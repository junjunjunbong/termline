"""The model baseline uses synthetic snapshots and a local stand-in for the CLI."""

import hashlib
import json
import os
import shutil
import subprocess
import sys

import pytest

from eval.alone import calls, inputs
from eval.alone.report import ALONE
from eval.alone.responses import predictions
from eval.run import EVAL, fixture_tables

EN = {"path": "content/en/docs/cluster.md", "language": "en"}
EMPTY = {"rename": [], "uncertain": []}


def raw(value):
    return json.dumps(value).encode()


def test_alignment_uses_positions_and_checks_actual_spelling():
    lines = ["The master and masters use `master`.", "master beside KUBE_master",
             "master and KEY_master", "A heading", "Leave Master."]
    answer = {"rename": [
        {"line": 1, "new": "The control plane and nodes use `master`."},
        {"line": 3, "new": "masters and KEY_worker"},
        {"line": 4, "new": "Another heading"}], "uncertain": [1, 2]}
    result, extra, failure = predictions(EN, lines, raw(answer))
    assert failure is None and extra == 1
    assert [(m["line"], m["col"], m["action"]) for m in result["mentions"]] == [
        (1, 5, "rename"), (1, 16, "rename"), (1, 29, "keep"), (2, 1, "review"),
        (3, 1, "keep"), (5, 7, "keep")]
    assert [(s["line"], s["original"], s["preserved"]) for s in result["spelling"]] == [
        (1, "master", False), (1, "masters", False), (1, "master", True),
        (2, "master", True), (2, "master", True), (3, "master", False),
        (3, "master", False), (5, "Master", True)]


@pytest.mark.parametrize("answer", [
    b"```json\n{}\n```", b"\xff", raw({"rename": [{"line": 1, "new": "control plane"}], "uncertain": [3]}),
    raw({"rename": [{"line": 0, "new": ""}], "uncertain": []}),
    raw({"rename": [{"line": True, "new": "x"}], "uncertain": []}),
    raw({"rename": [{"line": 1, "new": "two\nlines"}], "uncertain": []}),
    raw({"rename": [{"line": 1, "new": "A"}, {"line": 1, "new": "B"}], "uncertain": []}),
    b'{"rename": [], "rename": [], "uncertain": []}', raw({}),
])
def test_whole_failed_answer_counts_as_no_change(answer):
    result, extra, failure = predictions(EN, ["master", "master"], answer)
    assert failure and extra == 0
    assert [m["action"] for m in result["mentions"]] == ["keep", "keep"]
    assert all(s["preserved"] for s in result["spelling"])


def test_prompt_uses_only_selected_snapshot_and_registered_local_entries(tmp_path):
    repo = tmp_path / "synthetic"
    shutil.copytree(EVAL / "fixtures", repo)

    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

    # Git trees suffice for blob lookup. No contributor commits or external repository.
    git("init", "-q")
    git("add", "content")
    parent = git("write-tree")
    for path in (repo / "content").rglob("*.md"):
        path.write_text("A sentence present only after the contributor edit.\n")
    git("add", "content")
    later = git("write-tree")

    tables = fixture_tables()
    for row in tables["ko"] + tables["local"]:
        row.update(eval_rev=parent, fix_rev=later, eval_line="90210")
    tables["english"][0].update(parent=parent, sha=later)
    for row in tables["retained"]:
        row["sha"] = later
    local = tables["local"][0]
    tables["local"] += [dict(local, eval_path="content/es/absent.md"),
                        dict(local, eval_path="content/es/unscored.md", use="context")]
    output = tmp_path / "prepared"
    manifest = inputs.prepare(output, tables, repo)
    assert [d["path"] for d in manifest["absent"]] == ["content/es/absent.md"]
    docs = {d["language"]: d for d in manifest["documents"]}
    assert set(docs) == {"en", "es", "ko"}
    for lang, doc in docs.items():
        prompt = inputs.prompt_bytes(output, doc)
        assert doc["revision"] == parent
        assert b"only after the contributor edit" not in prompt
        assert later.encode() not in prompt and b"90210" not in prompt
        assert prompt.startswith(inputs.TEMPLATE.read_bytes())
        original = (EVAL / "fixtures" / doc["path"]).read_text()
        assert inputs.target_lines(prompt, doc["target_lines"]) == original.splitlines()
        if lang == "en":
            assert b"English reference at the same revision:" not in prompt
        else:
            assert (EVAL / "fixtures" / EN["path"]).read_bytes() in prompt
    korean = inputs.prompt_bytes(output, docs["ko"]).decode()
    assert "preferred: 컨트롤 플레인" in korean and "deprecated: 마스터" in korean
    assert "preferred:" not in inputs.prompt_bytes(output, docs["es"]).decode()


def test_missing_reference_and_numbered_blank_lines():
    prompt, count = inputs.render("Instructions", "content/ko/docs/page.md", "one\r\n\t\r\n\n", None)
    assert b"No page at this revision" in prompt
    assert inputs.target_lines(prompt, count) == ["one", "\t", ""]


def cli(*args, **kwargs):
    return subprocess.run([sys.executable, "-m", "eval.alone", *map(str, args)],
                          capture_output=True, text=True, **kwargs)


@pytest.fixture
def fake_codex(tmp_path, monkeypatch):
    folder = tmp_path / "bin"
    folder.mkdir()
    fake = folder / "codex"
    fake.write_text('''#!/usr/bin/env python
import hashlib, json, os, sys
from pathlib import Path
if sys.argv[1:] == ["--version"]:
    print("codex fixture")
    sys.exit(0)
args = sys.argv[1:]
cwd = Path.cwd()
scratch = args[args.index("-C") + 1]
assert Path(scratch).resolve() == cwd and not list(cwd.iterdir())
assert args[:6] == ["exec", "--json", "--ephemeral", "--ignore-rules", "-s", "read-only"]
assert args[args.index("-m") + 1] == "gpt-6.2-sol" and args[-1] == "-"
for setting in ['model_reasoning_effort="xhigh"', 'web_search="disabled"', "agents.enabled=false",
                "features.shell_tool=false", "features.memories=false", "features.code_mode_host=false",
                "mcp_servers.hermes-tools.enabled=false"]:
    assert setting in args, setting
assert json.loads(Path(args[args.index("--output-schema") + 1]).read_text())["required"] == ["rename", "uncertain"]
out = args[args.index("-o") + 1]
prompt = sys.stdin.buffer.read()
with Path(os.environ["FAKE_CALLS"]).open("a") as log:
    print(hashlib.sha256(prompt).hexdigest(), file=log)
text = prompt.decode()
if "Language: en" in text:
    line = next(line[2:] for line in text.splitlines() if line.startswith("3\\t"))
    answer = {"rename": [{"line": 3, "new": line.replace("master", "control plane", 1)},
                         {"line": 1, "new": "# Overview"}], "uncertain": [7]}
elif "Language: ko" in text:
    answer = {"rename": [{"line": 3, "new": "클러스터 컨트롤 플레인이 스케줄러를 실행한다."}], "uncertain": []}
else:
    answer = {"rename": [], "uncertain": [3]}
Path(out).write_text(json.dumps(answer))
print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 11, "cached_input_tokens": 2,
                                                       "output_tokens": 7}}))
''')
    fake.chmod(0o755)
    log = tmp_path / "invocations"
    monkeypatch.setenv("FAKE_CALLS", str(log))
    monkeypatch.setenv("PATH", str(folder) + os.pathsep + os.environ["PATH"])
    monkeypatch.delenv("TERMLINE_SCORED_RUN", raising=False)
    return log


def test_fixture_prepare_call_resume_score_and_offline_replay(tmp_path, fake_codex):
    prompts, answers = tmp_path / "original prompts", tmp_path / "answer archive"
    cli("prepare", "--fixture", "--out", prompts, check=True)
    answers.mkdir()
    manifest = calls.archive(prompts, answers)
    first = manifest["documents"][0]
    assert calls.call_one(answers, first, "codex fixture")
    # The child finished, but the parent stopped before saving its final receipt.
    record = answers / (first["id"] + ".call.json")
    started = json.loads(record.read_bytes())
    for key in ("exit_code", "answer_sha256", "usage"):
        del started[key]
    record.write_bytes(raw(dict(started, ended=None)))
    original = (answers / (first["id"] + ".answer.json")).stat().st_mtime_ns
    partial = cli("score", "--fixture", "--answers", answers)
    assert partial.returncode and "Resume the run" in partial.stderr

    command = [EVAL / "alone/call.sh", prompts, answers, "2"]
    subprocess.run(command, check=True)
    subprocess.run(command, check=True)
    assert json.loads(record.read_bytes())["completed_from_log"]
    assert (answers / (first["id"] + ".answer.json")).stat().st_mtime_ns == original
    assert sorted(fake_codex.read_text().splitlines()) == sorted(d["prompt_sha256"] for d in manifest["documents"])
    for doc in manifest["documents"]:
        stem = answers / doc["id"]
        receipt = json.loads(stem.with_suffix(".call.json").read_text())
        assert receipt["started"] <= receipt["ended"] and receipt["cli_version"] == "codex fixture"
        assert receipt["usage"]["cached_input_tokens"] == 2 and receipt["other_activity"] == []
        assert receipt["answer_sha256"] == hashlib.sha256(stem.with_suffix(".answer.json").read_bytes()).hexdigest()
        assert stem.with_suffix(".events.jsonl").is_file()

    shutil.rmtree(prompts)
    (answers / "cost.json").write_text('{"usd":"0.00","basis":"Fake CLI for this test."}')
    scored = json.loads(cli("score", "--fixture", "--answers", answers, "--json", check=True).stdout)
    translation = scored["test1"]["methods"][ALONE]
    assert translation["micro"] == {"hits": 1, "rows": 3, "rate": 1/3}
    assert translation["per_language"]["ko"]["hits"] == 1 and translation["file_macro"]["rate"] == 0.5
    english = scored["test2"]["methods"][ALONE]
    assert english["rename_recall"]["micro"]["hits"] == 1 and english["keep_accuracy"]["micro"]["hits"] == 1
    assert english["damage"] == 0 and english["review"] == 1 and english["applied_spelling"]["micro"]["hits"] == 2
    assert scored["reviews"][ALONE] == {"translation": 1, "rename": 0, "retain": 1}
    assert scored["model_run"]["extra_rewritten_lines"] == 1
    assert scored["model_run"]["token_usage"]["input_tokens"] == 33
    page = cli("score", "--fixture", "--answers", answers, check=True).stdout
    assert all(name in page for name in [ALONE, "termline", "skip URLs and code", "find-and-replace"])
    assert "Rewritten lines with no registered old term: 1." in page
    assert "USD 0.00" in page
    assert len(fake_codex.read_text().splitlines()) == len(manifest["documents"])


def test_interrupted_call_and_invalid_answer_are_reported_without_retry(tmp_path, fake_codex):
    prompts, answers = tmp_path / "p", tmp_path / "a"
    cli("prepare", "--fixture", "--out", prompts, check=True)
    answers.mkdir()
    manifest = calls.archive(prompts, answers)
    en, es, ko = manifest["documents"]
    (answers / (en["id"] + ".call.json")).write_bytes(raw({
        "document": en["id"], "prompt_sha256": en["prompt_sha256"], "ended": None}))
    (answers / (es["id"] + ".answer.json")).write_text("bad JSON")
    called = subprocess.run([EVAL / "alone/call.sh", prompts, answers])
    assert called.returncode and fake_codex.read_text().splitlines() == [ko["prompt_sha256"]]
    scored = json.loads(cli("score", "--fixture", "--answers", answers, "--json", check=True).stdout)
    assert {f["path"] for f in scored["model_run"]["failed_answers"]} == {en["path"], es["path"]}
    assert scored["test2"]["methods"][ALONE]["keep_accuracy"]["micro"]["hits"] == 2
    assert scored["test2"]["methods"][ALONE]["rename_recall"]["micro"]["hits"] == 0


def test_prompt_and_answer_integrity(tmp_path, fake_codex):
    prompts, answers = tmp_path / "p", tmp_path / "a"
    cli("prepare", "--fixture", "--out", prompts, check=True)
    doc = inputs.read_manifest(prompts)["documents"][0]
    subprocess.run([EVAL / "alone/call.sh", prompts, answers], check=True)
    answer = answers / (doc["id"] + ".answer.json")
    answer.write_bytes(raw(EMPTY))
    assert "differs from its receipt" in cli("score", "--fixture", "--answers", answers).stderr
    (answers / "prompts" / (doc["id"] + ".txt")).write_text("Changed")
    assert "differs from the manifest" in cli("score", "--fixture", "--answers", answers).stderr
