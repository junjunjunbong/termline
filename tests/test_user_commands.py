"""People use three commands in every client: start, review and rename.

These tests install the commands the way a person does and run the exact steps
each installed command tells the agent to run, from start to an applied diff.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

from termline import install, install_state, user_commands

ROOT = Path(__file__).resolve().parents[1]
QUICKSTART = ROOT / "examples/quickstart/docs"
NAMES = ("start", "review", "rename")


def test_plugin_commands_are_rendered_from_the_shared_steps():
    commands = ROOT / "plugin/commands"
    assert {p.stem for p in commands.glob("*.md")} == set(NAMES)
    for name in NAMES:
        assert (commands / f"{name}.md").read_text(encoding="utf-8") == user_commands.plugin_command(name), (
            "Run python -m termline.user_commands after editing termline/commands/*.md.")


@pytest.mark.parametrize("client", ["claude-code", "codex"])
def test_rendered_commands_name_the_same_steps_in_every_client(client):
    command = ["/usr/bin/python3", "-P", "-m", "termline", "--project", "/work/my docs"]
    prefix = shlex.join(command)
    names = user_commands.command_names(client)
    for name in NAMES:
        skill = user_commands.project_skill(name, client, command)
        plugin = user_commands.plugin_command(name)
        frontmatter = skill.split("---\n")[1]
        assert f"name: termline-{name}\n" in frontmatter
        assert ("disable-model-invocation: true" in frontmatter) == (client == "claude-code")
        assert "{{" not in skill and "{{" not in plugin
        # The steps are identical; only the command prefix and the names people type differ.
        normalized = skill.split("---\n", 2)[2].replace(prefix, "TERMLINE")
        for other in NAMES:
            normalized = normalized.replace(names[other], other.upper())
        expected = plugin.split("---\n", 2)[2].replace(user_commands.PLUGIN_PREFIX, "TERMLINE")
        for other in NAMES:
            expected = expected.replace(f"/termline:{other}", other.upper())
        strip = re.compile(r"If the person named a folder.*?open project\. |`\$ARGUMENTS`|the person's request")
        assert strip.sub("", normalized) == strip.sub("", expected)
    for name in NAMES:
        text = user_commands.project_skill(name, client, command)
        assert "Ask for explicit confirmation in chat before writing" in text
        assert f"{prefix} review apply SESSION --token TOKEN" in text
        assert all(old not in text for old in ("termline_context", "termline_gaps", "termline_plan", "termline_why"))
        if name != "rename":
            assert f"{prefix} review continue SESSION" in text
    assert "apply" not in names


def installed(tmp_path, client):
    project = tmp_path / "team handbook"
    shutil.copytree(QUICKSTART, project / "notes")
    assert install.main(["--client", client, "--project", str(project), "--write"]) == 0
    return project


def skill_prefix(project, client, name):
    base = ".claude/skills" if client == "claude-code" else ".agents/skills"
    text = (project / base / f"termline-{name}/SKILL.md").read_text(encoding="utf-8")
    block = re.search(r"```sh\n(.+?)\n```", text).group(1)
    words = shlex.split(block)
    return words[:words.index("--project") + 2]


def choices(items):
    """A person's chat answer: take the suggested replacement where there is one, keep the rest."""
    return ", ".join(f"{n} change" if item.get("replacement") and not item.get("names") else f"{n} keep"
                     for n, item in enumerate(items, start=1))


def runner(prefix, cwd):
    # The reviewer's name comes from --decided-by, not from this machine's Git identity.
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

    def run(*args, stdin=None, raw=False):
        result = subprocess.run([*prefix, *args], input=stdin, text=True, capture_output=True, cwd=cwd, timeout=120,
                                env=env)
        assert result.returncode == 0, result.stderr
        return result.stdout if raw else json.loads(result.stdout)
    return run


@pytest.mark.parametrize("client", ["claude-code", "codex"])
def test_install_offers_three_commands_before_start(tmp_path, capsys, client):
    project = installed(tmp_path, client)
    printed = capsys.readouterr().out
    names = user_commands.command_names(client)
    assert f"{names['start']}, {names['review']} and {names['rename']}" in printed
    assert "run the start command" in printed
    paths = install_state.COMMAND_SKILLS[client]
    assert all((project / path).is_file() for path in paths)
    if client == "codex":
        policy = project / ".agents/skills/termline-review/agents/openai.yaml"
        assert policy.read_text() == "policy:\n  allow_implicit_invocation: false\n"
    assert not (project / "termline.toml").exists()
    # Hooks run before start and say what to do instead of failing.
    settings = project / (install.CLAUDE_HOOKS if client == "claude-code" else install.CODEX_HOOKS)
    hooks = json.loads(settings.read_text())["hooks"]
    commands = [group["hooks"][0]["command"] for group in hooks["SessionStart"]]
    assert not any("termline.notice" in c for c in commands) and any("termline.agent_hooks" in c for c in commands)
    started = subprocess.run(shlex.split(next(c for c in commands if "agent_hooks" in c)), text=True,
                             input=json.dumps({"hook_event_name": "SessionStart", "session_id": "s", "cwd": str(project)}),
                             capture_output=True, timeout=30)
    assert names["start"] in json.loads(started.stdout)["systemMessage"]
    assert install.main(["--client", client, "--project", str(project), "--uninstall"]) == 0
    assert not any((project / path).exists() for path in paths)


@pytest.mark.parametrize("client", ["claude-code", "codex"])
def test_start_review_rename_end_to_end_with_installed_skills(tmp_path, client):
    project = installed(tmp_path, client)
    run = runner(skill_prefix(project, client, "start"), project)
    for name in NAMES:
        assert skill_prefix(project, client, name) == skill_prefix(project, client, "start")

    # start: choose the shared standards, then continue to their document updates.
    inventory = run("start")
    assert "notes/en/evaluation.md" in inventory["markdown"] and (project / "termline.toml").is_file()
    assert not any(path.startswith((".agents", ".claude", ".codex")) for path in inventory["markdown"])
    findings = [
        {"kind": "variants", "definition": "A set of examples scored together.",
         "forms": [{"lang": "en", "text": "evaluation batch"}, {"lang": "en", "text": "test batch"},
                   {"lang": "ko", "text": "평가 묶음"}, {"lang": "ko", "text": "시험 묶음"}]},
        {"kind": "new", "lang": "en", "text": "release gate", "definition": "The check before publishing."},
    ]
    first = run("review", "prepare", "--findings", "-", stdin=json.dumps(findings))
    assert first["mode"] == "start" and len(first["items"]) == 2
    line = ", ".join(
        f"{i['number']} standards " + json.dumps({"en": "evaluation batch", "ko": "평가 묶음"}, ensure_ascii=False)
        if i["kind"] == "variants" else f"{i['number']} approve" for i in first["items"])
    decided = run("review", "decide", first["session"], "--line", line, "--decided-by", "Editor")
    assert decided["decided"] == 2
    summary = run("review", "status", first["session"])
    assert {"evaluation batch", "평가 묶음", "release gate"} <= set(summary["standards"])
    assert "review" in summary["next"] and summary["places"] > 0
    before = {p: p.read_bytes() for p in project.joinpath("notes").rglob("*.md")}
    assert {p: p.read_bytes() for p in project.joinpath("notes").rglob("*.md")} == before

    documents = run("review", "continue", first["session"])
    assert documents["mode"] == "documents"
    assert documents["previous"] == first["session"] and documents["reviewer"] == "Editor"
    assert run("review", "continue", first["session"])["session"] == documents["session"]
    if documents["items"]:
        run("review", "decide", documents["session"], "--decided-by", "Editor", "--line", choices(documents["items"]))
    preview = run("review", "status", documents["session"])
    assert preview["changes"] and "confirm the preview" in preview["message"]
    assert {p: p.read_bytes() for p in project.joinpath("notes").rglob("*.md")} == before
    applied = run("review", "apply", documents["session"], "--token", preview["token"])
    assert applied["applied"] and applied["diff_summary"]
    korean = (project / "notes/ko/evaluation.md").read_text()
    assert "시험 묶음" not in korean and "평가 묶음" in korean
    assert run("review", "prepare", "--documents", raw=True).startswith("Nothing to apply.")

    # review uses the same continuation when no glossary choices or edits remain.
    scan = run("review", "scan")
    assert scan["glossary_items"] == 0
    terms = run("review", "prepare")
    assert terms["items"] == []
    clean = run("review", "continue", terms["session"])
    assert clean["ready"] is False and clean["next_step"] is None

    # rename: record the new name, review its passages, apply after confirmation.
    renamed = run("rename", "evaluation batch", "evaluation set", "--lang", "en", "--decided-by", "Editor")
    change = renamed["change"]
    assert renamed["decision"]["decided_by"] == "Editor" and renamed["affected"]["en"] > 0
    assert "evaluation set" not in (project / "notes/en/evaluation.md").read_text()
    page = run("review", "prepare", "--change", change)
    assert page["mode"] == "rename"
    if page["items"]:
        run("review", "decide", page["session"], "--decided-by", "Editor", "--line", choices(page["items"]))
    preview = run("review", "status", page["session"])
    run("review", "apply", page["session"], "--token", preview["token"])
    english = (project / "notes/en/evaluation.md").read_text()
    assert "Prepare an evaluation set" in english
