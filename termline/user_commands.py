"""The three commands people use, rendered for every client from one source.

People remember start, review and rename. Claude Code's plugin shows them as
/termline:start, /termline:review and /termline:rename. A project installation
adds them as skills: /termline-start in Claude Code and $termline-start in Codex.
Each rendering runs the same steps from termline/commands/*.md.
"""

import json
import shlex
import sys
from pathlib import Path

NAMES = ("start", "review", "rename")
DESCRIPTIONS = {
    "start": "Set up the project's shared terms, choose the first standards, then review the document updates.",
    "review": "Check every document against the glossary, settle open terminology questions, "
              "then update the documents after you approve the diff.",
    "rename": "Rename a term across the project and update the documents after you approve the diff.",
}
HINTS = {"start": "[folder]", "review": "[file or folder]", "rename": "<old> -> <new> [language]"}
PLUGIN_PREFIX = 'sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}"'
PLUGIN_COMMANDS = Path(__file__).resolve().parents[1] / "plugin/commands"
CODEX_POLICY = "policy:\n  allow_implicit_invocation: false\n"


def command_names(client, plugin=False):
    """How a person types each command in this client."""
    if plugin:
        return {name: f"/termline:{name}" for name in NAMES}
    sigil = "$" if client == "codex" else "/"
    return {name: f"{sigil}termline-{name}" for name in NAMES}


def body(name, prefix, client, plugin=False):
    from importlib.resources import files

    text = files("termline").joinpath("commands", name + ".md").read_text(encoding="utf-8")
    # Every entry point uses the same human decisions and exact-diff approval steps.
    for section in ("terms", "documents"):
        shared = files("termline").joinpath("commands", "_" + section + ".md").read_text(encoding="utf-8")
        text = text.replace("{{" + section + "}}", shared.rstrip())
    request = "`$ARGUMENTS`" if client == "claude-code" else "the person's request"
    values = {
        **command_names(client, plugin),
        "termline": prefix,
        "arguments": request,
        "folder": ("If the person named a folder in `$ARGUMENTS`, append it as one quoted `--folder FOLDER` "
                   "after `start`; termline then keeps the project in that folder of the open project. "
                   if plugin else ""),
        "path": (f"If {request} names a file or folder, append it as one quoted project-relative "
                 "`--path PATH` to both `review scan` and `review prepare`. The document stage inherits "
                 "this scope; glossary decisions still define the shared project vocabulary. "),
    }
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    if "{{" in text:
        raise ValueError(f"Unfilled placeholder in the {name} command.")
    return text


def frontmatter(fields):
    lines = []
    for key, value in fields.items():
        # JSON strings are valid YAML scalars, so descriptions may hold any punctuation.
        text = "true" if value is True else value if key == "name" else json.dumps(value, ensure_ascii=False)
        lines.append(f"{key}: {text}\n")
    return "---\n" + "".join(lines) + "---\n\n"


def plugin_command(name):
    """The Markdown for /termline:<name> in Claude Code's plugin."""
    return frontmatter({"description": DESCRIPTIONS[name], "argument-hint": HINTS[name],
                        "disable-model-invocation": True}) + body(name, PLUGIN_PREFIX, "claude-code", plugin=True)


def project_skill(name, client, command):
    """The SKILL.md for termline-<name> in a project installation; `command` runs the termline CLI."""
    prefix = shlex.join(command)
    fields = {"name": f"termline-{name}", "description": DESCRIPTIONS[name]}
    if client == "claude-code":
        if name != "start":
            fields["argument-hint"] = HINTS[name]
        # https://code.claude.com/docs/en/skills#control-who-invokes-a-skill
        fields["disable-model-invocation"] = True
    return frontmatter(fields) + body(name, prefix, client)


def write_plugin_commands(directory=PLUGIN_COMMANDS):
    directory.mkdir(parents=True, exist_ok=True)
    for name in NAMES:
        (directory / f"{name}.md").write_text(plugin_command(name), encoding="utf-8")


if __name__ == "__main__":
    # Regenerate plugin/commands after editing termline/commands/*.md.
    write_plugin_commands(Path(sys.argv[1]) if len(sys.argv) > 1 else PLUGIN_COMMANDS)
