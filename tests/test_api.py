import pytest

from termline import api
from termline.graph import connect
from termline.ingest import scan
from termline.project import build
from termline.similarity import DIMENSIONS


def test_lookup_exact_unknown_and_index(project):
    dbpath = project.store
    match = api.lookup(dbpath, "TEST BATCH", "en")["matches"][0]
    assert match["query_status"] == "deprecated" and match["use"]["ko"] == "평가 묶음"
    assert "test batch archive" in match["keep_forms"]
    matches = api.lookup(dbpath, "Scoring Guidebook", "en")["matches"]
    assert matches[0]["concept_id"] == "guide" and matches[0]["query_status"] == "unknown"
    assert matches == api.lookup(dbpath, "Scoring Guidebook", "en")["matches"]
    with connect(dbpath) as db:
        vec = db.execute("MATCH (c:Concept {id:'guide'}) RETURN c.vector AS v").fetchone()["v"]
        assert len(vec) == DIMENSIONS
        assert (
            db.execute(
                "MATCH (c:Concept) SEARCH c IN (VECTOR INDEX concept_vector FOR $v LIMIT 1) "
                "SCORE AS s RETURN c.id AS id, s",
                {"v": vec},
            ).fetchone()["id"]
            == "guide"
        )
    assert api.lookup(dbpath, "채점 지침서", "ko")["matches"][0]["concept_id"] == "guide"


def test_proposal_approval_and_rebuild(project):
    store = project.store
    p = api.propose(store, "score guide", "How reviewers assign a score", "en", "writer")
    assert p["status"] == "existing" and p["similar"][0]["preferred"] == "scoring guide"
    exact = api.approve(store, p["proposal_id"])
    assert exact["concept_id"] == "guide"
    submission = ("weather balloon", "Measures the upper atmosphere", "en", "editor")
    pending = api.propose(store, *submission)
    assert pending["status"] == "pending"
    assert api.propose(store, *submission) == pending
    approved = api.approve(store, pending["proposal_id"])
    assert approved == api.approve(store, pending["proposal_id"])
    with pytest.raises(ValueError, match="different concept"):
        api.approve(store, pending["proposal_id"], "guide")
    p = api.propose(store, "채점 편람", "심사에 쓰는 안내서", "ko", "editor")
    with pytest.raises(ValueError, match="No such concept"):
        api.approve(store, p["proposal_id"], "missing")
    alias = api.approve(store, p["proposal_id"], "guide")
    assert alias["concept_id"] == "guide"
    for op in (scan, build, scan):
        op(project)
        assert api.lookup(store, "채점 편람", "ko")["matches"][0]["query_status"] == "allowed"
        assert api.lookup(store, "weather balloon", "en")["matches"][0]["query_status"] == "preferred"
        assert api.approve(store, pending["proposal_id"]) == approved
    assert api.check(store, "채점 편람", "ko")["counts"] == {"synonym_drift": 1}


def test_check_statuses_offsets_drift_and_coined_names(project):
    store = project.store
    text = (
        "Use a test batch with a truth blob.\r\nTry the score guide, QZX and the \x60Scoring Guidebook\x60."
    )
    result = api.check(store, text, "en")
    assert result["counts"] == dict(
        deprecated=1, forbidden=1, synonym_drift=1, undefined_abbreviation=1, unregistered=1
    )
    for f in result["findings"]:
        assert set(f) == {"start", "end", "surface", "kind", "concept_id", "suggest", "rule", "message"}
        assert f["surface"] == text[f["start"] : f["end"]]
    assert result["findings"][-1]["message"] == "Scoring Guidebook may mean scoring guide."
    assert api.check(store, "시험 묶음을 채점 안내로 검토한다.", "ko")["counts"] == {
        "deprecated": 1,
        "synonym_drift": 1,
    }
    for text in ("Scoring Guidebook", "scoring-guidebook", "'Scoring Guidebook'", '"채점 지침서"'):
        assert any(f["kind"] == "unregistered" for f in api.check(store, text, "ko")["findings"])
    assert api.check(store, "Use 기준 답안 and reference answer.", "en")["counts"] == {"synonym_drift": 1}
    assert api.check(store, "Read the reference answer and 기준 답안.", "en")["counts"] == {
        "synonym_drift": 1
    }
    assert not api.check(store, "Use a weather balloon.", "en")["findings"]
    assert not api.check(store, "Read the test batch archive and \x60--test-batch\x60.", "en")["findings"]


def test_abbreviations(project):
    text = "quality assurance (QA) and ABC (annual budget cycle). QA, ABC, XYZ and TOOMANYLETTERS."
    result = api.check(project.store, text, "en")
    assert [f["surface"] for f in result["findings"]] == ["XYZ"]
    p = api.propose(project.store, "XYZ", "An editorial group", "en", "editor")
    api.approve(project.store, p["proposal_id"])
    assert not api.check(project.store, "XYZ", "en")["findings"]


def test_translation_edges_contribute_to_unknown_phrase_score(project):
    def score():
        return api.lookup(project.store, "scoring booklet", "en")["matches"][0]["score"]

    before = score()
    with connect(project.store, False) as db:
        db.execute("MATCH ()-[e:TRANSLATES]->() DELETE e")
    assert score() < before


def test_incoming_allowed_term_can_be_promoted_by_change(project):
    terms = project.read("terms")
    for t in terms:
        if t["text"] == "test batch":
            t["status"] = "preferred"
        elif t["text"] == "evaluation batch":
            t["status"] = "allowed"
    project.save("terms", terms)
    build(project)
    scan(project)
    assert api.lookup(project.store, "test batch", "en")["matches"][0]["query_status"] == "deprecated"
    assert api.plan(project.store, "name-the-batch", "en")["counts"]["en"]["rename"] == 1
