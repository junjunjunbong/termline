"""Return advisory context for a Markdown edit in a configured corpus."""

import json
import os
import sys
from contextlib import closing
from pathlib import Path

import relate

from termline import api
from drafts import corpus_language
from termline.ingest import decoded
from termline.project import Project, plugin_project


def main():
    event = json.load(sys.stdin)
    if event.get("hook_event_name") != "PostToolUse" or event.get("tool_name") not in {"Write", "Edit"}:
        return
    open_folder = Path(os.environ["CLAUDE_PROJECT_DIR"])
    root = plugin_project(open_folder)
    cwd = Path(event.get("cwd", open_folder)).resolve()
    file = cwd / event["tool_input"]["file_path"]
    if file.suffix.lower() not in {".md", ".markdown"} or file.resolve() != file or not file.is_file():
        return
    project = Project(root)
    lang = corpus_language(project, file)
    if not lang or not project.store.is_file():
        return
    body = decoded(file.read_bytes())
    if body is None:
        return
    path = os.path.relpath(file, root)
    # The CLI retries a locked store. For edit feedback, give the writer priority.
    with closing(relate.connect(str(project.store), read_only=True)) as db:
        findings = api.check(db, body, lang, path)["findings"]
    if findings:
        lines = [f"termline check ({lang}) — {path}"]
        for finding in findings:
            lines.append(f"- {finding['kind']} [{finding['start']},{finding['end']}): "
                         f"{finding['surface']} — {finding['message']}")
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse", "additionalContext": "\n".join(lines),
        }}, ensure_ascii=False))


if __name__ == "__main__":
    main()
