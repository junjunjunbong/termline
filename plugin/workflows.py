"""Executable steps behind Claude Code's /termline:start, /termline:review and /termline:rename.

The steps are the same ones the CLI and the project skills for Claude Code and Codex run:
`start`, `review <step>` and `rename`. `lookup`, `propose` and `check` remain for agents and tests.
"""

import argparse
import asyncio
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import AsyncExitStack
from pathlib import Path

import drafts
from termline import api, workflow as steps
from termline.errors import plain_error
from termline.cli import lookup_forms
from termline.decisions import using_project
from termline.project import Project, plugin_project

REVIEW_STEPS = ("scan", "prepare", "continue", "suggest", "open", "serve", "status", "decide", "apply")


def tool(project, url, name, *, local_endpoint=False, **arguments):
    if url:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client

        async def call():
            async with AsyncExitStack() as stack:
                http = None
                if local_endpoint:
                    import httpx
                    http = await stack.enter_async_context(httpx.AsyncClient(trust_env=False, timeout=.6))
                r, w, _ = await stack.enter_async_context(streamable_http_client(url, http_client=http))
                session = await stack.enter_async_context(ClientSession(r, w))
                await session.initialize()
                result = await session.call_tool("termline_" + name, arguments)
                if result.isError:
                    raise ValueError(result.content[0].text)
                return result.structuredContent
        return asyncio.run(call())
    if name == "lookup":
        arguments.pop("include_forms")
        return lookup_forms(project.store, **arguments)
    with using_project(project):
        return getattr(api, name)(project.store, **arguments)


def workflow(args, root):
    if args.action == "start":
        return steps.start(root, os.environ["CLAUDE_PROJECT_DIR"])
    project = Project(root)
    if args.action == "propose":
        return tool(project, args.url, "propose", text=args.text, lang=args.lang, definition=args.definition,
                    proposed_by=args.proposed_by)
    if args.action == "lookup":
        return tool(project, args.url, "lookup", text=args.text, lang=args.lang, include_forms=True)
    if args.action == "check":
        def check(**kwargs):
            return tool(project, args.url, "check", **kwargs)
        report = drafts.documents(project, args.file, args.lang, check)
        return {"files": report}
    if not args.old or not args.new or not args.decided_by:
        raise ValueError("Rename needs OLD NEW --decided-by PERSON.")
    return steps.rename(project, args.old, args.new, args.lang, args.decided_by, args.date)


def review(argv):
    from termline.review_server import main as review_main
    try:
        root = plugin_project(os.environ["CLAUDE_PROJECT_DIR"])
        return review_main(["--project", str(root), *argv])
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit("termline: " + plain_error(exc))


def main():
    # `page` is the earlier name of the review steps.
    if sys.argv[1:2] == ["page"] or (sys.argv[1:2] == ["review"] and sys.argv[2:3] and sys.argv[2] in REVIEW_STEPS):
        return review(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", help="project relative to Claude Code's open folder")
    actions = parser.add_subparsers(dest="action", required=True)
    start = actions.add_parser("start")
    start.add_argument("--folder", dest="start_folder", help="project relative to Claude Code's open folder")
    propose = actions.add_parser("propose")
    propose.add_argument("text")
    propose.add_argument("--definition", required=True)
    propose.add_argument("--lang", required=True)
    propose.add_argument("--proposed-by", required=True)
    lookup = actions.add_parser("lookup")
    lookup.add_argument("text")
    lookup.add_argument("--lang")
    check = actions.add_parser("check")
    check.add_argument("file", nargs="?")
    check.add_argument("--lang")
    for action in (lookup, propose, check):
        action.add_argument("--url", help="use the team's configured streamable HTTP endpoint")
    rename = actions.add_parser("rename")
    rename.add_argument("old", nargs="?")
    rename.add_argument("new", nargs="?")
    rename.add_argument("--lang")
    rename.add_argument("--decided-by")
    rename.add_argument("--date")
    args = parser.parse_args()
    try:
        open_folder = Path(os.environ["CLAUDE_PROJECT_DIR"])
        folder = args.folder or getattr(args, "start_folder", None)
        if folder or args.action == "start":
            root = (open_folder / (folder or ".")).resolve()
        else:
            root = plugin_project(open_folder)
        result = workflow(args, root)
        if result is not None:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except (KeyError, TypeError, ValueError, OSError, sqlite3.Error, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"termline: {plain_error(exc)}\n")


if __name__ == "__main__":
    main()
