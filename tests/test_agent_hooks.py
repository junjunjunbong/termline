"""Behavioral lifecycle checks against real project stores and files."""

import json
import os
import subprocess
import sys
import time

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


def session_file(project, session="writer-session", client="claude-code"):
    name = agent_hooks.digest(f"{client}:{session}") + ".json"
    return project.root / ".cache/termline-agent/sessions" / name


def age(path, seconds):
    stamp = time.time() - seconds
    os.utime(path, (stamp, stamp), follow_symlinks=False)


def other_session_starts(project):
    return agent_hooks.handle(
        dict(hook_event_name="SessionStart", session_id="other-session", cwd=str(project.root)),
        project.root, "claude-code",
    )


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.email=test@example.com", "-c", "user.name=Test",
                    *args], check=True, capture_output=True)


# Large projects: a modified document is checked wherever it sits.

def test_shell_edit_to_a_document_without_kept_text_is_checked(project, monkeypatch):
    monkeypatch.setattr(agent_hooks, "MAX_FILES", 1)
    for number in range(5):
        (project.root / f"docs/en/recent{number}.md").write_text("An introduction.\n", encoding="utf-8")
    target = project.root / "docs/en/zz-older.md"
    target.write_text("Read the scoring guide.\n", encoding="utf-8")
    age(target, 86400)
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    baseline = json.loads(session_file(project).read_text())["baseline"]
    assert "text" not in baseline[str(target)] and "stat" in baseline[str(target)]
    target.write_text("Read the score guide.\n", encoding="utf-8")
    # No PostToolUse names the file; only the fingerprint shows the change.
    result = handle(project, "Stop")
    assert result["decision"] == "block" and "Use scoring guide" in message(result)
    # Without Git or a tool event, the original cannot be compared, and the report says so.
    assert "Original text unavailable for 1 changed file(s)" in message(result)


def test_tool_edit_beyond_the_fingerprint_limit_is_checked(project, monkeypatch):
    monkeypatch.setattr(agent_hooks, "MAX_INDEX_FILES", 2)
    late = project.root / "docs/en/zz/late.md"
    late.parent.mkdir()
    original = "Read the scoring guide.\n"
    late.write_text(original, encoding="utf-8")
    started = handle(project, "UserPromptSubmit", prompt="Update the report.")
    assert "Only the first 2 configured Markdown files are tracked" in message(started)
    assert str(late) not in json.loads(session_file(project).read_text())["baseline"]
    late.write_text("Read the score guide.\n", encoding="utf-8")
    posted = handle(project, "PostToolUse", tool_name="Write",
                    tool_input={"file_path": str(late), "content": "Read the score guide.\n"},
                    tool_response={"originalFile": original})
    assert "Use scoring guide" in message(posted)
    assert handle(project, "PostToolUse", tool_name="Bash", tool_input={"command": "true"}) == {}
    stopped = handle(project, "Stop")
    assert stopped["decision"] == "block" and "Use scoring guide" in message(stopped)
    assert "Original text unavailable" not in message(stopped)
    # The shell ran this turn, and edits beyond the limit cannot be seen.
    assert "shell edits beyond them were not detected" in message(stopped)


def test_original_text_comes_from_the_commit_checked_out_when_the_turn_started(project, monkeypatch):
    monkeypatch.setattr(agent_hooks, "MAX_FILES", 0)
    task = project.root / "docs/en/task.md"
    task.write_text("Use `--test-batch` with the scoring guide.\n", encoding="utf-8")
    untouched = project.root / "docs/en/release.md"
    git(project.root, "init", "-q")
    git(project.root, "add", "-A")
    git(project.root, "commit", "-qm", "Start")
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    task.write_text("Use `--evaluation-batch` with the scoring guide.\n", encoding="utf-8")
    # The agent commits its own edit, so HEAD no longer holds the original.
    git(project.root, "commit", "-qam", "Agent edit")
    os.utime(untouched)  # Timestamp changes; content does not.
    result = handle(project, "Stop")
    assert result["decision"] == "block"
    assert "--test-batch" in message(result)
    assert "release.md" not in message(result)
    assert "Original text unavailable" not in message(result)


def test_checks_past_the_time_budget_continue_on_the_next_event(project, monkeypatch):
    files = [project.root / f"docs/en/bulk{number}.md" for number in range(3)]
    for file in files:
        file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the reports.")
    for file in files:
        file.write_text("Read the score guide.\n", encoding="utf-8")
    monkeypatch.setattr(agent_hooks, "CHECK_SECONDS", 0)
    # Nothing was checked yet, so nothing new is reported after this command.
    assert handle(project, "PostToolUse", tool_name="Bash", tool_input={"command": "sed -i s/x/y/ docs"}) == {}
    waiting = handle(project, "Stop", stop_hook_active=True)
    assert "3 changed file(s) not checked" in message(waiting)
    assert "not reached within the time limit" in message(waiting)
    assert "Unresolved items remain" in message(waiting)
    monkeypatch.undo()
    done = handle(project, "Stop", stop_hook_active=True)
    assert "checked 3 changed Markdown file(s); 3 finding(s)" in message(done)
    assert "not checked" not in message(done)


def test_hook_deadline_marks_the_document_unchecked_without_retrying(project, monkeypatch):
    file = project.root / "docs/en/task.md"
    file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file.write_text("Read the score guide.\n", encoding="utf-8")
    calls = []

    def expired(*args, **kwargs):
        calls.append(args)
        raise agent_hooks.HookDeadline("time budget exceeded")

    monkeypatch.setattr(agent_hooks.api, "check", expired)
    first = handle(project, "Stop")
    assert first.get("decision") != "block"
    assert "exceeded the hook's time limit" in message(first)
    assert "Unresolved items remain" in message(first)
    handle(project, "Stop")
    assert len(calls) == 1
    file.write_text("Read the score guide again.\n", encoding="utf-8")
    handle(project, "Stop")
    assert len(calls) == 2


# Coverage notices: only for the task and the documents it changed.

def test_unrelated_operations_stay_quiet_beside_large_untouched_documents(project, monkeypatch):
    monkeypatch.setattr(agent_hooks, "MAX_FILES", 1)
    big = project.root / "docs/en/changelog.md"
    big.write_text("Release notes.\n" * 20000, encoding="utf-8")
    assert big.stat().st_size > agent_hooks.MAX_FILE_BYTES
    started = handle(project, "UserPromptSubmit", prompt="List the files.")
    assert "coverage" not in message(started).lower() and "skipped" not in message(started).lower()
    assert handle(project, "PostToolUse", tool_name="Bash", tool_input={"command": "ls"}) == {}
    assert handle(project, "PostToolUse", tool_name="Edit",
                  tool_input={"file_path": str(project.root / "notes.txt")}) == {}
    assert handle(project, "Stop") == {}


def test_a_finding_is_reported_once_per_change(project):
    file = project.root / "docs/en/task.md"
    file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update docs/en/task.md.")
    file.write_text("Read the score guide.\n", encoding="utf-8")
    first = handle(project, "PostToolUse", tool_name="Write", tool_input={"file_path": str(file)})
    assert "Use scoring guide" in message(first)
    assert handle(project, "PostToolUse", tool_name="Bash", tool_input={"command": "ls"}) == {}
    file.write_text("Please read the score guide.\n", encoding="utf-8")
    again = handle(project, "PostToolUse", tool_name="Bash", tool_input={"command": "sed -i s/R/r/ x"})
    assert "Use scoring guide" in message(again)
    # The end of the turn still reports everything unresolved.
    stopped = handle(project, "Stop")
    assert stopped["decision"] == "block" and "Use scoring guide" in message(stopped)


# Session records: obsolete ones are cleaned up without disturbing live ones.

def test_idle_session_record_drops_text_and_still_resumes(project):
    file = project.root / "docs/en/task.md"
    file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file.write_text("Read the score guide.\n", encoding="utf-8")  # The turn is interrupted here.
    record = session_file(project)
    age(record, 2 * 86400)
    idle_since = record.stat().st_mtime_ns
    other_session_starts(project)
    state = json.loads(record.read_text())
    assert not [entry for entry in state["baseline"].values() if "text" in entry]
    assert state["baseline"][str(file)]["digest"] == agent_hooks.digest("Read the scoring guide.\n")
    assert record.stat().st_mtime_ns == idle_since
    handle(project, "SessionStart", source="resume")
    resumed = handle(project, "Stop")
    assert resumed["decision"] == "block" and "Use scoring guide" in message(resumed)


def test_expired_records_and_staged_files_are_removed_but_live_ones_kept(project, tmp_path):
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    live = session_file(project)
    directory = live.parent
    expired = directory / ("a" * 64 + ".json")
    expired.write_text("{}", encoding="utf-8")
    age(expired, 31 * 86400)
    staged = directory / ("." + "b" * 32 + ".tmp")
    staged.write_text("partial", encoding="utf-8")
    age(staged, 2 * 3600)
    writing = directory / ("." + "c" * 32 + ".tmp")
    writing.write_text("in progress", encoding="utf-8")
    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")
    link = directory / ("d" * 64 + ".json")
    link.symlink_to(outside)
    age(link, 31 * 86400)
    unrelated = directory / "notes.txt"
    unrelated.write_text("keep", encoding="utf-8")
    age(unrelated, 31 * 86400)
    before = live.read_bytes()
    other_session_starts(project)
    assert not expired.exists() and not staged.exists()
    assert writing.exists() and unrelated.exists()
    assert link.is_symlink() and outside.read_text() == "{}"
    assert live.read_bytes() == before


def test_cleanup_waits_until_no_hook_uses_the_records(project):
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    directory = session_file(project).parent
    expired = directory / ("e" * 64 + ".json")
    expired.write_text("{}", encoding="utf-8")
    age(expired, 31 * 86400)
    with agent_hooks.directory_lock(directory) as held:
        assert held
        agent_hooks.prune_sessions(directory, directory / "unrelated.json")
        assert expired.exists()
    agent_hooks.prune_sessions(directory, directory / "unrelated.json")
    assert not expired.exists()


def test_session_without_a_record_does_not_treat_the_corpus_as_changed(project):
    # Pre-existing drift elsewhere in the corpus is not this turn's change.
    (project.root / "docs/en/task.md").write_text("Read the score guide.\n", encoding="utf-8")
    first = handle(project, "PostToolUse", tool_name="Bash", tool_input={"command": "ls"})
    assert "started tracking during this turn" in message(first)
    assert "Use scoring guide" not in message(first)
    assert handle(project, "PostToolUse", tool_name="Bash", tool_input={"command": "ls"}) == {}
    stopped = handle(project, "Stop")
    assert stopped.get("decision") != "block"
    assert "started tracking during this turn" in message(stopped)
    assert "Use scoring guide" not in message(stopped)
