"""Serve one project's vocabulary over stdio or streamable HTTP."""

from .errors import plain_error
import argparse
import os
from contextlib import ExitStack
from importlib import import_module
from pathlib import Path
from typing import Any


def create_server(store=None, *, project_root=None, follow_setup=False, **settings):
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    app = FastMCP("termline", instructions=(
        "Look up terms before naming anything. Propose a missing term, check every "
        "draft, and consult the plan and its evidence before making a rename."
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
                    "No termline project here. Run /termline:start.")])
            project = Project(root)
            target = project.store.resolve()
            if not target.is_file():
                build(project)
        module = "termline.cli" if name == "lookup_forms" else "termline.api"
        with using_project(project) if project else ExitStack():
            return getattr(import_module(module), name)(target, *args, **kwargs)

    # HTTP tools share a thread-affine connection. Synchronous SDK handlers
    # finish on the server event loop before the next database call starts.
    @app.tool(annotations=read)
    def termline_lookup(text: str, lang: str | None = None, include_forms: bool = False) -> dict[str, Any]:
        """Look up a concept before naming it. Use its preferred text and preserve keep_forms."""
        if include_forms:
            return call("lookup_forms", text, lang)
        return call("lookup", text, lang)

    @app.tool(annotations=write)
    def termline_propose(text: str, definition: str, lang: str, proposed_by: str) -> dict[str, Any]:
        """Submit a candidate when lookup has no fit.

        For existing, use the returned preferred term. Track a pending ID for human approval.
        """
        return call("propose", text, definition, lang, proposed_by)

    @app.tool(annotations=read)
    def termline_check(text: str, lang: str, path: str | None = None) -> dict[str, Any]:
        """Check a complete draft before finishing. Fix the reported spans and check again."""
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
                from .graph import connect, writer

                # Synchronize opening with atomic build/scan publication. Once
                # open, Relate's own lock excludes other readers and writers.
                with writer(store, timeout=1):
                    db = resources.enter_context(connect(store, False))
                from .decisions import using_project, project_for
                from .project import Project
                project = project_for(store) if args.store else Project(root / args.project)
                resources.enter_context(using_project(project))
                app = create_server(db, host=host.strip("[]"), port=int(port))
                app.run(transport="streamable-http")
    except ModuleNotFoundError as exc:
        if exc.name not in {"mcp", "tomli"}:
            raise
        parser.exit(2, "Install termline with the agent extra to run the MCP server.\n")
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(2, f"termline mcp: {plain_error(exc)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
