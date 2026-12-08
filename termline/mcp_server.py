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
        "People keep this project's terminology with three commands: start chooses the first standard terms, "
        "review checks the documents and settles terminology questions, and rename renames a term across "
        "the documents. Your part is to look up, check and propose. Find terms with termline_context for a "
        "task or passage and termline_lookup for one concept, and reuse supplied definitions. Active termline "
        "hooks check the configured Markdown you save and stay silent when it passes. Check other drafts, and "
        "documents a hook reports as unchecked, with termline_check: pass the text, or only the path of a "
        "saved document. Submit missing terms with termline_propose; the person decides them in review. "
        "termline_gaps, termline_plan and termline_why support review and rename. These tools cannot approve "
        "terms or change documents. Human decisions are visible on the next call."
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
                    "No termline project here. Ask the person to run the start command: /termline:start with "
                    "the Claude Code plugin, /termline-start in Claude Code or $termline-start in Codex.")])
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
    @app.tool(title="Find terms for a task or passage", annotations=read)
    def termline_context(text: str = "", lang: str | None = None, limit: int | None = None,
                         max_chars: int | None = None, detail: str = "compact") -> dict[str, Any]:
        """Find the registered terms in a task description, passage or whole document.

        detail "compact" (default) reads up to 200,000 characters, so pass a whole document
        in one call; it returns one line per term with the form to use, allowed and avoided
        forms, protected spellings and a short definition, and reports how much text it read.
        detail "full" reads up to 20,000 characters and returns complete JSON records with
        concept IDs. Reuse supplied vocabulary before calling again. Pending proposals are
        counted separately and are not standards. For one unknown or ambiguous term, use
        termline_lookup."""
        return call("task_context", text, lang, limit, max_chars, detail)

    @app.tool(title="Look up a term or concept", annotations=read)
    def termline_lookup(text: str, lang: str | None = None, include_forms: bool = False) -> dict[str, Any]:
        """Find terms by name, concept ID or definition and compare matching concepts.

        Use for one unknown or ambiguous term; use termline_context for a whole task
        or passage. Returns preferred forms and protected spellings; include_forms
        also returns registered forms. Confirm that a similar candidate's meaning fits."""
        if include_forms:
            return call("lookup_forms", text, lang)
        return call("lookup", text, lang)

    @app.tool(title="Check terminology coverage in translations", annotations=read)
    def termline_gaps(change_id: str | None = None, lang: str | None = None, limit: int = 50) -> dict[str, Any]:
        """Check terminology coverage in stored source and translation passages.

        Find translations with no registered spelling for a concept named in the source.
        A result may be an omitted concept or an unregistered local spelling. Inspect
        the paired evidence before proposing a term. Counts include passages beyond
        the example limit. Use termline_check for a supplied draft."""
        return call("gaps", change_id=change_id, lang=lang, limit=limit)

    @app.tool(title="Propose a term for human review", annotations=write)
    def termline_propose(text: str, lang: str, proposed_by: str, definition: str | None = None,
                         concept_id: str | None = None, kind: str | None = None,
                         evidence_ids: list[str] | None = None) -> dict[str, Any]:
        """Submit a candidate term for the person's review.

        Provide a definition for a new concept, or concept_id, kind and evidence_ids
        for an old spelling or allowed variant. In review a person selects or writes the
        wording and approves it. A proposal does not approve terminology or edit documents."""
        return call("propose", text, definition, lang, proposed_by, concept_id=concept_id,
                    kind=kind, evidence_ids=evidence_ids)

    @app.tool(title="Check terminology in a draft or a saved document", annotations=read)
    def termline_check(text: str | None = None, lang: str | None = None, path: str | None = None,
                       before: str | None = None) -> dict[str, Any]:
        """Check terminology in a complete draft, or in a saved project document.

        With text (an empty string included), the text is checked and path only says
        where it belongs; lang is required. Without text, path names a saved document
        that termline.toml manages, which is read from disk; lang defaults to its
        configured language and findings carry line numbers. Provide confirmed previous
        text in before to detect edits to protected or undecided names. Reports findings
        without editing text. This checks terminology, not factual correctness. Use
        termline_gaps for stored translation coverage."""
        if text is not None:
            if lang is None:
                raise ValueError("lang is required when text is supplied.")
            if before is not None:
                return call("check", text, lang, path, before=before)
            return call("check", text, lang, path)
        if path is None:
            raise ValueError("Supply the draft as text, or omit text and give the path of a saved project document.")
        return call("check_document", path, lang, before=before)

    @app.tool(title="Preview a recorded term change", annotations=read)
    def termline_plan(change_id: str, lang: str | None = None, translation_links: bool = True) -> dict[str, Any]:
        """Preview document updates for an existing change_id.

        Returns mention decisions: rename, keep, unrelated or review. Show the preview
        for human approval before applying document updates. Use termline_why for
        a mention's evidence. This tool does not edit documents or approve vocabulary.
        """
        if translation_links:
            return call("plan", change_id, lang)
        return call("plan", change_id, lang, translation_links=False)

    @app.tool(title="Explain a term-change decision", annotations=read)
    def termline_why(mention_id: str) -> dict[str, Any]:
        """Explain a stored mention decision from a document-change preview.

        Pass a mention_id from termline_plan to see its rule, source passage and graph
        evidence. This explains a recorded term change, not arbitrary draft findings."""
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
