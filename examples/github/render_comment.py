"""Render a check and its optional plans as a single GitHub comment."""

import argparse
import json
import re
from pathlib import Path


MARKER = "<!-- termline:check -->"
PRIORITY = ("forbidden", "deprecated", "undefined_abbreviation", "synonym_drift", "unregistered")
LIMIT = 10


def code(value, *, full=False):
    """Keep even Markdown syntax and multiline CSV fields inside a code span."""
    text = " ".join(str(value).splitlines()).replace("\t", "\\t")
    if not full and len(text) > 240:
        text = text[:239] + "…"
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    if longest:
        text = f" {text} "
    return f"{fence}{text}{fence}"


def render(report):
    check = report["check"]
    counts = check["counts"]
    total = sum(counts.values())
    lines = [MARKER, "## termline vocabulary check", "",
             f"**{total} finding{'s' if total != 1 else ''}** on changed Markdown lines."]
    if total:
        lines.extend(["", ", ".join(f"{code(k)} {n}" for k, n in sorted(counts.items()) if n)])

    ranks = {kind: index for index, kind in enumerate(PRIORITY)}
    findings = sorted(check["findings"], key=lambda f: (
        ranks.get(f["kind"], len(ranks)), f["path"], f["line"], f["start"]
    ))
    if findings:
        lines.extend(["", f"### Top findings ({min(len(findings), LIMIT)} of {len(findings)})", ""])
        for finding in findings[:LIMIT]:
            location = code(f"{finding['path']}:{finding['line']}", full=True)
            surface = code(finding["surface"])
            suggestion = f" → {code(finding['suggest'])}" if finding.get("suggest") else ""
            message = f" · {code(finding['message'])}" if finding["message"] else ""
            lines.append(f"- {location} · {code(finding['kind'])} · {surface}{suggestion}{message}")

    if report["plans"]:
        lines.extend(["", "### Rename plans", ""])
        for plan in report["plans"]:
            lines.append(f"- {code(plan['change'])}")
            if not plan["counts"]:
                lines.append("  - No mentions.")
            for lang, counts in sorted(plan["counts"].items()):
                actions = ", ".join(f"{a} {counts.get(a, 0)}" for a in ("rename", "keep", "review", "unrelated"))
                lines.append(f"  - {code(lang)} · {actions}")

    # Leave room for UTF-8 and for the truncation notice in GitHub's body limit.
    output = []
    size = 0
    for line in lines:
        size += len(line.encode("utf-8")) + 1
        if size > 60000:
            output.extend(["", "Additional rows omitted to fit this comment."])
            break
        output.append(line)
    return "\n".join(output) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    print(render(json.loads(args.report.read_text(encoding="utf-8"))), end="")
