"""Behavioral lifecycle checks against real project stores and files."""

import json
import subprocess
import sys

import pytest

from termline import agent_hooks, api
from termline.decisions import vocabulary_edit


def handle(project, event, **fields):
    return agent_hooks.handle(
        dict(hook_event_name=event, session_id="writer-session", cwd=str(project.root), **fields),
        project.root, "claude-code",
    )


def message(result):
    return "\n".join(filter(None, [
        result.get("reason"),
        result.get("systemMessage"),
        result.get("hookSpecificOutput", {}).get("additionalContext"),
    ]))


def run_hook(project, raw, *, client="codex"):
    result = subprocess.run(
        [sys.executable, "-m", "termline.agent_hooks", "--client", client, "--project", str(project.root)],
        input=raw, text=True, capture_output=True, timeout=12,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_start_and_prompt_use_only_relevant_configured_context(project):
    configured = project.root / "docs/en/current.md"
    configured.write_text("Read the score guide.", encoding="utf-8")
    outside = project.root / "private.md"
    outside.write_text("The release gate controls publishing.", encoding="utf-8")
    started = handle(project, "SessionStart")
    assert "termline is connected" in message(started)
    assert "No relevant approved terms" in message(started)
    prompt = handle(project, "UserPromptSubmit", prompt="Update docs/en/current.md and private.md.")
    context = prompt["hookSpecificOutput"]["additionalContext"]
    assert "scoring guide" in context
    assert "release gate" not in context
    assert len(context) <= agent_hooks.OUTPUT_CHARS
    direct = handle(project, "UserPromptSubmit", prompt="Describe the reference answer.")
    assert "reference answer" in message(direct)
    assert "scoring guide" not in message(direct)
    assert configured.read_text() == "Read the score guide."
    assert outside.read_text() == "The release gate controls publishing."


@pytest.mark.parametrize("tool", ["Write", "Edit", "apply_patch", "Bash"])
def test_post_tool_checks_real_changes_without_editing_documents(project, tool):
    file = project.root / "docs/en/task.md"
    file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update docs/en/task.md.")
    changed = "Read the score guide.\n"
    file.write_text(changed, encoding="utf-8")
    if tool == "Write":
        inputs = {"file_path": str(file), "content": changed}
    elif tool == "Edit":
        inputs = {"file_path": str(file), "old_string": "scoring guide", "new_string": "score guide"}
    elif tool == "apply_patch":
        inputs = {"input": "*** Begin Patch\n*** Update File: docs/en/task.md\n@@\n-scoring guide\n+score guide\n*** End Patch"}
    else:
        # The hook observes the filesystem; it must never execute this command.
        inputs = {"command": "touch SHOULD_NOT_EXIST"}
    result = handle(project, "PostToolUse", tool_name=tool, tool_input=inputs)
    assert "Use scoring guide" in message(result)
    assert result.get("decision") != "block"
    assert file.read_text() == changed
    assert not (project.root / "SHOULD_NOT_EXIST").exists()


def test_stop_catches_shell_edits_and_limits_repairs_per_user_turn(project):
    file = project.root / "docs/en/task.md"
    file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file.write_text("Read the score guide.\n", encoding="utf-8")
    # No PostToolUse event is delivered for this shell edit.
    first = handle(project, "Stop")
    assert first["decision"] == "block" and "Use scoring guide" in message(first)
    second = handle(project, "Stop")
    assert second.get("decision") != "block"
    assert "Unresolved items remain" in message(second)
    handle(project, "UserPromptSubmit", prompt="Continue updating the report.")
    file.write_text("Please read the score guide.\n", encoding="utf-8")
    assert handle(project, "Stop")["decision"] == "block"


def test_stop_active_guard_and_completed_correction(project):
    file = project.root / "docs/en/task.md"
    file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file.write_text("Read the score guide.\n", encoding="utf-8")
    guarded = handle(project, "Stop", stop_hook_active=True)
    assert guarded.get("decision") != "block"
    assert "Unresolved items remain" in message(guarded)
    file.write_text("Please read the scoring guide.\n", encoding="utf-8")
    finished = handle(project, "Stop", stop_hook_active=True)
    assert finished.get("decision") != "block"
    assert "0 finding(s)" in message(finished)
    assert "Unresolved items remain" not in message(finished)


def test_changed_protected_flag_is_reported_and_preserved_for_review(project):
    file = project.root / "docs/en/release.md"
    original = file.read_text()
    handle(project, "UserPromptSubmit", prompt="Update docs/en/release.md.")
    changed = original.replace("--test-batch", "--evaluation-batch")
    file.write_text(changed, encoding="utf-8")
    result = handle(project, "PostToolUse", tool_name="Write",
                    tool_input={"file_path": str(file), "content": changed},
                    tool_response={"originalFile": original})
    assert "--test-batch" in message(result)
    assert "restore" in message(result).lower()
    assert file.read_text() == changed


def test_same_draft_is_rechecked_after_human_vocabulary_replacement(project):
    file = project.root / "docs/en/task.md"
    file.write_text("An introduction.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file.write_text("Read the score guide.\n", encoding="utf-8")
    event = {"tool_name": "Write", "tool_input": {"file_path": str(file)}}
    old = handle(project, "PostToolUse", **event)
    assert "Use scoring guide" in message(old)
    with vocabulary_edit(project) as save:
        terms = project.read("terms")
        next(t for t in terms if t["concept_id"] == "guide" and t["text"] == "scoring guide")["status"] = "deprecated"
        terms.append(dict(concept_id="guide", lang="en", text="review guide", status="preferred", note="", source_id=""))
        save("terms", terms)
    new = handle(project, "PostToolUse", **event)
    assert "Use review guide" in message(new)
    assert "Use scoring guide" not in message(new)


def test_pending_terms_stay_pending_through_the_hook_lifecycle(project):
    proposed = api.propose(project.store, "weather balloon", "Measures the upper atmosphere.", "en", "writer")
    assert proposed["status"] == "pending"
    prompt = handle(project, "UserPromptSubmit", prompt="Write about a weather balloon.")
    assert "await human review" in message(prompt)
    assert "Measures the upper atmosphere" not in message(prompt)
    file = project.root / "docs/en/task.md"
    file.write_text("We use a weather balloon.\n", encoding="utf-8")
    handle(project, "PostToolUse", tool_name="Write", tool_input={"file_path": str(file)})
    handle(project, "Stop")
    saved = next(p for p in project.read("proposals") if p["id"] == proposed["proposal_id"])
    assert saved["status"] == "pending" and not saved["decided_by"]


def test_validation_errors_and_large_files_never_report_a_clean_check(project, monkeypatch):
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file = project.root / "docs/en/task.md"
    file.write_text("Use the score guide.\n", encoding="utf-8")
    def unavailable(*args, **kwargs):
        raise ValueError("Fixture store unavailable")
    monkeypatch.setattr(agent_hooks.api, "check", unavailable)
    failed = handle(project, "Stop")
    assert failed.get("decision") != "block"
    assert "Validation unavailable" in message(failed)
    assert "Unresolved items remain" in message(failed)
    oversized = project.root / "docs/en/oversized.md"
    oversized.write_text("x" * (agent_hooks.MAX_FILE_BYTES + 1), encoding="utf-8")
    skipped = handle(project, "Stop")
    assert "Coverage incomplete" in message(skipped)
    assert "Unresolved items remain" in message(skipped)


def test_outside_and_symlink_documents_are_not_checked(project, tmp_path):
    outside = tmp_path / "private.md"
    outside.write_text("Use the score guide.", encoding="utf-8")
    linked = project.root / "docs/en/linked.md"
    linked.symlink_to(outside)
    handle(project, "UserPromptSubmit", prompt=f"Read {linked} and {outside}.")
    outside.write_text("Use the test batch and score guide.", encoding="utf-8")
    for path in (outside, linked):
        assert handle(project, "PostToolUse", tool_name="Write", tool_input={"file_path": str(path)}) == {}
    assert handle(project, "Stop") == {}
    assert outside.read_text() == "Use the test batch and score guide."


def test_unsafe_session_state_path_is_refused_without_writes(project, tmp_path):
    cache = project.root / ".cache"
    cache.mkdir(exist_ok=True)
    outside = tmp_path / "outside-state"
    outside.mkdir()
    (cache / "termline-agent").symlink_to(outside, target_is_directory=True)
    output = run_hook(project, json.dumps({"hook_event_name": "SessionStart", "session_id": "../../escape"}))
    assert "unavailable" in message(output)
    assert "symbolic links" in message(output)
    assert list(outside.iterdir()) == []


def test_missing_store_is_explicitly_unavailable(project):
    project.store.unlink()
    output = run_hook(project, json.dumps({"hook_event_name": "SessionStart", "session_id": "missing-store"}))
    assert "not built" in message(output) and "unavailable" in message(output)


@pytest.mark.parametrize("raw", ["not json", "[]", '{"hook_event_name":"Stop","tool_input":'])
def test_malformed_main_input_reports_unavailable(project, raw):
    output = run_hook(project, raw)
    assert "termline check unavailable" in message(output)


def test_stop_without_session_identity_cannot_repeat_correction_requests(project):
    # Separate hook invocations have different process IDs. They must not use
    # those IDs as if they provided a persistent one-repair budget.
    raw = json.dumps({"hook_event_name": "Stop", "cwd": str(project.root)})
    first, second = run_hook(project, raw), run_hook(project, raw)
    assert first.get("decision") != "block"
    assert second.get("decision") != "block"
    assert "session" in message(first).lower()


@pytest.mark.parametrize("source", ["compact", "resume"])
def test_session_restart_preserves_original_text_and_repair_budget(project, source):
    file = project.root / "docs/en/task.md"
    file.write_text("Use `--test-batch`.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file.write_text("Use `--evaluation-batch`.\n", encoding="utf-8")
    handle(project, "SessionStart", source=source)
    first = handle(project, "Stop")
    assert first["decision"] == "block"
    assert "--test-batch" in message(first)
    handle(project, "SessionStart", source=source)
    second = handle(project, "Stop")
    assert second.get("decision") != "block"
    assert "Unresolved items remain" in message(second)


def test_explicit_project_does_not_follow_marketplace_selection(project):
    child = project.root / "child"
    child.mkdir()
    (child / "termline.toml").write_text('store = "not-built.rl"\n', encoding="utf-8")
    marker = project.root / ".cache/termline-review/active-project"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("child", encoding="utf-8")
    result = handle(project, "UserPromptSubmit", prompt="Use the score guide.")
    assert "scoring guide" in message(result)
    assert (project.root / ".cache/termline-agent/sessions").is_dir()
    assert not (child / ".cache/termline-agent/sessions").exists()


def test_hook_deadline_escapes_per_file_recovery(project, monkeypatch):
    file = project.root / "docs/en/task.md"
    file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file.write_text("Read the score guide.\n", encoding="utf-8")

    def expired(*args, **kwargs):
        raise agent_hooks.HookDeadline("time budget exceeded")

    monkeypatch.setattr(agent_hooks.api, "check", expired)
    with pytest.raises(agent_hooks.HookDeadline):
        handle(project, "Stop")
