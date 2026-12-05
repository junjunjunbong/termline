"""Return advisory context for a Markdown edit in a configured corpus."""

import os
import signal

if __name__ == "__main__":
    # Bound the whole advisory process, including SDK imports and teardown.
    signal.signal(signal.SIGALRM, lambda *_: os._exit(0))
    signal.setitimer(signal.ITIMER_REAL, 1.65)

import json
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import relate

from termline import api
from drafts import corpus_language
from termline.ingest import decoded
from termline.mcp_server import live_endpoint
from termline.project import Project, plugin_project


def previous_text(event, file, body):
    response = event.get("tool_response")
    if isinstance(response, dict) and isinstance(response.get("originalFile"), str):
        return response["originalFile"], body
    if event["tool_name"] == "Edit":
        args = event["tool_input"]
        old, new = args.get("old_string"), args.get("new_string")
        if isinstance(old, str) and isinstance(new, str):
            if new and body.count(new) == 1:
                return body.replace(new, old, 1), body
            # The result may contain identical strings at other positions.
            return old, new
    else:
        # HEAD:./ resolves the filename relative to the containing directory,
        # including for corpora mounted outside the vocabulary project.
        try:
            git = ["git", "--literal-pathspecs", "-C", file.parent]
            tracked = subprocess.run([*git, "ls-files", "--error-unmatch", "--", file.name],
                                     capture_output=True, timeout=.25)
            if tracked.returncode:
                return None, body
            result = subprocess.run([*git, "show", "HEAD:./" + file.name],
                                    capture_output=True, timeout=.25)
            if result.returncode == 0:
                return decoded(result.stdout), body
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None, body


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
    before, after = previous_text(event, file, body)

    def findings_for(check):
        args = dict(lang=lang, path=path)
        if before is None:
            return check(text=body, **args)["findings"]
        if after == body:
            return check(text=body, before=before, **args)["findings"]
        findings = check(text=body, **args)["findings"]
        for f in check(text=after, before=before, **args)["findings"]:
            if f["kind"] in {"kept_spelling", "needs_review"}:
                findings.append({**f, "fragment": True})
        return findings

    # The CLI retries a locked store. For edit feedback, give the writer priority.
    try:
        connection = relate.connect(str(project.store), read_only=True)
    except relate.OperationalError:
        endpoint = live_endpoint(project.store)
        if not endpoint:
            return
        from workflows import tool
        findings = findings_for(lambda **args: tool(project, endpoint, "check", local_endpoint=True, **args))
    else:
        with closing(connection) as db:
            findings = findings_for(lambda **args: api.check(db, **args))
    if findings:
        lines = [f"termline check ({lang}) — {path}"]
        for finding in findings:
            if finding.get("fragment"):
                lines.append("- In the edited text: " + finding["message"])
                continue
            lines.append(f"- {finding['surface']} [{finding['start']},{finding['end']}): {finding['message']}")
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PostToolUse", "additionalContext": "\n".join(lines),
        }}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
