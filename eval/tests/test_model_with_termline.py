import json
import subprocess
import sys

import pytest

from eval.alone import inputs
from eval.alone.report import ALONE, reference_batches
from eval.posthoc import model_with_termline as comparison
from eval.run import EVAL, fixture_tables
from termline.check import DraftPolicy
from termline.graph import connect
from termline.similarity import Catalog


@pytest.fixture
def archive(tmp_path):
    folder = tmp_path / "prompts"
    manifest = inputs.prepare(folder, fixture_tables(), EVAL / "fixtures", fixture=True)
    for doc in manifest["documents"]:
        lines = inputs.target_lines(inputs.prompt_bytes(folder, doc), doc["target_lines"])
        lang = doc["language"]
        edits = {"en": {3: lines[2].replace("/master/", "/control-plane/"), 7: "Keep the literal `node` here."},
                 "es": {3: lines[2].replace("master", "plano de control"), 5: "El plano administra este clúster."},
                 "ko": {}}[lang]
        answer = dict(rename=[dict(line=n, new=new) for n, new in edits.items()],
                      uncertain=[3] if lang == "ko" else [])
        (tmp_path / (doc["id"] + ".answer.json")).write_text(json.dumps(answer), encoding="utf8")
    return tmp_path


def test_score_fixture(archive, monkeypatch):
    monkeypatch.delenv("TERMLINE_SCORED_RUN", raising=False)
    with pytest.raises(SystemExit, match="requires"):
        comparison.scored(archive)
    command = [sys.executable, "-m", "eval.posthoc.model_with_termline", "scored", "--answers", str(archive), "--fixture"]
    result = json.loads(subprocess.check_output([*command, "--json"]))
    page = subprocess.check_output(command, text=True)
    assert page.startswith("# Post-hoc fixture comparison") and comparison.CARDS in page and comparison.GUARDED in page
    methods = result["test2"]["methods"]
    guarded = methods[comparison.GUARDED]
    cards = methods[comparison.CARDS]
    assert methods[ALONE]["damage"] == 2
    for combined in (guarded, cards):
        assert combined["damage"] == 0
        assert combined["applied_spelling"]["micro"]["hits"] == 2
    assert guarded["rename_recall"]["micro"]["hits"] == 0
    assert cards["rename_recall"]["micro"]["hits"] == 1
    translated = result["test1"]["methods"]
    assert translated[comparison.GUARDED]["micro"]["hits"] == 1
    assert translated[comparison.CARDS]["micro"]["hits"] == 2
    assert result["reviews"][comparison.GUARDED]["translation"] == 1
    assert result["reviews"][comparison.CARDS]["translation"] == 0


def test_label_free_lists_occurrences_and_spans(archive, monkeypatch):
    batches = reference_batches(fixture_tables(), fixture=True)
    def forbidden(*_):
        pytest.fail("Label-free mode tried to read scoring tables")
    monkeypatch.setattr(inputs, "tables_for", forbidden)
    monkeypatch.setattr(inputs, "TEMPLATE", archive / "no-external-template")
    with connect("stores/k8s-current.rl") as db:
        result = comparison.label_free(archive, batches, DraftPolicy(db, Catalog(db)), ["en", "ko"])
    changed = result["changed_positions"]
    assert [(m["lang"], m["line"], m["action"]) for m in changed] == [
        ("en", 3, "keep"), ("en", 7, "keep"), ("es", 3, "review")]
    for m in changed:
        assert m["before"].startswith(m["surface"], m["col"]-1)
    assert result["replacements"] == [dict(lang="es", old="maestro", new="plano", count=1)]
    assert result["lines_without_old_term"] == {"es": 1}
    assert result["guard_counts"]["en"] == dict(kept_spelling=2, needs_review=0)


def test_spelling_in_actual_mixed_line():
    from eval.alone.responses import predictions

    doc = dict(language="en", path="content/en/test.md")
    lines = ["Keep `master` and inspect master or master. The setting is KEY_master."]
    new = "Keep `masters` and inspect control plane or master. The setting is KEY_node."
    raw = json.dumps({"rename": [dict(line=1, new=new)], "uncertain": []}).encode()
    model, _, _ = predictions(doc, lines, raw)
    plan = [dict(m, action=a) for m, a in zip(model["mentions"], ("keep", "review", "unrelated"))]
    guarded, cards = comparison.combinations(doc, lines, plan, model, {1: new})
    assert [m["action"] for m in guarded["mentions"]] == ["keep", "rename", "keep"]
    assert [m["action"] for m in cards["mentions"]] == ["keep", "rename", "unrelated"]
    # The old characters survive in "masters" but no longer form a whole token.
    # Only the guarded model also changes the identifier outside the plan.
    assert [s["preserved"] for s in guarded["spelling"]] == [False, False, True, False]
    assert [s["preserved"] for s in cards["spelling"]] == [True, False, True, True]
