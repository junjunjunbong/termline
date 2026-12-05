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
