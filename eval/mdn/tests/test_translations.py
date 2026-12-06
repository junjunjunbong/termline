import json
import subprocess
import sys

import pytest

from eval.mdn import translations as runner
from eval.mdn.predict import CACHE, list_objects, read_manifest
from eval.predict import ABLATION, FULL, ROOT
from eval.run import read_raw


def test_fixture_command_and_simulation():
    subprocess.run([sys.executable, "-m", "eval.mdn.translations", "--fixture"], cwd=ROOT, check=True)
    folder = CACHE / "translations-fixture"
    report = json.loads((folder / "scores.json").read_text())
    stages = report["stages"]
    assert stages["With pairing"][FULL]["actions"] == {"no mention": 5}
    assert stages["Old spelling approvals"][FULL]["actions"] == {"review": 4, "keep": 1}
    assert stages["Successor approvals"][FULL]["actions"] == {"rename": 3, "review": 1, "keep": 1}
    assert stages["Successor approvals"][ABLATION]["micro"]["hits"] == 0
    assert stages["Successor approvals"][FULL]["visible"] == 4
    approved, = report["old_approvals"]
    assert (approved["spelling"], approved["rows"]) == ("ancien nom", [1])
    assert [bool(r["passages"]) for r in report["rows"]] == [True, True, True, False, False]
    assert [r["successor_match"] for r in report["rows"]] == ["yes", "yes", "no", "no", "no"]
    meta = json.loads((folder / "run.json").read_text())
    assert meta["mode"] == "fixture" and meta["amendment"] == 4
    for name, hash_value in meta["predictions_sha256"].items():
        assert runner.digest((folder / name).read_bytes()) == hash_value
    pairs = read_raw(folder / "predictions-pairing.jsonl.gz")
    moved, = (b for b in pairs if "old-workshop" in b["path"])
    assert moved["english_path"] == "files/en-us/web/workshop/index.md"
    s, = moved["finder"]["suggestions"]
    assert s["spelling"] == "nom choisi" and s["line"] == 5
    assert all(m["path"] == moved["path"] for m in moved["methods"][FULL]["mentions"])
    assert "Amendment 4" in (folder / "scores.md").read_text().splitlines()[0]


def test_objects_include_every_blob_read_without_needing_target_blobs(tmp_path, monkeypatch):
    from eval.mdn import predict
    pages = read_manifest(runner.FIXTURE / "revisions.csv", fixture=True)
    objects, missing = list_objects(pages, runner.FIXTURE, fixture=True)
    assert not missing
    for name in [("content", "source", "files/en-us/_redirects.txt"),
                 ("translated-content", "before", "files/fr/_redirects.txt"),
                 ("content", "source", "files/en-us/web/workshop/index.md")]:
        assert name in objects
    calls = []
    original = predict.page_bytes

    def record(repo, rev, path, **kw):
        calls.append((repo.name, rev, path))
        return original(repo, rev, path, **kw)

    monkeypatch.setattr(predict, "page_bytes", record)
    list(predict.predict(pages, runner.FIXTURE, runner.FIXTURE / "vocab", tmp_path,
                         fixture=True, follow_moves=True))
    assert {c for c in calls if runner.FIXTURE.joinpath(*c).is_file()} == set(objects)
    # The tree can list a promised target whose file contents are unavailable.
    monkeypatch.setattr(predict, "blob_id", lambda repo, rev, path:
                        "oid" if (runner.FIXTURE / repo.name / rev / path).is_file() else None)
    def only_tables(repo, rev, path, **kw):
        assert path.endswith("_redirects.txt")
        return original(runner.FIXTURE / repo.name, rev, path, fixture=True)
    monkeypatch.setattr(predict, "page_bytes", only_tables)
    assert list_objects(pages, tmp_path) == (objects, [])


def test_no_key_access_without_release(monkeypatch):
    monkeypatch.delenv("TERMLINE_SCORED_RUN", raising=False)
    monkeypatch.setattr(runner, "load_tables", lambda *_: pytest.fail("unexpected key read"))
    with pytest.raises(SystemExit, match="TERMLINE_SCORED_RUN"):
        runner.run()


def test_names_do_not_travel_between_revision_pairs():
    from eval.mdn.predict import Page
    def page(rev, en_rev, n):
        return Page("translation", "fr", rev, en_rev, f"files/fr/{n}/index.md")
    pages = [page("a", "b", 1), page("a", "b", 2), page("a", "c", 3), page("d", "b", 4)]
    plans = {p: {"finder": {"suggestions": []}} for p in pages}
    plans[pages[0]]["finder"]["suggestions"] = [{"concept_id": "policy", "spelling": "forme"}]
    assert runner.choices(plans, []) == dict.fromkeys(pages[:2], "forme")
    plans[pages[1]]["finder"]["suggestions"] = [{"concept_id": "policy", "spelling": "variante"}]
    assert runner.choices(plans, []) == {}


def test_pinned_redirect_tables_are_not_interchangeable():
    from dataclasses import replace
    from eval.mdn.predict import PACK, corpus_for, source_for
    from termline.project import Project
    base = runner.FIXTURE
    page, = (p for p in read_manifest(base / "revisions.csv", fixture=True) if "old-workshop" in p.path)
    def resolve(p):
        corpus = corpus_for(p, Project(PACK).config["corpus"][0])
        path, _ = source_for(p, corpus, lambda path: (base / "content" / p.en_rev / path).is_file(),
                             lambda repo, rev, path: runner.page_bytes(base / repo, rev, path, fixture=True))
        return path
    assert resolve(page) == "files/en-us/web/workshop/index.md"
    assert resolve(replace(page, en_rev="before")) == page.english_path
    assert resolve(replace(page, rev="source")) == page.english_path


def test_only_prose_glosses_supply_a_successor(tmp_path):
    from eval.mdn.predict import PACK
    from termline import api
    from termline.project import Project, build
    from eval.mdn import CHANGE
    from eval.predict import product_vocab

    project = Project(PACK, store=tmp_path / "terms.rl")
    project.root = tmp_path
    project.vocab = product_vocab(runner.FIXTURE / "vocab", tmp_path)
    corpus = project.config["corpus"][0]
    corpus.update(root="docs", include=["**/*.md"], langs={"fr/": "fr"})
    directory = tmp_path / "docs/fr"
    directory.mkdir(parents=True)
    (directory / "guide.md").write_text(
        "# nom local (Permissions Policy)\n\n**autre nom** (Permissions Policy)\n\n"
        "`Permissions Policy (code)`\n\n<!-- Permissions Policy (commentaire) -->\n\n"
        "> Permissions Policy (citation)\n\nPermissions Policy is available here.")
    build(project)
    output = api.gaps(project.store, CHANGE, "fr", suggest=True)
    assert {(r["spelling"], r["line"]) for r in output["suggestions"]} == {("nom local", 1), ("autre nom", 3)}
