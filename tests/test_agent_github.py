import json
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


SCRIPTS = Path(__file__).resolve().parents[1] / "examples/github"
FIXTURE = SCRIPTS / "fixture.json"


def report():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_render_fixture_with_script():
    comment = subprocess.check_output(
        [sys.executable, "-I", str(SCRIPTS / "render_comment.py"), str(FIXTURE)], encoding="utf-8"
    )
    assert comment.startswith("<!-- termline:check -->\n")
    assert "**2 findings**" in comment
    assert "`deprecated` 1" in comment and "`undefined_abbreviation` 1" in comment
    assert "`docs/overview.md:4`" in comment and "`docs/storage.md:12`" in comment
    assert "`control plane`" in comment
    assert "`en` · rename 2, keep 3, review 1, unrelated 0" in comment


def test_render_limits_and_prioritizes_findings():
    render = runpy.run_path(str(SCRIPTS / "render_comment.py"))["render"]
    assert "**0 findings**" in render({"check": {"findings": [], "counts": {}}, "plans": []})
    data = report()
    first, other = data["check"]["findings"]
    data["check"]["findings"] = [dict(other, line=i, path="docs/table.md") for i in range(1, 14)]
    data["check"]["findings"].append(dict(first, kind="forbidden", message="a `` b\n## heading"))
    data["check"]["counts"] = {"forbidden": 1, "undefined_abbreviation": 13}
    comment = render(data)
    assert "10 of 14" in comment and comment.count("docs/table.md:") == 9
    assert comment.index("docs/overview.md:4") < comment.index("docs/table.md:1")
    assert "``` a `` b ## heading ```" in comment


CSV_HEADER = "id,from_concept,to_term,decided_by,date,note\n"
OLD_ROW = 'old,c,t,team,,"some, note"\n'
NEW_ROWS = 'new,c,t,team,,"two\nlines"\n"new, too",c,t,team,,note\n'


@pytest.mark.parametrize(("before", "after", "markdown", "plans"), [
    (None, None, True, []),
    (None, CSV_HEADER + NEW_ROWS, False, ["new", "new, too"]),
    (CSV_HEADER + OLD_ROW, CSV_HEADER + NEW_ROWS + OLD_ROW, True, ["new", "new, too"]),
    (CSV_HEADER + OLD_ROW, CSV_HEADER + OLD_ROW.replace("some, note", "edit"), True, []),
    (CSV_HEADER + NEW_ROWS, None, False, []),
])
def test_collect_uses_added_csv_ids_and_changed_markdown(tmp_path, monkeypatch, before, after, markdown, plans):
    collect = runpy.run_path(str(SCRIPTS / "pr_check.py"))["collect"]
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    vocab = Path("vocab")
    vocab.mkdir()
    changes = vocab / "changes.csv"

    def tree():
        subprocess.run(["git", "add", "-A"], check=True)
        return subprocess.check_output(["git", "write-tree"], text=True).strip()

    if before is not None:
        changes.write_text(before)
    Path("deleted.md").touch()
    base = tree()
    if after is None:
        changes.unlink(missing_ok=True)
    else:
        changes.write_text(after)
    Path("deleted.md").unlink()
    if markdown:
        Path("docs").mkdir()
        path = Path("docs/new file.md") if before else Path("new file.markdown")
        path.write_text("A draft.\n")
    Path("notes.txt").write_text("other change\n")
    head = tree()
    calls = []
    fixture = report()
    original = subprocess.run

    def run(args, **kwargs):
        if args[0] == "git":
            # These two index trees stand in for the PR base and HEAD.
            args = [head if part == "HEAD" else part.replace("HEAD:", head + ":") for part in args]
            return original(args, **kwargs)
        calls.append(args[1:])
        result = b""
        if args[1] == "check":
            assert args[2:5] == ["--diff", base, "--format"]
            if args[-1] == "md":
                result = "# Draft check\n"
            else:
                result = json.dumps(fixture["check"]).encode()
        if args[1] == "plan":
            assert args[2].startswith("--change=") and args[3:] == ["--format", "json"]
            change = args[2].removeprefix("--change=")
            result = json.dumps(dict(fixture["plans"][0], change=change, rev="test", mentions=[])).encode()
        status = int(args[1] == "check" and before is not None)
        return subprocess.CompletedProcess(args, status, stdout=result)

    monkeypatch.setattr(subprocess, "run", run)
    collect(base, tmp_path)
    result = json.loads(Path("report.json").read_text())
    assert [p["change"] for p in result["plans"]] == plans
    expected_calls = (["build"] if markdown or plans else []) + (["scan"] if plans else [])
    assert [c[0] for c in calls] == expected_calls + (["check", "check"] if markdown else []) + ["plan"] * len(plans)
    assert result["check"] == (fixture["check"] if markdown else {"findings": [], "counts": {}})
    expected_md = "# Draft check\n" if markdown else "No changed Markdown files.\n"
    assert Path("check.md").read_text() == expected_md


@pytest.mark.parametrize(("status", "stdout"), [
    (1, b""), (1, b'{"counts": {}, "findings": []}'), (2, b'{"counts": {}, "findings": []}'),
])
def test_failed_check_cannot_publish_a_clean_result(monkeypatch, status, stdout):
    check = runpy.run_path(str(SCRIPTS / "pr_check.py"))["check_markdown"]
    monkeypatch.setattr(subprocess, "run", lambda args, **kwargs: subprocess.CompletedProcess(args, status, stdout))
    with pytest.raises(subprocess.CalledProcessError):
        check("base")


@pytest.mark.skipif(not shutil.which("bash") or not shutil.which("jq"), reason="comment publisher needs bash and jq")
@pytest.mark.parametrize("existing", [False, True])
def test_post_or_update_only_the_marked_bot_comment(tmp_path, existing):
    comment = tmp_path / "comment.md"
    body = runpy.run_path(str(SCRIPTS / "render_comment.py"))["render"](report())
    comment.write_text(body)
    pages = [[{"id": 10, "user": {"login": "contributor"}, "body": body},
              {"id": 11, "user": {"login": "github-actions[bot]"}, "body": "different check"}],
             [{"id": 12, "user": {"login": "github-actions[bot]"}, "body": body}] if existing else []]
    responses = tmp_path / "pages"
    responses.write_text("\n".join(json.dumps(page) for page in pages))
    # Exercise the action's publisher with a local replacement for gh.
    shell = """
gh() {
    if [[ "$2" == --paginate ]]; then
        [[ "$3" == 'repos/team/docs/issues/9/comments?per_page=100' ]] || return 1
        cat "$PAGES"
    else
        printf '%s\\n' "$@"
    fi
}
source "$1"
"""
    result = subprocess.check_output(
        ["bash", "-c", shell, "test", str(SCRIPTS / "post_comment.sh")], text=True,
        env={**os.environ, "GITHUB_REPOSITORY": "team/docs", "PR_NUMBER": "9",
             "COMMENT_FILE": str(comment), "PAGES": str(responses)}
    )
    endpoint = "repos/team/docs/issues/comments/12" if existing else "repos/team/docs/issues/9/comments"
    assert result.splitlines() == ["api", "--silent", "-X", "PATCH" if existing else "POST",
                                   endpoint, "-F", f"body=@{comment}"]
