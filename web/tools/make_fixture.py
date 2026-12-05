"""Stand-in for termline export, using the pinned engine's plan and evidence queries."""

import gzip
import json
import os
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote

import relate

from termline.graph import PIN
from termline.query import evidence, plan, stats


STORE = Path("stores/k8s-current.rl")
OUTPUT = Path("web/data/k8s-current.json.gz")


def records(db, label):
    return [row["props"] for row in db.execute(
        f"MATCH (n:{label}) RETURN properties(n) AS props ORDER BY n.id"
    )]


def links(db, label, relation, target):
    found = defaultdict(list)
    for row in db.execute(
        f"MATCH (a:{label})-[:{relation}]->(b:{target}) RETURN a.id AS a, b.id AS b ORDER BY a, b"
    ):
        found[row["a"]].append(row["b"])
    return found


def explain(db, mention_id):
    graph = evidence(db, mention_id)
    # The slice's writer escaped these specific fields before storing them.
    for node in graph["nodes"]:
        if node["label"] in {"Passage", "Term"}:
            node["text"] = unquote(node["text"])
        if node["label"] == "Document":
            node["path"] = unquote(node["path"])
    for edge in graph["edges"]:
        if edge["rel"] == "TRANSLATION_OF":
            edge["basis"] = unquote(edge["basis"])
    return graph


def export_fixture(db):
    concepts = records(db, "Concept")
    terms = records(db, "Term")
    rules = records(db, "Rule")
    changes = records(db, "Change")
    if {change["rev"] for change in changes} != {PIN}:
        raise ValueError("Expected the committed store at the pinned revision")

    for concept in concepts:
        concept["definition"] = concept["description"]
    named = links(db, "Term", "NAMES", "Concept")
    glossary = links(db, "Term", "FROM", "Source")
    for term in terms:
        term["text"] = unquote(term["text"])
        if term["status"] == "listed":
            term["note"] = "Listed in the source glossary."
        term["status"] = {"current": "preferred", "former": "deprecated", "listed": "allowed"}[term["status"]]
        if named[term["id"]]:
            term["concept_id"], = named[term["id"]]
        term["source_id"], = glossary[term["id"]]
    rule_sources = links(db, "Rule", "FROM", "Source")
    for rule in rules:
        sources = rule_sources[rule["id"]]
        rule["source_id"] = sources[0]
        if len(sources) > 1:
            rule["source_ids"] = sources

    plans = {}
    graphs = {}
    keep_counts = Counter()
    for change in changes:
        result = plan(db, change["id"])
        plans[change["id"]] = result
        for row in result["mentions"]:
            row["path"] = unquote(row["path"])
            if row["action"] == "keep" and keep_counts[row["rule"]] < 50:
                keep_counts[row["rule"]] += 1
            elif row["action"] not in {"rename", "review"}:
                continue
            graphs[row["id"]] = explain(db, row["id"])

    built_at = datetime.now(timezone.utc)
    if "SOURCE_DATE_EPOCH" in os.environ:
        built_at = datetime.fromtimestamp(int(os.environ["SOURCE_DATE_EPOCH"]), timezone.utc)
    return {
        "meta": {"name": STORE.stem, "rev": PIN, "store": STORE.as_posix(),
                 "built_at": built_at.isoformat(timespec="seconds")},
        "concepts": concepts, "terms": terms, "rules": rules, "sources": records(db, "Source"),
        "changes": changes, "plans": plans, "evidence": graphs, "proposals": records(db, "Proposal"),
        "documents": [{"id": doc["id"], "lang": doc["lang"], "path": unquote(doc["path"])}
                      for doc in records(db, "Document")], "stats": stats(db),
    }


def main():
    if not STORE.is_file():
        raise SystemExit(f"Run from the repository root with {STORE} available")
    with closing(relate.connect(str(STORE), read_only=True)) as db:
        data = export_fixture(db)
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    compressed = gzip.compress(encoded, compresslevel=9, mtime=0)
    with TemporaryDirectory(dir=OUTPUT.parent) as staging:
        staged = Path(staging) / OUTPUT.name
        staged.write_bytes(compressed)
        staged.replace(OUTPUT)
    for result in data["plans"].values():
        print(result["change"], len(result["mentions"]), "mentions", result["counts"])
    print(OUTPUT, OUTPUT.stat().st_size, "bytes,", len(data["evidence"]), "evidence graphs")


if __name__ == "__main__":
    main()
