import json
import re
import shlex
import subprocess
from pathlib import Path

import pytest

try:
    import tomllib
except ImportError:
    import tomli as tomllib

from termline import install, install_state


@pytest.mark.parametrize("write", [False, True])
def test_print_leaves_project_untouched(tmp_path, monkeypatch, capsys, write):
    monkeypatch.chdir(tmp_path)
    store = 'stores/team "A" 한글.rl'
    options = ["--store", store] + (["--write"] if write else [])
    assert install.main(["--client", "print", *options]) == 0
    assert shlex.split(capsys.readouterr().out) == ["termline", "mcp", "--store", store]
    assert not list(tmp_path.iterdir())


def test_codex_preview_leaves_project_untouched(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    store = 'stores/team "A" 한글.rl'
    assert install.main(["--client", "codex", "--store", store]) == 0
    snippet = capsys.readouterr().out
    assert ".codex/config.toml" in snippet
    entry = tomllib.loads(snippet)["mcp_servers"]["termline"]
    assert [entry["command"], *entry["args"]] == ["termline", "mcp", "--store", store]
    assert not list(tmp_path.iterdir())


def test_project_install_merges_and_can_be_repeated(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    args = ["--client", "claude-code", "--store", "local terms.rl"]
    assert install.main(args) == 0
    preview = json.loads(capsys.readouterr().out)
    assert not list(tmp_path.iterdir())
    config = Path(".mcp.json")
    other = {"command": "other-tool"}
    original = json.dumps({"mcpServers": {"other": other}, "project": "demo"})
    config.write_text(original)
    assert install.main([*args, "--write"]) == 0
    result = json.loads(config.read_text())
    expected = {"type": "stdio", "command": "termline",
                "args": ["mcp", "--store", str(tmp_path / "local terms.rl")]}
    assert result == {"mcpServers": {"other": other, "termline": expected}, "project": "demo"}
    assert preview["mcpServers"]["termline"]["args"] == ["mcp", "--store", "local terms.rl"]
    skill = install.CLAUDE_SKILL
    guide = Path(__file__).resolve().parents[1] / "skills/termline/SKILL.md"
    assert skill.read_bytes() == guide.read_bytes()
    modified = [p.stat().st_mtime_ns for p in (config, skill, install_state.STATE)]
    assert install.main([*args, "--write"]) == 0
    assert modified == [p.stat().st_mtime_ns for p in (config, skill, install_state.STATE)]
    assert install.main(["--client", "claude-code", "--uninstall"]) == 0
    assert config.read_text() == original
    assert not skill.exists() and not install_state.STATE.exists()


@pytest.mark.parametrize("invalid", ["invalid JSON", "[]", '{"mcpServers":null}'])
def test_malformed_config_is_preserved(tmp_path, monkeypatch, invalid):
    monkeypatch.chdir(tmp_path)
    config = Path(".mcp.json")
    config.write_text(invalid)
    with pytest.raises(SystemExit):
        install.main(["--client", "claude-code", "--store", "team.rl", "--write"])
    assert config.read_text() == invalid and not Path(".claude").exists()


@pytest.mark.parametrize("symlink", [".mcp.json", ".claude", ".claude/skills/termline/SKILL.md", ".cache", ".cache/termline-agent/.gitignore"])
def test_write_stays_in_project(tmp_path, monkeypatch, symlink):
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.chdir(root)
    link = Path(symlink)
    link.parent.mkdir(parents=True, exist_ok=True)
    external = tmp_path / "external"
    link.symlink_to(external)
    with pytest.raises(SystemExit):
        install.main(["--client", "claude-code", "--store", "team.rl", "--write"])
    assert not external.exists() and link.is_symlink()


def test_home_is_not_a_project(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        install.main(["--client", "claude-code", "--store", "terms.rl", "--write"])
    assert not list(tmp_path.iterdir())


def test_shared_http_configuration(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    url = "http://127.0.0.1:8765/mcp"
    install.main(["--client", "claude-code", "--url", url, "--write"])
    assert json.loads(Path(".mcp.json").read_text())["mcpServers"]["termline"] == {"type": "http", "url": url}
    assert install.CLAUDE_SKILL.is_file()
    capsys.readouterr()
    install.main(["--client", "codex", "--url", url])
    assert tomllib.loads(capsys.readouterr().out)["mcp_servers"]["termline"] == {"url": url}


def test_codex_write_preserves_comments_and_remove_restores_bytes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    install.CODEX_CONFIG.parent.mkdir()
    original = '# Keep this comment\nmodel = "chosen-model"\n[mcp_servers.other]\ncommand = "other-tool"'
    install.CODEX_CONFIG.write_text(original)
    args = ["--client", "codex", "--store", "team.rl", "--write"]
    assert install.main(args) == 0
    written = install.CODEX_CONFIG.read_text()
    assert written.startswith(original)
    parsed = tomllib.loads(written)
    assert parsed["model"] == "chosen-model"
    assert parsed["mcp_servers"]["other"] == {"command": "other-tool"}
    assert parsed["mcp_servers"]["termline"]["args"][-1] == str(tmp_path / "team.rl")
    assert install.CODEX_SKILL.is_file()
    assert install.main(args) == 0
    assert install.CODEX_CONFIG.read_text() == written
    assert install.main(["--client", "codex", "--uninstall"]) == 0
    assert install.CODEX_CONFIG.read_text() == original


def test_reinstall_removes_an_earlier_session_start_notice(tmp_path, monkeypatch, capsys):
    """Earlier versions added a second SessionStart hook that counted waiting review items."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "termline.toml").write_text('store = "terms.rl"\n')
    current = install.hook_configuration

    def earlier(client, project):
        hooks = current(client, project)
        old = shlex.join([install.sys.executable, install.SAFE_PATH, "-m", "termline.notice", "--project",
                          str(project), "--review", install.command_names(client)["review"]])
        hooks["SessionStart"].append({"hooks": [{"type": "command", "command": old, "timeout": 3}]})
        return hooks

    args = ["--client", "both", "--project", str(root), "--write"]
    monkeypatch.setattr(install, "hook_configuration", earlier)
    assert install.main(args) == 0
    for path in (install.CLAUDE_HOOKS, install.CODEX_HOOKS):
        old, = [g["hooks"][0]["command"] for g in json.loads((root / path).read_text())["hooks"]["SessionStart"]
                if "termline.notice" in g["hooks"][0]["command"]]
        # Until termline is installed again, the earlier entry exits quietly.
        result = subprocess.run(shlex.split(old), cwd=root, text=True, capture_output=True, timeout=30)
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    monkeypatch.undo()
    assert install.main(args) == 0
    for path in (install.CLAUDE_HOOKS, install.CODEX_HOOKS):
        start = json.loads((root / path).read_text())["hooks"]["SessionStart"]
        assert [("termline.agent_hooks" in g["hooks"][0]["command"]) for g in start] == [True]
    capsys.readouterr()


def test_both_project_install_is_usable_from_another_directory(tmp_path, capsys):
    root = tmp_path / 'project "A" 한글'
    root.mkdir()
    (root / "termline.toml").write_text('store = "terms.rl"\n')
    original_hook = {"matcher": "Bash", "hooks": [{"type": "command", "command": "existing-check"}]}
    settings = root / install.CLAUDE_HOOKS
    settings.parent.mkdir()
    settings.write_text(json.dumps({"permissions": {"allow": ["Read"]}, "hooks": {"PostToolUse": [original_hook]}}))
    args = ["--client", "both", "--project", str(root), "--write"]
    assert install.main(args) == 0
    entries = [json.loads((root / install.CLAUDE_CONFIG).read_text())["mcpServers"]["termline"],
               tomllib.loads((root / install.CODEX_CONFIG).read_text())["mcp_servers"]["termline"]]
    for entry in entries:
        assert entry["args"] == [install.SAFE_PATH, "-m", "termline.mcp_server", "--project", str(root)]
        result = subprocess.run([entry["command"], *entry["args"][:3], "--help"],
                                cwd=tmp_path, text=True, capture_output=True, timeout=10)
        assert result.returncode == 0, result.stderr
        assert "--project" in result.stdout
    for client, path in [("claude-code", install.CLAUDE_HOOKS), ("codex", install.CODEX_HOOKS)]:
        hooks = json.loads((root / path).read_text())["hooks"]
        assert set(hooks) == {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"}
        assert re.fullmatch(hooks["PreToolUse"][-1]["matcher"], "Bash")
        assert not re.fullmatch(hooks["PreToolUse"][-1]["matcher"], "Write")
        matcher = hooks["PostToolUse"][-1]["matcher"]
        assert re.fullmatch(matcher, "Bash") and re.fullmatch(matcher, "Write")
        if client == "codex":
            assert re.fullmatch(matcher, "apply_patch") and re.fullmatch(matcher, "exec_command")
        for event, groups in hooks.items():
            commands = [shlex.split(g["hooks"][0]["command"]) for g in groups if "termline." in g["hooks"][0]["command"]]
            # One lifecycle hook per event; SessionStart has no separate review notice.
            expected = [[install.SAFE_PATH, "-m", "termline.agent_hooks", "--client", client, "--project", str(root)]]
            assert [command[1:] for command in commands] == expected
            assert not any("bypass" in " ".join(command) for command in commands)
    assert json.loads(settings.read_text())["hooks"]["PostToolUse"][0] == original_hook
    assert json.loads(settings.read_text())["permissions"] == {"allow": ["Read"]}
    files = [p for p in root.rglob("*") if p.is_file()]
    before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in files}
    assert install.main(args) == 0
    assert {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in files} == before
    capsys.readouterr()
    assert install.main(["--client", "both", "--project", str(root), "--status"]) == 0
    status = json.loads(capsys.readouterr().out)
    assert all(f["state"] == "present" for client in status.values() for f in client["managed_files"])
    assert (root / install_state.STATE).stat().st_mode & 0o777 == 0o600


def test_validation_of_both_clients_precedes_every_write(tmp_path):
    (tmp_path / "termline.toml").touch()
    config = tmp_path / install.CODEX_CONFIG
    config.parent.mkdir()
    bad = '# leave unchanged\n[mcp_servers.termline]\ncommand = "mine"\n'
    config.write_text(bad)
    with pytest.raises(SystemExit):
        install.main(["--client", "both", "--project", str(tmp_path), "--write"])
    assert config.read_text() == bad
    assert not (tmp_path / install.CLAUDE_CONFIG).exists()
    assert not (tmp_path / install.CLAUDE_SKILL).exists()
    assert not (tmp_path / install_state.STATE).exists()


def test_uninstall_preserves_later_other_settings_and_edited_skill(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "termline.toml").touch()
    assert install.main(["--client", "both", "--project", str(tmp_path), "--write"]) == 0
    config = json.loads(install.CLAUDE_CONFIG.read_text())
    config["mcpServers"]["later"] = {"command": "later"}
    install.CLAUDE_CONFIG.write_text(json.dumps(config))
    suffix = '\n[mcp_servers.later]\ncommand = "later"\n'
    install.CODEX_CONFIG.write_text(install.CODEX_CONFIG.read_text() + suffix)
    edited_skill = install.CODEX_SKILL.read_text() + "\nUser's amendment.\n"
    install.CODEX_SKILL.write_text(edited_skill)
    assert install.main(["--client", "both", "--uninstall"]) == 1
    assert json.loads(install.CLAUDE_CONFIG.read_text()) == {"mcpServers": {"later": {"command": "later"}}}
    assert tomllib.loads(install.CODEX_CONFIG.read_text()) == {"mcp_servers": {"later": {"command": "later"}}}
    assert install.CODEX_SKILL.read_text() == edited_skill
    assert not install.CLAUDE_SKILL.exists()
    assert not install.CLAUDE_HOOKS.exists() and not install.CODEX_HOOKS.exists()
    remaining = json.loads(install_state.STATE.read_text())["clients"]
    assert list(remaining) == ["codex"]
    assert list(remaining["codex"]) == [str(install.CODEX_SKILL)]


def test_update_to_no_hooks_removes_only_owned_hook_groups(tmp_path):
    (tmp_path / "termline.toml").touch()
    args = ["--client", "claude-code", "--project", str(tmp_path), "--write"]
    assert install.main(args) == 0
    path = tmp_path / install.CLAUDE_HOOKS
    data = json.loads(path.read_text())
    other = {"hooks": [{"type": "command", "command": "other-check"}]}
    data["hooks"]["Stop"].append(other)
    path.write_text(json.dumps(data))
    assert install.main([*args, "--no-hooks"]) == 0
    assert json.loads(path.read_text()) == {"hooks": {"Stop": [other]}}


def test_edited_owned_entry_is_not_overwritten_on_reinstall(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    args = ["--client", "claude-code", "--store", "terms.rl", "--write"]
    assert install.main(args) == 0
    data = json.loads(install.CLAUDE_CONFIG.read_text())
    data["mcpServers"]["termline"]["command"] = "my-termline"
    install.CLAUDE_CONFIG.write_text(json.dumps(data))
    original = install.CLAUDE_CONFIG.read_bytes()
    with pytest.raises(SystemExit):
        install.main(args)
    assert install.CLAUDE_CONFIG.read_bytes() == original


def test_partial_write_failure_restores_previous_files(tmp_path, monkeypatch):
    original = '{"mcpServers":{"other":{"command":"other"}}}'
    (tmp_path / install.CLAUDE_CONFIG).write_text(original)
    restore = install_state.restore_file
    def fail_skill(path, content):
        if path.name == "SKILL.md" and content is not None:
            raise OSError("simulated disk failure")
        return restore(path, content)
    monkeypatch.setattr(install_state, "restore_file", fail_skill)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        install.main(["--client", "claude-code", "--store", "terms.rl", "--write"])
    assert install.CLAUDE_CONFIG.read_text() == original
    assert not install.CLAUDE_SKILL.exists()
    assert not install_state.STATE.exists()


def test_preexisting_identical_entry_remains_user_owned(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    entry = {"type": "http", "url": "http://127.0.0.1:8765/mcp"}
    original = json.dumps({"mcpServers": {"termline": entry}})
    install.CLAUDE_CONFIG.write_text(original)
    assert install.main(["--client", "claude-code", "--url", entry["url"], "--write"]) == 0
    assert install.main(["--client", "claude-code", "--uninstall"]) == 0
    assert install.CLAUDE_CONFIG.read_text() == original


def test_concurrent_configuration_edit_is_not_overwritten(tmp_path):
    path = tmp_path / install.CLAUDE_CONFIG
    path.write_text("{}")
    def change_during_plan(content, name):
        path.write_text('{"user_edit":true}')
        return install_state.entry(content, name, ["mcpServers", "termline"], {"command": "termline"})
    with pytest.raises(ValueError, match="changed while preparing"):
        install_state.install(tmp_path, {"claude-code": {str(install.CLAUDE_CONFIG): (change_during_plan, ())}})
    assert path.read_text() == '{"user_edit":true}'
    assert not (tmp_path / install_state.STATE).exists()


def test_hook_install_requires_the_same_project_as_mcp(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "termline.toml").touch()
    with pytest.raises(SystemExit):
        install.main(["--client", "codex", "--url", "http://127.0.0.1:9876/mcp", "--hooks", "--write"])
    assert not install.CODEX_CONFIG.exists()


@pytest.mark.parametrize("existing_ignore", [None, "# Keep this comment\nuser-only.log\n!install.json"])
def test_install_journal_is_ignored_before_any_hook_runs(tmp_path, monkeypatch, existing_ignore):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)
    original = {"mcpServers": {"other": {"command": "other", "env": {"TEST_SECRET": "private-example"}}}}
    install.CLAUDE_CONFIG.write_text(json.dumps(original))
    if existing_ignore is not None:
        install_state.IGNORE.parent.mkdir(parents=True)
        install_state.IGNORE.write_text(existing_ignore)
    assert install.main(["--client", "claude-code", "--store", "team.rl", "--write"]) == 0
    assert "private-example" in install_state.STATE.read_text()
    ignored = install_state.IGNORE.read_text()
    assert ignored.endswith("*\n")
    if existing_ignore is not None:
        assert ignored.startswith(existing_ignore)
    status = subprocess.run(["git", "status", "--porcelain=v1", "--untracked-files=all"],
                            check=True, text=True, capture_output=True).stdout
    assert ".mcp.json" in status  # Ensure Git actually inspected untracked project files.
    assert "install.json" not in status and ".cache/termline-agent" not in status
    check = subprocess.run(["git", "check-ignore", str(install_state.STATE)],
                           check=True, text=True, capture_output=True)
    assert check.stdout.strip() == str(install_state.STATE)
    assert install.main(["--client", "claude-code", "--uninstall"]) == 0
    assert install_state.IGNORE.read_text() == ignored
    assert not install_state.STATE.exists()
