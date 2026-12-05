"""Executable steps used by Claude Code's vocabulary commands."""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
from contextlib import AsyncExitStack
from pathlib import Path

import relate

import drafts
from termline import api
from termline.errors import plain_error
from termline.cli import add_plan_reasons, lookup_forms, reject
from termline.decisions import using_project
from termline.graph import connect, writer
from termline.project import PLUGIN_SELECTION, Project, build, init, local_review_dir, plugin_project
from termline.review import pending as pending_rows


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


def pending(store):
    with connect(store) as db:
        return {"pending": pending_rows(db)}


def decide(project, shown, line):
    store = project.store
    if not shown or len(shown) != len(set(shown)):
        raise ValueError("Supply the IDs in the order shown in the review list.")
    decisions = {}
    for item in line.split(","):
        match = re.fullmatch(r"\s*([1-9]\d*)\s+(approve|reject|merge into\s+(\S+))\s*", item)
        if not match or int(match[1]) > len(shown):
            raise ValueError(f"Unrecognized review decision: {item.strip()}")
        pid = shown[int(match[1]) - 1]
        if pid in decisions:
            raise ValueError("A proposal was selected twice.")
        decisions[pid] = (match[2].split()[0], match[3])
    results = []
    with using_project(project), writer(store, timeout=1), connect(store, False) as db:
        # Validate the whole line before the first mutation. New proposals do not shift the displayed IDs.
        for pid, (_, cid) in decisions.items():
            if not db.execute("MATCH (p:Proposal {id:$id,status:'pending'}) RETURN p.id", {"id": pid}).fetchone():
                raise ValueError(f"Proposal is no longer pending: {pid}. Show the list again.")
            if cid and not db.execute("MATCH (c:Concept {id:$id}) RETURN c.id", {"id": cid}).fetchone():
                raise ValueError(f"No such concept: {cid}")
        for pid, (choice, cid) in decisions.items():
            result = reject(db, pid) if choice == "reject" else api.approve(db, pid, cid)
            results.append({"proposal_id": pid, "decision": choice, **result})
    return {"decisions": results}


def start(root):
    open_folder = Path(os.environ["CLAUDE_PROJECT_DIR"]).resolve()
    if not root.is_relative_to(open_folder):
        raise ValueError("Choose a vocabulary folder inside the open project.")
    if not (root / "termline.toml").exists():
        root.mkdir(parents=True, exist_ok=True)
        ensure_line(root / ".gitattributes", "vocab/*.csv merge=union")
        ensure_line(root / ".gitignore", "*.termline-server.json")
    init(root, corpus_root=".", language="auto")
    project = Project(root)
    from termline.findings import documents, scope
    build(project, scan_corpus=True)
    with connect(project.store) as db:
        docs = documents(project, db)
    relative = os.path.relpath(root, open_folder)
    marker = open_folder / PLUGIN_SELECTION
    if root == open_folder:
        marker.unlink(missing_ok=True)
    else:
        local_review_dir(open_folder)
        marker.write_text(relative, encoding="utf-8")
    return {"project": relative, "markdown": sorted(docs), "scope": scope(project, docs)}


def ensure_line(path, line):
    if path.is_symlink():
        raise ValueError(f"Use a regular project file for {path.name}.")
    original = path.read_bytes() if path.exists() else b""
    if line.encode() not in original.splitlines():
        with path.open("ab") as stream:
            if original and not original.endswith(b"\n"):
                stream.write(b"\n")
            stream.write(line.encode() + b"\n")


def plan_report(project, change):
    corpora = project.config.get("corpus", [])
    root = project.root / corpora[0]["root"] if len(corpora) == 1 else project.root
    keeps, reviews = [], []
    with connect(project.store) as db:
        plan = api.plan(db, change)
        add_plan_reasons(db, plan["mentions"])
    for m in plan["mentions"]:
        site = {"file": os.path.relpath(root / m["path"], project.root), "line": m["line"], "text": m["surface"],
                "rule": m["rule"], "reason": m["reason"]}
        if m["action"] == "keep" and len(keeps) < 3:
            keeps.append(site)
        elif m["action"] == "review":
            reviews.append(site)
    return root, {"change": change, "counts": plan["counts"], "keep_examples": keeps, "review": reviews}


def workflow(args, root):
    if args.action == "start":
        return start(root)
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
    if args.action == "review":
        return decide(project, args.ids, args.decisions) if args.decisions else pending(project.store)
    if not args.old or not args.new or not args.decided_by:
        raise ValueError("Rename needs OLD NEW --decided-by PERSON.")
    from termline.cli import record_rename
    decision = record_rename(project, args.old, args.new, args.lang, args.decided_by, args.date)
    build(project, scan_corpus=True)
    _, report = plan_report(project, decision["id"])
    return {"decision": decision, **report, "gaps": api.gaps(project.store, decision["id"], limit=50), "affected": {lang: c["rename"] + c["review"] for lang, c in report["counts"].items()},
            "next": "Run /termline:apply."}


def main():
    if sys.argv[1:2] == ["page"]:
        from termline.review_server import main as review_main
        try:
            root = plugin_project(os.environ["CLAUDE_PROJECT_DIR"])
            return review_main(["--project", str(root), *sys.argv[2:]])
        except (OSError, ValueError, KeyError) as exc:
            raise SystemExit("termline: " + plain_error(exc))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", help="project relative to Claude Code's open folder")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("start")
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
    review = actions.add_parser("review")
    review.add_argument("--ids", nargs="+", help="stable IDs from the displayed list, in order")
    review.add_argument("--decisions", help="the person's one-line decisions")
    rename = actions.add_parser("rename")
    rename.add_argument("old", nargs="?")
    rename.add_argument("new", nargs="?")
    rename.add_argument("--lang")
    rename.add_argument("--decided-by")
    rename.add_argument("--date")
    args = parser.parse_args()
    try:
        open_folder = Path(os.environ["CLAUDE_PROJECT_DIR"])
        if args.folder or args.action == "start":
            root = (open_folder / (args.folder or ".")).resolve()
        else:
            root = plugin_project(open_folder)
        result = workflow(args, root)
        if result is not None:
            print(json.dumps(result, ensure_ascii=False, indent=2))
    except (KeyError, TypeError, ValueError, OSError, relate.Error, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"termline: {plain_error(exc)}\n")


if __name__ == "__main__":
    main()
