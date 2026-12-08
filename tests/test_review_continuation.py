"""The three commands share a linked, scoped review before any document write."""

import json

import pytest

from termline import api
from termline.project import build
from termline.review import Review, prepare
from termline.review_server import main
from termline.workflow import continue_review, scan


def queue(project, word):
    return api.propose(project.store, word, "An interval set aside for editorial work.",
                       "en", "editor")["proposal_id"]


def documents(project):
    return {p: p.read_bytes() for p in (project.root / "docs").rglob("*.md")}


def test_continue_links_one_scoped_review_and_preserves_deferred_terms(project, monkeypatch):
    first = queue(project, "pause interval")
    deferred = queue(project, "night editor")
    monkeypatch.setattr("termline.review.configured_reviewer", lambda project: "")
    source = Review(project, prepare(project, limit="docs/en/evaluation.md")["session"])
    source.set_reviewer("Handbook editor")
    source.decide(first, "A")
    before = documents(project)

    # A different local Git name must not replace the person in this workflow.
    monkeypatch.setattr("termline.review.configured_reviewer", lambda project: "Another editor")
    child = continue_review(project, source.snapshot["session"])
    assert child["ready"]
    assert child["mode"] == "documents"
    assert child["workflow"] == child["previous"] == source.snapshot["session"]
    assert child["limit"] == "docs/en/evaluation.md"
    assert child["reviewer"] == "Handbook editor"
    assert {row["path"] for row in child["items"] + child["automatic_rows"]} == {"docs/en/evaluation.md"}
    assert continue_review(project, source.directory.name)["session"] == child["session"]
    assert source.summary()["remaining"] == [deferred]
    assert next(r for r in project.read("proposals") if r["id"] == deferred)["status"] == "pending"
    assert source.summary()["next_step"] == {"command": "review continue", "session": source.snapshot["session"]}
    assert documents(project) == before


def test_changed_source_decision_invalidates_link_and_child_operations(project):
    pid = queue(project, "pause interval")
    source = Review(project, prepare(project)["session"])
    source.decide(pid, "A")
    child = Review(project, continue_review(project, source.directory.name)["session"])
    before = documents(project)
    source.undo(pid)

    for operation in (lambda: continue_review(project, source.directory.name), child.state, child.summary,
                      lambda: child.decide(next(iter(child.items)), "A")):
        with pytest.raises(ValueError, match="glossary decisions changed"):
            operation()
    assert documents(project) == before


def test_another_agents_identical_approved_proposal_keeps_the_linked_review(project):
    pid = queue(project, "pause interval")
    source = Review(project, prepare(project)["session"])
    source.decide(pid, "A")
    child = Review(project, continue_review(project, source.directory.name)["session"])
    before = documents(project)
    result = api.propose(project.store, "pause interval", "An interval set aside for editorial work.",
                         "en", "another agent")
    assert result["proposal_id"] == pid and result["status"] == "existing"
    saved = next(row for row in project.read("proposals") if row["id"] == pid)
    assert "another agent" in saved["proposed_by"]
    assert continue_review(project, source.directory.name)["session"] == child.snapshot["session"]
    assert child.state()["previous"] == source.snapshot["session"]
    child.decide(next(iter(child.items)), "A")
    assert child.summary()["decided"] == 1
    assert documents(project) == before


@pytest.mark.parametrize("text,definition", [
    ("editing interval", "An interval set aside for editorial work."),
    ("pause interval", "A delay between repeated network requests."),
])
def test_changed_approved_name_or_definition_still_invalidates_continuation(project, text, definition):
    pid = queue(project, "pause interval")
    source = Review(project, prepare(project)["session"])
    source.decide(pid, "A")
    child = Review(project, continue_review(project, source.directory.name)["session"])
    source.undo(pid)
    source.decide(pid, "Edit", text=text, definition=definition)
    with pytest.raises(ValueError, match="glossary decisions changed"):
        child.summary()


def test_linked_documents_still_require_exact_preview_and_leave_other_paths_untouched(project):
    source = Review(project, prepare(project, limit="docs/en/evaluation.md")["session"])
    child = Review(project, continue_review(project, source.directory.name)["session"])
    before = documents(project)
    for item in child.items.values():
        child.decide(item["id"], "B" if item["replacement"] else "A")
    preview = child.summary()
    assert preview["changes"]
    assert preview["next_step"]["requires_confirmation"] is True
    with pytest.raises(ValueError, match="Confirm the latest preview"):
        child.summary("wrong-token")
    assert documents(project) == before

    result = child.summary(preview["token"])
    assert result["applied"] and result["next_step"] is None
    assert {row["path"] for row in result["diff_summary"]} == {"docs/en/evaluation.md"}
    for path, text in before.items():
        if path != project.root / "docs/en/evaluation.md":
            assert path.read_bytes() == text
    resumed = continue_review(project, source.directory.name)
    assert resumed["session"] == child.snapshot["session"] and resumed["ready"] is False
    assert resumed["applied"] is True and resumed["message"] == "This review has already been applied."
    assert resumed["diff_summary"] == result["diff_summary"]


def test_document_edit_after_continuation_keeps_stale_apply_protection(project):
    source = Review(project, prepare(project, limit="docs/en/evaluation.md")["session"])
    child = Review(project, continue_review(project, source.directory.name)["session"])
    for item in child.items.values():
        child.decide(item["id"], "B" if item["replacement"] else "A")
    preview = child.summary()
    path = project.root / "docs/en/evaluation.md"
    path.write_text(path.read_text() + "\nA separate editor added this sentence.\n")
    before = documents(project)
    with pytest.raises(ValueError, match="Document changed since scan"):
        child.summary(preview["token"])
    assert documents(project) == before


def test_cli_continuation_is_structured_even_when_there_is_nothing_to_apply(project, capsys):
    path = project.root / "docs/en/clean.md"
    path.write_text("Read the scoring guide.\n")
    build(project, scan_corpus=True)
    base = ["--project", str(project.root)]
    assert main([*base, "prepare", "--path", "docs/en/clean.md"]) == 0
    source = json.loads(capsys.readouterr().out)
    assert main([*base, "continue", source["session"]]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["limit"] == "docs/en/clean.md"
    assert result["ready"] is False and result["next_step"] is None
    assert result["message"] == "Nothing to apply."
    assert path.read_text() == "Read the scoring guide.\n"


def test_scoped_scan_limits_documents_and_gap_evidence(project, capsys):
    for name in ("selected", "elsewhere"):
        (project.root / f"docs/en/{name}.md").write_text("Prepare the reference answer.\n")
        (project.root / f"docs/ja/{name}.md").write_text("答えを読む。\n")
    result = scan(project, path="docs/ja/selected.md")
    assert result["markdown"] == ["docs/ja/selected.md"]
    assert result["scope"]["documents"] == 1 and result["scope"]["languages"] == {"ja": 1}
    assert {row["path"] for group in result["gaps"]["groups"] for row in group["passages"]} == {"ja/selected.md"}
    assert all(group["count"] == 1 for group in result["gaps"]["groups"])
    assert main(["--project", str(project.root), "scan", "--path", "docs/ja/selected.md"]) == 0
    assert json.loads(capsys.readouterr().out)["markdown"] == result["markdown"]
    with pytest.raises(ValueError, match="inside the project"):
        scan(project, path="..")
