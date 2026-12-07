"""Project-local, reversible ownership for the Agent installer."""

import copy
import json
import os
from pathlib import Path

from .atomic import atomic_open, restore_file

STATE = Path(".cache/termline-agent/install.json")
IGNORE = STATE.with_name(".gitignore")
BEGIN = "# >>> termline managed MCP configuration >>>"
END = "# <<< termline managed MCP configuration <<<"
# The skills people invoke: /termline-start in Claude Code and $termline-start in Codex.
COMMAND_SKILLS = {
    "claude-code": {f".claude/skills/termline-{name}/SKILL.md": "skill" for name in ("start", "review", "rename")},
    "codex": {path: kind for name in ("start", "review", "rename")
              for path, kind in ((f".agents/skills/termline-{name}/SKILL.md", "skill"),
                                 (f".agents/skills/termline-{name}/agents/openai.yaml", "policy"))},
}
OWNED_FILES = {
    # .claude/settings.json held hooks in earlier installs; keep it removable.
    "claude-code": {".mcp.json", ".claude/settings.json", ".claude/settings.local.json",
                    ".claude/skills/termline/SKILL.md", *COMMAND_SKILLS["claude-code"]},
    "codex": {".codex/config.toml", ".codex/hooks.json", ".agents/skills/termline/SKILL.md", *COMMAND_SKILLS["codex"]},
}


def target(root, relative):
    root = Path(root).resolve()
    relative = Path(relative)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Installer paths must stay inside the project.")
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f"Cannot install through a symbolic link: {relative}")
    if path.exists() and not path.is_file():
        raise ValueError(f"Expected a regular file at {relative}")
    return path


def read(path):
    return path.read_text(encoding="utf-8") if path.exists() else None


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def object_text(content, name):
    value = json.loads(content) if content is not None else {}
    if not isinstance(value, dict):
        raise ValueError(f"{name} must contain a JSON object.")
    return value


def load_state(root):
    content = read(target(root, STATE))
    if content is None:
        return {"version": 1, "clients": {}}
    value = object_text(content, STATE)
    if value.get("version") != 1 or not isinstance(value.get("clients"), dict):
        raise ValueError(f"Unsupported installer state in {STATE}.")
    for client, records in value["clients"].items():
        if client not in OWNED_FILES or not isinstance(records, dict) or set(records) - OWNED_FILES[client]:
            raise ValueError(f"Unexpected owned paths in {STATE}.")
    return value


def _prune(data, original, keys):
    """Remove only empty containers the installer created."""
    for size in range(len(keys), 0, -1):
        parent, old_parent = data, original
        for key in keys[:size - 1]:
            parent = parent.get(key, {})
            old_parent = old_parent.get(key, {}) if isinstance(old_parent, dict) else {}
        key = keys[size - 1]
        if parent.get(key) in ({}, []) and key not in old_parent:
            parent.pop(key, None)


def detach(content, record, name):
    """Remove an unchanged owned part, retaining unrelated user edits."""
    if content is None:
        return None
    if content == record["installed"]:
        return record["original"]
    kind = record["kind"]
    if kind == "file":
        raise ValueError(f"{name}: the installed file was edited; preserving it.")
    if kind == "toml":
        block = record["block"]
        if content.count(block) != 1:
            raise ValueError(f"{name}: the termline block was edited; preserving it.")
        return content.replace(block, "", 1)
    data = object_text(content, name)
    original = object_text(record["original"], name)
    if kind == "entry":
        keys = record["keys"]
        parent = data
        for key in keys[:-1]:
            parent = parent.get(key)
            if not isinstance(parent, dict):
                raise ValueError(f"{name}: the termline configuration was edited; preserving it.")
        if parent.get(keys[-1]) != record["value"]:
            raise ValueError(f"{name}: the termline configuration was edited; preserving it.")
        del parent[keys[-1]]
        _prune(data, original, keys[:-1])
    elif kind == "hooks":
        hooks = data.get("hooks")
        if not isinstance(hooks, dict):
            raise ValueError(f"{name}: the termline hooks were edited; preserving them.")
        for event, groups in record["added"].items():
            current = hooks.get(event)
            if not isinstance(current, list) or any(current.count(group) != 1 for group in groups):
                raise ValueError(f"{name}: the {event} termline hook was edited; preserving it.")
        for event, groups in record["added"].items():
            for group in groups:
                hooks[event].remove(group)
            _prune(data, original, ["hooks", event])
        _prune(data, original, ["hooks"])
    else:
        raise ValueError(f"Unknown installer record for {name}.")
    return dump(data)


def entry(content, name, keys, value):
    data = object_text(content, name)
    parent = data
    for key in keys[:-1]:
        parent = parent.setdefault(key, {})
        if not isinstance(parent, dict):
            raise ValueError(f"{name}: {'.'.join(keys[:-1])} must be an object.")
    if keys[-1] in parent:
        if parent[keys[-1]] == value:
            return content, None  # An identical pre-existing entry remains user-owned.
        raise ValueError(f"{name}: an existing termline entry conflicts; preserving it.")
    parent[keys[-1]] = value
    return dump(data), {"kind": "entry", "keys": keys, "value": value}


def hooks(content, name, wanted):
    data = object_text(content, name)
    table = data.setdefault("hooks", {})
    if not isinstance(table, dict):
        raise ValueError(f"{name}: hooks must be an object.")
    added = {}
    for event, groups in wanted.items():
        current = table.setdefault(event, [])
        if not isinstance(current, list):
            raise ValueError(f"{name}: hooks.{event} must be a list.")
        for group in groups:
            if group not in current:
                current.append(copy.deepcopy(group))
                added.setdefault(event, []).append(group)
    if not added:
        return content, None
    return dump(data), {"kind": "hooks", "added": added}


def file(content, name, wanted):
    if content is not None:
        if content == wanted:
            return content, None
        raise ValueError(f"{name}: an existing skill conflicts; preserving it.")
    return wanted, {"kind": "file"}


def toml(content, name, wanted, values):
    try:
        import tomllib
    except ImportError:
        from ._vendor import tomli as tomllib
    text = content or ""
    data = tomllib.loads(text)
    servers = data.get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise ValueError(f"{name}: mcp_servers must be a table.")
    if "termline" in servers:
        if servers["termline"] == values:
            return content, None
        raise ValueError(f"{name}: an existing termline entry conflicts; preserving it.")
    if BEGIN in text or END in text:
        raise ValueError(f"{name}: an unowned termline block exists; preserving it.")
    block = ("\n" if text and not text.endswith("\n") else "") + "\n" + BEGIN + "\n" + wanted + END + "\n"
    result = text + block
    # Appending a table to an unusual TOML document can redefine an inline table.
    if tomllib.loads(result).get("mcp_servers", {}).get("termline") != values:
        raise ValueError(f"Could not add termline to {name}.")
    return result, {"kind": "toml", "block": block}


def publish(root, changes, expected=None):
    """Validate every path first; restore files if publication fails partway."""
    paths = {name: target(root, name) for name in changes}
    before = {name: path.read_bytes() if path.exists() else None for name, path in paths.items()}
    for name, content in (expected or {}).items():
        wanted = content.encode("utf-8") if content is not None else None
        if name in before and before[name] != wanted:
            raise ValueError(f"{name} changed while preparing installation; retry after reviewing it.")
    published = []
    try:
        for name, content in changes.items():
            path = paths[name]
            encoded = content.encode("utf-8") if content is not None else None
            if encoded == before[name]:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            published.append(name)
            if name == str(STATE) and content is not None:
                # Backups can contain private MCP configuration. Set mode before publication.
                with atomic_open(path, "w", encoding="utf-8") as stream:
                    os.fchmod(stream.fileno(), 0o600)
                    stream.write(content)
            else:
                restore_file(path, encoded)
    except BaseException:
        for name in reversed(published):
            restore_file(paths[name], before[name])
        raise
    return published


def install(root, specifications):
    expected = {str(STATE): read(target(root, STATE))}
    ignored = read(target(root, IGNORE))
    expected[str(IGNORE)] = ignored
    state = load_state(root)
    changes = {}
    for client, specs in specifications.items():
        previous = state["clients"].get(client, {})
        if not isinstance(previous, dict):
            raise ValueError("Malformed installer client state.")
        owned = {}
        for name in dict.fromkeys([*previous, *specs]):
            current = read(target(root, name))
            expected[name] = current
            base = detach(current, previous[name], name) if name in previous else current
            if name in specs:
                operation, args = specs[name]
                after, record = operation(base, name, *args)
                if record is not None:
                    owned[name] = {**record, "original": base, "installed": after}
            else:
                after = base
            if after != current:
                changes[name] = after
        state["clients"][client] = owned
    # The journal can include original MCP configuration. Hide it before publication,
    # including in projects that do not otherwise ignore .cache. Preserve prior rules.
    if ignored is None or not ignored.splitlines() or ignored.splitlines()[-1].strip() != "*":
        prefix = ignored or ""
        changes[str(IGNORE)] = prefix + ("" if not prefix or prefix.endswith("\n") else "\n") + "*\n"
    changes[str(STATE)] = dump(state)
    return publish(root, changes, expected)


def uninstall(root, clients):
    expected = {str(STATE): read(target(root, STATE))}
    state = load_state(root)
    changes, preserved = {}, []
    for client in clients:
        owned = state["clients"].get(client, {})
        remaining = {}
        for name, record in owned.items():
            try:
                current = read(target(root, name))
                expected[name] = current
                after = detach(current, record, name)
            except (OSError, ValueError) as exc:
                preserved.append(str(exc))
                remaining[name] = record
                continue
            if after != current:
                changes[name] = after
        if remaining:
            state["clients"][client] = remaining
        else:
            state["clients"].pop(client, None)
    state_path = target(root, STATE)
    if state_path.exists():
        changes[str(STATE)] = dump(state) if state["clients"] else None
    return publish(root, changes, expected), preserved


def status(root, clients):
    state = load_state(root)
    result = {}
    for client in clients:
        records = []
        for name, record in state["clients"].get(client, {}).items():
            try:
                current = read(target(root, name))
                detach(current, record, name)
                value = "present" if current is not None else "missing"
            except (OSError, ValueError):
                value = "edited"
            records.append({"path": name, "state": value})
        result[client] = {"managed_files": records, "hook_trust": "managed by the client"}
    return result
