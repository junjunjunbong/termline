import pytest

from termline.guard import guard


@pytest.mark.parametrize(("before", "after", "kind", "reason"), [
    ("Run `--test-batch`.", "Run `--evaluation-batch`.", "kept_spelling", "command-line option"),
    ("Read about the test batch.", "Read about the evaluation batch.", None, None),
    ("Inspect the pilot test batch with its owner.", "Inspect the pilot evaluation batch with its owner.",
     "needs_review", "The pilot owner must confirm the scope."),
    ("Keep the notes. Run `--test-batch`.", "Keep the notes.", None, None),
    ("Overview\n\n```\ntest batch\n```\n", "Overview\n", None, None),
    ("Intro\n\n```\ntest batch\n```\n\nTail.", "Intro\n\nA note.\nDifferent text\nEnd.\n\nTail.", None, None),
    ("Read\r\n\r\n```\r\ntest batch\r\n```\r\n", "Read\r\n\r\n```\r\nevaluation batch\r\n```\r\n",
     "kept_spelling", "literal in code"),
    ("A test batch archive.", "An evaluation batch archive.", "kept_spelling", "External fixture"),
    ("Use `test\nbatch`.", "Use `evaluation\nbatch`.", None, None),  # resolver's inline rule is line-local
    ("Keep the test batch. Run `--test-batch`.", "Keep the evaluation batch. Run `--test-batch`.", None, None),
])
def test_quickstart(project, before, after, kind, reason):
    findings = guard(project.store, before, after, "en")
    if kind is None:
        assert findings == []
    else:
        finding, = findings
        assert finding["kind"] == kind and reason in finding["message"]
        assert finding["surface"] == after[finding["start"]:finding["end"]]
        if "--test-batch" in before:
            assert "--test-batch" in finding["message"]


def test_edit_and_write_hook(project, monkeypatch, capsys):
    import io
    import json
    import subprocess
    import sys
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path("plugin").resolve()))
    import post_edit

    file = project.root / "docs/en/release.md"
    before = file.read_text()
    after = before.replace("--test-batch", "--evaluation-batch")
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(project.root))

    def hook(name, args, response=None):
        event = dict(hook_event_name="PostToolUse", tool_name=name, tool_response=response,
                     tool_input=dict(file_path=str(file), **args))
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
        post_edit.main()
        output = json.loads(capsys.readouterr().out)
        assert set(output) == {"hookSpecificOutput"}
        return output["hookSpecificOutput"]["additionalContext"]

    file.write_text(after)
    args = dict(old_string="test-batch", new_string="evaluation-batch")
    assert "--test-batch" in hook("Edit", args)
    assert "--test-batch" in hook("Write", dict(content=after), {"originalFile": before})
    assert "--test-batch" not in hook("Write", dict(content=after))
    git = ["git", "-C", str(project.root)]
    subprocess.run([*git, "init", "-q"], check=True)
    file.write_text(before)
    subprocess.run([*git, "add", "docs"], check=True)
    subprocess.run([*git, "-c", "user.name=Test", "-c", "user.email=test@example.org",
                    "commit", "-qm", "Fixture"], check=True)
    file.write_text(after)
    assert "--test-batch" in hook("Write", dict(content=after), {"originalFile": None})
    assert "--test-batch" not in hook("Write", dict(content=after), {"originalFile": after})


def test_cli_before_uses_after_offsets(project, tmp_path):
    import json
    import subprocess
    import sys

    before = tmp_path / "before.md"
    after = project.root / "docs/en/after.md"
    before.write_bytes(b"Notes\r\nUse `--test-batch`.\r\n")
    after.write_bytes(before.read_bytes().replace(b"--test-batch", b"--evaluation-batch"))
    result = subprocess.run([sys.executable, "-m", "termline", "check", "--project", project.root,
                             after, "--before", before, "--format", "json"],
                            capture_output=True, text=True, check=True)
    finding, = json.loads(result.stdout)["findings"]
    assert finding["kind"] == "kept_spelling"
    assert after.read_bytes().decode()[finding["start"]:finding["end"]] == "evaluation-batch"


def test_saved_translation_decisions(project):
    from termline import api

    path = "docs/ko/evaluation.md"
    before = (project.root / path).read_text()
    after = before.replace("시험 묶음", "평가 묶음")
    finding, = guard(project.store, before, after, "ko", path)
    assert finding["kind"] == "needs_review"
    assert finding["start"] == after.rindex("평가 묶음")
    plan = api.plan(project.store, "name-the-batch", "ko")
    reviewed, = [m for m in plan["mentions"] if m["action"] == "review"]
    assert finding["rule"] == reviewed["rule"]


def test_markdown_context_without_a_scanned_document():
    from pathlib import Path

    store = Path("stores/k8s-current.rl")
    title = "[Automated HA master deployment - design doc](docs/v1)"
    example = "Use `<master-ip>:<master-port>`."
    text = title + "\n\n" + example
    findings = guard(store, text, text.replace("master", "control-plane"), "en")
    assert [f["kind"] for f in findings] == ["needs_review", "kept_spelling", "kept_spelling"]
    assert "human sense decision" in findings[0]["message"]


def test_mcp_before_matches_api(project):
    import asyncio
    from termline import api
    from termline.mcp_server import create_server

    args = dict(before="Use `--test-batch`.", text="Use `--evaluation-batch`.", lang="en")
    expected = api.check(project.store, **args)
    server = create_server(project.store)
    _, data = asyncio.run(server.call_tool("termline_check", args))
    assert data == expected and data["counts"] == {"kept_spelling": 1}
