import argparse
import csv
import json
import sys
from contextlib import closing
from pathlib import Path
from subprocess import CalledProcessError
from urllib.parse import unquote

import relate

from .graph import CHANGE
from .ingest import ingest
from .query import ACTIONS, development, evidence, plan, stats


def json_text(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def print_plan(result, fmt):
    if fmt == "json":
        # Keep the file diffable without pretty-printing every field on its own line.
        header = {k: v for k, v in result.items() if k != "mentions"}
        print(json_text(header)[:-1] + ',"mentions":[')
        print(",\n".join(json_text(row) for row in result["mentions"]))
        print("]}")
        return
    print(f"# {result['change'].replace('=', ' → ')}\n\nRevision `{result['rev']}`\n")
    print("| Language | Rename | Keep | Review | Unrelated |\n|---|---:|---:|---:|---:|")
    for lang, counts in result["counts"].items():
        print("|", lang, "|", " | ".join(str(counts[a]) for a in ACTIONS), "|")
    path = None
    for r in result["mentions"]:
        if path != r["path"]:
            path = r["path"]
            print(f"\n### `{path}`\n")
            print("| Line:col | Surface | Action | Concept | Rule | Suggested term | Mention |")
            print("|---|---|---|---|---|---|---|")
        print(f"| {r['line']}:{r['col']} | {r['surface']} | {r['action']} | {r['concept']} | "
              f"{r['rule']} | {r['replacement'] or '—'} | `{r['id']}` |")


def print_evidence(result):
    nodes = {(n["label"], n["id"]): n for n in result["nodes"]}
    mention = result["nodes"][0]
    outgoing = {(tuple(e["from"]), e["rel"]): tuple(e["to"]) for e in result["edges"]}
    root = ("Mention", mention["id"])
    rule = nodes[outgoing[root, "DECIDED_BY"]]
    passage = outgoing[root, "IN"]
    document = nodes[outgoing[passage, "IN"]]
    suggestion = outgoing.get((root, "SUGGESTS"))
    change = f" → {nodes[suggestion]['text']}" if suggestion else ""
    print(f"{rule['action']}  {mention['surface']}{change}")
    print(f"{document['path']}:{mention['line']}:{mention['col']}")
    print(f"{rule['id']}  {rule['rationale']}\n")
    for e in result["edges"]:
        props = {k: v for k, v in e.items() if k not in ("from", "to", "rel")}
        extra = " " + json_text(props) if props else ""
        print(f"{':'.join(e['from'])} -[{e['rel']}{extra}]-> {':'.join(e['to'])}")
    for n in result["nodes"]:
        props = {k: v for k, v in n.items() if k not in ("label", "id")}
        if n["label"] == "Passage":
            props["text"] = unquote(props["text"])
        print(f"\n{n['label']}:{n['id']}  {json_text(props)}")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="termline")
    sub = parser.add_subparsers(dest="cmd", required=True)
    build = sub.add_parser("ingest", help="build a store from immutable Git objects")
    build.add_argument("--repo", required=True, type=Path)
    build.add_argument("--rev", required=True)
    build.add_argument("--langs", default="en,ko")
    show = sub.add_parser("plan", help="list resolved mentions")
    show.add_argument("--change", required=True)
    show.add_argument("--lang", choices=("en", "ko"))
    show.add_argument("--format", choices=("md", "json"), default="md")
    why = sub.add_parser("why", help="follow one mention's evidence edges")
    why.add_argument("mention_id")
    why.add_argument("--format", choices=("text", "json"), default="text")
    report = sub.add_parser("stats", help="inspect graph size and alignment coverage")
    report.add_argument("--audit", type=Path, help="optional development positions CSV")
    for p in (build, show, why, report):
        p.add_argument("--store", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.cmd == "ingest":
            ingest(args.repo, args.rev, args.langs.split(","), args.store)
            print(args.store)
            return 0
        if not args.store.is_file():
            raise ValueError(f"Store file does not exist: {args.store}")
        with closing(relate.connect(str(args.store), read_only=True)) as db:
            if args.cmd == "plan":
                print_plan(plan(db, args.change, args.lang), args.format)
            elif args.cmd == "why":
                result = evidence(db, args.mention_id)
                if args.format == "json":
                    print(json.dumps(result, ensure_ascii=False, indent=2))
                else:
                    print_evidence(result)
            else:
                result = stats(db)
                result["store_bytes"] = args.store.stat().st_size
                if args.audit:
                    kinds = {r["id"]: r["kind"] for r in db.execute("MATCH (r:Rule) RETURN r.id AS id, r.kind AS kind")}
                    with args.audit.open(encoding="utf-8", newline="") as f:
                        result["development"] = development(plan(db, CHANGE)["mentions"], csv.DictReader(f), kinds)
                print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError, CalledProcessError, relate.Error) as exc:
        parser.exit(2, f"termline: {exc}\n")
    return 0
