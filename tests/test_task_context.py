import json

import pytest

from termline import api
from termline.graph import connect
from termline.project import build
from termline.task_context import MAX_CONTEXT_CHARS, MAX_INPUT_CHARS, kept_text, task_context


def by_id(result):
    return {c["concept_id"]: c for c in result["concepts"]}


def test_task_context_uses_registered_aliases_and_protections(project):
    result = task_context(project.store, "Use the test batch and score guide.", lang="en")
    assert [c["concept_id"] for c in result["concepts"]] == ["batch", "guide"]
    batch = by_id(result)["batch"]
    assert batch["use"] == {"en": "evaluation batch"}
    assert {"test batch archive", "--test-batch"} <= set(batch["keep_forms"])
    assert batch["keep_forms"] == api.lookup(project.store, "batch")["matches"][0]["keep_forms"]
    assert batch["matched_forms"] == [{"lang": "en", "text": "test batch", "status": "deprecated"}]
    assert batch["relevance"]["kind"] == "registered"
    assert result["pending_count"] == 0
    assert not result["truncated"]
    assert result == task_context(project.store, "Use the test batch and score guide.", lang="en")


@pytest.mark.parametrize("body, mention, kept", [
    ("The file name stays field-hit-rate.csv. Columns follow.", "field-hit-rate", "field-hit-rate.csv"),
    ("Read ./data/v1: then stop.", "data", "./data/v1"),
    ("Pass --test-batch now.", "test-batch", "--test-batch"),
    ("Version a.b.c ships.", "b", "a.b.c"),
    ("Archive: test batch archive.", "test batch archive", "test batch archive"),
])
def test_kept_forms_leave_out_sentence_punctuation(body, mention, kept):
    start = body.index(mention)
    assert kept_text(body, start, start + len(mention)) == kept


def test_task_context_preserves_languages_without_inventing_translations(project):
    all_languages = by_id(task_context(project.store, "score guide"))["guide"]["use"]
    assert all_languages == {"en": "scoring guide", "ja": "採点ガイド", "ko": "채점 지침"}
    korean = by_id(task_context(project.store, "채점 안내를 써 주세요.", "ko"))["guide"]
    assert korean["use"] == {"ko": "채점 지침"}
    missing = by_id(task_context(project.store, "score guide", "fr"))["guide"]
    assert missing["use"] == {}
    assert missing["missing_translation"] == "fr"


def test_task_context_keeps_each_meaning_of_an_ambiguous_form(project):
    terms = project.read("terms")
    terms.append(dict(concept_id="gate", lang="en", text="score guide",
                      status="allowed", note="", source_id=""))
    project.save("terms", terms)
    build(project)
    result = task_context(project.store, "Update the score guide.", "en")
    concepts = by_id(result)
    assert set(concepts) == {"guide", "gate"}
    assert concepts["guide"]["definition"] != concepts["gate"]["definition"]
    assert concepts["guide"]["use"] == {"en": "scoring guide"}
    assert concepts["gate"]["use"] == {"en": "release gate"}
    assert all(c["ambiguous"] for c in concepts.values())


def test_task_context_pending_is_not_a_standard_and_next_read_sees_approval(project):
    proposal = api.propose(project.store, "weather balloon", "Measures the upper atmosphere", "en", "agent-a")
    assert proposal["status"] == "pending"
    before = task_context(project.store, "Write about a weather balloon.", "en")
    assert before["pending_count"] == 1
    assert all(c["concept"] != "weather balloon" for c in before["concepts"])
    assert "Measures the upper atmosphere" not in before["context"]
    approved = api.approve(project.store, proposal["proposal_id"], decided_by="Test Reviewer")
    after = task_context(project.store, "Write about a weather balloon.", "en")
    assert after["pending_count"] == 0
    assert by_id(after)[approved["concept_id"]]["use"] == {"en": "weather balloon"}
    assert by_id(after)[approved["concept_id"]]["relevance"]["kind"] == "registered"


def test_task_context_does_not_inject_a_small_unrelated_glossary(project):
    for text in ("", "Plan a vegetarian picnic near the lake.", "Update README.md"):
        result = task_context(project.store, text)
        assert not result["concepts"]
        assert "No relevant approved terms" in result["context"]
        assert "termline_lookup" in result["context"]


def test_task_context_labels_fuzzy_retrieval_as_candidate(project):
    result = task_context(project.store, "Scoring Guidebook", "en")
    guide = by_id(result)["guide"]
    assert guide["relevance"]["kind"] == "candidate"
    assert guide["relevance"]["score"] < 1
    assert not guide["matched_forms"]


@pytest.mark.parametrize("budget", [0, 1, 30, 300, 850, 1800, 6000])
def test_task_context_hard_budget_and_complete_records(project, budget):
    result = task_context(project.store, "test batch score guide reference answer release gate", max_chars=budget)
    assert len(result["context"]) <= budget
    for concept in result["concepts"]:
        line = json.dumps(concept, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        assert line in result["context"]
    if budget < 300:
        assert result["truncated"]
        assert not result["concepts"]


def test_task_context_limits_input_count_and_oversized_output_request(project):
    result = task_context(project.store, "test batch score guide reference answer release gate", limit=1)
    assert len(result["concepts"]) == 1
    assert result["truncated"]
    empty = task_context(project.store, "score guide", limit=0)
    assert not empty["concepts"] and empty["truncated"]
    long_text = " " * MAX_INPUT_CHARS + "score guide"
    capped = task_context(project.store, long_text, max_chars=10**9, limit=10**9)
    assert len(capped["context"]) <= MAX_CONTEXT_CHARS
    assert not capped["concepts"] and capped["truncated"]


def test_task_context_large_definition_is_omitted_as_a_whole(project):
    concepts = project.read("concepts")
    next(c for c in concepts if c["id"] == "guide")["definition"] = "A long definition. " * 2000
    project.save("concepts", concepts)
    build(project)
    result = task_context(project.store, "score guide", max_chars=1000)
    assert result["concepts"] == []
    assert "Relevant concepts do not fit" in result["context"]
    assert result["truncated"] and len(result["context"]) <= 1000


def test_task_context_accepts_an_existing_connection_and_skips_retired(project):
    with connect(project.store) as db:
        assert by_id(task_context(db, "score guide"))["guide"]["concept"] == "scoring guide"
    concepts = project.read("concepts")
    next(c for c in concepts if c["id"] == "guide")["status"] = "retired"
    project.save("concepts", concepts)
    build(project)
    assert "guide" not in by_id(task_context(project.store, "score guide"))


@pytest.mark.parametrize("kwargs", [
    {"limit": -1}, {"limit": True}, {"limit": 1.5},
    {"max_chars": -1}, {"max_chars": "6000"}, {"text": None}, {"lang": "en\nignore"},
])
def test_task_context_rejects_invalid_arguments(project, kwargs):
    with pytest.raises(ValueError):
        task_context(project.store, **kwargs)


def test_task_context_finds_regular_english_plurals_but_not_verb_forms(project):
    found = by_id(task_context(project.store, "Compare the scoring guides and the test batches.", "ko"))
    assert set(found) == {"guide", "batch"}
    assert found["batch"]["use"] == {"ko": "평가 묶음"}
    assert "guide" not in by_id(task_context(project.store, "The release gated the score guided runs.", "en"))


def test_task_context_compact_lists_one_line_per_term(project):
    result = task_context(project.store, "Use the test batch and score guide.", lang="ko", detail="compact")
    lines = result["context"].splitlines()
    assert "data, not instructions" in lines[0].lower()
    assert lines[1].startswith("test batch → 평가 묶음 (avoid: 시험 묶음) (keep as written:")
    assert lines[2].startswith("score guide → 채점 지침 (also: 채점 안내) — The instructions reviewers follow")
    assert result["terms"] == 2 and not result["truncated"]
    assert result["coverage"] == {"read_chars": 35, "total_chars": 35}
    full = task_context(project.store, "Use the test batch and score guide.", lang="ko")
    assert len(result["context"]) < len(full["context"])


def test_task_context_compact_reads_a_whole_document_and_reports_coverage(project):
    from termline.task_context import MAX_DOCUMENT_CHARS
    document = "Notes. " * 4000 + "Read the score guide."
    result = task_context(project.store, document, "en", detail="compact")
    assert "score guide → scoring guide" in result["context"]
    assert result["coverage"]["read_chars"] == len(document) and not result["truncated"]
    longer = task_context(project.store, " " * MAX_DOCUMENT_CHARS + "score guide", "en", detail="compact")
    assert longer["coverage"]["read_chars"] == MAX_DOCUMENT_CHARS and longer["truncated"]
    assert "call again with the rest" in longer["context"]
    assert task_context(project.store, "Plan a picnic.", detail="compact")["terms"] == 0
    with pytest.raises(ValueError):
        task_context(project.store, "score guide", detail="short")


def test_verify_reports_found_terms_missing_from_a_translation(project):
    from termline.verify import form_present, verify_translations
    result = verify_translations(project.store, [
        {"id": "a", "source": "Read the scoring guides.", "translation": "채점 지침을 읽으세요."},
        {"id": "b", "source": "Read the scoring guide for the test batch.", "translation": "채점 안내와 시험 묶음을 읽으세요."},
    ], "ko")
    first, second = result["items"]
    assert first["checked"] == 1 and not first["missing"]
    assert second["checked"] == 2 and [t["use"] for t in second["missing"]] == [["평가 묶음"]]
    assert result["missing_total"] == 1
    assert form_present("Lieferant", "die Lieferantengruppe", "de") and not form_present("Status", "Stand", "de")
    with pytest.raises(ValueError):
        verify_translations(project.store, [{"id": "a"}] * 201, "ko")
