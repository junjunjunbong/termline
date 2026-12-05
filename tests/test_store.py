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
