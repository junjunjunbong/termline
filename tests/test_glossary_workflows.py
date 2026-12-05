import json
import shutil
from pathlib import Path

import pytest

from termline import api, batch, findings
from termline.cli import record_rename
from termline.graph import connect
from termline.project import build
from termline.review import Review, prepare
from termline.review_server import main


@pytest.fixture
def evidence(project):
    (project.root / "docs/en/metrics.md").write_text(
        "Recall and hit rate measure sensitivity. Hit rate is reported daily.\n\n"
        "The window lasts an hour.\n\nOpen the window to see alerts.\n\n"
        "The amber interval measures time. An ink pulse marks a cycle.\n")
    (project.root / "docs/ko/metrics.md").write_text("검출률을 확인한다.\n")
    build(project)
    return [
        {"kind": "variants", "definition": "Fraction of positives found.", "forms": [
            {"lang": "en", "text": "recall"}, {"lang": "en", "text": "hit rate"}, {"lang": "ko", "text": "검출률"}]},
        {"kind": "meanings", "lang": "en", "text": "window", "meanings": [
            {"definition": "A time interval.", "file": "docs/en/metrics.md", "line": 3},
            {"definition": "An application view.", "file": "docs/en/metrics.md", "line": 5}]},
        {"kind": "new", "lang": "en", "text": "amber interval", "definition": "A time measurement."},
        {"kind": "new", "lang": "en", "text": "ink pulse", "definition": "A cycle marker."},
    ]


def files(directory, glob):
    return {p.relative_to(directory): p.read_bytes() for p in directory.rglob(glob)}


def start(project, evidence):
    submitted = findings.submit(project, evidence)
    return Review(project, prepare(project, submitted=submitted)["session"])


def test_start_all_card_types_and_exact_undo(project, evidence):
    docs = files(project.root/"docs", "*.md")
    review = start(project, evidence)
    groups = {i["kind"]: i for i in review.items.values()}
    variants, meanings = groups["variants"], groups["meanings"]
    assert {f["text"]: f["count"] for f in variants["forms"]} == {"recall": 1, "hit rate": 2, "검출률": 1}
    assert meanings["meanings"][1]["sentence"] == "Open the window to see alerts."
    assert review.state()["suggestions"] == {}
    # A closed start tab leaves every undecided card in the review queue.
    assert set(Review(project, prepare(project)["session"]).items) == set(review.items)
    baseline = files(project.vocab, "*.csv")
    standards = {"en": "recall", "ko": "검출률"}
    names = ["scoring period", "alert display"]
    for item, choice, values in [(variants, "Standards", standards), (meanings, "One", {"definition":"An interval."}),
                                 (meanings, "Split", {"names": names})]:
        review.decide(item["id"], choice, values=values)
        assert files(project.vocab, "*.csv") != baseline
        review.undo(item["id"])
        assert files(project.vocab, "*.csv") == baseline
    suggestions = []
    for i in review.items.values():
        entry = {"id": i["id"], "reason": "The examples support this choice.", "choice": "A"}
        if i is variants:
            entry.update(choice="Standards", values=standards)
        if i is meanings:
            entry.update(choice="Split", values={"names": names})
        suggestions.append(entry)
    review.suggestions(suggestions)
    new = [i for i in review.items.values() if i["kind"] == "new"]
    review.decide(new[0]["id"], "Edit", text="review interval", definition="Time set aside for review.")
    assert any(r["text"] == "review interval" for r in project.read("terms"))
    review.undo(new[0]["id"])
    assert files(project.vocab, "*.csv") == baseline
    review.decide(new[0]["id"], "Reject")
    review.approve_new()
    assert review.state()["saved"][new[0]["id"]]["status"] == "rejected"
    review.accept_all()
    assert not review.summary()["remaining"] and "hit rate" in review.summary()["former"]
    assert review.summary()["rejected"] == [new[0]["text"]]
    assert "deprecated" in (project.vocab/"terms.csv").read_text()
    assert [r["from_term"] for r in project.read("changes") if r["note"] == variants["id"]] == ["hit rate"]
    assert names == json.loads(project.read("findings")[1]["decision"])["names"]
    assert files(project.root/"docs", "*.md") == docs
    assert not start(project, evidence).items
    assert not Review(project, prepare(project)["session"]).items
    assert len(api.lookup(project.store, "window")["matches"]) == 2


def test_invalid_findings_publish_nothing(project, evidence):
    before = files(project.vocab, "*.csv")
    evidence[1]["meanings"][1]["line"] = 1
    with pytest.raises(ValueError, match="cited line"):
        findings.submit(project, evidence)
    assert files(project.vocab, "*.csv") == before


def test_batch_path_split_keep_and_multiple_decisions(project, evidence, capsys):
    review = start(project, evidence[:2])
    variants, meanings = review.items.values()
    review.decide(variants["id"], "Standards", values={"en":"recall", "ko":"검출률"})
    review.decide(meanings["id"], "Split", values={"names":["scoring period", "alert display"]})
    before = files(project.root/"docs", "*.md")
    record_rename(project, "scoring guide", "scoring manual", "en", "Editor")
    build(project)
    assert before == files(project.root/"docs", "*.md")
    def open_batch(limit):
        return Review(project, prepare(project, batch.ALL, limit=limit)["session"])
    limited = open_batch("docs/en/metrics.md")
    assert len(limited.items) == 2
    first, second = limited.items.values()
    assert first["names"] == ["scoring period","alert display"]
    limited.decide(first["id"], "A")
    limited.chat("2 keep")
    limited.undo(first["id"])
    limited.decide(first["id"], "B")
    preview = limited.summary()
    assert {r["path"] for r in preview["changes"]} == {"docs/en/metrics.md"}
    assert files(project.root/"docs", "*.md") == before
    limited.summary(preview["token"])
    edited = project.root/"docs/en/metrics.md"
    assert "The alert display lasts an hour." in edited.read_text() and "Open the window" in edited.read_text()
    assert before[Path("en/evaluation.md")] == (project.root/"docs/en/evaluation.md").read_bytes()
    assert main(["--project",str(project.root),"prepare","--all","--path","docs/en/metrics.md"]) == 0
    assert capsys.readouterr().out.strip() == "Nothing to apply."
    combined = open_batch(None)
    for item in combined.items.values():
        combined.decide(item["id"], "A")
    preview = combined.summary()
    assert {"scoring manual","evaluation batch", "평가 묶음"} <= {r["replacement"] for r in preview["changes"]}
    combined.summary(preview["token"])
    with connect(project.store) as db:
        result = batch.plan(project, db)
    assert all(c["rename"] == c["review"] == 0 for c in result["counts"].values())
    assert any(r["rule"] == "human/keep" and r["surface"] == "window" for r in result["mentions"])


def test_apply_variant_and_rename_in_one_preview(project, evidence):
    review = start(project, evidence[:1])
    review.decide(next(iter(review.items)), "Standards", values={"en":"recall","ko":"검출률"})
    record_rename(project, "scoring guide", "scoring manual", "en", "Team")
    build(project)
    apply = Review(project, prepare(project, batch.ALL, limit="docs/en")["session"])
    for item in apply.items.values():
        apply.decide(item["id"], "A")
    preview = apply.summary()
    assert {"recall","scoring manual"} <= {r["replacement"] for r in preview["changes"]}
    apply.summary(preview["token"])
    with pytest.raises(ValueError, match="applied"):
        review.undo(next(iter(review.items)))
    assert not start(project, evidence[:1]).items
    assert "hit rate" not in (project.root/"docs/en/metrics.md").read_text().lower()
    assert "scoring manual" in (project.root/"docs/en/evaluation.md").read_text()


def test_check_only_apply_and_custom_text(project):
    path = project.root/"docs/en/draft.md"
    shutil.copyfile(project.root/"drafts/drift.md", path)
    build(project)
    review = Review(project, prepare(project, batch.ALL, limit="docs/en/draft.md")["session"])
    cards = {r["surface"]:r for r in review.items.values()}
    assert cards["QZX"]["replacement"] is None and cards["Scoring Guidebook"]["rule"] == "similar-unregistered"
    review.decide(cards["QZX"]["id"], "Edit", text="the score")
    review.decide(cards["Scoring Guidebook"]["id"], "A")
    preview = review.summary()
    assert {"the score","scoring guide","evaluation batch"} <= {r["replacement"] for r in preview["changes"]}
    review.summary(preview["token"])
    assert not api.check(project.store, path.read_text(), "en", path)["findings"]


def test_no_suggestions_open_and_friendly_errors(project, monkeypatch, capsys):
    snapshot = prepare(project, "name-the-batch")
    monkeypatch.setattr("termline.review_server.launch",lambda *args: {"url":"local"})
    assert main(["--project",str(project.root),"open",snapshot["session"]]) == 0
    assert json.loads(capsys.readouterr().out) == {"url":"local"}
    with pytest.raises(SystemExit):
        main(["--project",str(project.root),"suggest",snapshot["session"],"--file","missing-suggestions.json"])
    err = capsys.readouterr().err
    assert len(err.splitlines()) == 1 and "Errno" not in err and "Traceback" not in err


def test_split_does_not_rematch_the_standard_names(project, evidence):
    review = start(project, evidence[1:2])
    review.decide(next(iter(review.items)), "Split", values={"names":["scoring window","alert window"]})
    record_rename(project, "alert window", "status window", "en", "Team")
    build(project)
    session = Review(project, prepare(project, batch.ALL, limit="docs/en/metrics.md")["session"])
    assert all(i["names"] == ["scoring window", "status window"] for i in session.items.values())
    session.chat("1 change to trial window, 2 b")
    session.summary(session.summary()["token"])
    with connect(project.store) as db:
        later = batch.plan(project, db, "docs/en/metrics.md")
    assert not any(r["action"] in ("review","rename") for r in later["mentions"])
    assert any(r["rule"] == "human/keep" and r["surface"] == "window" for r in later["mentions"])
