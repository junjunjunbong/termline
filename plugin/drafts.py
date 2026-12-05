"""Select working-tree drafts and report vocabulary findings."""

import hashlib
import os
import subprocess
from pathlib import Path

from termline.ingest import configured_languages, document_language, eligible

MARKDOWN = {".md", ".markdown"}
IGNORED_DIRS = {".git", ".venv", ".hf", ".uv-cache", ".cache", "__pycache__", "node_modules"}


def corpus_language(project, file):
    corpora = project.config.get("corpus", [])
    for corpus in corpora:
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
        lang = corpus.get("lang", "en")
        if prefixes:
            for prefix in sorted(prefixes, key=len, reverse=True):
                if path.startswith(prefix.rstrip("/") + "/"):
                    lang = prefixes[prefix]
                    break
            else:
                continue
        if lang == "auto":
            return document_language(lang, path, file.read_text(encoding="utf-8"), configured_languages(corpora))
        return lang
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
