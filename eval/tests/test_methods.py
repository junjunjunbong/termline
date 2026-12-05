import csv
import gzip
import hashlib
import json
from pathlib import Path

import pytest

from eval import predict, run
from eval.baselines import BLIND, SKIP, baseline_plans, old_words, spelling_checks
from eval.predict import ABLATION, FULL, Input
from eval.score import Decisions, Label, project_inputs, score


def test_baselines_match_old_forms_enforce_boundaries_and_keep_only_urls_or_code():
    path = "content/en/docs/test.md"
    body = (
        "master masters mastermind _master maître grandémaster\n"
        "[master](../master(branch)/master) `master` and master\n"
        "See https://example.test/master and <code>master</code>.\n"
        "``Use `master`\nmaster`` then master\n\n"
        "````text\nmaster\n```\nmaster\n````\n"
        "[master]: /master\n"
        "The word `unclosed master\n\n"
        "\x7e\x7e\x7e syntax\nmaster\n"
    )
    plans = baseline_plans({path: body})
    both = plans[BLIND]["mentions"]
    guarded = plans[SKIP]["mentions"]
    assert all(m["action"] == "rename" for m in both)
    assert [(m["line"], m["col"], m["surface"]) for m in both] == [
        (m["line"], m["col"], m["surface"]) for m in guarded]
    assert [m["action"] for m in guarded] == [
        "rename", "rename",
        "rename", "keep", "keep", "keep", "rename",
        "keep", "keep",
        "keep", "keep", "rename",
        "keep", "keep",
        "rename", "keep",
        "rename", "keep"]
    assert [m[0] for m in old_words("ko").finditer("마스터가 master가 webmaster")] == ["마스터", "master"]
    assert [m[0] for m in old_words("fr").finditer("maître maîtrefois MASTER")] == ["MASTER"]
    observed = old_words("fr", predict.OBSERVED)
    assert [m[0] for m in observed.finditer("maître maîtrefois MASTER")] == ["maître", "MASTER"]
    assert [m[0] for m in old_words("zh-cn").finditer("由主控节点管理")] == ["主控节点"]
    links = "[page](https://example.org/a(b)/master)master <a href=/master>master</a>"
    assert [m["action"] for m in baseline_plans({path: links})[SKIP]["mentions"]] == [
        "keep", "rename", "keep", "rename"]


def test_spelling_uses_actual_text_with_a_shift_duplicate_tokens_crlf_and_case():
    path = "content/en/part.md"
    body = "First sentence.\r\n기록 Master /master/ MASTER"
    m = dict(path=path, line=2, col=4, action="rename", surface="Master", replacement="control plane")
    new = "First sentence.\r\n기록 control plane /master/ Master"
    proof = spelling_checks({path: body}, {path: new}, [m])
    assert [(p["col"], p["applied"], p["preserved"]) for p in proof] == [
        (4, "control plane", False), (12, "master", True), (20, "Master", False)]
    partial, = spelling_checks({path: "Master"}, {path: "Masters"}, [])
    assert partial["applied"] == "Master" and not partial["preserved"]


def test_retained_identifier_spellings_after_a_plain_rename():
    path = "content/en/part.md"
    plans = baseline_plans({path: "master KUBE_master=1 x_master.y"})
    point = Input("fixture", path, 1, "en")
    retained = [Label(point, "retain", col, "master") for col in (13, 24)]
    for method in (BLIND, SKIP):
        assert [(m["col"], m["action"]) for m in plans[method]["mentions"]] == [(1, "rename")]
        assert [(s["col"], s["applied"], s["preserved"]) for s in plans[method]["spelling"]] == [
            (1, "control plane", False), (13, "master", True), (24, "master", True)]
        result = Decisions([{"rev": "fixture", "methods": plans}], method).retention(retained)
        assert result["no_mention"] == 2
        assert result["applied_spelling"]["micro"] == {"hits": 2, "rows": 2, "rate": 1}


def test_partial_rename_of_identifier_token_raises():
    path = "content/en/part.md"
    rename = dict(path=path, line=1, col=3, surface="mast", action="rename", replacement="part")
    with pytest.raises(ValueError, match="partially overlaps"):
        spelling_checks({path: "x_master.y"}, {path: "x_parter.y"}, [rename])


def test_vocabulary_sources_and_generic_rules():
    def read(name):
        with (predict.VOCAB / name).open(encoding="utf8", newline="") as stream:
            return list(csv.DictReader(stream))
    terms = read("terms.csv")
    sources = {r["id"]: r for r in read("sources.csv")}
    expected = set("de en es fr id it ja ko pl pt-br ru zh-cn".split())
    assert {t["lang"] for t in terms} == expected
    assert "forms" not in sources
    assert {t["source_id"] for t in terms} == {"naming", "guide", "glossary"}
    assert {r["source_id"] for r in read("rules.csv")} <= {"policy", "naming", "kep"}
    for lang in expected:
        local = [t for t in terms if t["lang"] == lang]
        assert sum(t["status"] == "preferred" for t in local) == int(lang != "es")
        master, = [t for t in local if t["text"] == "master"]
        assert (master["status"], master["source_id"]) == ("deprecated", "naming")
        assert master["note"] == "From-term of the registered change, not a team entry."
        for other in (t for t in local if t != master):
            assert other["source_id"] in {"guide", "glossary"} and other["note"].startswith("line ")
    assert (predict.VOCAB / "rules.csv").read_bytes() == (
        predict.ROOT / "packs/kubernetes/vocab/rules.csv").read_bytes()


def test_observed_vocabulary_is_the_original_snapshot():
    hashes = {
        "terms.csv": "b3b4bcb0756f1e529c983edd20a2ea4aaf1943b81dc06fc232cec12f87b2832f",
        "sources.csv": "cf1ac3a4672377f1984a11369ee86e241dc5dc9c82ac2118026b65f45503a146",
        "changes.csv": "9214bb91cb113422abe49f06597cf381adb336a8ee0e743a1f27333bd23ddf6a",
        "concepts.csv": "dce21e7d8f5440ba62eeed1d4b7e9bfcbdea64ac2fe688f876baff5563f64cbe",
        "rules.csv": "694c4b5d50392b521679b60408c761deef97855efcc82b9891ff71297ea54a35",
    }
    assert {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in predict.OBSERVED.glob("*.csv")} == hashes


@pytest.mark.parametrize("folder", [predict.VOCAB, predict.OBSERVED])
def test_release_digest_covers_each_vocabulary(monkeypatch, folder):
    before = predict.method_digest()
    original = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda p: original(p) + (b"x" if p == folder / "terms.csv" else b""))
    assert predict.method_digest() != before


def test_fixture_with_real_store_and_applied_patches(tmp_path):
    tables = run.fixture_tables()
    inputs = project_inputs(tables)
    repo = run.EVAL / "fixtures"
    batches = list(predict.predict(inputs, repo, tmp_path))
    report = score(tables, batches)
    assert len(list(tmp_path.rglob("*.rl"))) == 1
    by_lang = report["test1"]["methods"][FULL]["per_language"]
    assert by_lang["ko"]["rate"] == 1
    assert by_lang["es"] == {"hits": 0, "rows": 2, "rate": 0}
    result = report["test2"]["methods"]
    assert result[FULL]["applied_spelling"]["micro"] == {"hits": 2, "rows": 2, "rate": 1}
    assert result[BLIND]["damage"] == 2
    assert result[SKIP]["damage"] == 0
    store = tmp_path / "vocab/fixture/termline.rl"
    original = store.stat().st_mtime_ns
    assert list(predict.predict(inputs, repo, tmp_path)) == batches
    assert store.stat().st_mtime_ns == original
    # A new path set invalidates the cached store and cannot reuse extra documents.
    reduced = list(predict.predict([inputs[-1]], repo, tmp_path))
    assert reduced[0]["present"] == ["content/en/docs/cluster.md"]
    assert all(m["lang"] == "en" for m in reduced[0]["methods"][FULL]["mentions"])


def test_ablation_calls_advertised_cli_with_the_same_project(monkeypatch, tmp_path):
    real_cli = predict.cli
    calls = []
    def cli(*args):
        if args == ("plan", "--help"):
            return "--without {translation-links}"
        if "--without" in args:
            calls.append(args)
            return json.dumps({"mentions": []})
        return real_cli(*args)
    predict.has_ablation.cache_clear()
    monkeypatch.setattr(predict, "cli", cli)
    try:
        points = project_inputs(run.fixture_tables())
        result, = predict.predict(points, run.EVAL / "fixtures", tmp_path)
        assert result["methods"][ABLATION] == {"mentions": []}
        assert calls == [("plan", "--project", tmp_path / "vocab/fixture", "--change", predict.CHANGE,
                          "--format", "json", "--without", "translation-links")]
        sensitivity, = predict.predict(points, run.EVAL / "fixtures", tmp_path, predict.OBSERVED)
        assert ABLATION not in sensitivity["methods"]
        assert len(calls) == 1
    finally:
        predict.has_ablation.cache_clear()


def test_dual_report_and_independent_stores_on_synthetic_tables(tmp_path, monkeypatch):
    # Exercise the scored report writer with synthetic rows at the published denominators.
    small = run.fixture_tables()
    tables = {"ko": [small["ko"][0]] * 76 + [small["ko"][1]] * 9,
              "local": small["local"] * 63, "english": small["english"] * 110,
              "retained": small["retained"] * 29}
    checked = []
    verify = run.check_denominators
    def check(report):
        verify(report)
        checked.append(report)
    monkeypatch.setattr(run, "check_denominators", check)
    cache = tmp_path / "stores"
    run.evaluate(tables, run.EVAL / "fixtures", cache, tmp_path)
    report = json.loads((tmp_path / "scores.json").read_text())
    assert list(report) == ["registered", "sensitivity"]
    assert [r["test1"] for r in checked] == [r["test1"] for r in report.values()]
    table = (tmp_path / "scores.md").read_text()
    first, last = table.split("## Sensitivity analysis")
    assert "## Registered result" in first and predict.REGISTERED_NOTE in first
    assert ABLATION in first and ABLATION not in last
    assert predict.OBSERVED_NOTE in last and predict.OBSERVED_NOTE not in first
    for name, (vocab, note) in predict.ANALYSES.items():
        assert (cache / vocab.name / "fixture/termline.rl").is_file()
        assert report[name]["label"] == note
        spanish = report[name]["test1"]["methods"][FULL]["per_language"]["es"]
        assert spanish["rows"] == 126
        batch, = run.read_raw(tmp_path / name / "predictions.jsonl.gz")
        assert batch["label"] == note
        methods = batch["methods"]
        actions = {m["surface"]: (m["action"], m["replacement"]) for m in methods[FULL]["mentions"]
                   if m["lang"] == "es"}
        if name == "registered":
            assert actions == {"master": ("review", None)}
            assert spanish["hits"] == 0
        else:
            assert actions["master"] == ("rename", "Plano de Control")
            assert "maestro" in actions and spanish["hits"] > 0
        for method in (BLIND, SKIP):
            replacements = {m["surface"]: m["replacement"] for m in methods[method]["mentions"]
                            if m["lang"] == "es"}
            assert replacements == ({"master": None} if name == "registered" else
                                    {"master": "Plano de Control", "maestro": "Plano de Control"})


def test_real_mode_gate_precedes_any_io(monkeypatch):
    monkeypatch.delenv("TERMLINE_SCORED_RUN", raising=False)
    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected read before the release gate")
    monkeypatch.setattr(Path, "read_bytes", forbidden)
    monkeypatch.setattr(Path, "read_text", forbidden)
    for entry in (run.scored_run, run.frozen_tables):
        with pytest.raises(SystemExit, match="reviewer"):
            entry()


@pytest.mark.parametrize("compressed", [False, True])
def test_receipts_and_projection_before_inference(compressed):
    payload = b'parent,parent_path,note\r\nfixture,content/en/a.md,"data,\nmore data"\r\n'
    raw = gzip.compress(payload) if compressed else payload
    path = Path("sample.csv.gz" if compressed else "sample.csv")
    digest = hashlib.sha256(raw).hexdigest()
    assert run.projected_rows(raw, path, "parent parent_path", digest) == [
        {"parent": "fixture", "parent_path": "content/en/a.md"}]
    with pytest.raises(ValueError, match="SHA-256"):
        run.projected_rows(raw + b"x", path, "parent", digest)
    with pytest.raises(ValueError, match="Missing required columns"):
        run.projected_rows(raw, path, "lang", digest)


@pytest.mark.parametrize("path", ["content/en/../x", "content/en/.env", "content/en/.git/index",
                                  "content/ko/other.md", "content/en//a.md"])
def test_invalid_input(path):
    with pytest.raises(ValueError):
        Input("fixture", path, 1, "en")
