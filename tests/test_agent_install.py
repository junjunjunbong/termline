import json
import shlex
from pathlib import Path

import pytest

try:
    import tomllib
except ImportError:
    import tomli as tomllib

from termline import install


@pytest.mark.parametrize("write", [False, True])
def test_codex_and_print_leave_project_untouched(tmp_path, monkeypatch, capsys, write):
    monkeypatch.chdir(tmp_path)
    store = 'stores/team "A" 한글.rl'
    options = ["--store", store] + (["--write"] if write else [])
    assert install.main(["--client", "print", *options]) == 0
    expected = ["termline", "mcp", "--store", store]
    assert shlex.split(capsys.readouterr().out) == expected
    assert install.main(["--client", "codex", *options]) == 0
    snippet = capsys.readouterr().out
    assert ".codex/config.toml" in snippet and "[mcp_servers.termline]" in snippet
    entry = tomllib.loads(snippet)["mcp_servers"]["termline"]
    assert [entry["command"], *entry["args"]] == expected
    assert not list(tmp_path.iterdir())


def test_project_install_merges_and_can_be_repeated(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    args = ["--client", "claude-code", "--store", "local terms.rl"]
    assert install.main(args) == 0
    preview = json.loads(capsys.readouterr().out)
    assert not list(tmp_path.iterdir())
    config = Path(".mcp.json")
    other = {"command": "other-tool"}
    config.write_text(json.dumps({"mcpServers": {"other": other}, "project": "demo"}))
    assert install.main([*args, "--write"]) == 0
    result = json.loads(config.read_text())
    assert result == {"mcpServers": {"other": other, **preview["mcpServers"]}, "project": "demo"}
    assert preview["mcpServers"]["termline"] == {"type": "stdio", "command": "termline",
                                                 "args": ["mcp", "--store", "local terms.rl"]}
    skill = Path(".claude/skills/termline/SKILL.md")
    guide = Path(__file__).resolve().parents[1] / "skills/termline/SKILL.md"
    assert skill.read_bytes() == guide.read_bytes()
    modified = [p.stat().st_mtime_ns for p in (config, skill)]
    assert install.main([*args, "--write"]) == 0
    assert modified == [p.stat().st_mtime_ns for p in (config, skill)]


@pytest.mark.parametrize("invalid", ["invalid JSON", "[]", '{"mcpServers":null}'])
def test_malformed_config_is_preserved(tmp_path, monkeypatch, invalid):
    monkeypatch.chdir(tmp_path)
    config = Path(".mcp.json")
    config.write_text(invalid)
    with pytest.raises(SystemExit):
        install.main(["--client", "claude-code", "--store", "team.rl", "--write"])
    assert config.read_text() == invalid and not Path(".claude").exists()


@pytest.mark.parametrize("symlink", [".mcp.json", ".claude", ".claude/skills/termline/SKILL.md"])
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
