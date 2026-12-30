import json
import os
import sys
import shutil
import subprocess
from pathlib import Path

import pytest

import termline.project
from termline import api, batch, findings
from termline.cli import record_rename
from termline.graph import connect, nodes, save_nodes
from termline.project import Project, build
from termline.review import Review, prepare
from termline.review_server import ReviewPage, main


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


@pytest.mark.parametrize("kind,choice,values", [
    ("meanings", "Split", {"names": ["evaluation batch", "alert display"]}),
    ("meanings", "Split", {"names": ["alert display", "eval batch"]}),
    ("variants", "Standards", {"en": "evaluation batch", "ko": "검출률"}),
    ("variants", "Standards", {"en": "Evaluation Batch", "ko": "검출률"}),
    ("new", "Edit", {}),
])
def test_adopting_registered_name_preserves_definition_and_undo(project, evidence, kind, choice, values):
    review = start(project, evidence)
    item = next(i for i in review.items.values() if i["kind"] == kind)
    before = files(project.vocab, "*.csv")
    concept = next(c for c in review.state()["concepts"] if c["id"] == "batch")
    assert {"lang":"en", "text":"eval batch"} in concept["forms"]
    original = before[Path("concepts.csv")]
    batch_row = next(line for line in original.splitlines(keepends=True) if line.startswith(b"batch,"))
    assert concept["definition"].encode() in batch_row
    if choice == "Edit":
        result = review.decide(item["id"], choice, text="evaluation batch", definition="The proposed wording.")
        assert result["concept_id"] == "batch"
        saved = review.state()["saved"][item["id"]]
        assert saved["decision"] == "edit-merge" and saved["decided_by"] == "Test Reviewer"
    else:
        row = review.decide(item["id"], choice, values=values)
        assert row["decided_by"] == "Test Reviewer"
    after = (project.vocab / "concepts.csv").read_bytes()
    if choice == "Split":
        decision = json.loads(row["decision"])
        targets = dict(zip(decision["names"], decision["concept_ids"]))
        assert targets.get("evaluation batch", targets.get("eval batch")) == "batch"
        assert batch_row in after.splitlines(keepends=True)
        preview = Review(project, prepare(project, batch.ALL, limit="docs/en/metrics.md")["session"])
        assert preview.items and all(set(i["names"]) == {"evaluation batch", "alert display"} for i in preview.items.values())
        for card in preview.items.values():
            assert card["meanings"][card["names"].index("evaluation batch")]["definition"] == concept["definition"]
    else:
        assert after == original
    review.undo(item["id"])
    assert files(project.vocab, "*.csv") == before


def test_one_meaning_requires_explicit_definition_edit(project, evidence):
    entry = evidence[1]
    path = project.root / entry["meanings"][0]["file"]
    path.write_text(path.read_text().replace("window", "evaluation batch"))
    entry["text"] = "evaluation batch"
    build(project)
    review = start(project, [entry])
    item_id, = review.items
    original = files(project.vocab, "*.csv")
    values = {"definition": "A revised definition."}
    review.suggestions([{"id": item_id, "choice": "One", "reason": "Both examples agree.", "values": values}])
    review.accept_all()
    assert (project.vocab / "concepts.csv").read_bytes() == original[Path("concepts.csv")]
    review.undo(item_id)
    values["edit_approved_definition"] = True
    with pytest.raises(ValueError, match="Only a person"):
        review.suggestions([{"id": item_id, "choice": "One", "reason": "Both examples agree.", "values": values}])
    review.decide(item_id, "One", values=values)
    assert next(c for c in project.read("concepts") if c["id"] == "batch")["definition"] == values["definition"]
    review.undo(item_id)
    assert files(project.vocab, "*.csv") == original


@pytest.mark.parametrize("use_git", [True, False])
def test_review_records_session_reviewer(project, evidence, monkeypatch, use_git):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(project.root / "missing.gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    subprocess.run(["git", "init", "-q", str(project.root)], check=True)
    person = "Project Reviewer" if use_git else "Page Reviewer"
    if use_git:
        subprocess.run(["git", "-C", str(project.root), "config", "user.name", person], check=True)
    start(project, evidence)
    review = Review(project, prepare(project)["session"])
    page = ReviewPage(review, "localhost", "token")

    def post(endpoint, payload):
        return page.dispatch("POST", "/token/" + endpoint, page.address, page.origin, payload)

    item = next(i for i in review.items.values() if i.get("kind") == "variants")
    payload = {"id": item["id"], "choice": "Standards", "values": {"en":"recall","ko":"검출률"}}
    assert review.state()["reviewer"] == (person if use_git else "")
    if not use_git:
        before = files(project.vocab, "*.csv")
        assert post("decision", payload)[0] == 400
        assert post("reviewer", {"name":"  "})[0] == 400
        assert files(project.vocab, "*.csv") == before
        assert post("reviewer", {"name":person}) == (200, {"reviewer":person})
    assert post("reviewer", {"name":"Another person"})[0] == 400
    assert Review(project, review.directory.name).state()["reviewer"] == person
    assert post("decision", payload)[0] == 200
    changes = [c for c in project.read("changes") if c["note"] == item["id"]]
    assert changes and {c["decided_by"] for c in changes} == {person}
    new = next(i for i in review.items.values() if i.get("kind") == "new")
    assert post("decision", {"id":new["id"],"choice":"Reject"})[0] == 200
    build(project)
    assert next(r for r in project.read("proposals") if r["id"] == new["id"])["decided_by"] == person
    assert next(r for r in project.read("findings") if r["id"] == item["id"])["decided_by"] == person


def exercise_forms(review, mode):
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require.resolve('jsdom')"], capture_output=True).returncode:
        pytest.skip("Install jsdom and expose it through NODE_PATH to run the review form test.")
    subprocess.run([node, "tests/review_forms.cjs", sys.executable, str(review.project.root),
                    review.directory.name, mode], check=True, timeout=30)


def test_review_page_suggested_inputs_and_existing_name_notice(project, evidence, monkeypatch):
    """Exercise the shipped page with a DOM when Node and jsdom are available."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    subprocess.run(["git", "init", "-q", str(project.root)], check=True)
    project.save("terms", [*project.read("terms"), dict(concept_id="batch", lang="en", text="Straße",
                                                        status="allowed", note="", source_id="")])
    build(project)
    review = start(project, evidence[:2])
    suggestions = []
    for item in review.items.values():
        if item["kind"] == "variants":
            choice, values = "Standards", {"en":"evaluation batch", "ko":"검출률"}
        else:
            choice, values = "Split", {"names":["evaluation batch", "alert display"]}
        suggestions.append(dict(id=item["id"], choice=choice, values=values, reason="See the examples."))
    review.suggestions(suggestions)
    before = files(project.vocab, "*.csv")
    exercise_forms(review, "start")
    assert review.reviewer() == "Page Reviewer"
    assert files(project.vocab, "*.csv") == before


def test_review_page_validation_and_save_feedback(project, evidence):
    review = start(project, evidence[:1])
    item, = review.items
    review.suggestions([dict(id=item, choice="Standards", reason="Keep both language names together.",
                             values={"en": "evaluation batch", "ko": "평가 묶음"})])
    before = files(project.vocab, "*.csv")
    exercise_forms(review, "save-feedback")
    assert files(project.vocab, "*.csv") == before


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
    keeps = [r for r in project.read("passages") if r["action"] == "keep"]
    assert keeps and all(r["decided_by"] == "Test Reviewer" for r in keeps)

def test_plan_of_one_document_is_its_part_of_the_whole(project, evidence):
    review = start(project, evidence[1:2])
    review.decide(next(iter(review.items)), "Split", values={"names": ["scoring window", "alert window"]})
    shutil.copyfile(project.root/"drafts/drift.md", project.root/"docs/en/draft.md")
    build(project)
    with connect(project.store) as db:
        paths = {r["path"]: r["project_path"] for r in db.execute("SELECT path, project_path FROM documents")}
        whole = batch.plan(project, db)
        assert {"names" in m for m in whole["mentions"]} == {"mention_id" in m for m in whole["mentions"]} == {True, False}
        for limit in (None, "docs/en"):
            planned = batch.plan(project, db, limit)
            for path, file in paths.items():
                one = batch.plan(project, db, limit, only={file})
                assert one["mentions"] == [m for m in planned["mentions"] if m["path"] == path]
                assert one["digests"] == planned["digests"]
        # Each document is checked as it would be alone, whatever was checked before it.
        for path, file in paths.items():
            alone = api.check_draft(db, (project.root/file).read_text(), path[:2], file, include_kept=True)["findings"]
            together = [m["finding"] for m in whole["mentions"] if m["path"] == path and "finding" in m]
            assert all(finding in alone for finding in together)


def test_decision_stops_when_any_reviewed_document_changed(project):
    review = Review(project, prepare(project, batch.ALL)["session"])
    item = next(i for i in (review.items | review.rows).values()
                if i["path"] == "docs/en/evaluation.md" and i["action"] in ("rename", "review"))
    other = project.root/"docs/ko/evaluation.md"
    original = other.read_bytes()
    before = files(project.vocab, "*.csv")
    other.write_bytes(original + b"\nAnother editor added this.\n")
    with pytest.raises(batch.DocumentsChanged, match="docs/ko/evaluation.md"):
        review.decide(item["id"], "A")
    assert files(project.vocab, "*.csv") == before
    other.write_bytes(original)
    assert review.decide(item["id"], "A")["action"] == "keep"
    # The same place cannot be decided again from a page that was already open.
    with pytest.raises(ValueError, match="already decided"):
        review.decide(item["id"], "A")


def passage_reviews(project, tmp_path, count=2):
    """The same document review, opened in identical copies of one project."""
    shutil.copyfile(project.root/"drafts/drift.md", project.root/"docs/en/draft.md")
    (project.root/"docs/en/more.md").write_text("Test batch opens a line. A test batch and a test batch.\n\nThe QZX.\n")
    (project.root/"docs/ko/more.md").write_text("시험 묶음을 연다.\n")
    build(project)
    prepare(project, batch.ALL)
    for n in range(count):
        shutil.copytree(project.root, tmp_path/f"copy {n}")
        copied = Project(tmp_path/f"copy {n}")
        session, = [p.parent.name for p in (copied.root/".cache/termline-review").glob("*/items.json")]
        yield copied, Review(copied, session)


def recorded(project, review):
    """Everything a decision writes: the table, the store and each card's undo record."""
    return (files(project.vocab, "*.csv"), project.store.read_bytes(),
            files(project.root/".cache/termline-review/undo", "*.json"), review.state())


def test_accepting_all_matches_deciding_each_card(project, tmp_path, monkeypatch):
    builds = []
    rebuild = termline.project.build_locked
    monkeypatch.setattr(termline.project, "build_locked", lambda *args, **kw: builds.append(1) or rebuild(*args, **kw))
    (one, each), (other, together) = passage_reviews(project, tmp_path)
    ids = list(each.items)
    assert len(ids) >= 4
    for review in (each, together):
        review.suggestions([{"id": key, "choice": "B" if n % 2 and review.items[key]["replacement"] else "A",
                             "reason": "Agrees with the glossary."} for n, key in enumerate(ids)])
    builds.clear()
    for key in ids[:-1]:
        each.decide(key, each.state()["suggestions"][key]["choice"])
    assert len(builds) == len(ids) - 1
    builds.clear()
    together.accept_all(later=[ids[-1]])
    assert len(builds) == 2  # The first card's own rebuild, then one for all the others.
    assert recorded(one, each) == recorded(other, together)
    # Each card can still be reopened by itself, in any order.
    for key in (ids[1], ids[0], ids[2]):
        each.undo(key)
        together.undo(key)
        assert recorded(one, each) == recorded(other, together)


def test_accepting_all_stops_at_a_card_that_changed(project, tmp_path):
    (one, each), (other, together) = passage_reviews(project, tmp_path)
    ids = list(each.items)
    line = ", ".join(f"{n} change to wording {n}" for n in range(1, len(ids) + 1))
    for copied, review in ((one, each), (other, together)):
        # Another page decides the third card after this page read what is saved.
        Review(copied, review.directory.name).decide(ids[2], "A")
        monkey = review.saved_decisions
        review.saved_decisions = dict
        with pytest.raises(ValueError, match="already decided"):
            if review is each:
                for n, key in enumerate(ids, start=1):
                    review.decide(key, "Edit", text=f"wording {n}")
            else:
                review.chat(line)
        review.saved_decisions = monkey
    assert recorded(one, each) == recorded(other, together)
    assert [r["replacement"] for r in other.read("passages")] == ["", "wording 1", "wording 2"]


def test_apply_form_disclosures_and_defer(project):
    exercise_forms(Review(project, prepare(project, batch.ALL)["session"]), "apply")


def test_same_name_proposal_cards(project):
    pid = api.propose(project.store, "score rubric", "A scoring guide for evaluating answers.", "en", "author")["proposal_id"]
    # Seed the other pending submission independently of the engine's matching policy.
    with connect(project.store, False) as db:
        proposal, = nodes(db, "Proposal", "WHERE id = ?", (pid,))
        save_nodes(db, "Proposal", [{**proposal, "id": "other-proposal", "definition": "A guide to scoring a performance."}])
        db.execute("INSERT INTO proposal_similar (proposal_id, concept_id, score) "
                   "SELECT 'other-proposal', concept_id, score FROM proposal_similar WHERE proposal_id = ?", (pid,))
    review = Review(project, prepare(project)["session"])
    for item in review.items.values():
        other, = item["other_definitions"]
        assert other != item["definition"]
    exercise_forms(review, "proposals")


def test_cards_ordered_by_attested_places(project, evidence):
    review = start(project, evidence)
    places = [item["places"] for item in review.items.values()]
    assert places == sorted(places, reverse=True) and places[0] > places[-1]
