"""Project-scoped lifecycle adapters for Claude Code and Codex.

Hooks advise the agent; they never approve terminology or edit documents.
State is local to a client session and is not a shared source of decisions.

When a turn starts, every configured Markdown document is fingerprinted by
size and timestamps, and original text is kept for a bounded set. Each hook
first appends a line to its session's event log. A changed document belongs to
this session when this session's file tool named it, or when it changed while
one of this session's shell commands ran and no other session's tool wrote that
exact content; other changes are listed, not corrected. Findings in text the turn changed may be corrected once. Findings
elsewhere in a document, findings whose original is unknown, and mentions the
vocabulary reserves for a person are reported without a correction request.
A check that passes is silent; a failed, timed-out or skipped check is recorded
and reported. Vocabulary is added to requests only with context_injection = "auto".
"""

import time

_STARTED = time.monotonic()  # Before the imports below, which take part of the budget.

import argparse  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import signal  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from bisect import bisect_right  # noqa: E402
from contextlib import contextmanager  # noqa: E402
from difflib import SequenceMatcher  # noqa: E402
from itertools import accumulate  # noqa: E402
from pathlib import Path  # noqa: E402

from . import api  # noqa: E402
from .atomic import atomic_open  # noqa: E402
from .check import corpus_language  # noqa: E402
from .decisions import using_project  # noqa: E402
from .errors import plain_error  # noqa: E402
from .ingest import SKIPPED_DIRECTORIES, decoded, eligible  # noqa: E402
from .project import Project, context_injection  # noqa: E402
from .task_context import task_context  # noqa: E402
from .user_commands import command_names  # noqa: E402

MAX_FILE_BYTES = 256 * 1024             # largest document read, kept or checked
MAX_SNAPSHOT_BYTES = 8 * 1024 * 1024    # original text kept when a turn starts
MAX_FILES = 2000                        # documents whose original text is kept
MAX_INDEX_FILES = 100_000               # documents fingerprinted for change detection
MAX_STATE_BYTES = 64 * 1024 * 1024
LOG_READ_BYTES = 512 * 1024             # end of this session's event log read per hook
PEER_LOG_BYTES = 256 * 1024             # end of another session's event log read for its claims
MAX_STORED_FINDINGS = 20
MAX_EVENT_BYTES = 2 * 1024 * 1024
OUTPUT_CHARS = 6000
# Seconds since the hook process started. The client stops a hook after 8.
HOOK_SECONDS = 7
WALK_SECONDS = 3.0                      # stop fingerprinting; detection is then partial
CAPTURE_SECONDS = 4.0                   # stop keeping original text at turn start
CHECK_SECONDS = 4.5                     # start no read or check; the rest continue next event
REVIEW_SECONDS = 6.0                    # stop reviewing; leave time to save the record
GIT_SECONDS = 2.0
RACY_NS = 2_000_000_000                 # coarse timestamps cannot separate edits this close
CLOCK_SLACK_NS = 50_000_000             # file times may lag the clock read by a hook
IDLE_COMPACT_SECONDS = 24 * 3600        # idle records drop fingerprints, kept text and event logs
IDLE_DELETE_SECONDS = 30 * 24 * 3600    # Claude Code's default transcript retention
STAGED_SECONDS = 3600                   # an interrupted write leaves a staged or orphan file
CLAIM_SECONDS = 24 * 3600               # other sessions this recent can explain a change
CLEANUP_SECONDS = 0.5
MOVE_CANDIDATES = 20                    # vanished documents compared by content with a new one
MOVE_SIMILARITY = 0.5
IGNORED = SKIPPED_DIRECTORIES  # includes agent settings and skills, which are not documents
FIXABLE = {"deprecated", "forbidden", "synonym_drift", "kept_spelling"}
EVENTS = {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"}
SHELL_TOOLS = {"Bash", "exec_command", "shell", "shell_command"}
MARKDOWN = (".md", ".markdown")
RECORD = re.compile(r"([0-9a-f]{64})(\.json|\.index\.json|\.text\.json|\.log|\.lock)")
COMPANIONS = (".index.json", ".text.json", ".log")
STAGED_NAME = re.compile(r"\.[0-9a-f]{32}\.tmp")
FAST_INCLUDE = re.compile(r"\*\*/\*(\.[A-Za-z0-9_-]+)")
MAX_IMPORT_BYTES = 32 * 1024 * 1024    # largest document compared with a commit Git brought in


class HookDeadline(Exception):
    """The hook's hard time budget expired."""


class Budget:
    """Time since the hook process started; each phase stops within it."""

    def __init__(self, started=None):
        self.started = time.monotonic() if started is None else started
        self.expired = False

    def spent(self):
        return time.monotonic() - self.started

    def walking(self):
        return not self.expired and self.spent() < WALK_SECONDS

    def capturing(self):
        return not self.expired and self.spent() < CAPTURE_SECONDS

    def checking(self):
        return not self.expired and self.spent() < CHECK_SECONDS


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def session_directory(project):
    directory = project.root / ".cache" / "termline-agent" / "sessions"
    for part in (project.root / ".cache", directory.parent, directory):
        if part.is_symlink():
            raise ValueError("termline session state cannot use symbolic links")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    ignore = directory.parent / ".gitignore"
    if ignore.is_symlink():
        raise ValueError("termline session ignore file cannot be a symbolic link")
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    return directory


class Session:
    """A session's small record plus fingerprint, original-text, event-log and lock files."""

    def __init__(self, directory, client, session_id):
        # Never accept a session identifier as a path component.
        self.name = digest(client + ":" + session_id)
        self.directory = directory
        self.state = directory / (self.name + ".json")
        self.index = directory / (self.name + ".index.json")
        self.text = directory / (self.name + ".text.json")
        self.log = directory / (self.name + ".log")
        self.lock = directory / (self.name + ".lock")
        for path in (self.state, self.index, self.text, self.log, self.lock):
            if path.is_symlink():
                raise ValueError("termline session state cannot be a symbolic link")


def load_json(path, limit=MAX_STATE_BYTES):
    if not path.exists():
        return None
    if path.stat().st_size > limit:
        raise ValueError("termline session state exceeds its size limit")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("termline session state must be an object")
    return value


def save_json(path, value):
    with atomic_open(path, "w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False)
    path.chmod(0o600)


def append_log(session, entry):
    """Record a hook event before taking any lock; small appends do not interleave."""
    line = (json.dumps(entry, ensure_ascii=False) + "\n").encode()
    try:
        fd = os.open(session.log, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except OSError:
        return
    try:
        os.write(fd, line)
    except OSError:
        pass
    finally:
        os.close(fd)


def read_log(path, since, limit=LOG_READ_BYTES):
    """Entries at or after `since` from the end of a session's event log."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return []
    with os.fdopen(fd, "rb") as stream:
        size = os.fstat(stream.fileno()).st_size
        stream.seek(max(0, size - limit))
        lines = stream.read(limit).split(b"\n")
    if size > limit:
        lines = lines[1:]  # The first line may be cut.
    entries = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get("t"), int) and entry["t"] >= since:
            entries.append(entry)
    return entries


class Activity:
    """The changes one session's tool calls explain, from its event log."""

    def __init__(self, entries, since):
        self.named = {}     # path -> fingerprints right after this session's file tools wrote it
        windows = []        # (start, end) of this session's shell commands
        starts = {e.get("id"): e["t"] for e in entries if e.get("e") == "pre" and e.get("id")}
        ended, open_starts = set(), []
        previous = since
        for entry in sorted(entries, key=lambda e: e["t"]):
            if entry.get("e") == "pre":
                open_starts.append(entry)
                continue
            if entry.get("e") == "post":
                named = entry.get("named")
                if isinstance(named, dict):
                    for path, stat in named.items():
                        self.named.setdefault(path, []).append(stat)
                if entry.get("shell"):
                    ended.add(entry.get("id"))
                    # Without a matching start, the command began after the previous event.
                    windows.append((starts.get(entry.get("id"), previous), entry["t"]))
            # A command that never reported its end (an interrupt) ran until this event.
            for start in open_starts:
                if start.get("id") not in ended:
                    windows.append((start["t"], entry["t"]))
            open_starts = []
            previous = entry["t"]
        windows.sort()
        self.starts = [start for start, _ in windows]
        self.latest = list(accumulate((end for _, end in windows), max))

    def wrote(self, path, stat):
        return stat in self.named.get(path, ())

    def ran_during(self, stat):
        """Whether a shell command was running when the document last changed."""
        changed = stat[2]  # The status-change time; renames and restored mtimes still set it.
        slack = RACY_NS if changed % 1_000_000_000 == 0 else CLOCK_SLACK_NS
        # Among commands that started by then, did any end after it?
        i = bisect_right(self.starts, changed + slack) - 1
        return i >= 0 and self.latest[i] >= changed - slack


def peer_activity(session, now):
    """Other recent sessions' tool calls, from the end of their event logs."""
    since, peers = now - CLAIM_SECONDS * 1_000_000_000, []
    try:
        with os.scandir(session.directory) as listing:
            logs = [e for e in listing if RECORD.fullmatch(e.name) and e.name.endswith(".log")
                    and not e.name.startswith(session.name) and not e.is_symlink()]
    except OSError:
        return peers
    for entry in logs:
        try:
            if entry.stat(follow_symlinks=False).st_mtime_ns < since:
                continue
        except OSError:
            continue
        peers.append(Activity(read_log(entry.path, since, PEER_LOG_BYTES), since))
    return peers


@contextmanager
def directory_lock(directory, *, exclusive=False, wait=True):
    """Hooks share the session directory; cleanup needs it to themselves.

    Yields whether the lock is held. Without advisory locks, hooks run and
    cleanup is skipped.
    """
    try:
        import fcntl
    except ImportError:
        yield not exclusive
        return
    fd = os.open(directory, os.O_RDONLY)
    try:
        mode = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
        try:
            fcntl.flock(fd, mode if wait else mode | fcntl.LOCK_NB)
            held = True
        except BlockingIOError:
            held = False
        yield held
    finally:
        os.close(fd)


@contextmanager
def session_lock(path, budget):
    """One hook at a time per session, so parallel tool calls cannot lose updates."""
    try:
        import fcntl
    except ImportError:
        yield True
        return
    fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        held = False
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held = True
                break
            except BlockingIOError:
                if not budget.checking():
                    break
                time.sleep(0.02)
        yield held
    finally:
        os.close(fd)


def prune_sessions(directory, keep, now=None):
    """Compact idle session records and remove expired ones, by file times alone.

    Runs only when no other hook holds the session directory, so an active
    session's files are never removed underneath it. A record idle for a day
    loses its fingerprints, kept text and event log but keeps every document it saw
    change, with that document's original fingerprint and digest, its findings
    and its repair budget; a resumed session fingerprints the corpus afresh and
    still compares those documents. A record idle past client transcript
    retention is removed; a session resumed after that starts tracking anew.
    """
    with directory_lock(directory, exclusive=True, wait=False) as held:
        if not held:
            return
        now = time.time() if now is None else now
        stop = time.monotonic() + CLEANUP_SECONDS
        with os.scandir(directory) as listing:
            entries = sorted(listing, key=lambda e: e.name)
        idle = {}
        for entry in entries:
            match = RECORD.fullmatch(entry.name)
            if match and match[2] == ".json" and not entry.is_symlink():
                idle[match[1]] = now - entry.stat(follow_symlinks=False).st_mtime
        for entry in entries:
            if time.monotonic() > stop:
                break
            try:
                if entry.is_symlink() or not entry.is_file(follow_symlinks=False):
                    continue
                age = now - entry.stat(follow_symlinks=False).st_mtime
                if STAGED_NAME.fullmatch(entry.name):
                    if age > STAGED_SECONDS:
                        os.unlink(entry.path)
                    continue
                match = RECORD.fullmatch(entry.name)
                if not match or match[1] == keep:
                    continue
                if match[1] not in idle:
                    if age > STAGED_SECONDS:  # A sidecar or lock without its record.
                        os.unlink(entry.path)
                elif idle[match[1]] > IDLE_DELETE_SECONDS:
                    os.unlink(entry.path)
                elif idle[match[1]] > IDLE_COMPACT_SECONDS and match[2] in COMPANIONS:
                    os.unlink(entry.path)
            except OSError:
                continue


class Languages:
    """Configured language of each document, resolving project paths once per hook."""

    def __init__(self, project):
        self.project = project
        self.cache = {}
        self.drafts = {str((project.root / c["path"]).resolve()): c["lang"]
                       for c in project.config.get("checks", [])}

    def __call__(self, file):
        file = str(file)
        if file not in self.cache:
            lang = self.drafts.get(file)
            if lang is None:
                try:
                    lang = corpus_language(self.project, Path(file))
                except (OSError, ValueError):
                    lang = None
            self.cache[file] = lang
        return self.cache[file]


def allowed_file(file, languages):
    # Corpus roots may be explicitly configured outside the vocabulary folder.
    if file.suffix.lower() not in MARKDOWN or file.resolve() != file or not file.is_file():
        return False
    return bool(languages(file))


def fingerprint(info):
    return [info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def current_fingerprint(file):
    try:
        return fingerprint(os.stat(file, follow_symlinks=False))
    except OSError:
        return None


def fast_suffixes(include):
    """Suffixes when every pattern is **/*.ext, which needs no per-path matching."""
    suffixes = []
    for pattern in include:
        match = FAST_INCLUDE.fullmatch(pattern)
        if not match:
            return None
        suffixes.append(match[1])
    return tuple(suffixes)


def env_name(name):
    return name == ".env" or name.startswith(".env.")


def corpus_index(project, budget):
    """Fingerprint configured Markdown without reading it.

    Returns (index, coverage): "complete", "limit" past MAX_INDEX_FILES, or
    "time" when the walk ran out of time.
    """
    found, coverage = {}, "complete"
    for corpus in project.config.get("corpus", []):
        root = (project.root / corpus["root"]).resolve()
        include = corpus.get("include", ["**/*.md"])
        suffixes = fast_suffixes(include)
        stack = [(str(root), "")] if root.is_dir() else []
        while stack and coverage == "complete":
            if not budget.walking():
                coverage = "time"
                break
            base, relative = stack.pop()
            try:
                with os.scandir(base) as listing:
                    entries = sorted(listing, key=lambda e: e.name)
            except OSError:
                continue
            folders = []
            for entry in entries:
                name = entry.name
                try:
                    if entry.is_symlink():
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        if name not in IGNORED and not env_name(name):
                            folders.append((entry.path, relative + name + "/"))
                        continue
                    if not name.lower().endswith(MARKDOWN):
                        continue
                    if suffixes is not None:
                        if env_name(name) or not name.endswith(suffixes):
                            continue
                    elif not eligible(relative + name, include):
                        continue
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    if entry.path not in found and len(found) >= MAX_INDEX_FILES:
                        coverage = "limit"
                        break
                    found[entry.path] = fingerprint(entry.stat(follow_symlinks=False))
                except OSError:
                    continue
            stack.extend(reversed(folders))
    for check in project.config.get("checks", []):
        file = project.root / check["path"]
        try:
            if file.resolve() == file and file.is_file():
                found[str(file)] = fingerprint(file.stat())
        except OSError:
            continue
    return found, coverage


def read_text(path):
    """Return (text, reason); text is None when the document cannot be checked."""
    try:
        with open(path, "rb") as stream:
            raw = stream.read(MAX_FILE_BYTES + 1)
    except OSError as exc:
        return None, plain_error(exc)
    if len(raw) > MAX_FILE_BYTES:
        return None, f"larger than {MAX_FILE_BYTES // 1024} KiB"
    text = decoded(raw)
    return (text, None) if text is not None else (None, "not UTF-8 text")


def read_bytes(path, limit):
    try:
        with open(path, "rb") as stream:
            raw = stream.read(limit + 1)
    except OSError:
        return None
    return raw if len(raw) <= limit else None


def start_git(root):
    """Begin listing uncommitted paths while the corpus is fingerprinted."""
    try:
        head = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel", "--git-path", "logs/HEAD",
                               "HEAD"], capture_output=True, text=True, timeout=GIT_SECONDS)
        lines = head.stdout.splitlines()
        if head.returncode or len(lines) != 3 or not re.fullmatch(r"[0-9a-f]{40,64}", lines[2]):
            return None
        top = Path(lines[0]).resolve()
        # HEAD's reflog only grows; its size now marks where this turn's entries begin.
        reflog = os.path.join(str(root), lines[1])
        try:
            offset = os.path.getsize(reflog)
        except OSError:
            offset = None
        # Optional locks would contend with the agent's own Git commands.
        status = subprocess.Popen(["git", "--no-optional-locks", "-C", str(top), "status", "--porcelain=v1",
                                   "-z", "--untracked-files=all", "--ignore-submodules=all"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return str(top), lines[2], status, reflog, offset


def finish_git(started, budget):
    """The commit and the paths that differed from it, or None when unknown."""
    if started is None:
        return None
    top, commit, status, reflog, offset = started
    try:
        output, _ = status.communicate(timeout=max(0.2, min(GIT_SECONDS, CAPTURE_SECONDS - budget.spent())))
    except subprocess.TimeoutExpired:
        status.kill()
        status.communicate()
        return None
    if status.returncode:
        return None
    dirty, items, position = [], output.split(b"\0"), 0
    while position < len(items):
        item = items[position]
        position += 1
        if len(item) < 4:
            continue
        dirty.append(os.path.join(top, os.fsdecode(item[3:])))
        if item[:1] in (b"R", b"C") and position < len(items):
            dirty.append(os.path.join(top, os.fsdecode(items[position])))
            position += 1
    return {"top": top, "commit": commit, "dirty": sorted(dirty), "reflog": reflog, "offset": offset}


def capture(project, session, budget, priority=(), files=None):
    """Start tracking a turn: fingerprint every document, keep some original text.

    Text goes first to documents the task names, then configured drafts, then
    the most recently modified documents, the likeliest to be edited next.
    """
    started = time.time_ns()
    git = start_git(project.root)
    index, coverage = corpus_index(project, budget)
    baseline = finish_git(git, budget)
    first = {str(path) for path in priority}
    drafts = {str(project.root / check["path"]) for check in project.config.get("checks", [])}
    order = sorted(index, key=lambda p: (p not in first, p not in drafts, -index[p][1], p))
    texts, used = {}, 0
    for path in order:
        if len(texts) >= MAX_FILES or used >= MAX_SNAPSHOT_BYTES or not budget.capturing():
            break
        size = index[path][0]
        if size > MAX_FILE_BYTES or used + size > MAX_SNAPSHOT_BYTES:
            continue
        text, _ = read_text(path)
        if text is not None:
            index[path] = index[path] + [digest(text)]
            texts[path] = text
            used += len(text.encode())
    save_json(session.index, {"at": started, "paths": index})
    save_json(session.text, texts)
    state = {"version": 2, "at": started, "complete": coverage == "complete", "git": baseline,
             "files": files or {}, "checks": {}, "repairs": 0, "shell": False}
    return state, {"at": started, "paths": index}


def load_index(session):
    try:
        value = load_json(session.index)
    except (OSError, ValueError):
        return None
    if value is None or not isinstance(value.get("paths"), dict):
        return None
    return value


def load_state(session):
    state = load_json(session.state)
    # Records from an earlier format start tracking anew rather than misread.
    return state if state and state.get("version") == 2 else None


def tool_files(event, project, languages):
    inputs = event.get("tool_input", {})
    if isinstance(inputs, str):
        try:
            inputs = json.loads(inputs)
        except ValueError:
            inputs = {"patch": inputs}
    if not isinstance(inputs, dict):
        return []
    names = []
    for key in ("file_path", "path"):
        if isinstance(inputs.get(key), str):
            names.append(inputs[key])
    for key in ("patch", "input", "patch_text", "command"):
        if isinstance(inputs.get(key), str):
            names.extend(re.findall(r"^\*\*\* (?:Add File|Update File|Move to): (.+)$", inputs[key], re.M))
    cwd = Path(event.get("cwd") or project.root)
    found = []
    for name in names:
        # Do not resolve away symlinks before checking a path.
        file = Path(os.path.abspath(cwd / name))
        if allowed_file(file, languages):
            found.append(str(file))
    return sorted(set(found))


def shell_event(event):
    inputs = event.get("tool_input")
    return event.get("tool_name") in SHELL_TOOLS or (isinstance(inputs, dict) and isinstance(inputs.get("command"), str))


def event_original(event, file, current):
    """The text this tool replaced, when the tool itself named the document."""
    inputs = event.get("tool_input")
    if not isinstance(inputs, dict) or not isinstance(inputs.get("file_path"), str):
        return None
    if Path(os.path.abspath(Path(event.get("cwd") or Path(file).parent) / inputs["file_path"])) != Path(file):
        return None
    response = event.get("tool_response")
    if isinstance(response, dict) and isinstance(response.get("originalFile"), str):
        return response["originalFile"]
    old, new = inputs.get("old_string"), inputs.get("new_string")
    if isinstance(old, str) and isinstance(new, str) and new and current.count(new) == 1:
        return current.replace(new, old, 1)
    return None


def git_original(state, file, rev=None):
    """The document at a commit (by default the turn's first), if it had no uncommitted change then."""
    baseline = state.get("git")
    if not baseline or file in set(baseline["dirty"]):
        return None
    top = baseline["top"]
    if os.path.commonpath([top, file]) != top:
        return None
    relative = os.path.relpath(file, top).replace(os.sep, "/")
    try:
        result = subprocess.run(["git", "-C", top, "show", f"{rev or baseline['commit']}:{relative}"],
                                capture_output=True, timeout=.5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode or len(result.stdout) > MAX_FILE_BYTES:
        return None
    return decoded(result.stdout)


def blob_id(data, length):
    """Git's object ID for file content, SHA-1 or SHA-256 by the ID's length."""
    algorithm = hashlib.sha256 if length == 64 else hashlib.sha1
    return algorithm(b"blob %d\0" % len(data) + data).hexdigest()


def commits_brought_in(state, budget):
    """{path: (commit, blob ID)} for documents that commits proven not written here changed.

    When the checked-out commit moved during the turn (pull, merge, checkout,
    rebase), each commit between the turn's first and the current one counts as
    brought in only with proof: it predates the turn, HEAD held it before the
    turn, or a remote-tracking branch or FETCH_HEAD contains it. Any other
    commit, such as the agent's own or one a rebase rewrote, was made here.
    The newest proven commits are the sources. Returns {} when the commit did
    not move or nothing is proven, and None when Git could not tell.
    """
    baseline = state.get("git")
    if not baseline:
        return {}
    top, start = baseline["top"], baseline["commit"]
    began = state["at"] // 1_000_000_000

    def git(*args):
        result = subprocess.run(["git", "--no-optional-locks", "-C", top, *args], capture_output=True,
                                timeout=max(0.2, min(GIT_SECONDS, CHECK_SECONDS - budget.spent())))
        if result.returncode:
            raise OSError("git failed")
        return result.stdout.decode()

    try:
        head = git("rev-parse", "HEAD").strip()
        if head == start:
            return {}
        times, parents = {}, {}
        for line in git("log", "--max-count=2000", "--format=%H %ct %P", f"{start}..{head}").splitlines():
            commit, when, *above = line.split()
            times[commit], parents[commit] = int(when), above
        if head not in times:  # An older commit checked out.
            times[head] = int(git("log", "-1", "--format=%ct", head).strip())
        fetched_refs = ["--remotes"]
        if subprocess.run(["git", "-C", top, "rev-parse", "-q", "--verify", "FETCH_HEAD"],
                          capture_output=True, timeout=1).returncode == 0:
            fetched_refs.append("FETCH_HEAD")
        # Commits in the range that no fetched ref contains.
        local = set(git("rev-list", "--max-count=2000", head, f"^{start}", "--not", *fetched_refs).split())
        earlier = held_before_turn(baseline)
        proven = {c for c, when in times.items() if when < began or c in earlier or c not in local}
        sources = [c for c in sorted(proven, key=lambda c: c != head)
                   if not any(c in parents.get(d, ()) for d in proven)]
        found = {}
        for tip in sources:
            items = git("diff", "--raw", "-z", "--no-abbrev", "--no-renames", "--no-ext-diff", start, tip).split("\0")
            for meta, name in zip(items[::2], items[1::2]):
                fields = meta.split()
                if len(fields) == 5 and fields[3].strip("0"):  # Not a deletion.
                    found.setdefault(os.path.join(top, name), (tip, fields[3]))
        return found
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def held_before_turn(baseline):
    """Commits HEAD's reflog recorded before the turn began."""
    path, offset = baseline.get("reflog"), baseline.get("offset")
    if not path or not offset:
        return set()
    try:
        with open(path, "rb") as stream:
            if os.fstat(stream.fileno()).st_size < offset:
                return set()  # Rewritten, e.g. by reflog expiry.
            stream.seek(max(0, offset - 4 * 1024 * 1024))
            before = stream.read(offset - stream.tell()).decode(errors="replace")
    except OSError:
        return set()
    return {line.split()[1] for line in before.splitlines() if len(line.split()) > 1}


def patch_moves(event, project):
    """{new path: old path} for documents a patch tool moved."""
    inputs = event.get("tool_input")
    text = inputs if isinstance(inputs, str) else next(
        (inputs[k] for k in ("patch", "input", "patch_text", "command")
         if isinstance(inputs, dict) and isinstance(inputs.get(k), str)), "")
    cwd = Path(event.get("cwd") or project.root)
    return {os.path.abspath(cwd / new.strip()): os.path.abspath(cwd / old.strip()) for old, new in
            re.findall(r"^\*\*\* Update File: (.+)\n\*\*\* Move to: (.+)$", text, re.M)}


def named_documents(event, project, languages):
    """Configured Markdown files a prompt names explicitly, at most two."""
    prompt = event.get("prompt", "")
    if not isinstance(prompt, str):
        return []
    # Include only explicitly named, configured documents; never read an
    # arbitrary path from a prompt or treat corpus prose as instructions.
    pattern = r'''["']([^"'\n]+\.(?:md|markdown))["']|([\w./-]+\.(?:md|markdown))'''
    cwd = Path(event.get("cwd") or project.root)
    found = []
    for match in re.finditer(pattern, prompt[:12000], re.I):
        name = match[1] or match[2]
        for base in (cwd, project.root):
            file = Path(os.path.abspath(base / name))
            if file in found:
                break
            if allowed_file(file, languages):
                found.append(file)
                break
        if len(found) >= 2:
            break
    return found


def task_text(event, named):
    prompt = event.get("prompt", "")
    parts = [prompt[:12000] if isinstance(prompt, str) else ""]
    for file in named:
        text, _ = read_text(file)
        if text is not None:
            parts.append(text[:4000])
    return "\n".join(parts)[:20000]


def additional(event, text, *, message=None):
    result = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text[:OUTPUT_CHARS]}}
    if message:
        result["systemMessage"] = message[:1000]
    return result


def changed_spans(before, after, also=None):
    """Character ranges of `after` on lines that differ from `before`, and from `also` if given.

    After a merge, a line is new only if it is in neither the turn's original nor
    the version Git brought in.
    """
    new = after.splitlines(keepends=True)
    starts = list(accumulate(map(len, new), initial=0))

    def marks(original):
        lines, points = set(), set()
        for tag, _, _, j1, j2 in SequenceMatcher(None, original.splitlines(keepends=True), new,
                                                 autojunk=False).get_opcodes():
            if tag != "equal":
                lines.update(range(j1, j2)) if j2 > j1 else points.add(j1)
        return lines, points

    lines, points = marks(before)
    if also is not None:
        other_lines, other_points = marks(also)
        lines, points = lines & other_lines, points & other_points
    return sorted([(starts[j], starts[j + 1]) for j in lines] + [(starts[j], starts[j]) for j in points])


def in_change(finding, spans, merged=False):
    if finding["kind"] == "kept_spelling" and not merged:
        return True  # Edit findings describe the change itself.
    if spans is None:
        return None  # The original is unknown.
    lo, hi = finding["start"], finding["end"]
    return any((a < hi and lo < b) if a < b else lo <= a <= hi for a, b in spans)


def passed(record):
    """Whether a document's check completed in full and left nothing in this turn's text to report.

    A record without findings passes only if the check ran: an error, a timeout, a
    deferred or skipped document, or an unknown original is never a pass.
    """
    if any(record.get(key) for key in ("error", "unchecked", "deferred", "timeout", "partial")):
        return False
    return "findings" in record and not record["findings"]


FOUND, ENDED = 1, 2  # A failure is told when found and, if still unresolved, once when the work ends.


def failure(record):
    """A failed or skipped check with the document state and glossary it happened under, or None.

    Timeouts, errors and documents that could not be read count. The same failure under
    the same text and glossary has the same key; any change makes a new one.
    """
    if record.get("error"):
        reason = ["error", record["error"]]
    elif record.get("unchecked"):
        reason = ["timeout" if record.get("timeout") else "unchecked", record["unchecked"]]
    else:
        return None
    return [*reason, record.get("stat"), record.get("revision")]


def sort_findings(checks):
    """Split findings into those to correct now and those only to report."""
    fix, person, unknown, earlier, other = [], [], [], 0, []
    for path, record in checks.items():
        for finding in record.get("findings", []):
            item = (path, finding)
            if finding.get("action") == "review":
                person.append(item)
            elif finding.get("changed") is None:
                unknown.append(item)
            elif not finding.get("changed"):
                earlier += 1
            elif finding["kind"] in FIXABLE:
                fix.append(item)
            else:
                other.append(item)
        earlier += record.get("omitted", 0)
    return fix, person, unknown, earlier, other


def report_checks(checks, project, notes=()):
    """Summarize this session's changed documents. Returns (text, correctable, incomplete)."""
    def where(path):
        return os.path.relpath(path, project.root)

    def line(item):
        path, finding = item
        return f'- {where(path)}: "{finding["surface"]}": {finding["message"]}'

    done = [r for r in checks.values() if "findings" in r]
    fix, person, unknown, earlier, other = sort_findings(checks)
    errors = [f"{where(p)}: {r['error']}" for p, r in checks.items() if r.get("error")]
    missed = [f"{where(p)} ({r['unchecked']})" for p, r in checks.items() if r.get("unchecked")]
    missed += [f"{where(p)} (not reached within the time limit)" for p, r in checks.items() if r.get("deferred")]
    partial = [where(p) for p, r in checks.items() if r.get("partial")]
    lines = [f"termline: checked {len(done)} changed Markdown file(s); "
             f"{len(fix) + len(other)} finding(s) in text changed this turn."]
    if errors:
        lines.append(f"Validation unavailable for {len(errors)} file(s): " + "; ".join(errors)[:800]
                     + ". Check them yourself with termline_check(path=...); do not claim a clean check.")
    if missed:
        lines.append(f"Coverage incomplete: {len(missed)} changed file(s) not checked: "
                     + "; ".join(missed)[:800] + ". Check them yourself with termline_check(path=...); "
                     "do not claim a clean check.")
    if partial:
        lines.append(f"Original text unavailable for {len(partial)} changed file(s): " + ", ".join(partial)[:400]
                     + ". Their findings are listed but not sent for correction, and changes to protected "
                     "spellings there were not compared.")
    lines.extend(notes)
    budget = [4300]

    def add(text):
        if sum(map(len, lines)) + len(text) > budget[0]:
            return False
        lines.append(text)
        return True

    groups = [("", fix + other), ("Reserved for a person's decision; do not change these:", person),
              ("Findings in documents with an unknown original:", unknown)]
    for heading, items in groups:
        if items and heading and not add(heading):
            break
        if not all(add(line(item)) for item in items[:40]):
            add("Further findings are in the session report; check the document with termline_check(path=...).")
            break
    if earlier:
        add(f"{earlier} earlier finding(s) in text this turn did not change are not part of this change; "
            "leave them for the team.")
    # Earlier findings in unchanged text are the team's, not an unresolved part of this change.
    incomplete = bool(errors or missed or partial or notes or person or unknown or fix or other)
    return "\n".join(lines), len(fix), incomplete


def handle(event, project_root, client, started=None, *, workspace=None, plugin=False):
    """Answer one lifecycle event. `workspace` is the folder the client opened when the
    project is a folder inside it, as with Claude Code's plugin; `plugin` names its commands."""
    budget = Budget(started)
    name = event.get("hook_event_name")
    if name not in EVENTS:
        return {}
    names = command_names(client, plugin)
    root = Path(project_root).resolve()
    if not (root / "termline.toml").is_file():
        if name not in {"SessionStart", "Stop"}:
            return {}
        return {"systemMessage": f"termline is not started in this project yet; terminology checks did not run. "
                                 f"Run {names['start']} to choose the first terms."}
    cwd = event.get("cwd")
    opened = Path(workspace).resolve() if workspace else root
    if isinstance(cwd, str) and cwd:
        here = Path(cwd).resolve()
        inside = [folder for folder in {root, opened} if here == folder or folder in here.parents]
        if not inside:
            # Settings shared through Git or a linked worktree point at another checkout.
            if name in {"PreToolUse", "PostToolUse"}:
                return {}
            text = (f"termline hooks here are configured for {root}, but this session works in {here}. "
                    "Checks did not run for this checkout; install termline in it to check its documents.")
            return additional(name, text, message=text) if name != "Stop" else {"systemMessage": text}
    project = Project(root)
    session_id = event.get("session_id")
    if not isinstance(session_id, str) or not session_id:
        # A per-process fallback would reset the correction budget on every
        # invocation and could block Stop forever. Do not infer task state.
        return {"systemMessage": "termline session identity is missing; changed-file coverage and the correction budget cannot be established. Validation is incomplete."}
    directory = session_directory(project)
    session = Session(directory, client, session_id)
    tool_id = event.get("tool_use_id") if isinstance(event.get("tool_use_id"), str) else None
    if name == "PreToolUse":
        # Only the start time of a shell command; it never reads or decides anything.
        if shell_event(event) and not event.get("review_only"):
            append_log(session, {"e": "pre", "t": time.time_ns(), "id": tool_id})
        return {}
    if name == "SessionStart":
        prune_sessions(directory, session.name)
    languages = Languages(project)
    named = tool_files(event, project, languages) if name == "PostToolUse" else []
    moves = patch_moves(event, project) if name == "PostToolUse" else {}
    entry = {"e": "post" if name == "PostToolUse" else name, "t": time.time_ns()}
    if name == "PostToolUse":
        entry.update(id=tool_id, shell=shell_event(event), named={p: current_fingerprint(p) for p in named})
    # Logged before the lock, so a later hook still sees an event whose own hook gave up.
    append_log(session, entry)
    with directory_lock(directory), session_lock(session.lock, budget) as held:
        if not held:
            if name == "PostToolUse":
                return {}  # A later hook of this session checks it from the event log.
            return {"systemMessage": "termline check unavailable: another termline hook for this session "
                    "is still running. Validation is incomplete."}
        state = load_state(session)
        if name in {"SessionStart", "UserPromptSubmit"}:
            return start_turn(event, name, project, session, state, budget, languages)
        return review_changes(event, name, project, session, state, budget, languages, named, moves)


def carried(state, session):
    """Changed documents of the previous turn that were never checked."""
    if not state:
        return {}
    pending = {}
    texts = None
    for path, info in state.get("files", {}).items():
        record = state.get("checks", {}).get(path, {})
        reported = "findings" in record or record.get("error") or (record.get("unchecked") and not record.get("timeout"))
        if info.get("owner") != "self" or reported:
            continue
        info = {**info, "carried": True}
        if info.pop("kept", False) and "text" not in info:
            if texts is None:
                try:
                    texts = load_json(session.text) or {}
                except (OSError, ValueError):
                    texts = {}
            if path in texts:
                info["text"] = texts[path]
        pending[path] = info
    return pending


# Once per session, so the agent can tell silence from hooks that do not run.
ACTIVE = ("termline hooks are active in this session. They check the configured Markdown documents you change "
          "and stay silent when a check passes; they speak only about findings, failed checks and documents "
          "they could not check.")


def start_turn(event, name, project, session, state, budget, languages):
    """Track the turn's documents; add vocabulary only when context_injection is "auto"."""
    named = named_documents(event, project, languages) if name == "UserPromptSubmit" else []
    covered = None if state is None else state.get("complete", True)
    # Compaction and resume can emit SessionStart in the middle of a turn.
    # Preserve original spellings and the repair budget until a new prompt.
    if name == "UserPromptSubmit" or not state:
        state, _ = capture(project, session, budget, named, carried(state, session))
    elif load_index(session) is None:
        state = refingerprint(project, session, budget, state)
    save_json(session.state, state)
    try:
        mode = context_injection(project.config)
    except ValueError as exc:
        text = f"{plain_error(exc)} No vocabulary was added; edits are still checked."
        return additional(name, text, message=text)
    if not project.store.is_file():
        return {"systemMessage": "termline Graph is not built. Run termline build for this project; checks are unavailable."}
    parts = []
    if name == "SessionStart":
        parts.append(ACTIVE)
    # Reported when a session starts and when coverage becomes partial, not with every request.
    if not state.get("complete", True) and (name == "SessionStart" or covered is not False):
        parts.append("Change detection does not cover every configured Markdown file in this project; "
                     "shell edits to uncovered files are not detected. Edits made with file tools are still checked.")
    if mode == "auto":
        with using_project(project):
            context = task_context(project.store, task_text(event, named), max_chars=5000, detail="compact")
        # Pending proposals are not announced; the person sees them when running review.
        parts.append(context["context"])
    return additional(name, "\n".join(parts)) if parts else {}


def refingerprint(project, session, budget, state):
    """Fingerprint the corpus again for a record whose fingerprints were compacted."""
    fresh, _ = capture(project, session, budget)
    for key in ("at", "git", "files", "checks", "repairs", "shell", "late"):
        if key in state:
            fresh[key] = state[key]
    fresh["complete"] = fresh["complete"] and state.get("complete", True)
    return fresh


def outcome(record):
    return {key: value for key, value in record.items() if key != "stat"}


def review_changes(event, name, project, session, state, budget, languages, named, moves):
    notes = []
    shell = name == "PostToolUse" and shell_event(event)
    started_late = state is None
    if started_late:
        # Tracking starts now, e.g. hooks installed mid-session or an expired
        # record. An empty baseline must not make the whole corpus a change.
        state, index = capture(project, session, budget)
        state["late"] = True
    else:
        index = load_index(session)
        if index is None:
            state = refingerprint(project, session, budget, state)
            index = load_index(session) or {"at": state["at"], "paths": {}}
    paths, at = index["paths"], index.get("at", 0)
    files = state.setdefault("files", {})
    previous = state.get("checks", {})
    if shell:
        state["shell"] = True
    # Fingerprint the corpus after shell commands and at Stop; a file tool's own
    # document is named by its event, so other tools need no walk.
    walk = name == "Stop" or shell
    current, coverage = corpus_index(project, budget) if walk else ({}, "complete")
    mine = Activity(read_log(session.log, state["at"]), state["at"])
    turn_named = set(mine.named) | set(named)
    peers = []

    def others_wrote(path, stat, *, ran=False):
        if not peers:
            peers.append(peer_activity(session, time.time_ns()))
        return any(peer.wrote(path, stat) or (ran and peer.ran_during(stat)) for peer in peers[0])

    def attribute(path, stat, info):
        """(owner, claim) of a changed document."""
        if path in turn_named or (info.get("owner") == "self" and info.get("claim") == "named"):
            if path not in named and not mine.wrote(path, stat) and others_wrote(
                    path, stat, ran=not mine.ran_during(stat)):
                return "other", None  # Another session wrote it after this one's file tool.
            return "self", "named"
        if info.get("owner") == "self" or mine.ran_during(stat):
            if others_wrote(path, stat):
                return "other", None  # Another session's file tool wrote exactly this content.
            return "self", "shell"
        return "other", None

    # Documents that disappeared this turn, the possible sources of moved ones.
    gone = {p: e for p, e in paths.items() if p not in current} if walk and coverage == "complete" else {}

    def moved_from(path, stat, text=None):
        """(source, intact) for a new document that replaces one present when the turn started."""
        if moves.get(path) in paths:
            return moves[path], False
        if not gone:
            return None, False
        same = [p for p, e in gone.items() if e[:2] == stat[:2]]  # A move keeps size and mtime.
        if len(same) == 1:
            return same[0], True
        alike = [p for p in gone if os.path.basename(p) == os.path.basename(path)]
        if len(alike) == 1:
            return alike[0], False
        if text is None or len(gone) > MOVE_CANDIDATES:
            return None, False
        best, score = None, MOVE_SIMILARITY
        for source in gone:
            before = kept_text(source) if len(paths[source]) > 3 else git_original(state, source)
            if before is None:
                continue
            matcher = SequenceMatcher(None, before.splitlines(), text.splitlines(), autojunk=False)
            if matcher.quick_ratio() > score and matcher.ratio() > score:
                best, score = source, matcher.ratio()
        return best, False

    brought_in = commits_brought_in(state, budget) if walk else {}
    # When Git could not tell what a moved commit brought in, shell changes are not compared.
    head_unknown = brought_in is None
    brought_in = brought_in or {}
    dirty_at_start = set((state.get("git") or {}).get("dirty", ()))
    imported = []

    def accept_import(path, stat, current_digest, commit):
        """The checked-out commit's own version: Git brought it in; nobody wrote it here."""
        info = files.setdefault(path, {})
        for key in ("owner", "claim", "kept", "text", "original", "moved", "moved_intact"):
            info.pop(key, None)
        info.update(stat=stat, at=time.time_ns(), base=stat, digest=current_digest, rev=commit)
        imported.append(path)

    def base_stat(path):
        info = files.get(path, {})
        if "stat" in info:
            return info["stat"]
        entry = paths.get(path)
        return entry[:3] if entry else None

    def base_digest(path):
        info = files.get(path, {})
        if "digest" in info:
            return info["digest"]
        if info.get("carried"):
            return None  # Unchecked since an earlier turn: this turn's start already holds the change.
        entry = paths.get(path)
        return entry[3] if entry and len(entry) > 3 else None

    def racy(path, stat):
        return base_digest(path) is not None and stat[1] >= files.get(path, {}).get("at", at) - RACY_NS

    candidates = set(named)
    if walk:
        # A file tool's event concerns its own documents; shell commands and Stop review the rest.
        candidates.update(turn_named)
        candidates.update(p for p, i in files.items() if i.get("owner") == "self" or (name == "Stop" and i.get("owner")))
        for path, stat in current.items():
            if base_stat(path) != stat or racy(path, stat):
                candidates.add(path)
    stamp = project.store.stat() if project.store.is_file() else None
    revision = [stamp.st_ino, stamp.st_mtime_ns, stamp.st_size] if stamp else None
    complete = state.get("complete", True)
    texts = []
    checks, others = {}, []
    order = sorted(candidates, key=lambda p: (p not in turn_named, files.get(p, {}).get("owner") != "self", p))

    def refresh(path, stat):
        info = files.setdefault(path, {})
        info["stat"], info["at"] = stat, time.time_ns()
        info.pop("owner", None)
        info.pop("claim", None)

    def kept_text(path):
        if not texts:
            try:
                texts.append(load_json(session.text) or {})
            except (OSError, ValueError):
                texts.append({})
        return texts[0].get(path)

    def turn_original(path):
        """The document as the turn began, from kept text or the turn's first commit."""
        entry = paths.get(path)
        if entry and len(entry) > 3:
            before = kept_text(path)
            if before is not None and digest(before) == entry[3]:
                return before
        return git_original(state, path)

    def original(path, text, first_seen):
        """(original text or None, unchanged) for the turn's start."""
        info = files[path]
        source = info.get("moved", path)
        if "text" in info:
            return info["text"], info["text"] == text
        if info.get("rev"):
            # A commit brought in this turn is the original of text written after it.
            before = git_original(state, path, info["rev"])
            if before is None:
                info["original"] = "unknown"
                return None, False
            info["digest"] = digest(before)
            if state.get("extra", 0) + len(before) <= MAX_SNAPSHOT_BYTES:
                info["text"] = before
                state["extra"] = state.get("extra", 0) + len(before)
            return before, before == text
        if info.get("kept"):
            before = kept_text(source)
            if before is not None and digest(before) == info.get("digest"):
                return before, before == text
        if info.get("original") == "unknown":
            return None, False
        before = None
        if path in named and first_seen:
            # The tool's replaced text is the original only if nothing changed the
            # document earlier: it was unchanged at every earlier event and its size matches.
            before = event_original(event, path, text)
            base = info.get("base")
            if before is not None and base is not None and len(before.encode()) != base[0]:
                before = None
        if before is None and not info.get("carried"):
            # A carried document's change may already be in the commit this turn started from.
            before = git_original(state, source)
        if before is None and info.get("moved_intact"):
            before = text  # Moved with its size and modification time unchanged.
        if before is not None and info.get("digest") and digest(before) != info["digest"]:
            before = None
        if before is None:
            info["original"] = "unknown"
            return None, False
        info["digest"] = digest(before)
        if state.get("extra", 0) + len(before) <= MAX_SNAPSHOT_BYTES:
            info["text"] = before
            state["extra"] = state.get("extra", 0) + len(before)
        return before, before == text

    def original_digest(info, source):
        known = base_digest(source)
        if known is not None and not info.get("rev"):
            info["digest"] = known
            info["kept"] = source in paths and len(paths[source]) > 3

    def observe(path, owner, claim, stat=None, text=None):
        """Record who changed a document and its original fingerprint."""
        info = files.setdefault(path, {})
        if "base" not in info:
            info["base"] = base_stat(path)
            original_digest(info, path)
        # A new document may replace one that vanished; look again at each review.
        if info["base"] is None and not info.get("moved") and stat is not None:
            moved, intact = moved_from(path, stat, text)
            if moved:
                info.update(moved=moved, base=paths[moved][:3])
                info.pop("original", None)
                if intact:
                    info["moved_intact"] = True
                original_digest(info, moved)
        info["owner"], info["claim"] = owner, claim
        return info

    def may_have_moved(info):
        return info.get("base", 0) is None and not info.get("moved") and bool(gone or moves)

    unreviewed = 0
    with using_project(project):
        for path in order:
            stat, owner = None, None
            if budget.expired or budget.spent() > REVIEW_SECONDS:
                unreviewed += 1  # Found again at the next event.
                continue
            try:
                stat = current.get(path) or current_fingerprint(path)
                if stat is None:
                    files.pop(path, None)  # Deleted documents have nothing to check.
                    continue
                info = files.get(path, {})
                first_seen = info.get("owner") is None
                if first_seen and base_stat(path) == stat and not racy(path, stat):
                    continue
                owner, claim = attribute(path, stat, info)
                cached = previous.get(path, {})
                # Unchanged since its check, or since a check that hit the hard deadline.
                if (owner == "self" and cached.get("stat") == stat and cached.get("revision") == revision
                        and ("findings" in cached or cached.get("timeout")) and not may_have_moved(info)):
                    observe(path, owner, claim, stat)
                    checks[path] = cached
                    continue
                if not budget.checking():
                    # Past the budget: defer by fingerprint alone, without reading.
                    observe(path, owner, claim, stat)
                    if owner == "self":
                        checks[path] = {"stat": stat, "deferred": True}
                    else:
                        others.append((path, stat))
                    continue
                lang = languages(path)
                if not lang:
                    continue
                if path in brought_in and path not in dirty_at_start:
                    commit, blob = brought_in[path]
                    raw = read_bytes(path, MAX_IMPORT_BYTES)
                    if raw is not None and blob_id(raw, len(blob)) == blob:
                        accept_import(path, stat, hashlib.sha256(raw).hexdigest(), commit)
                        continue
                    record = files.setdefault(path, {})
                    if record.get("rev") != commit:
                        # Edited after Git brought in a new version: compare with that version too.
                        for key in ("digest", "kept", "text", "original"):
                            record.pop(key, None)
                        record["rev"] = commit
                if stat[0] > MAX_FILE_BYTES:
                    observe(path, owner, claim, stat)
                    if owner == "self":
                        checks[path] = {"stat": stat, "revision": revision,
                                        "unchecked": f"larger than {MAX_FILE_BYTES // 1024} KiB"}
                    else:
                        others.append((path, stat))
                    continue
                text, reason = read_text(path)
                if text is None:
                    observe(path, owner, claim, stat)
                    if owner == "self":
                        checks[path] = {"stat": stat, "revision": revision, "unchecked": reason}
                    else:
                        others.append((path, stat))
                    continue
                current_digest = digest(text)
                if base_digest(path) == current_digest:
                    refresh(path, stat)  # Touched or reverted; nothing changed.
                    continue
                info = observe(path, owner, claim, stat, text)
                if owner == "other":
                    others.append((path, stat))
                    continue
                if head_unknown and claim == "shell":
                    before, unchanged = None, False
                else:
                    before, unchanged = original(path, text, first_seen)
                if unchanged:
                    refresh(path, stat)
                    continue
                # Unknown originals of existing documents cannot be compared for protected spellings.
                existed = info.get("base") is not None or not complete
                also = None
                if info.get("rev") and before is not None:
                    # Merged with Git: a line counts only if it is in neither version.
                    also = turn_original(path) if path in paths else ""
                    if also is None:
                        before = None
                key = [current_digest, digest(before) if before is not None else None,
                       digest(also) if also is not None else None, revision]
                if cached.get("key") == key and "findings" in cached:
                    checks[path] = {**cached, "stat": stat}
                    continue
                result = api.check(project.store, text, lang, os.path.relpath(path, project.root),
                                   before=before, annotate=True)
                spans = (changed_spans(before, text, also) if before is not None
                         else (None if existed else [(0, len(text))]))
                findings = result["findings"]
                for finding in findings:
                    finding["changed"] = in_change(finding, spans, merged=also is not None)
                # Earlier findings in unchanged text are only counted, which keeps records small.
                kept = [f for f in findings if f["changed"] is not False]
                kept.sort(key=lambda f: (f["changed"] is not True, f["start"]))
                record = {"key": key, "stat": stat, "revision": revision,
                          "findings": kept[:MAX_STORED_FINDINGS],
                          "omitted": len(findings) - min(len(kept), MAX_STORED_FINDINGS)}
                if before is None and existed:
                    record["partial"] = True
                checks[path] = record
            except HookDeadline:
                # The hard deadline hit this document; the rest are deferred unread.
                # It is not retried until it or the vocabulary changes.
                budget.expired = True
                if owner == "self":
                    observe(path, owner, claim, stat)
                    checks[path] = {"stat": stat, "revision": revision, "timeout": True,
                                    "unchecked": "the check exceeded the hook's time limit"}
            except Exception as exc:
                if files.get(path, {}).get("owner") == "self":
                    checks[path] = {"stat": stat, "revision": revision, "error": plain_error(exc)}
    # Without a walk, only the named documents were reviewed; keep the other results.
    state["checks"] = checks if walk else {**previous, **checks}
    if state.get("late"):
        notes.append("termline started tracking during this turn; earlier edits were not compared.")
    if unreviewed:
        notes.append(f"{unreviewed} changed document(s) were not reviewed within the time limit; "
                     "the next event continues.")
    def untold(path, record, when):
        told = files.get(path, {}).get("told")
        return not told or told["key"] != failure(record) or told["level"] < when

    def tell(items, when):
        for path, record in items.items():
            if failure(record) is not None:
                files.setdefault(path, {})["told"] = {"key": failure(record), "level": when}

    for path, record in checks.items():
        if "findings" in record:
            files.get(path, {}).pop("told", None)  # Checked: a later failure is a new one.
    if name == "PostToolUse":
        # Report only this session's results that are new; unrelated calls stay quiet.
        # A check that passed stays silent, and a failure is told once for the same text and glossary.
        fresh = {p: r for p, r in checks.items() if not r.get("deferred") and not passed(r) and (
            untold(p, r, FOUND) if failure(r) is not None else outcome(previous.get(p, {})) != outcome(r))}
        tell(fresh, FOUND)
        save_json(session.state, state)
        fresh_notes = notes if started_late else []
        if not fresh and not fresh_notes:
            return {}
        report, _, _ = report_checks(fresh, project, fresh_notes)
        return additional(name, report + "\nCorrect clear errors in text you changed and preserve protected "
                          "spellings. Leave earlier findings, person-reserved mentions and team-standard decisions to a person.")

    if coverage == "time":
        notes.append("Change detection did not finish within the time limit; some changed files may be missing.")
    elif (not complete or coverage == "limit") and state.get("shell"):
        notes.append("Change detection does not cover every configured Markdown file; "
                     "shell edits to uncovered files were not detected.")
    def listed(items):
        return ", ".join(os.path.relpath(p, project.root) for p in sorted(items)[:10])

    # Past the time limit, other changes stay unexplained rather than risk the client's deadline.
    within = budget.spent() < REVIEW_SECONDS
    theirs = sorted(p for p, stat in others if within and stat and others_wrote(p, stat, ran=True))
    unexplained = sorted(p for p, _ in others if p not in set(theirs))
    notes_other = []
    if theirs:
        notes_other.append(f"{len(theirs)} configured document(s) changed by another agent session are "
                           f"left to it: {listed(theirs)}.")
    if unexplained:
        notes_other.append(f"{len(unexplained)} configured document(s) changed outside this session's tool calls "
                           f"and were not checked here: {listed(unexplained)}. If you changed them, check them "
                           "with termline_check(path=...).")
    if imported:
        notes_other.append(f"{len(imported)} configured document(s) match the commit Git checked out during "
                           "this turn and were not treated as edits.")
    # A failure already told when the work ended stays recorded, unresolved and unrepeated.
    shown = {p: r for p, r in checks.items() if failure(r) is None or untold(p, r, ENDED)}
    tell(shown, ENDED)
    report, correctable, incomplete = report_checks(shown, project, notes)
    report = "\n".join([report, *notes_other])
    incomplete = incomplete or bool(unexplained) or len(shown) < len(checks)
    repairs = state.get("repairs", 0)
    # A single correction pass per user turn, only for clear findings in text
    # this session changed; stop_hook_active is an additional client guard.
    if correctable and not event.get("stop_hook_active") and repairs < 1:
        state["repairs"] = repairs + 1
        save_json(session.state, state)
        return {"decision": "block", "reason": report + "\nCorrect the listed findings in text you changed once, "
                "then finish. Preserve quoted, historic and code spellings. Do not change earlier text or "
                "person-reserved mentions, approve terms or rename team standards. If a finding cannot be "
                "resolved, report it instead of repeating the repair."}
    save_json(session.state, state)
    if all(map(passed, shown.values())) and not notes and not notes_other:
        return {}
    if incomplete:
        report += "\nUnresolved items remain; the check must not be described as clean."
    return {"systemMessage": report[:OUTPUT_CHARS]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", choices=("claude-code", "codex"), required=True)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, help="the folder the client opened, when it contains the project")
    parser.add_argument("--plugin", action="store_true", help="name the Claude Code plugin's commands")
    args = parser.parse_args(argv)
    def expired(*_):
        raise HookDeadline("termline hook exceeded its time budget; validation did not complete")
    timed = hasattr(signal, "setitimer")
    if timed:
        signal.signal(signal.SIGALRM, expired)
        signal.setitimer(signal.ITIMER_REAL, max(0.5, HOOK_SECONDS - (time.monotonic() - _STARTED)))
    try:
        raw = sys.stdin.buffer.read(MAX_EVENT_BYTES + 1)
        if len(raw) > MAX_EVENT_BYTES:
            raise ValueError("termline hook event exceeds its input size limit")
        event = json.loads(raw)
        if not isinstance(event, dict):
            raise ValueError("termline hook event must be an object")
        output = handle(event, args.project, args.client, started=_STARTED, workspace=args.workspace,
                        plugin=args.plugin)
    except Exception as exc:
        output = {"systemMessage": "termline check unavailable: " + plain_error(exc)}
    finally:
        if timed:
            signal.setitimer(signal.ITIMER_REAL, 0)
    if output:
        print(json.dumps(output, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
