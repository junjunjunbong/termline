import json
import os
import shutil
import stat
from datetime import date

import pytest

from termline import api, proposals
from termline.korean import agree, particle_forms
from termline.project import Project, build
from termline.review import Review, prepare
from termline.review_server import ReviewPage, main


CHANGE = "name-the-batch"


def start(project, change=None):
    snapshot = prepare(project, change)
    review = Review(project, snapshot["session"])
    review.suggestions([{"id": k, "choice": "A", "reason": "Keep the proposed wording."} for k in review.items])
    return review


def vocab(project):
    return {p.name: p.read_bytes() for p in project.vocab.glob("*.csv")}


@pytest.mark.parametrize(("before", "word", "after"), [
    ("을", "배치", "를"), ("를", "묶음", "을"), ("이", "배치", "가"), ("가", "묶음", "이"),
    ("은", "배치", "는"), ("는", "묶음", "은"), ("과", "배치", "와"), ("와", "묶음", "과"),
    ("으로", "배치", "로"), ("로", "묶음", "으로"), ("으로", "길", "로"), ("로", "길", "로"),
])
def test_particle_agreement(before, word, after):
    for boundary in (" ", "\n", ".", "。", ""):
        surface, replacement = agree("단어", word, particle_forms("ko", before + boundary))
        assert ("단어" + before + boundary).replace(surface, replacement, 1) == word + after + boundary
    for tail in ("이다", "으로부터", " 은 ", "가2", "을가"):
        assert agree("단어", word, particle_forms("ko", tail)) == ("단어", word)
    assert agree("단어", word, particle_forms("en", before)) == ("단어", word)


def test_korean_automatic_plan_preview_and_apply(project):
    terms = project.read("terms")
    for row in terms:
        if row["text"] == "평가 묶음":
            row["text"] = "평가 배치"
    project.save("terms", terms)
    build(project)
    plan = api.plan(project.store, CHANGE, "ko")
    row = next(m for m in plan["mentions"] if m["action"] == "rename")
    assert row["replacement"] == "평가 배치"
    assert row["edit"] == {"surface": "시험 묶음을", "replacement": "평가 배치를"}
    review = start(project, CHANGE)
    for card in review.items.values():
        if card["lang"] == "ko":
            review.decide(card["id"], "Edit", text="검토 배치")
        else:
            review.decide(card["id"], "A")
    preview = review.summary()
    assert any("검토 배치를" in r["after"] for r in preview["changes"])
    review.summary(preview["token"])
    assert "검토 배치를" in (project.root / "docs/ko/evaluation.md").read_text()
    assert all(c["rename"] == 0 for c in api.plan(project.store, CHANGE)["counts"].values())
    assert any(m["rule"] == "human/keep" for m in api.plan(project.store, CHANGE)["mentions"])
    with pytest.raises(ValueError, match="applied"):
        review.undo(next(iter(review.items)))


@pytest.mark.parametrize(("choice", "fields"), [
    ("A", {}), ("Reject", {}), ("Edit", {"text": "eval round", "definition": "One round.", "concept": "batch"})
])
def test_change_proposal_exact_undo(project, choice, fields):
    proposal = api.propose(project.store, "edit clock", "Time for an edit.", "en", "author")["proposal_id"]
    # Byte equality includes the source file's line endings.
    terms = project.vocab / "terms.csv"
    terms.write_bytes(terms.read_bytes().replace(b"\n", b"\r\n"))
    before = vocab(project)
    review = start(project)
    review.decide(proposal, choice, **fields)
    page = ReviewPage(Review(project, review.directory.name), "127.0.0.1:8888", "test")
    status, state = page.dispatch("POST", "/test/undo", page.address, page.origin, {"id": proposal})
    assert status == 200 and not state["saved"] and vocab(project) == before
    review.decide(proposal, "Reject")
    assert review.state()["saved"][proposal]["status"] == "rejected"


def test_out_of_order_passage_undo(project):
    before = vocab(project)
    initial = api.plan(project.store, CHANGE)
    review = start(project, CHANGE)
    second_tab = start(project, CHANGE)
    en, ko = review.items
    review.decide(en, "A")
    review.decide(ko, "Edit", text="평가 배치")
    assert en in second_tab.state()["editable"]
    second_tab.undo(en)
    assert list(review.state()["saved"]) == [ko]
    review.undo(ko)
    assert vocab(project) == before and api.plan(project.store, CHANGE) == initial


def test_failed_refresh_rolls_back_documents_and_apply_marker(project, monkeypatch):
    import termline.project as project_module
    review = start(project, CHANGE)
    review.accept_all()
    before = {p: p.read_bytes() for p in (project.root / "docs").rglob("*.md")}
    preview = review.summary()
    def fail(*args, **kwargs):
        raise OSError("simulated publication failure")
    monkeypatch.setattr(project_module, "build_locked", fail)
    with pytest.raises(OSError, match="publication failure"):
        review.summary(preview["token"])
    assert {p: p.read_bytes() for p in before} == before
    assert review.state()["editable"] and not review.receipt.exists()
    assert review.summary()["token"] == preview["token"]


def test_second_session_apply_seals_saved_card(project):
    review = start(project, CHANGE)
    review.accept_all()
    other = start(project, CHANGE)
    other.summary(other.summary()["token"])
    assert review.state()["editable"] == []
    with pytest.raises(ValueError, match="applied"):
        review.undo(next(iter(review.items)))


def test_apply_keeps_another_span_in_the_same_sentence(project):
    file = project.root / "docs/en/release.md"
    file.write_text("Inspect the pilot test batch with its owner and a second pilot test batch.\n")
    build(project)
    review = start(project, CHANGE)
    english = [i for i in review.items.values() if i["path"] == "docs/en/release.md"]
    assert len(english) == 2
    review.decide(english[0]["id"], "Edit", text="sample")
    review.decide(english[1]["id"], "A")
    review.accept_all()
    review.summary(review.summary()["token"])
    assert any(r["rule"] == "human/keep" for r in api.plan(project.store, CHANGE, "en")["mentions"])
    assert not api.check(project.store, file.read_text(), "en", file)["findings"]


def test_session_paths(project, capsys):
    review = start(project, CHANGE)
    for session in (review.directory.name, review.snapshot["session"], str(review.directory)):
        assert main(["--project", str(project.root), "suggest", session,
                     "--file", str(review.directory / "suggestions.json")]) == 0
        capsys.readouterr()
        assert main(["--project", str(project.root), "status", session]) == 0
        assert json.loads(capsys.readouterr().out)["total"] == len(review.items)
    with pytest.raises(ValueError, match="Unknown review session"):
        Review(project, project.root / review.directory.name)


def test_detached_store_owns_its_decisions(project, tmp_path):
    detached = Project(project.root, tmp_path / "run" / "team.db")
    before = vocab(project)
    build(detached)
    pid = api.propose(detached.store, "night shift", "The night shift.", "en", "author")["proposal_id"]
    api.approve(detached.store, pid)
    other = api.propose(detached.store, "edit clock", "Time for an edit.", "en", "author")["proposal_id"]
    proposals.reject(detached.store, other)
    build(detached)
    assert api.lookup(detached.store, "night shift")["matches"][0]["query_status"] == "preferred"
    assert api.propose(detached.store, "edit clock", "", "en", "other")["status"] == "rejected"
    assert vocab(project) == before


def test_walkthrough_proposal_is_byte_stable(tmp_path, monkeypatch):
    root = tmp_path / "quickstart"
    shutil.copytree("examples/quickstart", root, ignore=shutil.ignore_patterns("*.db", "*.rl"))
    project = Project(root)
    path = project.vocab / "proposals.csv"
    before = path.read_bytes(), path.stat().st_mtime_ns
    class Later(date):
        @classmethod
        def today(cls):
            return cls(2040, 1, 1)
    monkeypatch.setattr(proposals, "date", Later)
    build(project)
    reply = api.propose(project.store, "pause interval", "Time between evaluation runs.", "en", "writer")
    assert reply["proposal_id"] == "proposal-e4bb31a8ef6c60100f9b"
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before


def test_atomic_output_modes(project, tmp_path):
    def mode(path):
        return stat.S_IMODE(path.stat().st_mode)
    original = os.umask(0o027)
    try:
        terms = project.vocab / "terms.csv"
        terms.chmod(0o664)
        pid = api.propose(project.store, "night shift", "The night shift.", "en", "author")["proposal_id"]
        assert mode(project.vocab / "proposals.csv") == 0o640
        api.approve(project.store, pid)
        assert mode(terms) == 0o664
        review = start(project, CHANGE)
        assert mode(review.directory / "items.json") == 0o640
        review.decide(next(iter(review.items)), "A")
        assert mode(project.vocab / "passages.csv") == 0o640
        export = tmp_path / "graph.gz"
        api.export(project.store, export)
        assert mode(export) == 0o640
        export.chmod(0o604)
        api.export(project.store, export)
        assert mode(export) == 0o604
    finally:
        os.umask(original)


def test_failed_decision_restores_file_modes(project, monkeypatch):
    pid = api.propose(project.store, "edit bell", "A signal to edit.", "en", "author")["proposal_id"]
    concepts = project.vocab / "concepts.csv"
    concepts.chmod(0o660)
    before = vocab(project)
    save = Project.save
    def fail_terms(self, name, rows):
        if name == "terms":
            raise OSError("simulated full disk")
        return save(self, name, rows)
    monkeypatch.setattr(Project, "save", fail_terms)
    with pytest.raises(OSError, match="full disk"):
        api.approve(project.store, pid)
    assert vocab(project) == before and stat.S_IMODE(concepts.stat().st_mode) == 0o660
