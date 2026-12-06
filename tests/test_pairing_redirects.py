from pathlib import Path

import pytest

from termline import api
from termline.graph import connect
from termline.pairing import moved_source, parse_redirects
from termline.project import Project, build


def redirect(old, new):
    return f"/en-US/docs/{old}\t/en-US/docs/{new}\n"


@pytest.mark.parametrize(("moves", "option", "expected"), [
    (redirect("Before", "After"), True, "rename"),
    (redirect("Before", "Middle") + redirect("Middle", "After"), True, "rename"),
    (redirect("Before", "Gone"), True, "review"),
    (redirect("Before", "Middle") + redirect("Middle", "Before"), True, "review"),
    (redirect("Before", "After"), False, "review"),
    (redirect("Before", "After#part"), True, "review"),
    (redirect("Before", "After") + redirect("Before", "Other"), True, "review"),
])
def test_scan_through_moves(tmp_path, moves, option, expected):
    project = Project(Path(__file__).resolve().parents[1] / "examples/quickstart", store=tmp_path / "test.rl")
    project.root = tmp_path
    corpus = project.config["corpus"][0]
    corpus.update(root=".", include=["**/index.md"], langs={"en-us/": "en", "ja/": "ja"})
    if option:
        corpus["pairing"]["redirects"] = ["_redirects.txt"]
    for path, body in {
        "en-us/after/index.md": "Use an evaluation batch.",
        "en-us/_redirects.txt": moves,
        "ja/before/index.md": "テストバッチを使う。",
        "ja/after/index.md": "テストバッチを使う。",
    }.items():
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(body)
    build(project)
    mentions = api.plan(project.store, "name-the-batch", lang="ja")["mentions"]
    assert {m["path"]: m["action"] for m in mentions} == {
        "ja/before/index.md": expected, "ja/after/index.md": "rename"}
    with connect(project.store) as db:
        assert {r["p"] for r in db.execute("MATCH (d:Document) RETURN d.path AS p")} == {
            "ja/before/index.md", "ja/after/index.md", "en-us/after/index.md"}


def test_locale_redirect_then_english_move_and_nonlocal_targets():
    tables = [("fr", "/fr/docs/Local\t/fr/docs/Middle"),
              ("en-us", redirect("Middle", "Web/::name"))]
    links = parse_redirects(tables)
    exists = {"web/_doublecolon_name/index.md"}.__contains__
    assert moved_source("local/index.md", "fr", "en-us", links, exists) == "web/_doublecolon_name/index.md"
    for target in ["https://example.org", "/de/docs/Web/::name", "/fr/docs/%2e%2e/hidden"]:
        links = parse_redirects([("fr", f"/fr/docs/Local\t{target}")])
        assert moved_source("local/index.md", "fr", "en-us", links, lambda _: True) is None


def test_relative_paths_work_for_other_corpora():
    links = parse_redirects([("en", "old/Fruit.md new/Fruit.md")])
    assert moved_source("old/Fruit.md", "de", "en", links, {"new/Fruit.md"}.__contains__) == "new/Fruit.md"
