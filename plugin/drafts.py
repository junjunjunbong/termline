"""Select working-tree drafts and apply a reviewed set of vocabulary findings."""

import hashlib
import json
import os
import subprocess
from pathlib import Path
from stat import S_IMODE
from tempfile import NamedTemporaryFile

from termline.ingest import eligible

MARKDOWN = {".md", ".markdown"}
IGNORED_DIRS = {".git", ".venv", ".hf", ".uv-cache", ".cache", "__pycache__"}


def corpus_language(project, file):
    for corpus in project.config.get("corpus", []):
        root = (project.root / corpus["root"]).resolve()
        if not file.is_relative_to(root):
            continue
        relative = file.relative_to(root)
        if IGNORED_DIRS.intersection(relative.parts):
            continue
        path = relative.as_posix()
        if not eligible(path, corpus.get("include", ["**/*.md"])):
            continue
        prefixes = corpus.get("langs", {})
        if not prefixes:
            return corpus.get("lang", "en")
        for prefix in sorted(prefixes, key=len, reverse=True):
            if path.startswith(prefix.rstrip("/") + "/"):
                return prefixes[prefix]
    return None


def markdown(file):
    return file.suffix.lower() in MARKDOWN and file.resolve() == file and file.is_file()


def changed_files(project):
    found = set()
    for corpus in project.config.get("corpus", []):
        root = (project.root / corpus["root"]).resolve()
        git = ["git", "-C", str(root)]
        repo = Path(subprocess.check_output([*git, "rev-parse", "--show-toplevel"], text=True).rstrip("\n"))
        status = subprocess.check_output([*git, "status", "--porcelain=v1", "-z", "--no-renames",
                                          "--untracked-files=all", "--", "."])
        for entry in status.split(b"\0"):
            if entry:
                file = repo / os.fsdecode(entry[3:])
                if markdown(file) and corpus_language(project, file):
                    found.add(file)
    return sorted(found)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def documents(project, path, lang, check):
    files = [project.root / path] if path else changed_files(project)
    checks = {item["path"]: item["lang"] for item in project.config.get("checks", [])}
    report = []
    for file in files:
        if not markdown(file) or not eligible(file.name, ["*"]):
            raise ValueError(f"Expected a regular Markdown file: {file}")
        name = os.path.relpath(file, project.root)
        language = lang or corpus_language(project, file) or checks.get(name)
        if not language:
            raise ValueError(f"Language unspecified for {name}. Supply --lang.")
        raw = file.read_bytes()
        text = raw.decode()
        findings = check(text=text, lang=language, path=name)["findings"]
        report.append({"path": name, "lang": language, "digest": hashlib.sha256(raw).hexdigest(),
                       "findings": [{**f, "line": text.count("\n", 0, f["start"]) + 1} for f in findings]})
    return report


def replace_file(file, contents):
    with NamedTemporaryFile(dir=file.parent, delete=False) as f:
        staged = Path(f.name)
        try:
            f.write(contents)
            f.flush()
            os.chmod(staged, S_IMODE(file.stat().st_mode))
            os.replace(staged, file)
        finally:
            staged.unlink(missing_ok=True)


def fix(project, report, token):
    if fingerprint(report) != token:
        raise ValueError("Drafts or findings changed. Check again before applying fixes.")
    edits = {}
    for doc in report:
        file = project.root / doc["path"]
        raw = file.read_bytes()
        if hashlib.sha256(raw).hexdigest() != doc["digest"]:
            raise ValueError(f"Draft changed: {doc['path']}")
        text = raw.decode()
        last = len(text)
        for f in reversed(doc["findings"]):
            if not f["suggest"]:
                continue
            start, end = f["start"], f["end"]
            if end > last or text[start:end] != f["surface"]:
                raise ValueError(f"Conflicting spans in {doc['path']}. Review manually.")
            text = text[:start] + f["suggest"] + text[end:]
            last = start
        if text.encode() != raw:
            edits[file] = raw, text.encode()
    written = []
    try:
        for file, (original, updated) in edits.items():
            if not markdown(file) or file.read_bytes() != original:
                raise ValueError(f"Draft changed: {file}")
            replace_file(file, updated)
            written.append(file)
    except (OSError, ValueError):
        for file in reversed(written):
            original, updated = edits[file]
            if file.read_bytes() == updated:
                replace_file(file, original)
        raise
