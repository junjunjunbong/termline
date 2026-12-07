"""Connect Claude Code and Codex to a project's shared termline vocabulary."""

import argparse
import json
import shlex
import sys
from importlib.resources import files
from pathlib import Path

from . import install_state as state
from .errors import plain_error
from .user_commands import CODEX_POLICY, command_names, project_skill


# https://code.claude.com/docs/en/mcp
# https://code.claude.com/docs/en/hooks
# https://developers.openai.com/codex/mcp/
# https://learn.chatgpt.com/docs/hooks
CLAUDE_CONFIG = Path(".mcp.json")
CLAUDE_SKILL = Path(".claude/skills/termline/SKILL.md")
# Hook commands hold this machine's paths, so they go in the unshared local settings.
CLAUDE_HOOKS = Path(".claude/settings.local.json")
CODEX_CONFIG = Path(".codex/config.toml")
CODEX_SKILL = Path(".agents/skills/termline/SKILL.md")
CODEX_HOOKS = Path(".codex/hooks.json")


def skill_text():
    resource = files("termline").joinpath("_agent_skill.md")
    if resource.is_file():
        return resource.read_text(encoding="utf-8")
    source = Path(__file__).resolve().parents[1] / "skills/termline/SKILL.md"
    return source.read_text(encoding="utf-8")


def project_target(relative):
    """Compatibility helper for callers of the original Claude installer."""
    root = Path.cwd().resolve()
    if root == Path.home().resolve():
        raise ValueError("Run --write in the project directory.")
    return state.target(root, relative)


def codex_snippet(entry):
    lines = ["[mcp_servers.termline]"]
    for key in ("url", "command", "args"):
        if key in entry:
            value = json.dumps(entry[key], ensure_ascii=False).replace("\x7f", "\\u007f")
            lines.append(f"{key} = {value}")
    return "\n".join(lines) + "\n"


# `python -m` would import a `termline` folder from the client's working
# directory (the documentation project) first; these flags leave it out.
SAFE_PATH = "-P" if sys.version_info >= (3, 11) else "-I"


def cli_command(root):
    """The termline CLI for this project, as the installed command skills run it."""
    return [sys.executable, SAFE_PATH, "-m", "termline", "--project", str(root)]


def hook_configuration(client, root):
    command = shlex.join([
        sys.executable, SAFE_PATH, "-m", "termline.agent_hooks", "--client", client,
        "--project", str(root),
    ])
    notice = shlex.join([
        sys.executable, SAFE_PATH, "-m", "termline.notice", "--project", str(root),
        "--review", command_names(client)["review"],
    ])
    result = {}
    shells = "Bash|exec_command|shell|shell_command" if client == "codex" else "Bash"
    for event in ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"):
        group = {"hooks": [{"type": "command", "command": command, "timeout": 8}]}
        if event == "PreToolUse":
            # Records only when a shell command starts, to tell its changes from others'.
            group["matcher"] = f"^({shells})$"
        if event == "PostToolUse":
            # The runtime compares corpus files; it never evaluates a shell tool's command text.
            group["matcher"] = ("^(Write|Edit|apply_patch|" + shells + ")$" if client == "codex"
                                else "^(Write|Edit|MultiEdit|" + shells + ")$")
        result[event] = [group]
    # A line for the person about the glossary items and document places waiting for review.
    result["SessionStart"].append({"hooks": [{"type": "command", "command": notice, "timeout": 3}]})
    return result


def specifications(clients, entry, root, with_hooks, project=False):
    result = {}
    text = skill_text()
    for client in clients:
        if client == "claude-code":
            config, skill, hooks = CLAUDE_CONFIG, CLAUDE_SKILL, CLAUDE_HOOKS
            specs = {str(config): (state.entry, (["mcpServers", "termline"], entry))}
        else:
            config, skill, hooks = CODEX_CONFIG, CODEX_SKILL, CODEX_HOOKS
            values = {k: v for k, v in entry.items() if k != "type"}
            specs = {str(config): (state.toml, (codex_snippet(values), values))}
        specs[str(skill)] = (state.file, (text,))
        if with_hooks:
            specs[str(hooks)] = (state.hooks, (hook_configuration(client, root),))
        if project:
            for path, kind in state.COMMAND_SKILLS[client].items():
                name = path.split("/")[2].removeprefix("termline-")
                content = project_skill(name, client, cli_command(root)) if kind == "skill" else CODEX_POLICY
                specs[path] = (state.file, (content,))
        result[client] = specs
    return result


def install_claude(entry):
    root = Path.cwd().resolve()
    project_target(CLAUDE_CONFIG)
    return state.install(root, specifications(["claude-code"], entry, root, False))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="termline install-agent", description=__doc__)
    parser.add_argument("--client", choices=("claude-code", "codex", "both", "print"), required=True)
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--store", type=Path, help="launch a stdio server for this store")
    target.add_argument("--url", help="connect to a running streamable HTTP server")
    target.add_argument("--project", type=Path, help="install in an existing termline project; enables hooks by default")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--write", action="store_true", help="write the selected clients' project settings")
    action.add_argument("--uninstall", action="store_true", help="remove unchanged files and entries owned by this installer")
    action.add_argument("--status", action="store_true", help="show managed files without changing settings")
    hooks = parser.add_mutually_exclusive_group()
    hooks.add_argument("--hooks", dest="hooks", action="store_true", default=None, help="install project lifecycle hooks")
    hooks.add_argument("--no-hooks", dest="hooks", action="store_false", help="install only MCP and the Agent Skill")
    args = parser.parse_args(argv)
    root = (args.project or Path.cwd()).expanduser().resolve()
    clients = ["claude-code", "codex"] if args.client == "both" else [args.client]
    try:
        if args.uninstall or args.status:
            if args.client == "print":
                raise ValueError("Choose a client for --status or --uninstall.")
            if args.status:
                print(state.dump(state.status(root, clients)), end="")
                return 0
            if root == Path.home().resolve():
                raise ValueError("Run --uninstall in the project directory.")
            changed, preserved = state.uninstall(root, clients)
            print(f"Removed termline's managed settings from {root} ({len(changed)} files changed).")
            for message in preserved:
                print(message, file=sys.stderr)
            return 1 if preserved else 0
        if not (args.store or args.url or args.project):
            raise ValueError("Supply --project, --store, or --url.")
        with_hooks = args.hooks if args.hooks is not None else args.project is not None
        if with_hooks and args.project is None:
            raise ValueError("--hooks requires --project so hooks and MCP use the same vocabulary.")
        if args.project and not root.is_dir():
            raise ValueError(f"No project folder at {root}.")
        started = (root / "termline.toml").is_file()
        if args.project:
            command = sys.executable
            server_args = [SAFE_PATH, "-m", "termline.mcp_server", "--project", str(root)]
        else:
            command = "termline"
            store = args.store.expanduser().resolve() if args.store and args.write and args.client != "print" else args.store
            server_args = ["mcp", "--store", str(store)]
        entry = {"type": "http", "url": args.url} if args.url else {
            "type": "stdio", "command": command, "args": server_args,
        }
        if args.client == "print":
            print(args.url or shlex.join([command, *server_args]))
            return 0
        if args.write:
            if root == Path.home().resolve():
                raise ValueError("Run --write in the project directory.")
            changed = state.install(root, specifications(clients, entry, root, with_hooks, args.project is not None))
            print(f"Installed termline for {', '.join(clients)} in {root} ({len(changed)} files changed).")
            if args.project:
                for client in clients:
                    names = command_names(client)
                    label = "Claude Code" if client == "claude-code" else "Codex"
                    print(f"{label}: {names['start']}, {names['review']} and {names['rename']}.")
                if not started:
                    print("Next, run the start command in your agent to choose the first terms.")
            if with_hooks:
                print("Hooks are configured; client trust and permissions remain unchanged.")
                if "codex" in clients:
                    print("In Codex, trust this project and review the installed hooks with /hooks.")
                if "claude-code" in clients:
                    print("In Claude Code, review project permissions and the new hooks with /hooks.")
            print("Open a new session in the project to load the configuration.")
        elif args.client == "codex":
            print("# Add to .codex/config.toml in your trusted project.")
            print(codex_snippet(entry), end="")
        elif args.client == "both":
            preview = {"claude-code": {"mcpServers": {"termline": entry}}, "codex": codex_snippet(entry)}
            if with_hooks:
                preview["hooks"] = {client: hook_configuration(client, root) for client in clients}
            print(state.dump(preview), end="")
        else:
            print(state.dump({"mcpServers": {"termline": entry}}), end="")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"termline install-agent: {plain_error(exc)}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
