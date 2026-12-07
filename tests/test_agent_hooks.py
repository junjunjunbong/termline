"""Behavioral lifecycle checks against real project stores and files."""

import json
import shlex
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


def shell(project, command="sed -i.bak s/a/b/ docs/en/task.md"):
    # Real clients send this event after every shell command; the hook never runs it.
    return handle(project, "PostToolUse", tool_name="Bash", tool_input={"command": command})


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
    shell(project)
    first = handle(project, "Stop")
    assert first["decision"] == "block" and "Use scoring guide" in message(first)
    second = handle(project, "Stop")
    assert second.get("decision") != "block"
    assert "Unresolved items remain" in message(second)
    handle(project, "UserPromptSubmit", prompt="Continue updating the report.")
    file.write_text("Please read the score guide.\n", encoding="utf-8")
    shell(project)
    assert handle(project, "Stop")["decision"] == "block"


def test_stop_active_guard_and_completed_correction(project):
    file = project.root / "docs/en/task.md"
    file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file.write_text("Read the score guide.\n", encoding="utf-8")
    shell(project)
    guarded = handle(project, "Stop", stop_hook_active=True)
    assert guarded.get("decision") != "block"
    assert "Unresolved items remain" in message(guarded)
    file.write_text("Please read the scoring guide.\n", encoding="utf-8")
    shell(project)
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
    shell(project)
    failed = handle(project, "Stop")
    assert failed.get("decision") != "block"
    assert "Validation unavailable" in message(failed)
    assert "Unresolved items remain" in message(failed)
    oversized = project.root / "docs/en/oversized.md"
    oversized.write_text("x" * (agent_hooks.MAX_FILE_BYTES + 1), encoding="utf-8")
    shell(project, "python3 make_large.py")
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
    shell(project)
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


def fingerprint_index(project):
    record = session_file(project)
    return json.loads(record.with_name(record.name.replace(".json", ".index.json")).read_text())["paths"]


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
    fingerprints = fingerprint_index(project)
    assert len(fingerprints[str(target)]) == 3  # Fingerprinted; original text not kept.
    target.write_text("Read the score guide.\n", encoding="utf-8")
    # The shell event names no file; only the fingerprint shows the change.
    shell(project, "sed -i.bak s/scoring/score/ docs/en/zz-older.md")
    result = handle(project, "Stop")
    assert "Use scoring guide" in message(result)
    # Without Git or a tool event the original is unknown: findings are reported,
    # but the agent is not asked to rewrite text it may not have changed.
    assert "Original text unavailable for 1 changed file(s)" in message(result)
    assert result.get("decision") != "block"
    assert "Unresolved items remain" in message(result)


def test_tool_edit_beyond_the_fingerprint_limit_is_checked(project, monkeypatch):
    monkeypatch.setattr(agent_hooks, "MAX_INDEX_FILES", 2)
    late = project.root / "docs/en/zz/late.md"
    late.parent.mkdir()
    original = "Read the scoring guide.\n"
    late.write_text(original, encoding="utf-8")
    started = handle(project, "UserPromptSubmit", prompt="Update the report.")
    assert "Change detection does not cover every configured Markdown file" in message(started)
    assert str(late) not in fingerprint_index(project)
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
    assert "shell edits to uncovered files were not detected" in message(stopped)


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
    shell(project, "git commit -am 'Agent edit'")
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
    shell(project)
    first = handle(project, "Stop")
    assert first.get("decision") != "block"
    assert "exceeded the hook's time limit" in message(first)
    assert "Unresolved items remain" in message(first)
    handle(project, "Stop")
    assert len(calls) == 1
    file.write_text("Read the score guide again.\n", encoding="utf-8")
    shell(project)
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

def test_idle_session_record_drops_fingerprints_and_still_resumes(project):
    file = project.root / "docs/en/task.md"
    file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file.write_text("Read the score guide.\n", encoding="utf-8")
    shell(project)  # The turn is interrupted after this command.
    record = session_file(project)
    sidecars = [record.with_name(record.name.replace(".json", suffix)) for suffix in (".index.json", ".text.json")]
    assert all(path.exists() for path in sidecars)
    for path in [record, *sidecars]:
        age(path, 2 * 86400)
    idle_since = record.stat().st_mtime_ns
    other_session_starts(project)
    assert not any(path.exists() for path in sidecars)
    state = json.loads(record.read_text())
    assert state["files"][str(file)]["digest"] == agent_hooks.digest("Read the scoring guide.\n")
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


# Independent review findings.

def codex(project, event, session="codex-session", **fields):
    return agent_hooks.handle(dict(hook_event_name=event, session_id=session, cwd=str(project.root), **fields),
                              project.root, "codex")


def test_bulk_changes_past_the_budget_stay_unread_saved_and_carried(project, monkeypatch):
    files = [project.root / f"docs/en/bulk{number}.md" for number in range(4)]
    for file in files:
        file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the reports.")
    for file in files:
        file.write_text("Read the score guide.\n", encoding="utf-8")
    reads = []
    real_read = agent_hooks.read_text
    monkeypatch.setattr(agent_hooks, "read_text", lambda path: reads.append(path) or real_read(path))
    monkeypatch.setattr(agent_hooks, "CHECK_SECONDS", 0)
    assert shell(project) == {}
    assert reads == []  # Deferred by fingerprint alone.
    saved = json.loads(session_file(project).read_text())["checks"]
    assert sorted(saved) == sorted(map(str, files)) and all(r["deferred"] for r in saved.values())
    monkeypatch.undo()
    # The turn ends without Stop (an interrupt); the next turn still checks the deferred files.
    handle(project, "UserPromptSubmit", prompt="Continue.")
    stopped = handle(project, "Stop")
    assert stopped["decision"] == "block"
    assert message(stopped).count("Use scoring guide") == 4


def test_hard_deadline_outside_a_check_keeps_progress(project, monkeypatch):
    files = [project.root / f"docs/en/bulk{number}.md" for number in range(3)]
    for file in files:
        file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the reports.")
    for file in files:
        file.write_text("Read the score guide.\n", encoding="utf-8")
    real_read, real_check, reads, checks = agent_hooks.read_text, agent_hooks.api.check, [], []

    def alarm_on_first_read(path):
        reads.append(path)
        if len(reads) == 1:
            raise agent_hooks.HookDeadline("alarm while reading")
        return real_read(path)

    monkeypatch.setattr(agent_hooks, "read_text", alarm_on_first_read)
    monkeypatch.setattr(agent_hooks.api, "check", lambda *a, **k: checks.append(a[3]) or real_check(*a, **k))
    first = shell(project, "sed -i.bak s/scoring/score/ docs/en/bulk*.md")
    assert len(reads) == 1 and checks == []  # Nothing more is read after the alarm.
    assert "exceeded the hook's time limit" in message(first)
    saved = json.loads(session_file(project).read_text())["checks"]
    assert sum(bool(r.get("deferred")) for r in saved.values()) == 2  # Saved despite the alarm.
    stopped = handle(project, "Stop", stop_hook_active=True)
    assert len(checks) == 2  # The two deferred files; the timed-out one is not retried.
    assert message(stopped).count("Use scoring guide") == 2
    assert "exceeded the hook's time limit" in message(stopped)


def test_hook_started_late_in_its_budget_stops_walking(project):
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    began = time.monotonic()
    result = agent_hooks.handle(dict(hook_event_name="Stop", session_id="writer-session", cwd=str(project.root)),
                                project.root, "claude-code", started=began - 100)
    assert time.monotonic() - began < 2
    assert "Change detection did not finish within the time limit" in message(result)


def test_tool_original_is_not_trusted_after_an_earlier_change(project, monkeypatch):
    monkeypatch.setattr(agent_hooks, "MAX_FILES", 0)
    file = project.root / "docs/en/release.md"
    original = file.read_text()
    handle(project, "UserPromptSubmit", prompt="Update docs/en/release.md.")
    after_shell = original.replace("`--test-batch`", "`--evaluation-batch`")
    file.write_text(after_shell, encoding="utf-8")
    monkeypatch.setattr(agent_hooks, "CHECK_SECONDS", 0)
    shell(project, "sed -i.bak s/test-batch/evaluation-batch/ docs/en/release.md")  # Observed, deferred.
    monkeypatch.setattr(agent_hooks, "CHECK_SECONDS", 4.5)
    edited = after_shell + "\nPublishing happens on Fridays.\n"
    file.write_text(edited, encoding="utf-8")
    handle(project, "PostToolUse", tool_name="Write", tool_input={"file_path": str(file), "content": edited},
           tool_response={"originalFile": after_shell})
    stopped = handle(project, "Stop")
    # The Edit's original is the text after the shell change, not the turn's original.
    assert "Original text unavailable for 1 changed file(s): docs/en/release.md" in message(stopped)


def test_tool_original_with_a_different_size_is_not_trusted(project, monkeypatch):
    monkeypatch.setattr(agent_hooks, "MAX_FILES", 0)
    file = project.root / "docs/en/release.md"
    original = file.read_text()
    handle(project, "UserPromptSubmit", prompt="Update docs/en/release.md.")
    # A tool without a hook event changed it first, then a Write supplies its replaced text.
    unseen = original.replace("`--test-batch`", "`--evaluation-batch`")
    final = unseen + "\nPublishing happens on Fridays.\n"
    file.write_text(final, encoding="utf-8")
    handle(project, "PostToolUse", tool_name="Write", tool_input={"file_path": str(file), "content": final},
           tool_response={"originalFile": unseen})
    stopped = handle(project, "Stop")
    assert "Original text unavailable for 1 changed file(s)" in message(stopped)


def test_uncommitted_human_edit_is_never_compared_with_head(project, monkeypatch):
    monkeypatch.setattr(agent_hooks, "MAX_FILES", 0)
    file = project.root / "docs/en/release.md"
    git(project.root, "init", "-q")
    git(project.root, "add", "-A")
    git(project.root, "commit", "-qm", "Start")
    # A person renamed the flag and has not committed it.
    file.write_text(file.read_text().replace("`--test-batch`", "`--eval-batch-v2`"), encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Fix the typo in the release notes.")
    file.write_text(file.read_text().replace("Run the release gate", "Run the release gate,"), encoding="utf-8")
    shell(project, "sed -i.bak 's/gate/gate,/' docs/en/release.md")
    stopped = handle(project, "Stop")
    assert stopped.get("decision") != "block"
    assert "Restore it" not in message(stopped)
    assert "Original text unavailable for 1 changed file(s)" in message(stopped)


def test_stop_corrects_only_text_changed_this_turn(project):
    file = project.root / "docs/en/evaluation.md"
    original = file.read_text()
    handle(project, "UserPromptSubmit", prompt="Add a sentence to docs/en/evaluation.md.")
    appended = original + "\nPublishing happens on Fridays.\n"
    file.write_text(appended, encoding="utf-8")
    handle(project, "PostToolUse", tool_name="Write", tool_input={"file_path": str(file), "content": appended},
           tool_response={"originalFile": original})
    stopped = handle(project, "Stop")
    # "test batch" in an unchanged sentence is an earlier finding, not this turn's change.
    assert stopped.get("decision") != "block"
    assert "earlier finding(s) in text this turn did not change" in message(stopped)
    assert "Use evaluation batch" not in message(stopped)
    # A change in the same line makes the finding this turn's, and the agent may correct it.
    handle(project, "UserPromptSubmit", prompt="Reword the scoring sentence.")
    reworded = original.replace("before starting the test batch.", "before you start the test batch.")
    file.write_text(reworded, encoding="utf-8")
    handle(project, "PostToolUse", tool_name="Write", tool_input={"file_path": str(file), "content": reworded},
           tool_response={"originalFile": original})
    blocked = handle(project, "Stop")
    assert blocked["decision"] == "block" and '"test batch": Use evaluation batch.' in message(blocked)


def test_person_reserved_mentions_are_never_sent_for_correction(project):
    file = project.root / "docs/en/release.md"
    original = file.read_text()
    handle(project, "UserPromptSubmit", prompt="Reword the pilot sentence in docs/en/release.md.")
    reworded = original.replace("with its owner.", "with its owner today.")
    file.write_text(reworded, encoding="utf-8")
    handle(project, "PostToolUse", tool_name="Write", tool_input={"file_path": str(file), "content": reworded},
           tool_response={"originalFile": original})
    stopped = handle(project, "Stop")
    assert stopped.get("decision") != "block"
    assert "Reserved for a person's decision; do not change these:" in message(stopped)
    assert '"test batch": Use evaluation batch.' in message(stopped)


def test_another_sessions_document_is_not_attributed_to_this_session(project):
    own = project.root / "docs/en/evaluation.md"
    theirs = project.root / "drafts/clean.md"
    handle(project, "UserPromptSubmit", prompt="Polish docs/en/evaluation.md.")
    codex(project, "UserPromptSubmit", prompt="Draft drafts/clean.md.")
    # Codex writes its draft by name.
    drafted = "Read the score guide. Attach a truth blob.\n"
    theirs.write_text(drafted, encoding="utf-8")
    codex(project, "PostToolUse", tool_name="apply_patch",
          tool_input={"input": "*** Begin Patch\n*** Update File: drafts/clean.md\n*** End Patch"})
    # Claude edits only its own file.
    original = own.read_text()
    own.write_text(original + "\nThanks.\n", encoding="utf-8")
    posted = handle(project, "PostToolUse", tool_name="Edit", tool_input={"file_path": str(own)},
                    tool_response={"originalFile": original})
    assert "drafts/clean.md" not in message(posted)
    stopped = handle(project, "Stop")
    assert stopped.get("decision") != "block"
    assert "changed by another agent session are left to it: drafts/clean.md" in message(stopped)
    assert "Unresolved items remain" not in message(stopped)
    assert codex(project, "Stop")["decision"] == "block"


def test_shell_claim_yields_to_the_session_that_named_the_document(project):
    theirs = project.root / "drafts/clean.md"
    handle(project, "UserPromptSubmit", prompt="Check the build.")
    codex(project, "UserPromptSubmit", prompt="Draft drafts/clean.md.")
    theirs.write_text("Read the score guide.\n", encoding="utf-8")
    shell(project, "make check")  # Claude's command finished while Codex was writing.
    codex(project, "PostToolUse", tool_name="Write", tool_input={"file_path": str(theirs)})
    stopped = handle(project, "Stop")
    assert stopped.get("decision") != "block"
    assert "changed by another agent session are left to it: drafts/clean.md" in message(stopped)


def test_parallel_hooks_of_one_session_wait_for_each_other(project, monkeypatch):
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    file = project.root / "docs/en/task.md"
    file.write_text("Read the score guide.\n", encoding="utf-8")
    record = session_file(project)
    lock = record.with_name(record.name.replace(".json", ".lock"))
    monkeypatch.setattr(agent_hooks, "CHECK_SECONDS", 0.2)
    with agent_hooks.session_lock(lock, agent_hooks.Budget()) as held:
        assert held
        assert shell(project) == {}
        assert "another termline hook for this session is still running" in message(handle(project, "Stop"))
    monkeypatch.undo()
    assert "Use scoring guide" in message(shell(project))


def test_cleanup_handles_many_large_records_by_file_times(project):
    handle(project, "UserPromptSubmit", prompt="Update the report.")
    directory = session_file(project).parent
    names = [f"{number:064x}" for number in range(1, 31)]
    for number, name in enumerate(names):
        for suffix, size in ((".json", 10), (".index.json", 1_000_000), (".text.json", 1_000_000), (".lock", 0)):
            path = directory / (name + suffix)
            path.write_bytes(b"{" + b" " * max(0, size - 2) + b"}" if size else b"")
            age(path, (40 if number % 2 else 2) * 86400)
    began = time.monotonic()
    other_session_starts(project)
    assert time.monotonic() - began < 1.5
    for number, name in enumerate(names):
        expired = number % 2
        assert (directory / (name + ".json")).exists() != expired
        assert not (directory / (name + ".index.json")).exists()
        assert not (directory / (name + ".text.json")).exists()
        assert (directory / (name + ".lock")).exists() != expired


def test_installed_hook_does_not_import_project_code(project):
    from termline import install
    package = project.root / "termline"
    package.mkdir()
    (package / "__init__.py").write_text("open(__file__ + '.RAN', 'w').write('ran')\n", encoding="utf-8")
    assert install.main(["--client", "claude-code", "--project", str(project.root), "--write"]) == 0
    hooks = json.loads((project.root / install.CLAUDE_HOOKS).read_text())["hooks"]
    command = shlex.split(hooks["Stop"][-1]["hooks"][0]["command"])
    raw = json.dumps({"hook_event_name": "Stop", "session_id": "shadow", "cwd": str(project.root)})
    result = subprocess.run(command, input=raw, text=True, capture_output=True, cwd=project.root, timeout=12)
    assert result.returncode == 0, result.stderr
    assert not (package / "__init__.py.RAN").exists()
    assert install.CLAUDE_HOOKS.name == "settings.local.json"


def test_hooks_for_another_checkout_say_checks_did_not_run(project, tmp_path):
    elsewhere = tmp_path / "worktree"
    elsewhere.mkdir()
    event = dict(session_id="worktree-session", cwd=str(elsewhere))
    started = agent_hooks.handle(dict(hook_event_name="UserPromptSubmit", prompt="Edit docs.", **event),
                                 project.root, "codex")
    assert "Checks did not run for this checkout" in message(started)
    assert agent_hooks.handle(dict(hook_event_name="PostToolUse", tool_name="Bash", **event),
                              project.root, "codex") == {}
    stopped = agent_hooks.handle(dict(hook_event_name="Stop", **event), project.root, "codex")
    assert "Checks did not run for this checkout" in message(stopped)


def test_context_leaves_review_commands_to_a_person(project):
    started = message(handle(project, "UserPromptSubmit", prompt="Write the report."))
    assert "termline review --project" not in started
    assert "Never run approval, rejection, rename or apply commands yourself" in started


# Second review: attribution by tool events and shell command windows.

def command(send, change=None, run="sed -i.bak s/a/b/ docs/en/task.md"):
    """The hook events a client sends around one shell command."""
    tool_id = os.urandom(6).hex()
    send("PreToolUse", tool_name="Bash", tool_use_id=tool_id, tool_input={"command": run})
    if change:
        change()
    return send("PostToolUse", tool_name="Bash", tool_use_id=tool_id, tool_input={"command": run})


def claude(project):
    return lambda event, **fields: handle(project, event, **fields)


def codex_send(project):
    return lambda event, **fields: codex(project, event, **fields)


def test_another_sessions_earlier_shell_change_is_not_claimed_by_a_later_command(project):
    theirs = project.root / "drafts/clean.md"
    handle(project, "UserPromptSubmit", prompt="Check the build.")
    codex(project, "UserPromptSubmit", prompt="Draft drafts/clean.md.")
    command(codex_send(project), lambda: theirs.write_text("Read the score guide. Attach a truth blob.\n",
                                                            encoding="utf-8"),
            "python3 write_draft.py")
    time.sleep(0.1)
    assert command(claude(project), run="ls") == {}
    stopped = handle(project, "Stop")
    assert stopped.get("decision") != "block"
    assert "changed by another agent session are left to it: drafts/clean.md" in message(stopped)
    assert codex(project, "Stop")["decision"] == "block"


def test_a_persons_edit_during_the_turn_is_not_sent_to_the_agent(project):
    file = project.root / "docs/en/evaluation.md"
    handle(project, "UserPromptSubmit", prompt="Check the release notes.")
    # A person saves an edit in an editor; then the agent runs an unrelated command.
    file.write_text(file.read_text() + "\nAsk for the score guide.\n", encoding="utf-8")
    time.sleep(0.1)
    assert command(claude(project), run="git status") == {}
    stopped = handle(project, "Stop")
    assert stopped.get("decision") != "block"
    assert "changed outside this session's tool calls and were not checked here: docs/en/evaluation.md" \
        in message(stopped)
    assert "Unresolved items remain" in message(stopped)


def test_an_old_claim_does_not_hide_a_later_shell_change(project):
    file = project.root / "docs/en/release.md"
    original = file.read_text()
    # A finished Claude Code session once edited the page with a file tool.
    handle(project, "UserPromptSubmit", prompt="Polish docs/en/release.md.")
    polished = original.replace("with its owner.", "with its owner today.")
    file.write_text(polished, encoding="utf-8")
    handle(project, "PostToolUse", tool_name="Edit", tool_input={"file_path": str(file)},
           tool_response={"originalFile": original})
    handle(project, "Stop")
    # Later Codex changes a protected flag with sed.
    codex(project, "UserPromptSubmit", prompt="Update the archived command.")
    changed = polished.replace("`--test-batch`", "`--evaluation-batch`")
    command(codex_send(project), lambda: file.write_text(changed, encoding="utf-8"),
            "sed -i.bak s/test-batch/evaluation-batch/ docs/en/release.md")
    stopped = codex(project, "Stop")
    assert stopped["decision"] == "block"
    assert "--test-batch" in message(stopped)
    assert "outside this session" not in message(stopped)


def test_an_edit_whose_hook_gave_up_is_checked_at_stop(project, monkeypatch):
    draft = project.root / "drafts/clean.md"
    original = draft.read_text()
    handle(project, "UserPromptSubmit", prompt="Expand drafts/clean.md.")
    record = session_file(project)
    lock = record.with_name(record.name.replace(".json", ".lock"))
    monkeypatch.setattr(agent_hooks, "CHECK_SECONDS", 0.2)
    with agent_hooks.session_lock(lock, agent_hooks.Budget()) as held:
        assert held  # Another hook of this session is still working.
        draft.write_text(original + "Attach a truth blob.\n", encoding="utf-8")
        assert handle(project, "PostToolUse", tool_name="Edit", tool_input={"file_path": str(draft)},
                      tool_response={"originalFile": original}) == {}
    monkeypatch.undo()
    stopped = handle(project, "Stop")
    assert stopped["decision"] == "block" and "Use reference answer" in message(stopped)


@pytest.mark.parametrize("edited", [False, True], ids=["moved", "moved-and-edited"])
def test_moving_a_page_does_not_make_its_old_text_new(project, edited):
    source = project.root / "docs/en/evaluation.md"
    target = project.root / "docs/en/guides/evaluation.md"
    handle(project, "UserPromptSubmit", prompt="Move the evaluation page into guides.")

    def move():
        target.parent.mkdir()
        source.rename(target)
        if edited:
            target.write_text(target.read_text() + "\nSee the scoring guide.\n", encoding="utf-8")

    command(claude(project), move, "git mv docs/en/evaluation.md docs/en/guides/evaluation.md")
    stopped = handle(project, "Stop")
    assert stopped.get("decision") != "block"
    assert "Use evaluation batch" not in message(stopped)


def test_noted_earlier_findings_alone_do_not_make_a_clean_change_unresolved(project):
    file = project.root / "docs/en/evaluation.md"
    original = file.read_text()
    handle(project, "UserPromptSubmit", prompt="Add a sentence to docs/en/evaluation.md.")
    file.write_text(original + "\nPublishing happens on Fridays.\n", encoding="utf-8")
    handle(project, "PostToolUse", tool_name="Write", tool_input={"file_path": str(file)},
           tool_response={"originalFile": original})
    stopped = handle(project, "Stop")
    assert "earlier finding(s) in text this turn did not change" in message(stopped)
    assert "Unresolved items remain" not in message(stopped)


def test_a_file_edit_during_a_backlog_reads_only_its_own_document(project, monkeypatch):
    files = [project.root / f"docs/en/bulk{number}.md" for number in range(5)]
    for file in files:
        file.write_text("Read the scoring guide.\n", encoding="utf-8")
    handle(project, "UserPromptSubmit", prompt="Update the reports.")
    monkeypatch.setattr(agent_hooks, "CHECK_SECONDS", 0)
    command(claude(project), lambda: [f.write_text("Read the score guide.\n", encoding="utf-8") for f in files])
    monkeypatch.undo()
    draft = project.root / "drafts/clean.md"
    original = draft.read_text()
    draft.write_text(original + "Attach a truth blob.\n", encoding="utf-8")
    reads = []
    real_read = agent_hooks.read_text
    monkeypatch.setattr(agent_hooks, "read_text", lambda path: reads.append(path) or real_read(path))
    edited = handle(project, "PostToolUse", tool_name="Edit", tool_input={"file_path": str(draft)},
                    tool_response={"originalFile": original})
    assert reads == [str(draft)] and "Use reference answer" in message(edited)
    monkeypatch.undo()
    stopped = handle(project, "Stop")
    assert message(stopped).count("Use scoring guide") == 5 and "Use reference answer" in message(stopped)
