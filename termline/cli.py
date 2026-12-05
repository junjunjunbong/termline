"""CLI for project authors, writers, and reviewers."""

import argparse
import copy
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import relate

from . import api
from .decisions import using_project
from .graph import connect, uid, writer
from .proposals import reject
from .ingest import eligible, scan
from .project import HEADERS, Project, build, compile_vocab, import_table, init
from .query import ACTIONS, stats
from .similarity import COINED_THRESHOLD, normalize


def lookup_forms(store, text, lang=None):
    """Expand registered matches with their exact spellings for interactive lookup."""
    with connect(store) as db:
        result = api.lookup(db, text, lang)
        matches = []
        for match in result["matches"]:
            named = normalize(text) in (normalize(match["concept"]), normalize(match["concept_id"]))
            if match["query_status"] == "unknown" and not named and match["score"] < COINED_THRESHOLD:
                continue
            forms = db.execute(
                "MATCH (t:Term)-[:NAMES]->(:Concept {id:$cid}) "
                "RETURN t.lang AS lang, t.text AS text, t.status AS status ORDER BY lang, status, text",
                {"cid": match["concept_id"]},
            )
            matches.append({**match, "forms": list(forms)})
        return {**result, "matches": matches}


def record_rename(project, old, new, lang, decided_by, day=None):
    """Publish a validated vocabulary edit. Repeating the same decision reuses its ID."""
    old, new, decided_by = old.strip(), new.strip(), decided_by.strip()
    if not old or not new or not decided_by or normalize(old) == normalize(new):
        raise ValueError("Supply different old and new terms and the human decision maker.")
    day = date.fromisoformat(day).isoformat() if day else date.today().isoformat()
    with writer(project.store, timeout=1), TemporaryDirectory(dir=project.vocab) as scratch:
        staged = copy.copy(project)
        staged.vocab = Path(scratch)
        for table in HEADERS:
            if (project.vocab / (table + ".csv")).exists():
                shutil.copy2(project.vocab / (table + ".csv"), staged.vocab / (table + ".csv"))
        terms, changes = staged.read("terms"), staged.read("changes")
        # A local review must not race the HTTP writer.
        if project.store.is_file():
            with connect(project.store, False):
                pass
        matches = [t for t in terms if normalize(t["text"]) == normalize(old) and (not lang or t["lang"] == lang)]
        if len(matches) != 1:
            raise ValueError("Old term absent or ambiguous. Look it up and specify its language.")
        former, = matches
        cid, lang = former["concept_id"], former["lang"]
        owners = [t for t in terms if t["lang"] == lang and normalize(t["text"]) == normalize(new)]
        if any(t["concept_id"] != cid for t in owners):
            raise ValueError("New spelling already belongs to another concept in this language.")
        target = owners[0] if owners else None
        change_id = uid("change", cid, lang, normalize(old), normalize(new))
        # Freeze a legacy multilingual change before updating the current spellings.
        if any(c["from_concept"] == cid and not c.get("from_term") for c in changes):
            effective = compile_vocab(staged).nodes["Term"]
            for term in terms:
                if term["concept_id"] == cid:
                    tid = uid("t", cid, term["lang"], normalize(term["text"]))
                    term["status"] = effective[tid]["status"]
        expanded = []
        for previous in changes:
            if previous["from_concept"] != cid or previous.get("from_term"):
                expanded.append(previous)
                continue
            for retiring in terms:
                if retiring["concept_id"] == cid and retiring["status"] == "deprecated":
                    preferred = next(t for t in terms if t["concept_id"] == cid and t["lang"] == retiring["lang"]
                                     and t["status"] == "preferred")
                    expanded.append({**previous, "lang": retiring["lang"], "from_term": retiring["text"],
                                     "to_term": preferred["text"]})
        changes = expanded
        change = next((c for c in changes if c["from_concept"] == cid and c.get("lang") == lang
                       and c.get("from_term") == former["text"] and normalize(c["to_term"]) == normalize(new)), None)
        if change is None:
            if former["status"] != "preferred" and not (target and target["status"] == "preferred"):
                raise ValueError("Specify the current preferred term or rename an alias to that preferred term.")
            former["status"] = "deprecated"
            if target:
                target["status"] = "preferred"
            else:
                target = dict(concept_id=cid, lang=lang, text=new, status="preferred", note="", source_id="")
                terms.append(target)
            change = dict(id=change_id, from_concept=cid, from_term=former["text"], lang=lang, to_term=target["text"],
                          decided_by=decided_by, date=day, note="")
            changes.append(change)
        updated = []
        for name, rows in (("terms", terms), ("changes", changes)):
            if rows != project.read(name):
                staged.save(name, rows)
                updated.append(name + ".csv")
        compile_vocab(staged)
        published = []
        try:
            for name in updated:
                shutil.copy2(project.vocab / name, staged.vocab / (name + ".bak"))
                os.replace(staged.vocab / name, project.vocab / name)
                published.append(name)
        except OSError:
            for name in reversed(published):
                os.replace(staged.vocab / (name + ".bak"), project.vocab / name)
            raise
        return change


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
    if result.get("path_format") == "document-id":
        print("Document headings use store IDs. The why command shows each source path.\n")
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
        edit = r.get("edit", r)
        cells = [
            f"{r['line']}:{r['col']}",
            edit["surface"],
            r["action"],
            r["concept"],
            r["rule"],
            edit["replacement"] or "—",
            f"`{r['id']}`",
        ]
        print("| " + " | ".join("<br>".join(c.splitlines()).replace("|", r"\|") for c in cells) + " |")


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
        print(f"\n{n['label']}:{n['id']}  {json_text(props)}")


def changed_draft(store, project, base, lang):
    root = Path(project).resolve()
    git = ["git", "-C", str(root)]
    commit = subprocess.check_output(
        [*git, "rev-parse", "--verify", "--end-of-options", base + "^{tree}"], text=True
    ).strip()
    paths = (
        subprocess.check_output(
            [*git, "diff", "--name-only", "--relative", "-z", "--diff-filter=AMR", commit, "--", "."]
        )
        .decode()
        .split("\0")
    )
    findings = []
    for path in filter(None, paths):
        file = root / path
        if not file.is_file() or file.is_symlink() or not eligible(path, ["**/*"]):
            continue
        delta = subprocess.check_output(
            [*git, "diff", "--no-ext-diff", "--no-textconv", "--unified=0", commit, "--", path], text=True
        )
        lines = set()
        for start, count in re.findall(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", delta, re.M):
            lines.update(range(int(start), int(start) + int(count or 1)))
        try:
            text = file.read_bytes().decode()
        except UnicodeDecodeError:
            continue
        if "\0" in text:
            continue
        for f in api.check(store, text, lang, path)["findings"]:
            first = text.count("\n", 0, f["start"]) + 1
            last = text.count("\n", 0, f["end"]) + 1
            if any(i in lines for i in range(first, last + 1)):
                findings.append({**f, "path": path, "line": first})
    return {"findings": findings, "counts": dict(Counter(f["kind"] for f in findings))}


def export_drafts(project):
    for entry in project.config.get("checks", []):
        path = Path(entry["path"])
        root = project.root.resolve()
        file = root / path
        if (path.is_absolute() or ".." in path.parts or file.resolve() != file
                or not eligible(path.as_posix(), ["**/*"])):
            raise ValueError(f"Expected a project-relative draft path: {path}")
        yield path.as_posix(), entry["lang"], file.read_bytes().decode()


def query_value(value):
    if isinstance(value, relate.Vector):
        return list(value.values)
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.hex()
    return str(value)


def print_query(store, cypher, fmt):
    with connect(store, read_only=True) as db:
        cursor = db.execute(cypher)
        rows = [row.to_dict() for row in cursor]
        columns = [field[0] for field in cursor.description or []]
    if fmt == "json":
        print(json.dumps(rows, ensure_ascii=False, indent=2, default=query_value))
        return
    def cell(value):
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=query_value)
        return text.replace("|", r"\|").replace("\n", "<br>")
    print("| " + " | ".join(map(cell, columns)) + " |")
    print("| " + " | ".join("---" for _ in columns) + " |")
    for row in rows:
        print("| " + " | ".join(cell(row[k]) for k in columns) + " |")


def render(result, fmt, cmd):
    if cmd == "plan":
        print_plan(result, fmt)
    elif fmt == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif cmd == "why":
        print_evidence(result)
    elif cmd == "apply":
        for p in result["patches"]:
            print(p["diff"], end="")
        print("Review:", ", ".join(result["review"]) or "none")
    elif cmd == "check":
        if not result["findings"]:
            print("No findings.")
        for f in result["findings"]:
            print(f"- {f['kind']} [{f['start']},{f['end']}): {f['surface']} — {f['message']}")
    elif cmd == "lookup":
        for m in result["matches"]:
            print(
                f"- {m['concept']} ({m['query_status']}, {m['score']:.3f}) — "
                + ", ".join(f"{l}: {t}" for l, t in m["use"].items())
            )
            if m["definition"]:
                print("  " + m["definition"])
            if m["keep_forms"]:
                print("  Keep: " + ", ".join(m["keep_forms"]))
    elif cmd == "propose":
        print(result["status"], result["proposal_id"], result["message"])
        for s in result["similar"]:
            print(f"- {s['preferred']} ({s['concept_id']}, {s['score']:.3f})")
    else:
        for k, v in result.items():
            print(f"- {k}: {json_text(v) if isinstance(v, dict) else v}")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "review":
        from .review_server import main as review_main
        return review_main(argv[1:])
    if argv and argv[0] in ("mcp", "install-agent"):
        name = "termline." + {"mcp": "mcp_server", "install-agent": "install"}[argv[0]]
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError as exc:
            if exc.name != name:
                raise
            print(
                f"termline: {argv[0]} needs {name}, which is missing from this installation.",
                file=sys.stderr,
            )
            return 2
        return module.main(argv[1:])

    parser = argparse.ArgumentParser(prog="termline")
    sub = parser.add_subparsers(dest="cmd", required=True)
    parsers = {
        name: sub.add_parser(name)
        for name in (
            "init",
            "import",
            "build",
            "scan",
            "plan",
            "why",
            "apply",
            "lookup",
            "check",
            "propose",
            "approve",
            "reject",
            "record-rename",
            "review",
            "export",
            "stats",
            "query",
            "mcp",
            "install-agent",
        )
    }
    for p in parsers.values():
        p.add_argument("--project", type=Path)
        p.add_argument("--store", type=Path)
        formats = ("md", "table", "json") if p is parsers["query"] else ("md", "json")
        p.add_argument("--format", choices=formats, default="md")
    imp = parsers["import"]
    imp.add_argument("kind", choices=("markdown-table", "csv-dictionary"))
    imp.add_argument("file", type=Path)
    imp.add_argument("--columns")
    imp.add_argument("--from-col")
    imp.add_argument("--to-col")
    imp.add_argument("--from-lang", default="en")
    imp.add_argument("--lang")
    imp.add_argument("--source-id")
    for name in ("plan", "apply"):
        parsers[name].add_argument("--change", required=True)
        parsers[name].add_argument("--lang")
    parsers["plan"].add_argument(
        "--document-ids",
        action="store_true",
        help="use stable document IDs as path references in a shareable report",
    )
    parsers["why"].add_argument("mention_id")
    parsers["query"].add_argument("cypher")
    parsers["plan"].add_argument("--without", choices=["translation-links"])
    parsers["apply"].add_argument("--root", type=Path)
    parsers["apply"].add_argument("--write", action="store_true")
    for name in ("lookup", "propose"):
        parsers[name].add_argument("phrase", nargs="?")
        parsers[name].add_argument("--text")
        parsers[name].add_argument("--lang", required=name == "propose")
    parsers["propose"].add_argument("--definition", required=True)
    parsers["propose"].add_argument("--proposed-by", required=True)
    parsers["approve"].add_argument("proposal_id")
    parsers["approve"].add_argument("--concept-id")
    parsers["reject"].add_argument("proposal_id")
    rename = parsers["record-rename"]
    rename.add_argument("old")
    rename.add_argument("new")
    rename.add_argument("--lang")
    rename.add_argument("--decided-by", required=True)
    rename.add_argument("--date")
    parsers["check"].add_argument("file", nargs="?")
    parsers["check"].add_argument("--diff", metavar="BASE")
    parsers["check"].add_argument("--lang", required=True)
    parsers["export"].add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    use_project = args.project is not None or args.store is None
    args.project = args.project or Path(".")
    cmd = args.cmd
    try:
        if cmd == "init":
            result = init(args.project, args.store)
        elif cmd == "record-rename":
            result = record_rename(Project(args.project, args.store), args.old, args.new, args.lang,
                                   args.decided_by, args.date)
        elif cmd in ("build", "scan", "import"):
            project = Project(args.project, args.store)
            if cmd == "import":
                if args.kind == "markdown-table":
                    if not args.columns:
                        raise ValueError("markdown-table requires --columns 'column=lang,column=lang'")
                    columns = dict(pair.strip().split("=", 1) for pair in args.columns.split(","))
                else:
                    if not all((args.from_col, args.to_col, args.lang)):
                        raise ValueError("csv-dictionary requires --from-col, --to-col and --lang")
                    columns = {args.from_col: args.from_lang, args.to_col: args.lang}
                result = import_table(project, args.file, columns, args.kind, args.source_id)
            else:
                result = (build if cmd == "build" else scan)(project)
        else:
            store = args.store or Project(args.project).store
            if cmd == "plan":
                result = api.plan(store, args.change, args.lang, translation_links=not args.without)
                if args.document_ids:
                    with connect(store) as db:
                        ids = {
                            r["path"]: r["id"]
                            for r in db.execute("MATCH (d:Document) RETURN d.path AS path, d.id AS id")
                        }
                    result["path_format"] = "document-id"
                    for m in result["mentions"]:
                        m["path"] = ids[m["path"]]
            elif cmd == "why":
                result = api.why(store, args.mention_id)
            elif cmd == "lookup":
                phrase = args.text or args.phrase
                if not phrase:
                    raise ValueError(f"{cmd} requires a phrase")
                result = api.lookup(store, phrase, args.lang)
            elif cmd in ("propose", "approve", "reject"):
                project = Project(args.project, args.store) if use_project else None
                with using_project(project):
                    if cmd == "propose":
                        result = api.propose(store, args.text or args.phrase, args.definition, args.lang, args.proposed_by)
                    elif cmd == "approve":
                        result = api.approve(store, args.proposal_id, args.concept_id)
                    else:
                        result = reject(store, args.proposal_id)
            elif cmd == "check":
                if bool(args.diff) == bool(args.file):
                    raise ValueError("check requires either a file, - for stdin, or --diff BASE")
                if args.diff:
                    result = changed_draft(store, args.project, args.diff, args.lang)
                else:
                    text = sys.stdin.read() if args.file == "-" else Path(args.file).read_bytes().decode()
                    result = api.check(store, text, args.lang, None if args.file == "-" else args.file)
            elif cmd == "apply":
                root = args.root
                if root is None:
                    project = Project(args.project) if (args.project / "termline.toml").exists() else None
                    corpora = project.config.get("corpus", []) if project else []
                    root = args.project / corpora[0]["root"] if len(corpora) == 1 else args.project
                project = Project(args.project, args.store) if use_project else None
                with using_project(project):
                    result = api.apply(store, args.change, root, args.lang, args.write)
            elif cmd == "export":
                path = args.out or Path("web/data") / (Path(store).stem + ".json.gz")
                drafts = export_drafts(Project(args.project)) if use_project else ()
                result = api.export(store, path, drafts=drafts)
            elif cmd == "query":
                print_query(store, args.cypher, args.format)
                return 0
            else:
                with connect(store) as db:
                    result = {**stats(db), "store_bytes": Path(store).stat().st_size}
        render(result, args.format, cmd)
    except api.StalePlan as exc:
        if args.format == "json":
            parser.exit(2, json_text({"error": "Document changed since scan", "stale": exc.stale}) + "\n")
        parser.exit(2, f"termline: {exc}\n")
    except (ValueError, OSError, subprocess.CalledProcessError, re.error, relate.Error) as exc:
        parser.exit(2, f"termline: {exc}\n")
    return 0
