import json
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import pytest

from eval.baselines import BLIND, SKIP
from eval.mdn import CHANGE
from eval.mdn import run as runner
from eval.mdn.baselines import Readback
from eval.mdn.predict import CACHE, HERE, PACK, Page, page_bytes, predict, read_manifest
from eval.mdn.run import KEYS, digest, freeze_map, load_tables, run
from eval.mdn.score import markdown
from eval.predict import ABLATION, FULL, ROOT
from eval.run import read_raw
from termline import api
from termline.markdown import blocks
from termline.project import Project, build

FIXTURE = HERE / "fixtures"
EN = "files/en-us/web/example/index.md"
JA = "files/ja/web/example/index.md"
RELEASE = "files/en-us/mozilla/firefox/releases/12/index.md"


def test_fixture_command_and_published_metrics():
    result = subprocess.run([sys.executable, "-m", "eval.mdn.run", "--fixture"],
                            cwd=ROOT, capture_output=True, text=True, check=True)
    assert ".cache/mdn/fixture/scores.md" in result.stdout
    out = CACHE / "fixture"
    report = json.loads((out / "scores.json").read_text())
    one = report["test1"]
    assert one["moved_or_deleted"] == {"candidate_rows": 1, "attempted_rows": 1}
    assert one["methods"][FULL]["micro"] == {"hits": 1, "rows": 3, "rate": 1/3}
    assert one["methods"][FULL]["file_macro"] == {"files": 2, "rate": .25}
    assert one["methods"][FULL]["actions"] == {"rename": 1, "review": 1, "no_mention": 1}
    assert one["methods"][ABLATION]["micro"]["hits"] == 0
    english = report["test2"]["methods"]
    assert english[FULL]["rename_recall"]["micro"]["hits"] == 4
    assert english[FULL]["keep_accuracy"]["micro"]["hits"] == 4
    assert (english[FULL]["damage"], english[FULL]["no_mention"], english[FULL]["review"]) == (0, 2, 0)
    assert english[FULL]["applied_spelling"]["micro"] == {"hits": 6, "rows": 6, "rate": 1}
    assert (english[BLIND]["damage"], english[SKIP]["damage"]) == (3, 2)
    assert report["literal_change"] == [dict(path=EN, line=19, rev="before", en_rev="before", lang="en",
                                              old_form="Feature-Policy", matches=[dict(col=39, actions=["keep"])])]
    meta = json.loads((out / "run.json").read_text())
    assert meta["mode"] == "fixture" and len(meta["pages"]) == 4
    assert all(row["build_seconds"] > 0 and row["plan_seconds"] > 0 for row in meta["pages"])
    raw = out / "predictions.jsonl.gz"
    assert meta["predictions_sha256"] == digest(raw.read_bytes())
    batches = read_raw(raw)
    assert all(set(b) == {"analysis", "label", "vocabulary", "rev", "present", "missing", "methods"}
               for b in batches)
    release, english, japanese, missing = batches
    assert release["present"] == [RELEASE]
    assert [(m["action"], m["rule"]) for m in release["methods"][FULL]["mentions"]] == [
        ("review", "builtin/historical-record"), ("keep", "builtin/markup"),
        ("keep", "builtin/history"), ("review", "builtin/weak-history")]
    assert japanese["present"] == [EN, JA]
    assert all(m["path"] == JA for m in japanese["methods"][FULL]["mentions"])
    assert missing["methods"][FULL]["mentions"] == []
    full = english["methods"][FULL]
    actions = {(m["line"], m["col"]): m["action"] for m in full["mentions"]}
    assert {p for p, action in actions.items() if action == "rename"} == {
        (2, 8), (3, 14), (17, 1), (19, 2), (34, 21), (36, 13), (39, 9), (53, 50)}
    assert all(actions[pos] == "keep" for pos in
               [(4, 19), (5, 12), (9, 5), (12, 10), (17, 51), (17, 69), (19, 39),
                (22, 5), (25, 4), (26, 17), (29, 19), (29, 43), (34, 2), (41, 23), (43, 25), (45, 25)])
    assert all(s["applied"] == s["original"] and s["preserved"] for s in full["spelling"]
               if s["original"] in {"FeaturePolicy", "document.featurePolicy", "Feature-Policy"})
    assert "No matching text" not in (out / "scores.md").read_text()

    registered = deepcopy(report)
    registered["test2"]["methods"][FULL]["damage"] = 9
    comparison = markdown(report, registered=registered, amendment=2)
    assert "After-the-fact result" in comparison.splitlines()[0] and "Amendment 2" in comparison.splitlines()[0]
    assert "| 9 → 0 |" in comparison
    for line in comparison.split("## Literal changes")[0].splitlines():
        if any(line.startswith(f"| {method} |") for method in (FULL, ABLATION, BLIND, SKIP)):
            assert all(" → " in cell for cell in line.split("|")[2:-1])


def test_same_translation_at_two_english_revisions(tmp_path):
    pages = [Page("translation", "ja", "before", en_rev, JA) for en_rev in ("before", "source")]
    batches = list(predict(pages, FIXTURE, FIXTURE / "vocab", tmp_path, fixture=True))
    def action(batch):
        return next(m["action"] for m in batch["methods"][FULL]["mentions"] if m["line"] == 10)
    assert [action(b) for b in batches] == ["review", "rename"]


def test_history_and_comments_in_mdn_fixture(tmp_path):
    pages = [Page("english", "en", "before", "before", EN), Page("translation", "ja", "before", "source", JA)]
    english, japanese = [batch["methods"][FULL]["mentions"] for batch in
                         predict(pages, FIXTURE, FIXTURE / "vocab", tmp_path, fixture=True)]
    assert [(m["line"], m["rule"], m["action"]) for m in english if m["line"] >= 48] == [
        (48, "builtin/history", "keep"), (51, "builtin/markup", "keep"),
        (53, "builtin/markup", "keep"), (53, "builtin/fallback", "rename")]
    assert [(m["line"], m["rule"]) for m in japanese if m["line"] >= 14] == [
        (14, "builtin/translated-history"), (16, "builtin/unconfirmed")]


def test_pack_can_extend_history_in_its_own_language(tmp_path):
    project = Project(PACK, store=tmp_path / "history.rl")
    project.root, project.vocab = tmp_path, FIXTURE / "vocab"
    project.config["history"] = {"cues": {"en": ["gave way to"]}}
    project.config["corpus"][0].update(root="docs", include=["**/index.md"], langs={"en/": "en", "ja/": "ja"})
    body = "Feature Policy gave way to Permissions Policy. Enable Feature Policy."
    for lang, text in (("en", body), ("ja", "機能ポリシーを使用します。")):
        page = tmp_path / "docs" / lang / "test/index.md"
        page.parent.mkdir(parents=True)
        page.write_text(text)
    build(project)
    assert [m["action"] for m in api.plan(project.store, CHANGE, "en")["mentions"]] == ["keep", "review"]
    translated, = api.plan(project.store, CHANGE, "ja")["mentions"]
    assert translated["rule"] == "builtin/translated-history"
    draft = api.check(project.store, body, "en")["findings"]
    assert [f["start"] for f in draft if f["kind"] == "deprecated"] == [body.rindex("Feature Policy")]
    edited = body.replace("Feature Policy", "Permissions Policy", 1)
    assert [f["kind"] for f in api.check(project.store, edited, "en", before=body)["findings"]
            if f["kind"] == "kept_spelling"] == ["kept_spelling"]
    mixed = "権限ポリシーは以前は Feature Policy と呼ばれていました。"
    assert not [f for f in api.check(project.store, mixed, "ja")["findings"] if f["kind"] == "deprecated"]


def test_release_index_uses_ordinary_prose_rules(tmp_path):
    guide = "files/en-us/mozilla/firefox/releases/index.md"
    dest = tmp_path / "content/before" / guide
    dest.parent.mkdir(parents=True)
    shutil.copyfile(FIXTURE / "content/before" / RELEASE, dest)
    page = Page("english", "en", "before", "before", guide)
    batch, = predict([page], tmp_path, FIXTURE / "vocab", tmp_path / "cache", fixture=True)
    assert [m["action"] for m in batch["methods"][FULL]["mentions"]] == ["rename", "keep", "keep", "review"]


@pytest.mark.parametrize("opener", [
    "**Note:**", "**Warning:**", "**Callout:**", "[!NOTE]", "[!WARNING]", "[!CALLOUT]",
    "**メモ:**", "**警告：**", "**备注**：", "**備註：**", "**참고 :**", "**주의**:",
    "**경고**", "**Attention\u00a0:**", "**Avertissement :**", "**Observação:**", "**Примечание**:",
])
def test_mdn_openers(opener):
    markup = Project(PACK).config["markdown"]
    block, = blocks("page.md", f"  > {opener}\n  > Body.", markup)
    assert block.kind == "paragraph" and block.prose_text().strip() == "Body."


@pytest.mark.parametrize("line", ["> [!TIP]", "> [!NOTE] was printed.", "> **Note taking:**",
                                  "> The author wrote **Note:**", "> **An ordinary title**"])
def test_other_openers_remain_quotations(line):
    block, = blocks("page.md", line, Project(PACK).config["markdown"])
    assert block.kind == "quote"


def test_callout_source_evidence_gap_and_draft_guard(tmp_path):
    project = Project(PACK, store=tmp_path / "review.rl")
    project.root, project.vocab = tmp_path, FIXTURE / "vocab"
    corpus = project.config["corpus"][0]
    corpus.update(root="docs", include=["**/index.md"], langs={"en/": "en", "ja/": "ja"})
    docs = tmp_path / "docs"
    source = '> [!NOTE]\r\n>\r\n> Use Permissions\r\n> Policy here.\r\n'
    for slug, en, ja in [
        ("paired", source, "> **メモ:** 機能ポリシーです。"),
        ("gap", source, "> [!NOTE]\n> 別の用語です。"),
        ("quote", "> The standard specifies Permissions Policy.", "> 別の用語です。"),
        ("edit", '> [!NOTE]\r\n> You can enable Feature\r\n> Policy.\r\n>\r\n'
                 '> `Feature Policy` and “Feature Policy” stay.\r\n>\r\n'
                 '> ```text\r\n> Feature Policy\r\n> ```\r\n', None),
    ]:
        for lang, body in (("en", en), ("ja", ja)):
            if body is not None:
                path = docs / lang / slug / "index.md"
                path.parent.mkdir(parents=True)
                path.write_bytes(body.encode())
    build(project)
    jp, = api.plan(project.store, CHANGE, "ja")["mentions"]
    assert jp["action"] == "rename" and jp["replacement"] == "権限ポリシー"
    group, = api.gaps(project.store, CHANGE, "ja")["groups"]
    gap, = group["passages"]
    assert gap["path"] == "ja/gap/index.md"
    assert gap["marked_source"] == source.rstrip().replace("Permissions\r\n> Policy", "[Permissions\r\n> Policy]")
    path = docs / "en/edit/index.md"
    original = path.read_bytes().decode()
    expected = original.replace("Feature\r\n> Policy", "Permissions Policy")
    api.apply(project.store, CHANGE, docs, "en", write=True)
    assert path.read_bytes().decode() == expected
    assert not api.check(project.store, expected, "en", before=original)["findings"]
    changed = expected.replace("Feature Policy", "Permissions Policy")
    findings = api.check(project.store, changed, "en", before=expected)["findings"]
    assert [f["kind"] for f in findings] == ["kept_spelling"] * 3


def test_missing_translation_does_not_borrow_present_source(tmp_path):
    repos = tmp_path / "fixtures"
    shutil.copytree(FIXTURE / "content", repos / "content")
    p = Page("translation", "ja", "before", "source", JA)
    b, = predict([p], repos, FIXTURE / "vocab", tmp_path / "cache", fixture=True)
    assert b["present"] == [EN] and b["missing"] == [JA]
    assert all(not method["mentions"] for method in b["methods"].values())


def test_pack_normal_entry_points(tmp_path):
    pack = tmp_path / "packs/mdn"
    pack.mkdir(parents=True)
    shutil.copyfile(PACK / "termline.toml", pack / "termline.toml")
    project = Project(pack)
    shutil.copytree(FIXTURE / "vocab", project.vocab)
    # Exercise an explicitly registered old API spelling as well as prose.
    with (project.vocab / "terms.csv").open("a", encoding="utf8") as f:
        f.write("policy,en,FeaturePolicy,deprecated,,example\n")
    root = tmp_path / "data/raw/mdn"
    for repo, rev in (("content", "source"), ("translated-content", "before")):
        shutil.copytree(FIXTURE / repo / rev, root / repo)
    path = "content/files/en-us/web/literals/index.md"
    body = ('---\ntitle: "Feature Policy"\nshort-title: >\n  Feature Policy\n'
            'extra:\n  title: Feature Policy\n---\n\n'
            'FeaturePolicy and document.featurePolicy use Feature-Policy.\n\n'
            'See {{Glossary("}}",\n\n"Feature Policy")}} or Feature Policy.\n\n'
            '[Feature Policy](</an example/Feature Policy>)\n\n'
            'Here is `inline\nFeature Policy` code.\n\n'
            '```http\n# Feature Policy\n```\n')
    dest = root / path
    dest.parent.mkdir(parents=True)
    dest.write_bytes(body.encode())
    build(project)
    actions = [(m["line"], m["action"]) for m in api.plan(project.store, CHANGE)["mentions"] if m["path"] == path]
    assert [line for line, action in actions if action == "rename"] == [2, 4, 13, 15]
    assert all(a == "keep" for line, a in actions if line in (6, 9, 18, 21))
    applied = api.apply(project.store, CHANGE, root, lang="en", write=False)["patches"]
    assert any(p["path"] == path and '+title: "Permissions Policy"' in p["diff"] for p in applied)
    plan = api.plan(project.store, CHANGE, "ja")["mentions"]
    assert any(m["path"] == "translated-content/" + JA and m["line"] == 10 and m["action"] == "rename" for m in plan)
    findings = api.check(project.store, body, "en", path)["findings"]
    assert [body.count("\n", 0, f["start"]) + 1 for f in findings if f["kind"] == "deprecated"] == [2, 4, 13, 15]
    guard = api.check(project.store, body.replace("document.featurePolicy", "document.permissionsPolicy"),
                      "en", path, before=body)
    assert any(f["kind"] == "kept_spelling" for f in guard["findings"])


def test_gate_precedes_file_access(monkeypatch):
    monkeypatch.delenv("TERMLINE_SCORED_RUN", raising=False)
    monkeypatch.setattr(Path, "read_bytes", Mock(side_effect=AssertionError("unexpected read")))
    with pytest.raises(SystemExit, match="TERMLINE_SCORED_RUN"):
        run()
    with pytest.raises(SystemExit, match="TERMLINE_SCORED_RUN"):
        runner.scored_output("callouts")


def test_output_preflight(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "HERE", tmp_path)
    monkeypatch.setattr(runner, "require_release", lambda: None)
    git = Mock(return_value="")
    monkeypatch.setattr(runner, "git", git)
    for name in ("", "../results", "..", "a/b", str(tmp_path)):
        with pytest.raises(SystemExit, match="single folder"):
            runner.scored_output(name)
    output = runner.scored_output("callouts")
    assert output == tmp_path / "posthoc/callouts" and not output.exists()
    assert "termline" in git.call_args.args and "packs/mdn/termline.toml" in git.call_args.args
    git.return_value = " M termline/markdown.py"
    with pytest.raises(SystemExit, match="Commit"):
        runner.scored_output("callouts")
    git.return_value = ""
    results = tmp_path / "results"
    results.mkdir()
    output.parent.symlink_to(results, target_is_directory=True)
    with pytest.raises(SystemExit, match="symbolic link"):
        runner.scored_output("callouts")
    output.parent.unlink()
    output.mkdir(parents=True)
    with pytest.raises(SystemExit, match="already exists"):
        runner.scored_output("callouts")
    assert list(results.iterdir()) == []


def test_registered_comparison_requires_identical_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "HERE", tmp_path)
    results = tmp_path / "results"
    results.mkdir()
    _, keys = load_tables(FIXTURE / "key")
    inputs = runner.input_hashes(FIXTURE / "revisions.csv", FIXTURE / "vocab", keys)
    (results / "run.json").write_text(json.dumps(inputs))
    (results / "scores.json").write_text('{"fixture": true}')
    assert runner.registered_scores(inputs) == {"fixture": True}
    for field in inputs:
        with pytest.raises(ValueError, match=field):
            runner.registered_scores({**inputs, field: None})


@pytest.mark.parametrize(("name", "amendment"), [("history", None), (None, 2), ("history", 0), ("history", -1)])
def test_amendment_arguments_checked_before_io(monkeypatch, name, amendment):
    monkeypatch.setattr(runner, "scored_output", Mock(side_effect=AssertionError("unexpected scored preflight")))
    with pytest.raises(SystemExit, match="together|positive"):
        run(after_the_fact=name, amendment=amendment)


def test_freeze_and_changed_bytes(tmp_path):
    path = tmp_path / "freeze.json"
    with pytest.raises(ValueError, match="Missing registration"):
        freeze_map(path)
    key = tmp_path / "key"
    shutil.copytree(FIXTURE / "key", key)
    names = [name for name, _ in KEYS.values()]
    hashes = {name: digest((key / name).read_bytes()) for name in names}
    path.write_text(json.dumps({"data/checks/mdn/" + k: v for k, v in hashes.items()}))
    assert load_tables(key, freeze_map(path))[1] == hashes
    for name in names:
        data = (key / name).read_bytes()
        (key / name).write_bytes(data + b"\n")
        with pytest.raises(ValueError, match="SHA-256 mismatch"):
            load_tables(key, hashes)
        (key / name).write_bytes(data)
    path.write_text(json.dumps({names[0]: hashes[names[0]]}))
    with pytest.raises(ValueError, match="all three"):
        freeze_map(path)


def test_git_reader_uses_only_pinned_local_objects(monkeypatch):
    oid = b"1" * 40
    mock = Mock(side_effect=[b"100644 blob " + oid + b"\t" + EN.encode() + b"\0", b"page"])
    monkeypatch.setattr(subprocess, "check_output", mock)
    repo = Path("English")
    rev = "a" * 40
    assert page_bytes(repo, rev, EN) == b"page"
    git = ["git", "--no-lazy-fetch", "--literal-pathspecs", "-C", repo]
    assert [call.args[0] for call in mock.call_args_list] == [
        [*git, "ls-tree", "-z", rev, "--", EN], [*git, "cat-file", "blob", oid]]
    mock.side_effect = subprocess.CalledProcessError(1, "git")
    with pytest.raises(subprocess.CalledProcessError):
        page_bytes(repo, rev, EN)


@pytest.mark.parametrize("bad", ["files/ja/../index.md", "files/fr/web/example/index.md",
                                  "files/ja/./web/index.md", "files/ja/web/.env/index.md"])
def test_manifest_rejects_invalid_paths(tmp_path, bad):
    path = tmp_path / "manifest.csv"
    path.write_text(f"kind,lang,rev,en_rev,path\ntranslation,ja,{'a'*40},{'b'*40},{bad}\n")
    with pytest.raises(ValueError, match="path"):
        read_manifest(path)


def test_spelling_readback_honors_actual_characters_and_token_boundaries():
    text = "Feature Policy _FeaturePolicy"
    mentions = [dict(action="rename", line=1, col=1, surface="Feature Policy", replacement="Permissions Policy")]
    readback = Readback(EN, text, "Permissions Policy _FeaturePolicy", mentions)
    assert readback.proof(1, 17, "FeaturePolicy")["preserved"]
    readback = Readback(EN, text, "Permissions Policy _FeaturePolicyX", mentions)
    assert not readback.proof(1, 17, "FeaturePolicy")["preserved"]
    with pytest.raises(ValueError, match="original parent token"):
        readback.proof(1, 16, "FeaturePolicy")
