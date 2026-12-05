import json
from collections import Counter
from contextlib import closing

import pytest
import relate

from termline.cli import main
from termline.project import Project
from termline.query import evidence

PACK = Project("packs/kubernetes")
STORE = PACK.store
PIN = PACK.config["corpus"][0]["rev"]
CHANGE = PACK.read("changes")[0]["id"]


@pytest.mark.skipif(not STORE.is_file(), reason="sample store absent")
def test_pinned_plan_and_evidence(capsys):
    args = ["plan", "--store", str(STORE), "--change", CHANGE, "--format", "json"]
    assert main(args) == 0
    result = json.loads(capsys.readouterr().out)
    rows = result["mentions"]
    with open("data/plans/current_master_control-plane.json") as f:
        baseline = json.load(f)
    assert {r["id"]: r["action"] for r in rows} == {
        r["id"]: r["action"] for r in baseline["mentions"]
    }
    assert result["rev"] == PIN and set(result["counts"]) == {"en", "ko"}
    assert len(rows) == len({r["id"] for r in rows})
    counts = Counter((r["lang"], r["action"]) for r in rows)
    assert result["counts"] == {
        "en": {"rename": 57, "keep": 2010, "review": 125, "unrelated": 37},
        "ko": {"rename": 10, "keep": 322, "review": 7, "unrelated": 4},
    }
    for lang, actions in result["counts"].items():
        assert all(n == counts[lang, action] for action, n in actions.items())
    for row in rows:
        expected = {"ko": "컨트롤 플레인", "en": "control plane"}[row["lang"]]
        assert row["replacement"] == (expected if row["action"] == "rename" else None)
    assert main(args + ["--lang", "ko"]) == 0
    filtered = json.loads(capsys.readouterr().out)
    assert filtered["mentions"] == [r for r in rows if r["lang"] == "ko"]
    assert main(args + ["--lang", "ko", "--without", "translation-links"]) == 0
    local = json.loads(capsys.readouterr().out)["mentions"]
    differences = [(a["id"], a["action"], b["action"])
                   for a, b in zip(filtered["mentions"], local) if a["action"] != b["action"]]
    assert differences == [("m-6d2369ba901337a3118c", "rename", "review")]
    with closing(relate.connect(str(STORE), read_only=True)) as db:
        assert len(rows) == db.execute("MATCH (m:Mention) RETURN count(m) AS n").fetchone()["n"]
        for r in db.execute("MATCH (m:Mention)-[:IN]->(p:Passage) RETURN p.text AS text, "
                            "m.start AS lo, m.end AS hi, m.surface AS surface"):
            assert r["text"][r["lo"]:r["hi"]] == r["surface"]
        example = next(r for r in filtered["mentions"] if r["rule"] == "translated")
        why = evidence(db, example["id"])
        rels = {e["rel"] for e in why["edges"]}
        assert {"DECIDED_BY", "FROM", "HAS_FORM", "REFERS_TO", "IN", "TRANSLATION_OF", "TRANSLATES",
                "SUGGESTS", "REPLACED_BY"} <= rels
        assert {"issue", "kep", "naming", "glossary"} <= {n["id"] for n in why["nodes"] if n["label"] == "Source"}
        with pytest.raises(ValueError, match="No such mention"):
            evidence(db, "unknown")


def test_documented_queries_match_shipped_stores(capsys):
    import re
    import shlex
    from pathlib import Path

    guide = Path("docs/QUERIES.md").read_text()
    stores = dict(re.findall(r"^([QK])=(\S+)$", guide, re.M))
    examples = re.findall(r'```sh\nuv run termline (query .*?)\n```\n\n((?:\|[^\n]*\|\n)+)', guide, re.S)
    assert len(examples) == 5
    for cmd, table in examples:
        args = shlex.split(cmd)
        args[2] = stores[args[2].removeprefix("$")]
        assert main(args) == 0
        assert capsys.readouterr().out == table


def test_resolve_shipped_passages(tmp_path):
    """Rescore the published current passages without requiring a website checkout."""
    from termline import api
    from termline.graph import Graph, LABELS, connect
    from termline.ingest import Scanner, add_scan_rules, resolve_translation_links
    from termline.markdown import Block
    from termline.passages import Sentences

    with connect(STORE) as db:
        graph = Graph.read(db, set(LABELS) - {"Mention"})
    graph.edges["Passage", "USES", "Term"].clear()
    add_scan_rules(graph)
    scanner = Scanner(graph, PACK.config["corpus"][0])
    for pid, did in graph.edges["Passage", "IN", "Document"]:
        p = graph.nodes["Passage"][pid]
        d = graph.nodes["Document"][did]
        block = Block(p["line"], p["kind"], p["text"])
        # The published pack contains sparse blocks. Preserve original line numbers.
        # There are no human sentence decisions to carry over.
        scanner.project_path = d["path"]
        scanner.sentences = Sentences("\n" * (p["line"] - 1) + p["text"])
        if d["lang"] == "en":
            scanner.source_facts(pid, block)
        scanner.mentions(did, pid, d["path"], d["lang"], block, d["lang"] != "en")

    with open("data/plans/current_master_control-plane.json") as stream:
        baseline = {r["id"]: r for r in json.load(stream)["mentions"]}
    # Omitted blocks may carry content signals. Check both extremes for every
    # positional link. Shared anchors stay eligible in both runs.
    for allow_positional in (False, True):
        for link in graph.edges["Passage", "TRANSLATION_OF", "Passage"].values():
            link["consistent"] = allow_positional or link["method"] == "shared anchor"
        store = tmp_path / "rechecked.rl"
        graph.publish(store, after_write=resolve_translation_links)
        result = {r["id"]: r for r in api.plan(store, CHANGE)["mentions"]}
        assert result.keys() == baseline.keys()
        changed = [(r["lang"], baseline[k]["action"], r["action"], r["rule"], r["path"], r["line"], r["col"])
                   for k, r in result.items() if r["action"] != baseline[k]["action"]]
        print("Positional links eligible:", allow_positional, "compared:", len(result), "changes:", changed)
        assert changed == [("ko", "rename", "review", "builtin/joined",
                            "content/ko/docs/tasks/administer-cluster/dns-horizontal-autoscaling.md", 191, 11)]
