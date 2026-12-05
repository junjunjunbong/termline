"""Tests use constructed tables and predictions only."""

import pytest

from eval.baselines import BLIND, SKIP
from eval.predict import ABLATION, FULL, Input
from eval.run import check_denominators
from eval.score import Decisions, labels, markdown, project_inputs, rates, score


def local(path, line=1, use="published"):
    return dict(eval_rev="fixture", eval_path=path, eval_line=str(line),
                lang=path.split("/")[1], use=use)


def mention(row, action, col=1):
    return dict(lang=row["lang"], path=row["eval_path"], line=int(row["eval_line"]),
                col=col, action=action)


def batch(present, mentions, spelling=(), ablated=None):
    methods = {name: {"mentions": mentions, "spelling": spelling} for name in (FULL, BLIND, SKIP)}
    if ablated is not None:
        methods[ABLATION] = {"mentions": ablated}
    return dict(rev="fixture", present=present, methods=methods)


def test_translation_cohorts_file_weighting_and_ablation():
    ko = "content/ko/a.md"
    de = "content/de/b.md"
    gone = "content/de/gone.md"
    korean = [dict(local(ko, i, "score"), family="master") for i in range(1, 5)]
    white = dict(local(ko, 9, "score"), family="whitelist")
    others = [local(de), local(gone, 0, "input absent")]
    tables = {"ko": [*korean, white, dict(korean[0], use="context")], "local": others,
              "english": [], "retained": []}
    mentions = [mention(korean[0], "rename"), mention(korean[1], "review"),
                mention(korean[2], "keep"), mention(korean[3], "unrelated"),
                mention(others[0], "keep"), mention(others[0], "rename", 15), mention(white, "rename")]
    predictions = batch([ko, de], mentions, ablated=[mention(others[0], "review")])
    result = score(tables, [predictions])["test1"]
    assert result["not_attempted"] == {"family": "whitelist", "rows": 1}
    assert result["moved_or_deleted"] == {"candidate_rows": 1, "attempted_rows": 0}
    assert result["methods"][FULL] == {
        "micro": {"hits": 2, "rows": 5, "rate": 0.4},
        "file_macro": {"files": 2, "rate": 0.625},
        "per_language": {"ko": {"hits": 1, "rows": 4, "rate": 0.25},
                         "de": {"hits": 1, "rows": 1, "rate": 1.0}}}
    assert result["methods"][ABLATION]["micro"] == {"hits": 0, "rows": 5, "rate": 0}


def test_absent_scored_page_is_a_miss_even_with_another_file_on_that_line():
    row = local("content/ja/gone.md")
    other = local("content/ja/elsewhere.md")
    tables = dict(ko=[], local=[row, dict(other, use="excluded")], english=[], retained=[])
    report = score(tables, [batch([other["eval_path"]], [mention(other, "rename")])])
    assert report["test1"]["moved_or_deleted"] == {"candidate_rows": 1, "attempted_rows": 1}
    assert report["test1"]["methods"][FULL]["micro"] == {"hits": 0, "rows": 1, "rate": 0}
    assert report["test1"]["methods"][ABLATION] == {"status": "unavailable"}
    assert "unavailable" in markdown(report)


def test_input_projection_does_not_need_labels_future_ids_or_retained_columns():
    rev = "a" * 40
    tables = dict(ko=[dict(eval_rev=rev, eval_path="content/ko/doc.md", eval_line="")],
                  local=[dict(eval_rev=rev, eval_path="content/fr/%64oc.md", eval_line="2", lang="fr")],
                  english=[dict(parent=rev, parent_path="content/en/%64oc.md")])
    assert project_inputs(tables) == [Input(rev, "content/ko/doc.md", 0, "ko"),
                                      Input(rev, "content/fr/doc.md", 2, "fr"),
                                      Input(rev, "content/en/doc.md", 0, "en")]


def test_english_parent_join_retention_actions_and_spelling():
    first, second = "content/en/a.md", "content/en/b.md"
    english = dict(sha="edit", parent="fixture", parent_path=first, before_line="1",
                   use="published", eval_line="90", eval_rev="later", eval_path="elsewhere")
    renamed = [english, dict(english, before_line="2"), dict(english, before_line="3"),
               dict(english, parent_path=second), dict(english, before_line="7", use="excluded")]
    retain = dict(sha="edit", parent_path=first, parent_line="1", eligible="1", form="Master")
    kept = [dict(retain, parent_col=str(c)) for c in (9, 19, 29, 39)]
    kept += [dict(retain, parent_path=second, parent_col="2"), dict(retain, eligible="0")]
    tables = dict(ko=[], local=[], english=renamed, retained=kept)
    rows = labels(tables)
    assert all(r.point.eval_rev == "fixture" for r in rows)
    assert [r.point.eval_line for r in rows if r.task == "rename"] == [1, 2, 3, 1]
    mentions = [mention(local(first), "rename"), mention(local(first, 2), "review"),
                mention(local(first), "keep", 9), mention(local(first), "unrelated", 19),
                mention(local(first), "rename", 29), mention(local(first), "review", 39)]
    proof = [dict(path=r.point.eval_path, line=r.point.eval_line, col=r.col, original="Master",
                  applied="control plane" if r.col == 29 else "Master", preserved=r.col != 29)
             for r in rows if r.task == "retain"]
    report = score(tables, [batch([first, second], mentions, proof)])
    for name in (FULL, BLIND, SKIP):
        result = report["test2"]["methods"][name]
        assert result["rename_recall"]["micro"] == {"hits": 1, "rows": 4, "rate": 0.25}
        assert result["rename_recall"]["file_macro"]["rate"] == pytest.approx(1/6)
        assert result["keep_accuracy"]["micro"] == {"hits": 2, "rows": 5, "rate": 0.4}
        assert result["keep_accuracy"]["file_macro"] == {"files": 2, "rate": 0.25}
        assert (result["damage"], result["review"], result["no_mention"]) == (1, 1, 1)
        assert result["applied_spelling"]["micro"] == {"hits": 4, "rows": 5, "rate": 0.8}
    assert "Spelling preserved after apply" in markdown(report)
    proof[0]["applied"] = "master"
    result = score(tables, [batch([first, second], mentions, proof)])["test2"]["methods"][FULL]
    assert result["applied_spelling"]["micro"]["hits"] == 3
    assert result["damage"] == 1
    proof[0]["original"] = "wrong parent token"
    with pytest.raises(ValueError, match="original parent token"):
        score(tables, [batch([first, second], mentions, proof)])


def test_file_macro_pools_one_path_across_revisions_and_uses_only_defined_rates():
    points = [Input(ch * 40, "content/en/doc.md", 1, "en") for ch in "ab"]
    points += [Input("c"*40, "content/en/other.md", 1, "en")]
    metric = rates(list(zip(points, (False, False, True))))
    assert metric["file_macro"] == {"files": 2, "rate": 0.5}
    assert rates([])["file_macro"] == {"files": 0, "rate": None}
    assert rates([])["micro"]["rate"] is None


def test_conflicting_position_is_not_silently_resolved():
    row = local("content/en/doc.md")
    with pytest.raises(ValueError, match="Conflicting"):
        Decisions([batch([], [mention(row, "keep"), mention(row, "rename")])], FULL)


def test_release_checks_registered_denominators():
    recall = {"micro": {"rows": 202}, "per_language": {"ko": {"rows": 76}}}
    english = {"rename_recall": {"micro": {"rows": 110}}, "keep_accuracy": {"micro": {"rows": 58}}}
    report = {"test1": {"methods": {FULL: recall}, "not_attempted": {"rows": 9}},
              "test2": {"methods": {FULL: english}}}
    check_denominators(report)
    recall["per_language"]["ko"]["rows"] -= 1
    with pytest.raises(ValueError, match="denominators"):
        check_denominators(report)
