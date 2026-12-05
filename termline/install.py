"""Print an MCP client configuration or install it in the current Claude Code project."""

import argparse
import json
import shlex
import tempfile
from importlib.resources import files
from pathlib import Path


# Project configuration and skill discovery formats:
# https://code.claude.com/docs/en/mcp
# https://code.claude.com/docs/en/skills
# https://developers.openai.com/codex/mcp/
CLAUDE_CONFIG = Path(".mcp.json")
CLAUDE_SKILL = Path(".claude/skills/termline/SKILL.md")


def skill_text():
    resource = files("termline").joinpath("_agent_skill.md")
    if resource.is_file():
        return resource.read_text(encoding="utf-8")
    # Editable install or source checkout. Wheels include this as _agent_skill.md.
    source = Path(__file__).resolve().parents[1] / "skills/termline/SKILL.md"
    return source.read_text(encoding="utf-8")


def project_target(relative):
    path = Path.cwd()
    if path == Path.home().resolve():
        raise ValueError("Run --write in the project directory.")
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"Cannot install through a symbolic link: {relative}")
    if path.exists() and not path.is_file():
        raise ValueError(f"Expected a regular file at {relative}")
    return path


def write_text(path, content):
    if path.is_file() and path.read_text(encoding="utf-8") == content:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    staged = Path(temp.name)
    try:
        with temp:
            temp.write(content)
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


def install_claude(entry):
    config = project_target(CLAUDE_CONFIG)
    skill = project_target(CLAUDE_SKILL)
    data = json.loads(config.read_text(encoding="utf-8")) if config.exists() else {}
    if not isinstance(data, dict) or not isinstance(data.setdefault("mcpServers", {}), dict):
        raise ValueError(".mcp.json must contain an object with an mcpServers object.")
    data["mcpServers"]["termline"] = entry
    write_text(skill, skill_text())
    write_text(config, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="termline install-agent", description=__doc__)
    parser.add_argument("--client", choices=("claude-code", "codex", "print"), required=True)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--store", type=Path, help="launch a stdio server for this store")
    target.add_argument("--url", help="connect to a running streamable HTTP server")
    parser.add_argument("--write", action="store_true", help="install project files for Claude Code")
    args = parser.parse_args(argv)
    server_args = ["mcp", "--store", str(args.store)]
    command = "termline"
    if args.client == "print":
        print(args.url or shlex.join([command, *server_args]))
    elif args.client == "codex":
        print("# Add to .codex/config.toml in your trusted project.")
        print("[mcp_servers.termline]")
        if args.url:
            print(f"url = {json.dumps(args.url, ensure_ascii=False)}")
        else:
            print(f"command = {json.dumps(command)}")
            print("args = " + json.dumps(server_args, ensure_ascii=False).replace("\x7f", "\\u007f"))
    else:
        entry = {"type": "http", "url": args.url} if args.url else {
            "type": "stdio", "command": command, "args": server_args
        }
        if args.write:
            try:
                install_claude(entry)
            except (OSError, ValueError) as exc:
                parser.exit(2, f"termline install-agent: {exc}\n")
            print(f"Installed {CLAUDE_CONFIG} and {CLAUDE_SKILL}. Reopen the project in Claude Code.")
        else:
            print(json.dumps({"mcpServers": {"termline": entry}}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
