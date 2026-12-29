import pytest

from termline import api
from termline.graph import connect, unpack_vector
from termline.ingest import scan
from termline.project import build
from termline.similarity import DIMENSIONS, Catalog, concept_vector


def test_lookup_exact_unknown_and_index(project):
    dbpath = project.store
    match = api.lookup(dbpath, "TEST BATCH", "en")["matches"][0]
    assert match["query_status"] == "deprecated" and match["use"]["ko"] == "평가 묶음"
    assert "test batch archive" in match["keep_forms"]
    matches = api.lookup(dbpath, "Scoring Guidebook", "en")["matches"]
    assert matches[0]["concept_id"] == "guide" and matches[0]["query_status"] == "unknown"
    assert matches == api.lookup(dbpath, "Scoring Guidebook", "en")["matches"]
    with connect(dbpath) as db:
        blob = db.execute("SELECT vector FROM concepts WHERE id = 'guide'").fetchone()["vector"]
        assert len(blob) == 4 * DIMENSIONS and len(unpack_vector(blob)) == DIMENSIONS
        concept = next(c for c in project.read("concepts") if c["id"] == "guide")
        terms = [t["text"] for t in project.read("terms") if t["concept_id"] == "guide"]
        assert unpack_vector(blob) == pytest.approx(concept_vector(concept, terms), abs=1e-7)
        assert Catalog(db).rank("scoring guidebook")[0][0] == "guide"
        assert Catalog(db).rank("---") == []  # Punctuation has no letters to compare.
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
        db.execute("DELETE FROM term_translates")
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


def test_similar_score_names_need_separate_concepts(project):
    concepts, terms = project.read("concepts"), project.read("terms")
    concepts.append(dict(id="latency", name="response time", definition="Latency in milliseconds.", status="active"))
    terms.append(dict(concept_id="latency", lang="en", text="response time", status="preferred", note="", source_id=""))
    for cid, name, denominator in [
        ("all", "answer coverage score", "all questions"),
        ("attempted", "attempted answer coverage score", "attempted questions"),
    ]:
        concepts.append(dict(id=cid, name=name, definition=f"Correct answers divided by {denominator}.", status="active"))
        terms.append(dict(concept_id=cid, lang="en", text=name, status="preferred", note="", source_id=""))
        terms.append(dict(concept_id=cid, lang="en", text="coverage score", status="allowed", note="", source_id=""))
    project.save("terms", terms)
    project.save("concepts", concepts)
    build(project)
    decision = api.propose(project.store, "coverage score", concepts[-1]["definition"], "en", "editor")
    assert decision["similar"][0]["concept_id"] == "attempted"
    assert [s["concept_id"] for s in decision["similar"][:2]] == ["attempted", "all"]
    assert decision["status"] == "pending"
    # A registered spelling alone cannot justify a different proposed meaning.
    other = api.propose(project.store, "answer coverage score", "Latency in milliseconds.", "en", "editor")
    assert other["status"] == "pending"
    assert {"all", "latency"} <= {candidate["concept_id"] for candidate in other["similar"]}
    assert api.propose(project.store, "score guide", "How reviewers assign a score", "en", "writer")["status"] == "existing"


def test_unique_preferred_name_accepts_paraphrase_on_propose_rebuild_and_approval(project):
    args = ("ＳＣＯＲＩＮＧ   Guide", "A handbook for marking submissions.", "en", "writer")
    proposal = api.propose(project.store, *args)
    assert proposal["status"] == "existing" and proposal["similar"][0]["concept_id"] == "guide"
    build(project)
    with connect(project.store) as db:
        assert db.execute("SELECT status FROM proposals").fetchone()["status"] == "existing"
    assert api.propose(project.store, *args) == proposal
    assert api.approve(project.store, proposal["proposal_id"])["concept_id"] == "guide"


@pytest.mark.parametrize("suffix", ["", " Only an editor can release it."])
def test_exact_name_with_other_concepts_definition_requires_review(project, suffix):
    definition = next(c["definition"] for c in project.read("concepts") if c["id"] == "gate")
    proposal = api.propose(project.store, "scoring guide", definition + suffix, "en", "writer")
    assert proposal["status"] == "pending"
    assert {"guide", "gate"} <= {candidate["concept_id"] for candidate in proposal["similar"]}


def test_only_active_owners_count_after_vocab_changes(project):
    text = "scoring guide"
    definition = next(c["definition"] for c in project.read("concepts") if c["id"] == "guide")
    args = (text, definition, "en", "writer")
    first = api.propose(project.store, *args)
    assert first["status"] == "existing"
    terms = project.read("terms")
    terms.append(dict(concept_id="gate", lang="en", text=text, status="allowed", note="", source_id=""))
    project.save("terms", terms)
    build(project)
    shared = api.propose(project.store, *args)
    assert shared["proposal_id"] == first["proposal_id"]
    assert shared["status"] == "pending"
    assert {"guide", "gate"} <= {s["concept_id"] for s in shared["similar"]}
    concepts = project.read("concepts")
    next(c for c in concepts if c["id"] == "gate")["status"] = "retired"
    project.save("concepts", concepts)
    build(project)
    again = api.propose(project.store, *args)
    assert again["proposal_id"] == first["proposal_id"]
    assert again["status"] == "existing" and again["similar"][0]["concept_id"] == "guide"


def test_legacy_proposal_id_survives_normalized_replay(project):
    with connect(project.store, False) as db:
        db.execute("INSERT INTO proposals (id, text, lang, definition, proposed_by, status) "
                   "VALUES ('prior', 'Pause  interval', 'en', 'Original meaning', 'alice', 'pending')")
    result = api.propose(project.store, "ＰＡＵＳＥ interval", "Original meaning", " EN ", "bob")
    assert result["proposal_id"] == "prior" and result["status"] == "pending"
    other = api.propose(project.store, "pause interval", "Another definition", "en", "bob")
    assert other["proposal_id"] != "prior" and "same name" in other["message"]
    assert api.approve(project.store, "prior")["term_id"]
    assert api.propose(project.store, "pause interval", "", "en", "carol")["status"] == "existing"
    assert api.propose(project.store, "pause interval", "", "fr", "carol")["proposal_id"] != "prior"


@pytest.mark.parametrize(("definition", "expected"), [
    ("Share of all submitted photos, including blurry ones, divided by the number of sessions.", "pending"),
    ("A collection of examples evaluated together.", "existing"),
    ("", "existing"),
])
def test_exact_batch_definition(project, definition, expected):
    reply = api.propose(project.store, "evaluation batch", definition, "en", "writer")
    assert reply["status"] == expected and reply["similar"][0]["concept_id"] == "batch"
    if expected == "pending":
        assert "name already exists" in reply["message"] and "definition differs" in reply["message"]


@pytest.mark.parametrize(("original", "proposed"), [
    ("Errors divided by all requests", "Errors divided by attempted requests"),
    ("Errors per session", "Errors out of all requests"),
    ("Errors / requests", "Errors over sessions"),
    ("Share of submitted requests that failed", "Fraction of completed requests that failed"),
    ("Share of requests flagged", "Share of sessions flagged"),
    ("오류 수를 전체 요청 수로 나눈 값", "오류 수를 전체 세션 수로 나눈 값"),
    ("세션당 오류", "요청당 오류"),
    ("전체 요청 중 오류 비율", "완료 요청 중 오류 비율"),
])
def test_same_name_different_rate_base(project, original, proposed):
    concepts = project.read("concepts")
    next(c for c in concepts if c["id"] == "batch")["definition"] = original
    project.save("concepts", concepts)
    build(project)
    result = api.propose(project.store, "evaluation batch", proposed, "en", "agent")
    assert result["status"] == "pending" and result["similar"][0]["concept_id"] == "batch"


def test_each_proposed_definition_and_author_survives_rebuild(project):
    def submit(definition, author):
        return api.propose(project.store, "speed bucket", definition, "en", author)

    first = submit("Requests grouped by latency.", "agent-a")
    second = submit("Hosts grouped by CPU speed.", "agent-b")
    assert second["proposal_id"] != first["proposal_id"]
    assert "another proposal with the same name is waiting" in second["message"].lower()
    assert submit(" requests  GROUPED by latency. ", "agent-b")["proposal_id"] == first["proposal_id"]
    rows = project.read("proposals")
    assert [(r["definition"], r["proposed_by"]) for r in rows] == [
        ("Requests grouped by latency.", "agent-a; agent-b"), ("Hosts grouped by CPU speed.", "agent-b")]
    build(project)
    before = {p: p.read_bytes() for p in project.vocab.glob("*.csv")}
    assert submit("Requests grouped by latency.", "agent-a")["proposal_id"] == first["proposal_id"]
    assert submit("Hosts grouped by CPU speed.", "agent-b") == second
    assert before == {p: p.read_bytes() for p in before}


def test_reviewers_can_adopt_each_meaning(project):
    first = api.propose(project.store, "speed bucket", "Requests grouped by latency.", "en", "agent-a")
    second = api.propose(project.store, "speed bucket", "Hosts grouped by CPU speed.", "en", "agent-b")
    latency = api.approve(project.store, first["proposal_id"])
    hosts = api.approve(project.store, second["proposal_id"])
    assert latency["concept_id"] != hosts["concept_id"]
    build(project)
    assert api.approve(project.store, first["proposal_id"]) == latency
    assert api.approve(project.store, second["proposal_id"]) == hosts
