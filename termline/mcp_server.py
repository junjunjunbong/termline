"""Serve one project's vocabulary over MCP stdio."""

import argparse
import os
from importlib import import_module
from pathlib import Path
from typing import Any


def create_server(store: Path):
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    store = store.resolve()
    app = FastMCP("termline", instructions=(
        "Look up terms before naming anything. Propose a missing term, check every "
        "draft, and consult the plan and its evidence before making a rename."
    ))
    read = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
    write = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)

    # The API owns each connection, including read-only mode for the four reads.
    # Import on dispatch so listing the tools does not load the database engine.
    @app.tool(annotations=read)
    def termline_lookup(text: str, lang: str | None = None) -> dict[str, Any]:
        """Look up a concept before naming it. Use its preferred text and preserve keep_forms."""
        return import_module("termline.api").lookup(store, text, lang)

    @app.tool(annotations=write)
    def termline_propose(text: str, definition: str, lang: str, proposed_by: str) -> dict[str, Any]:
        """Submit a candidate when lookup has no fit.

        For existing, use the returned preferred term. Track a pending ID for human approval.
        """
        return import_module("termline.api").propose(store, text, definition, lang, proposed_by)

    @app.tool(annotations=read)
    def termline_check(text: str, lang: str, path: str | None = None) -> dict[str, Any]:
        """Check a complete draft before finishing. Fix the reported spans and check again."""
        return import_module("termline.api").check(store, text, lang, path)

    @app.tool(annotations=read)
    def termline_plan(change_id: str, lang: str | None = None) -> dict[str, Any]:
        """Before a rename, list decisions by mention.

        Apply rename suggestions, preserve keep and unrelated mentions, and inspect review decisions.
        """
        return import_module("termline.api").plan(store, change_id, lang)

    @app.tool(annotations=read)
    def termline_why(mention_id: str) -> dict[str, Any]:
        """Explain a plan mention. Follow its evidence edges to the rule, source and passage."""
        return import_module("termline.api").why(store, mention_id)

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
    args = parser.parse_args(argv)
    try:
        # Claude supplies the project root even when opened in a subdirectory.
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR", "."))
        store = root / args.store if args.store else project_store(root / args.project)
        if not store.is_file():
            raise ValueError(f"Store file does not exist: {store}")
        app = create_server(store)
    except ModuleNotFoundError as exc:
        if exc.name not in {"mcp", "tomli"}:
            raise
        parser.exit(2, "Install termline with the agent extra to run the MCP server.\n")
    except (OSError, ValueError, TypeError) as exc:
        parser.exit(2, f"termline mcp: {exc}\n")
    app.run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
