import json

import pytest

from termline import api
from termline.cli import main
from termline.graph import connect
from termline.project import build


def test_gap_question_and_legacy_link(project, capsys):
    # No local Japanese batch spelling, even when the English spelling appears.
    sources = ["The eval batch is ready.", "Keep the test batch.", "Use the evaluation batch.",
               "Prepare the reference answer.", "Check the truth blob."]
    targets = ["eval batch を確認する。", "テストバッチを確認する。", "評価バッチを用意する。",
               "答えを読む。", "答えを記録する。"]
    for i, (source, target) in enumerate(zip(sources, targets)):
        for lang, body in (("en", source), ("ja", target)):
            (project.root / f"docs/{lang}/pair{i}.md").write_text(body)
    (project.root / "docs/ja/unpaired.md").write_text("別の名前")
    build(project)
    groups = api.gaps(project.store, lang="ja")["groups"]
    def matches(cid):
        return [p for g in groups if g["concept_id"] == cid for p in g["passages"] if "pair" in p["path"]]
    example, = matches("batch")
    assert example["path"] == "ja/pair0.md" and example["line"] == 1
    assert example["source_spans"] == [[4, 14]] and example["consistent"]
    assert len(matches("reference")) == 2  # preferred and forbidden sources
    assert all("unpaired" not in p["path"] for g in groups for p in g["passages"])
    full = api.gaps(project.store, "name-the-batch", "ja")["groups"]
    limited = api.gaps(project.store, "name-the-batch", "ja", limit=1)["groups"]
    assert len(full) == 1 and full[0]["concept_id"] == "batch"
    assert limited[0]["count"] == full[0]["count"] and len(limited[0]["passages"]) == 1
    with connect(project.store, False) as db:
        db.execute("UPDATE translation_links SET consistent = NULL, check_detail = NULL WHERE passage_id = ?",
                   (example["id"],))
    args = ["gaps", "--project", str(project.root), "--change", "name-the-batch", "--lang", "ja"]
    assert main(args) == 0
    out = capsys.readouterr().out
    assert "not recorded" in out and "The [eval batch] is ready." in out
    assert main(args + ["--json"]) == 0
    assert json.loads(capsys.readouterr().out) == api.gaps(project.store, "name-the-batch", "ja")
    with pytest.raises(ValueError, match="No such change"):
        api.gaps(project.store, "unknown")


def test_contradicted_positional_gap_is_reported(project):
    (project.root / "docs/en/pair.md").write_text("Inspect the evaluation batch.\n\nRead the scoring guide.")
    (project.root / "docs/ja/pair.md").write_text("採点ガイドを先に読む。\n\n試験組を確認する。")
    build(project)
    g, = api.gaps(project.store, "name-the-batch", "ja")["groups"]
    p, = [p for p in g["passages"] if p["path"] == "ja/pair.md"]
    assert p["consistent"] is False and p["method"] == "block order"
    assert "concepts" in p["check"] and p["source_text"] == "Inspect the evaluation batch."


def test_prose_positions_on_both_sides(project):
    pairs = {
        "url": ("See https://example.org/test-batch.", "https://example.org/test-batch を開く。"),
        "inline": ("Keep `test batch`.", "そのまま使う。"),
        "target": ("Read [the guide](../test-batch).", "資料を読む。"),
        "fence": ("```text\ntest batch\n```", "```text\n試験組\n```"),
        "flag": ("Pass --test-batch.", "そのまま使う。"),
        "identifier": ("Use runner-test-batch-v1.", "そのまま使う。"),
        "project-keep": ("Read the test batch archive.", "資料を読む。"),
        "mixed": ("See https://example.org/test-batch, use `test batch`, and read [more](../test-batch).\n"
                  "Prepare the evaluation batch.", "保存名は `評価バッチ` です。"),
        "local-prose": ("Prepare the evaluation batch.", "保存名は `評価バッチ` です。評価バッチを用意する。"),
        "link-label": ("Read about the [evaluation batch](../test-batch).", "資料を読む。"),
    }
    for name, (source, local) in pairs.items():
        for lang, body in (("en", source), ("ja", local)):
            (project.root / f"docs/{lang}/span-{name}.md").write_text(body)
    build(project)

    group, = api.gaps(project.store, "name-the-batch", "ja")["groups"]
    found = {p["path"]: p for p in group["passages"] if "/span-" in p["path"]}
    assert set(found) == {"ja/span-mixed.md", "ja/span-link-label.md"}
    source, _ = pairs["mixed"]
    mixed = found["ja/span-mixed.md"]
    assert mixed["marked_source"] == source.replace("evaluation batch", "[evaluation batch]")
    start = source.index("evaluation batch")
    assert mixed["source_spans"] == [[start, start + len("evaluation batch")]]
    assert api.gaps(project.store, "name-the-batch", "ja", limit=0)["groups"] == [dict(group, passages=[])]
