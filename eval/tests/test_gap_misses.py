import json
from pathlib import Path

import pytest

from eval.posthoc import gap_misses as study
from eval.predict import Input


def test_fixture_runs_search_approvals_predictor_and_scorer(monkeypatch, capsys):
    monkeypatch.delenv("TERMLINE_SCORED_RUN", raising=False)

    def forbidden(*args):
        pytest.fail("Fixture tried to enter the scored data path.")

    monkeypatch.setattr(study.run, "require_release", forbidden)
    monkeypatch.setattr(study.run, "frozen_tables", forbidden)
    original = study.execute

    def inspect_outputs(scratch, output, *, fixture):
        report = original(scratch, output, fixture=fixture)
        assert json.loads((scratch / "fixture.json").read_text()) == report
        assert (scratch / "fixture.md").read_text() == study.markdown(report)
        copied = output / "vocab"
        base = (study.VOCAB / "terms.csv").read_bytes()
        assert (copied / "terms.csv").read_bytes().startswith(base)
        additions = study.concept_terms(copied)[len(study.concept_terms(study.VOCAB)):]
        assert [(r["lang"], r["text"], r["status"]) for r in additions] == [
            ("es", "maestro", "deprecated"), ("fr", "maître", "deprecated")]
        for p in study.VOCAB.glob("*.csv"):
            if p.name != "terms.csv":
                assert (copied / p.name).read_bytes() == p.read_bytes()
        after, = study.run.read_raw(output / "predictions.jsonl.gz")
        assert after["analysis"] == "approved spellings" and after["rev"] == "fixture"
        return report

    monkeypatch.setattr(study, "execute", inspect_outputs)
    report = study.main(["--fixture"])
    page = capsys.readouterr().out
    assert report["fixture"] and "synthetic fixtures" in page and "75/202" not in page
    assert report["registered_micro"] == dict(hits=1, rows=7, rate=1/7)
    assert report["after_micro"] == dict(hits=2, rows=7, rate=2/7)
    assert report["seconds"]["build"] > 0 and report["seconds"]["finder"] > 0
    timing, = report["revisions"]
    assert timing["rev"] == "fixture" and set(timing["search_seconds"]) == {"es", "fr"}
    assert "content/ko/docs/cluster.md" in timing["paths"]  # full registered revision scope
    missed, review = (report["cohorts"][c] for c in study.COHORTS)
    assert (missed["recovered"], missed["total"]) == (3, 4)
    d, french = missed["decisions"]
    assert (d["lang"], d["spelling"], d["rows"]) == ("es", "maestro", [4, 5])
    assert (french["lang"], french["spelling"], french["rows"]) == ("fr", "maître", [7])
    passage_id, = d["passage_ids"]
    p, = [p for p in report["matched_passages"] if p["id"] == passage_id]
    assert (p["line"], p["end_line"]) == (1, 2)
    assert (review["recovered"], review["total"]) == (1, 2)
    assert review["decisions"] == [] and review["without_spelling"] == [6]
    assert missed["after"] == {"rename": 1, "review": 3, "keep or unrelated": 0, "no mention": 0}
    assert missed["lead_counts"] == report["lead_counts"] == dict(zip(study.CLASSES, (2, 1, 1)))
    assert review["lead_counts"] == dict.fromkeys(study.CLASSES, 1)
    assert [(p["lang"], p["line"]) for p in report["leads"]] == [("es", 4), ("es", 6), ("es", 8), ("fr", 4)]
    assert all(p["text"] in page and p["source_text"] in page for p in report["leads"])
    assert report["test2"]["byte_identical"] and not report["test2"]["differences"]
    assert report["test2"]["registered_sha256"] == report["test2"]["after_sha256"]


def test_passage_matches_use_revision_path_and_both_ends_and_exclude_all_scored_rows():
    path = "content/es/docs/doc.md"
    rows = [Input("fixture", path, n, "es") for n in (8, 9, 10, 11)]
    other_rev = Input("a"*40, path, 10, "es")
    other_doc = Input("fixture", path.replace("doc.md", "other.md"), 10, "es")
    p = dict(rev="fixture", path=path, line=9, id="p-1", lang="es", text="maestro\r\nmáster")
    other_hit = dict(p, id="p-2", line=11, text="control plane")
    observed = study.concept_terms(study.OBSERVED)
    team = study.concept_terms(study.VOCAB)
    hits, leads = study.match_passages(
        [p, p, other_hit, dict(p, id="p-3", line=12, text="control plane y maestro")],
        [*rows, other_rev, other_doc], team, observed)
    assert set(hits) == set(rows[1:])
    assert [r["id"] for r in hits[rows[2]]] == ["p-1"]
    lead, = leads
    assert lead["category"] == "known missing local spelling"
    assert lead["matched_terms"] == ["maestro"]


def test_decisions_use_only_the_matched_key_line_and_keep_actual_inflections():
    path = "content/es/docs/doc.md"
    pts = [Input("fixture", path, n, "es") for n in (1, 2, 3)]
    p = dict(line=1, id="one", text="Maestros y máster.\nmaestros.\nmaster.")
    before = dict(zip(pts, p["text"].splitlines()))
    group = study.account(list(enumerate(pts, 1)), dict.fromkeys(pts, [p]), before, study.concept_terms(study.VOCAB))
    assert {d["spelling"]: d["rows"] for d in group["decisions"]} == {"Maestros": [1, 2], "máster": [1]}
    assert group["without_spelling"] == [3] and group["recovered"] == 3


def test_english_comparison_catches_changes_that_leave_recall_unchanged():
    point = Input("fixture", "content/en/docs/cluster.md", 3, "en")
    def batch(rule):
        m = dict(path=point.eval_path, action="review", line=3, col=1, rule=rule)
        return [dict(rev="fixture", present=[point.eval_path],
                     methods={method: {"mentions": [m]} for method in (study.FULL, study.BLIND, study.SKIP)})]
    result = study.compare_english([point], batch("old rule"), batch("new rule"))
    assert not result["byte_identical"] and result["registered_sha256"] != result["after_sha256"]
    assert all(d["changed_fields"] == ["rule"] for d in result["differences"])


def test_release_gate_precedes_output_reservation_and_key_io(monkeypatch):
    monkeypatch.delenv("TERMLINE_SCORED_RUN", raising=False)
    def forbidden(*args, **kwargs):
        pytest.fail("Access before release.")
    monkeypatch.setattr(study.run, "frozen_tables", forbidden)
    monkeypatch.setattr(study.run, "read_raw", forbidden)
    monkeypatch.setattr(Path, "mkdir", forbidden)
    with pytest.raises(SystemExit, match="reviewer"):
        study.main([])
