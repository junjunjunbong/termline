"""Serve one project's vocabulary over stdio or streamable HTTP."""

from .errors import plain_error
import argparse
import os
import json
import secrets
import socket
from contextlib import ExitStack, asynccontextmanager, closing, contextmanager
from http.client import HTTPConnection, HTTPException
from ipaddress import ip_address
from importlib import import_module
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .atomic import atomic_open


def announcement_file(store):
    return Path(str(store) + ".termline-server.json")


@contextmanager
def announce(store, endpoint, instance):
    path = announcement_file(store)
    with atomic_open(path, "w", encoding="utf-8") as out:
        json.dump({"url": endpoint, "instance": instance}, out)
    try:
        yield
    finally:
        # Another local server may have announced itself while this one ran.
        # Its discovery record must survive this server shutting down.
        try:
            if (not path.is_symlink() and path.is_file() and path.stat().st_size <= 1024
                    and json.loads(path.read_bytes()).get("instance") == instance):
                path.unlink(missing_ok=True)
        except (OSError, ValueError, TypeError, AttributeError):
            pass


def live_endpoint(store):
    """Check the local writer's identity before handing a draft to its endpoint."""
    try:
        path = announcement_file(store)
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024:
            return None
        record = json.loads(path.read_bytes())
        url = urlsplit(record["url"])
        host = ip_address(url.hostname)
        if url.scheme != "http" or not url.port or url.path != "/mcp" or url.username or url.query or url.fragment:
            return None
        with closing(HTTPConnection(str(host), url.port, timeout=.15)) as http:
            http.connect()
            if not host.is_loopback and host != ip_address(http.sock.getsockname()[0]):
                return None
            http.request("GET", "/termline-health")
            reply = http.getresponse()
            if reply.status == 200 and reply.read(128).decode() == record["instance"]:
                return record["url"]
    except (OSError, HTTPException, KeyError, TypeError, ValueError):
        pass
    return None


def serve_http(app, store, host, port):
    import uvicorn
    from starlette.responses import PlainTextResponse

    instance = secrets.token_hex(24)
    # Advertise an address usable on the machine that owns the store.
    address = ip_address(socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)[0][4][0])
    if address.is_unspecified:
        address = ip_address("127.0.0.1" if address.version == 4 else "::1")
    authority = f"[{address}]" if address.version == 6 else str(address)
    endpoint = f"http://{authority}:{port}/mcp"

    @app.custom_route("/termline-health", methods=["GET"])
    async def health(request):
        return PlainTextResponse(instance)

    web = app.streamable_http_app()
    original_lifespan = web.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application):
        async with original_lifespan(application):
            with announce(store, endpoint, instance):
                yield

    web.router.lifespan_context = lifespan
    uvicorn.run(web, host=host, port=port, log_level=app.settings.log_level.lower())


def create_server(store=None, *, project_root=None, follow_setup=False, **settings):
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    app = FastMCP("termline", instructions=(
        "Use termline_context for task vocabulary and reuse supplied definitions. "
        "Look up missing or ambiguous concepts, propose missing terms without approving them, "
        "and check complete drafts. Human approvals are visible on the next call. "
        "Consult the plan and its evidence before an explicitly approved rename."
    ), **settings)
    read = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
    write = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False)

    def call(name, *args, **kwargs):
        from .decisions import using_project
        from .project import Project, build, plugin_project
        target = store
        project = None
        if project_root is not None:
            root = plugin_project(project_root) if follow_setup else project_root
            if not (root / "termline.toml").is_file():
                from mcp.types import CallToolResult, TextContent
                return CallToolResult(isError=True, structuredContent={}, content=[TextContent(type="text", text=
                    "No termline project here. Initialize and review a glossary with termline init and termline review, or use /termline:start in the Claude Code plugin.")])
            project = Project(root)
            target = project.store.resolve()
            if not target.is_file():
                build(project)
        module = {"lookup_forms": "termline.cli", "task_context": "termline.task_context"}.get(name, "termline.api")
        with using_project(project) if project else ExitStack():
            return getattr(import_module(module), name)(target, *args, **kwargs)

    # Open the store for each call. This lets human review publish a new graph
    # while clients stay connected; the next call reads the newly approved data.
    # The existing transaction/publication locks serialize vocabulary writes.
    @app.tool(annotations=read)
    def termline_context(text: str = "", lang: str | None = None, limit: int = 12,
                         max_chars: int = 6000) -> dict[str, Any]:
        """Get bounded task vocabulary in one call. Pending proposals are not team standards."""
        return call("task_context", text, lang, limit, max_chars)

    @app.tool(annotations=read)
    def termline_lookup(text: str, lang: str | None = None, include_forms: bool = False) -> dict[str, Any]:
        """Look up a concept before naming it. Use its preferred text and preserve keep_forms."""
        if include_forms:
            return call("lookup_forms", text, lang)
        return call("lookup", text, lang)

    @app.tool(annotations=read)
    def termline_gaps(change_id: str | None = None, lang: str | None = None, limit: int = 50) -> dict[str, Any]:
        """Find aligned translations missing a local term. Counts include passages beyond the example limit."""
        return call("gaps", change_id=change_id, lang=lang, limit=limit)

    @app.tool(annotations=write)
    def termline_propose(text: str, lang: str, proposed_by: str, definition: str | None = None,
                         concept_id: str | None = None, kind: str | None = None,
                         evidence_ids: list[str] | None = None) -> dict[str, Any]:
        """Submit a new term with its definition, or an old-spelling or allowed-variant with its concept and gap IDs."""
        return call("propose", text, definition, lang, proposed_by, concept_id=concept_id,
                    kind=kind, evidence_ids=evidence_ids)

    @app.tool(annotations=read)
    def termline_check(text: str, lang: str, path: str | None = None,
                       before: str | None = None) -> dict[str, Any]:
        """Check a complete draft. Supply its previous text to flag edits to protected or undecided names."""
        if before is not None:
            return call("check", text, lang, path, before=before)
        return call("check", text, lang, path)

    @app.tool(annotations=read)
    def termline_plan(change_id: str, lang: str | None = None, translation_links: bool = True) -> dict[str, Any]:
        """Before a rename, list decisions by mention.

        Apply rename suggestions, preserve keep and unrelated mentions, and inspect review decisions.
        """
        if translation_links:
            return call("plan", change_id, lang)
        return call("plan", change_id, lang, translation_links=False)

    @app.tool(annotations=read)
    def termline_why(mention_id: str) -> dict[str, Any]:
        """Explain a plan mention. Follow its evidence edges to the rule, source and passage."""
        return call("why", mention_id)

    return app


def project_store(project: Path) -> Path:
    try:
        import tomllib
    except ImportError:  # Python 3.10
        import tomli as tomllib

    with (project / "termline.toml").open("rb") as config:
        return project / tomllib.load(config).get("store", "termline.rl")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="termline mcp", description=__doc__)
    location = parser.add_mutually_exclusive_group()
    location.add_argument("--store", type=Path)
    location.add_argument("--project", type=Path, default=Path("."))
    parser.add_argument("--http", metavar="HOST:PORT", help="serve multiple clients at /mcp")
    args = parser.parse_args(argv)
    try:
        # Claude supplies the project root even when opened in a subdirectory.
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR", "."))
        if not args.store and not args.http:
            follow_setup = "CLAUDE_PROJECT_DIR" in os.environ and args.project == Path(".")
            create_server(project_root=(root / args.project).resolve(), follow_setup=follow_setup).run(transport="stdio")
            return 0
        store = root / args.store if args.store else project_store(root / args.project)
        if not store.is_file():
            raise ValueError(f"Store file does not exist: {store}")
        with ExitStack() as resources:
            if args.http is None:
                create_server(store.resolve()).run(transport="stdio")
            else:
                host, sep, port = args.http.rpartition(":")
                if not host or not sep or not port.isdigit() or not 0 < int(port) <= 65535:
                    raise ValueError("Expected --http HOST:PORT, for example 127.0.0.1:8765")
                from .decisions import using_project, project_for
                from .project import Project
                project = project_for(store) if args.store else Project(root / args.project)
                resources.enter_context(using_project(project))
                app = create_server(store.resolve(), host=host.strip("[]"), port=int(port))
                serve_http(app, store, host.strip("[]"), int(port))
    except ModuleNotFoundError as exc:
        if exc.name not in {"mcp", "tomli"}:
            raise
        parser.exit(2, "Install termline with the agent extra to run the MCP server.\n")
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(2, f"termline mcp: {plain_error(exc)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
