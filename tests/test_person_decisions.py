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
    ("> **", True, True), ("“", True, True), ("1. ", True, True), ("1) ", True, True),
    ("Steps:\n- ", False, True), ("Steps:\n1. ", False, True), ("Steps:\n1) ", False, True),
    ("“Run it.” ", True, True), ("(Run it.) ", True, True), ("| ", True, True), ("| Name | ", True, True),
    ("> [!NOTE]\n> ", False, True), ("Inspect the ", True, False), ("Note: ", True, False),
    ("v1.2", True, False), ("the gate\n", True, False), ("Inspect the\n**", True, False),
    ("Inspect the\n*", True, False), ("> Read the\n> ", True, False), ("See e.g. ", True, False),
    ("in U.S. ", True, False),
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
    ("Test batch", "", "non-ASCII text", "Non-ASCII text"),
    ("Test batch", "", "multi-GPU training", "Multi-GPU training"),
    ("Test batch", "", "gRPC-based", "gRPC-based"),
    ("Test batch", "", "k-NN search", "k-NN search"),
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


def test_query_batch_and_review_agree_on_heading_without_blank_line(project):
    draft = project.root / "docs/en/draft.md"
    draft.write_text("# Release\nTest batch results go to the owner.\n")
    build(project)
    q_mention, = (m for m in api.plan(project.store, CHANGE, "en")["mentions"] if m["path"] == "en/draft.md")
    b_row, = prepare(project, batch.ALL, limit="docs/en/draft.md")["automatic_rows"]
    r_row, = [r for r in prepare(project, CHANGE)["automatic_rows"] if r["path"] == "docs/en/draft.md"]
    expected = {"surface": "Test batch", "replacement": "Evaluation batch"}
    assert q_mention["edit"] == expected
    assert b_row["capital"] is True and b_row["edit"] == expected
    assert r_row["capital"] is True


@pytest.mark.parametrize("combined", [True, False])
def test_sentence_initial_lowercase_edit_records_keep(project, combined):
    draft = project.root / "docs/en/draft.md"
    path = "docs/en/draft.md"
    rules = project.read("rules")
    rules.append(dict(id="review-start", action="review", kind="prose", pattern="test batch results",
                      concept_id="batch", rationale="Check start.", source_id="handbook"))
    project.save("rules", rules)
    draft.write_text("Test batch results go to the owner.\n")
    build(project)
    session = Review(project, prepare(project, batch.ALL if combined else CHANGE,
                                      limit=path if combined else None)["session"])
    card = next(c for c in session.items.values() if c["path"] == path)
    session.decide(card["id"], "Edit", text="test batch")
    preview = apply(session)
    assert not [c for c in preview["changes"] if c["path"] == path]
    assert any(k["path"] == path and k["rule"] == "human/keep" for k in preview["kept"])
    assert draft.read_text() == "Test batch results go to the owner.\n"
    assert not api.check(project.store, draft.read_text(), "en", path)["findings"]


def test_guard_rejects_corrupted_wording_and_mixed_keep_bypass(project):
    from termline.graph import uid
    from termline.guard import follows, human_rule

    assert follows("평가 배치를", "평가 배치", "ko")
    assert not follows("평가 배치 아님", "평가 배치", "ko")
    assert not follows("allotment", "lot", "en")
    assert human_rule([{"action": "keep", "replacement": ""},
                       {"action": "rename", "replacement": "evaluation batch"}])["wording"] == []

    release = project.root / "docs/en/release.md"
    old = release.read_text()
    session = Review(project, prepare(project, CHANGE)["session"])
    for card in session.items.values():
        session.decide(card["id"], "B" if card["lang"] == "en" else "A")
    apply(session)

    for bad in ("deprecated evaluation batch", "fake evaluation batch", "evaluation batching"):
        corrupted = old.replace("pilot test batch", f"pilot {bad}")
        found = api.check(project.store, corrupted, "en", "docs/en/release.md", before=old)["findings"]
        assert any(f["kind"] == "needs_review" and f["suggest"] == "evaluation batch" for f in found), bad

    # Even if another change records a keep on the same span, a rename wording cannot bypass human/keep.
    rows = project.read("passages")
    en_row = next(r for r in rows if r["path"] == "docs/en/release.md")
    keep_row = dict(en_row, id=uid("review", "other-change", en_row["scope"]),
                    change_id="other-change", action="keep", replacement="", applied="")
    project.save("passages", [*rows, keep_row])
    build(project)
    found = api.check(project.store, old.replace("pilot test batch", "pilot evaluation batch"),
                      "en", "docs/en/release.md", before=old)["findings"]
    assert any(f["kind"] == "kept_spelling" and f["rule"] == "human/keep" for f in found)


def test_applied_rename_does_not_leak_to_new_or_reverted_paragraphs(project):
    release = project.root / "docs/en/release.md"
    original = release.read_text()
    session = Review(project, prepare(project, CHANGE)["session"])
    for card in session.items.values():
        session.decide(card["id"], "B" if card["lang"] == "en" else "A")
    apply(session)

    # A new paragraph later in the same file with the same sentence must still require human review.
    with_new = release.read_text() + "\n## Historical pilot\n\nInspect the pilot test batch with its owner.\n"
    release.write_text(with_new)
    build(project)
    new_mention, = [m for m in api.plan(project.store, CHANGE, "en")["mentions"]
                    if m["path"] == "en/release.md" and m["line"] > 7]
    assert new_mention["action"] == "review" and not new_mention["rule"].startswith("human/")
    reopened = prepare(project, CHANGE)
    assert any(i["path"] == "docs/en/release.md" and i["line"] > 7 for i in reopened["items"])
    agent_edited = with_new.replace("Inspect the pilot test batch", "Inspect the pilot evaluation batch")
    finding, = api.check(project.store, agent_edited, "en", "docs/en/release.md", before=with_new)["findings"]
    assert finding["kind"] == "needs_review" and "The plan leaves this to a person" in finding["message"]

    # Reverting line 3 allows reviewing and re-deciding it without an ID collision.
    release.write_text(original)
    build(project)
    reverted = Review(project, prepare(project, CHANGE)["session"])
    en_card = next(c for c in reverted.items.values() if c["path"] == "docs/en/release.md")
    reverted.decide(en_card["id"], "A")
    build(project)
    kept_mention, = [m for m in api.plan(project.store, CHANGE, "en")["mentions"]
                     if m["path"] == "en/release.md" and m["line"] == 3]
    assert kept_mention["action"] == "keep" and kept_mention["rule"] == "human/keep"


def test_move_kept_spans_preserves_same_turn_guard_in_edited_sentence(project):
    summary = project.root / "docs/ko/summary.md"
    path = "docs/ko/summary.md"
    summary.write_text("# 요약\n\n시험 묶음(test batch)은 지난주에 닫았다.\n")
    build(project)
    before = summary.read_text()
    session = Review(project, prepare(project, batch.ALL, limit=path)["session"])
    cards = {c["surface"]: c for c in session.items.values()}
    session.decide(cards["test batch"]["id"], "Edit", text="evaluation batch")
    session.decide(cards["시험 묶음"]["id"], "A")
    apply(session)

    # Undoing the kept Korean term in the same sentence during the same turn is still caught as human/keep.
    corrupted = summary.read_text().replace("시험 묶음", "평가 묶음")
    found = api.check(project.store, corrupted, "ko", path, before=before)["findings"]
    assert any(f["kind"] == "kept_spelling" and f["rule"] == "human/keep" and f["suggest"] == "시험 묶음"
               for f in found)


def test_guard_catches_korean_particle_change_on_kept_term(project):
    korean = project.root / "docs/ko/evaluation.md"
    before = korean.read_text()
    session = Review(project, prepare(project, CHANGE)["session"])
    for card in session.items.values():
        session.decide(card["id"], "B" if card["lang"] == "en" else "A")
    apply(session)
    after_apply = korean.read_text()
    corrupted = after_apply.replace("시험 묶음을 시작하기 전에", "평가 배치를 시작하기 전에")
    for base in (before, after_apply):
        found = api.check(project.store, corrupted, "ko", "docs/ko/evaluation.md", before=base)["findings"]
        assert any(f["kind"] == "kept_spelling" and f["rule"] == "human/keep" and f["suggest"] == "시험 묶음"
                   for f in found)


def test_solo_english_gloss_in_korean_doc_and_later_rename_stay_consistent(project):
    from termline.cli import record_rename

    summary = project.root / "docs/ko/summary.md"
    path = "docs/ko/summary.md"
    summary.write_text("# 요약\n\ntest batch를 확인한다.\n")
    build(project)
    session = Review(project, prepare(project, batch.ALL, limit=path)["session"])
    cards = {c["surface"]: c for c in session.items.values()}
    session.decide(cards["test batch"]["id"], "Edit", text="evaluation batch")
    apply(session)

    # Protected even when evaluation batch was the only occurrence of the concept at apply time.
    updated = summary.read_text() + "\n평가 묶음은 월요일에 연다.\n"
    assert not api.check(project.store, updated, "ko", path)["findings"]

    # A later rename of evaluation batch stays consistent across query.plan, batch.plan, and guard.
    c2 = record_rename(project, "evaluation batch", "scoring cohort", "en", "Team")["id"]
    build(project)
    q_row, = [m for m in api.plan(project.store, c2, "ko")["mentions"] if m["path"] == "ko/summary.md"]
    assert q_row["action"] == "keep" and q_row["rule"] == "human/keep"
    with api.connect(project.store) as db:
        b_row, = [m for m in batch.plan(project, db, limit=path)["mentions"] if m["surface"] == "evaluation batch"]
    assert b_row["action"] == "keep" and b_row["rule"] == "human/keep"


def test_guard_protects_kept_unregistered_custom_wording(project):
    draft = project.root / "docs/en/draft.md"
    path = "docs/en/draft.md"
    draft.write_text("Inspect the pilot test batch with its owner.\n")
    build(project)
    session = Review(project, prepare(project, batch.ALL, limit=path)["session"])
    card, = session.items.values()
    session.decide(card["id"], "Edit", text="Scoring Guidebook")
    apply(session)
    after = draft.read_text()
    undone = after.replace("Scoring Guidebook", "something else")
    found = api.check(project.store, undone, "en", path, before=after)["findings"]
    assert any(f["kind"] == "kept_spelling" and f["rule"] == "human/keep" and f["suggest"] == "Scoring Guidebook"
               for f in found)


def test_guard_honors_corpus_relative_and_dot_slash_paths(project):
    release = project.root / "docs/en/release.md"
    old = release.read_text()
    session = Review(project, prepare(project, CHANGE)["session"])
    for card in session.items.values():
        session.decide(card["id"], "B" if card["lang"] == "en" else "A")
    apply(session)
    new = release.read_text()
    assert not api.check(project.store, new, "en", "en/release.md", before=old)["findings"]
    assert not api.check(project.store, new, "en", "./docs/en/release.md", before=old)["findings"]
