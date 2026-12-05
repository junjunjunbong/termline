"""Select working-tree drafts and report vocabulary findings."""

import hashlib
import os
import subprocess
from pathlib import Path

from termline.check import corpus_language
from termline.ingest import eligible

MARKDOWN = {".md", ".markdown"}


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
