"""Collect a pull request's check and rename plans in a termline project."""

import argparse
import csv
import io
import json
import subprocess
from pathlib import Path


CHANGES = "vocab/changes.csv"


def git(*args):
    return subprocess.check_output(["git", *args])


def change_ids(revision):
    if not git("ls-tree", "-z", "--name-only", revision, "--", CHANGES):
        return []
    contents = git("show", f"{revision}:{CHANGES}").decode("utf-8-sig")
    rows = csv.DictReader(io.StringIO(contents, newline=""))
    if "id" not in (rows.fieldnames or ()):
        raise ValueError(f"{CHANGES} is missing its id column")
    ids = [row["id"] for row in rows]
    if not all(ids) or len(ids) != len(set(ids)):
        raise ValueError(f"{CHANGES} requires a unique, nonempty id per row")
    return ids


def check_markdown(base):
    command = ["termline", "check", "--diff", base, "--format"]
    # Some checkers signal findings with exit 1. Accept that status only when
    # the structured run actually produced findings; propagate command errors.
    raw = subprocess.run([*command, "json"], stdout=subprocess.PIPE)
    if raw.returncode not in (0, 1) or not raw.stdout.strip():
        raw.check_returncode()
    check = json.loads(raw.stdout)
    if not check["findings"]:
        raw.check_returncode()
    md = subprocess.run([*command, "md"], stdout=subprocess.PIPE, encoding="utf-8")
    if md.returncode != raw.returncode or not md.stdout.strip():
        md.check_returncode()
    return check, md.stdout


def collect(base, report_dir):
    changed = git("diff", "--name-only", "-z", "--diff-filter=ACMRT", base, "HEAD",
                  "--", ":(icase,glob)**/*.md", ":(icase,glob)**/*.markdown")
    added_ids = []
    if git("diff", "--name-only", base, "HEAD", "--", CHANGES):
        previous = set(change_ids(base))
        added_ids = [change for change in change_ids("HEAD") if change not in previous]

    # Build from this PR's vocabulary, including changes that have no store yet.
    if changed or added_ids:
        subprocess.run(["termline", "build", "--project", "."], check=True)
    if added_ids:
        subprocess.run(["termline", "scan", "--project", "."], check=True)
    check = {"counts": {}, "findings": []}
    markdown = "No changed Markdown files.\n"
    if changed:
        check, markdown = check_markdown(base)
    plans = []
    for change in added_ids:
        result = json.loads(subprocess.check_output(
            ["termline", "plan", f"--change={change}", "--format", "json"]
        ))
        plans.append({"change": result["change"], "counts": result["counts"]})
    (report_dir / "check.md").write_text(markdown, encoding="utf-8")
    report = {"check": check, "plans": plans}
    (report_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", help="base commit SHA of the checked-out PR merge")
    parser.add_argument("report_dir", type=Path)
    args = parser.parse_args()
    collect(args.base, args.report_dir)
