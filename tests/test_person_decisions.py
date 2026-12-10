"""A person's passage decisions hold through the apply that carries them out."""
import pytest

from termline import api, batch
from termline.agreement import capital, fit, opens_sentence
from termline.project import build
from termline.review import Review, prepare

CHANGE = "name-the-batch"


def apply(session):
    preview = session.summary()
    session.summary(preview["token"])
    return preview


def originals(project):
    return {p: p.read_text() for p in (project.root / "docs").rglob("*.md")}


def turn(project, before):
    """The Stop hook's view of a turn: every changed document against its text when the turn began."""
    findings = {}
    for file, old in before.items():
        new = file.read_text()
        if new != old:
            path = file.relative_to(project.root).as_posix()
            found = api.check(project.store, new, path.split("/")[1], path, before=old, annotate=True)["findings"]
            if found:
                findings[path] = found
    return findings


@pytest.mark.parametrize(("head", "complete", "opens"), [
    ("", True, True), ("", False, False), ("Run it. ", True, True), ("- ", True, True), ("## ", True, True),
    ("> **", True, True), ("“", True, True), ("1. ", True, True), ("Steps:\n- ", False, True),
    ("Inspect the ", True, False), ("Note: ", True, False), ("v1.2", True, False), ("the gate\n", True, False),
])
def test_opens_sentence(head, complete, opens):
    assert opens_sentence(head, complete) is opens


@pytest.mark.parametrize(("surface", "head", "replacement", "applied"), [
    ("Test batch", "", "evaluation batch", "Evaluation batch"),
    ("GL", "Run it. ", "glare lot", "Glare lot"),
    ("GL", "the ", "glare lot", "glare lot"),
    ("test batch", "", "evaluation batch", "evaluation batch"),
    ("Test batch", "", "iOS build", "iOS build"),
    ("Test batch", "", "Evaluation Batch", "Evaluation Batch"),
])
def test_sentence_case(surface, head, replacement, applied):
    assert fit(surface, replacement, "en", capitalized=capital(surface, head)) == (surface, applied)
    assert fit("시험 묶음", "평가 배치", "ko", capitalized=True, tail="을 ") == ("시험 묶음을", "평가 배치를")


def test_sentence_initial_renames_keep_the_capital(project):
    draft = project.root / "docs/en/draft.md"
    draft.write_text("Test batch results go to the owner. Read the score guide before starting the test batch.\n\n"
                     "Scoring Guidebook pages list each reference answer.\n")
    build(project)
    first, later = (m for m in api.plan(project.store, CHANGE, "en")["mentions"] if m["path"] == "en/draft.md")
    assert first["replacement"] == "evaluation batch"
    assert first["edit"] == {"surface": "Test batch", "replacement": "Evaluation batch"}
    assert "edit" not in later
    session = Review(project, prepare(project, batch.ALL, limit="docs/en/draft.md")["session"])
    card, = session.items.values()
    assert (card["surface"], card["replacement"], card["capital"]) == ("Scoring Guidebook", "scoring guide", True)
    session.decide(card["id"], "B")
    assert project.read("passages")[0]["replacement"] == "scoring guide"
    preview = apply(session)
    assert {r["after"] for r in preview["changes"]} >= {"Evaluation batch results go to the owner.",
                                                         "Scoring guide pages list each reference answer."}
    assert draft.read_text() == ("Evaluation batch results go to the owner. Read the scoring guide before starting "
                                 "the evaluation batch.\n\nScoring guide pages list each reference answer.\n")
    assert not api.check(project.store, draft.read_text(), "en", "docs/en/draft.md")["findings"]


def test_guard_honors_a_reviewed_rename_after_the_store_is_rebuilt(project):
    """The rename scene: B on the release card, then the Stop hook compares the turn's original text."""
    before = originals(project)
    session = Review(project, prepare(project, CHANGE)["session"])
    for card in session.items.values():
        session.decide(card["id"], "B" if card["lang"] == "en" else "A")
    apply(session)
    release = project.root / "docs/en/release.md"
    assert "Inspect the pilot evaluation batch with its owner." in release.read_text()
    assert not turn(project, before)
    # The rebuilt store has no passage with the original text; the decision is still found by its span.
    old = before[release]
    other = old.replace("pilot test batch", "pilot cohort")
    finding, = api.check(project.store, other, "en", "docs/en/release.md", before=old)["findings"]
    assert (finding["kind"], finding["surface"], finding["suggest"]) == ("needs_review", "cohort", "evaluation batch")
    assert "A reviewer chose the wording “evaluation batch”" in finding["message"]
    # A rename that the plan left to a person is still flagged where no one decided.
    unreviewed = "# Release\n\nInspect the pilot test batch with its owner.\n"
    finding, = api.check(project.store, unreviewed.replace("test", "evaluation"), "en", "docs/en/other.md",
                         before=unreviewed)["findings"]
    assert finding["kind"] == "needs_review" and "The plan leaves this to a person" in finding["message"]


def test_guard_flags_an_edit_that_undoes_a_kept_passage_after_apply(project):
    before = originals(project)
    session = Review(project, prepare(project, CHANGE)["session"])
    for card in session.items.values():
        session.decide(card["id"], "B" if card["lang"] == "en" else "A")
    apply(session)
    korean = project.root / "docs/ko/evaluation.md"
    kept = "시험 묶음을 시작하기 전에"
    assert kept in korean.read_text()
    korean.write_text(korean.read_text().replace(kept, "평가 묶음을 시작하기 전에"))
    findings = turn(project, before)
    finding, = findings.pop("docs/ko/evaluation.md")
    assert (finding["kind"], finding["rule"], finding["suggest"]) == ("kept_spelling", "human/keep", "시험 묶음")
    assert not findings


def test_check_accepts_the_wording_a_person_typed(project):
    """The start scene: a person writes their own English gloss inside a Korean sentence."""
    summary = project.root / "docs/ko/summary.md"
    path = "docs/ko/summary.md"
    summary.write_text("# 요약\n\n시험 묶음(test batch)은 지난주에 닫았다.\n")
    build(project)
    before = summary.read_text()
    session = Review(project, prepare(project, batch.ALL, limit=path)["session"])
    cards = {c["surface"]: c for c in session.items.values()}
    assert cards["test batch"]["replacement"] == "평가 묶음"
    session.decide(cards["test batch"]["id"], "Edit", text="evaluation batch")
    session.decide(cards["시험 묶음"]["id"], "A")
    apply(session)
    after = summary.read_text()
    assert after == "# 요약\n\n시험 묶음(evaluation batch)은 지난주에 닫았다.\n"
    assert not api.check(project.store, after, "ko", path, before=before)["findings"]
    keep = next(r for r in project.read("passages") if r["surface"] == "evaluation batch")
    assert (keep["action"], keep["decided_by"], keep["start"]) == ("keep", "Test Reviewer", "6")
    # Only the span the person chose is accepted. The same name written elsewhere is still flagged.
    added = after + "\n다음 묶음(evaluation batch)은 월요일에 연다.\n"
    finding, = api.check(project.store, added, "ko", path, before=after)["findings"]
    assert (finding["kind"], finding["start"]) == ("synonym_drift", added.rindex("evaluation batch"))
    # The person's wording is a kept spelling now: an edit that drops it is flagged.
    edited = after.replace("(evaluation batch)", "(test batch)")
    found = api.check(project.store, edited, "ko", path, before=after)["findings"]
    assert {(f["kind"], f["surface"]) for f in found} >= {("kept_spelling", "test batch"), ("deprecated", "test batch")}
    # Another review shows the passage as the person's earlier decision.
    again = prepare(project, batch.ALL, limit=path)
    row = next(r for r in again["automatic_rows"] if r["surface"] == "evaluation batch")
    assert row["rule"] == "human/keep"


def test_review_page_previews_the_capital(project):
    import shutil
    import subprocess
    import sys
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require.resolve('jsdom')"], capture_output=True).returncode:
        pytest.skip("Install jsdom and expose it through NODE_PATH to run the review page check.")
    (project.root / "docs/en/draft.md").write_text(
        "Test batch results go to the owner. Read the score guide before starting the test batch.\n\n"
        "Scoring Guidebook pages list each reference answer.\n")
    build(project)
    session = prepare(project, batch.ALL, limit="docs/en/draft.md")["session"]
    subprocess.run([node, "tests/review_forms.cjs", sys.executable, str(project.root), session, "capital"],
                   check=True, timeout=30)
