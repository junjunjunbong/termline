"""Record the Quickstart review for the hosted viewer.

Run from the repository root: uv run python web/tools/export_review_demo.py

The browser review page (web/review.html) cannot reach a review server, so this script runs the real one ahead of
time. It prepares the Quickstart review on a temporary Git copy and records the page's first state, every saved
decision, every evidence text, and, for each combination of button choices, the finish summary, the apply result
and the Git diff. web/review_demo.js answers the page's requests from this file. Only wording a person writes
in the browser is filled in there, with the same agreement rules the page already uses for its preview.
"""

import argparse
import gzip
import itertools
import json
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from termline import batch
from termline.project import Project, build
from termline.review import Review, prepare

REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "examples" / "quickstart"
OUT = REPO / "web" / "data" / "review-demo.json.gz"
PAGE = REPO / "web" / "review.html"
TITLE = "<title>termline · Review decisions</title>\n"
# The site's tab icons, then the script that answers the page's requests in the browser.
SHIM = ('<link rel="icon" href="./favicon.png" sizes="32x32" type="image/png">\n'
        '<link rel="icon" href="./favicon.svg" type="image/svg+xml">\n'
        '<link rel="apple-touch-icon" href="./apple-touch-icon.png">\n'
        '<script src="./review_demo.js"></script>\n')


def page():
    """The shipped review page with the script that answers its requests in the browser."""
    html = (REPO / "termline" / "review.html").read_text(encoding="utf-8")
    if html.count(TITLE) != 1:
        raise SystemExit("termline/review.html no longer has the title line this script inserts after.")
    return html.replace(TITLE, TITLE + SHIM)
# Recorded decisions carry this name. The page shows the name the person enters instead.
PLACEHOLDER = "Reviewer"
# A saved decision in the evidence text carries the reviewer and the day. Both are filled in on the page.
DECISION = re.compile(r'("date":)"\d{4}-\d{2}-\d{2}"(,"decided_by":)"' + PLACEHOLDER + '"')
ITEM_CHOICES = ("A", "B", "-")  # keep, change, decide later
AUTO_CHOICES = ("-", "A")  # stay renamed, changed to Keep
CHANGE_FIELDS = ("id", "path", "lang", "line", "col", "surface", "replacement", "sentence", "after", "rule")
KEPT_FIELDS = ("id", "path", "lang", "line", "surface", "sentence", "rule")


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout


def prepared(temporary):
    root = shutil.copytree(SOURCE, Path(temporary) / "handbook", ignore=shutil.ignore_patterns(
        "*.db", "*.db-wal", "*.db-shm", "*.rl", "*.termline-server.json", ".cache", "__pycache__", ".env", ".env.*"))
    git(root, "init", "-q")
    git(root, "config", "user.name", PLACEHOLDER)
    git(root, "config", "user.email", "reviewer@example.invalid")
    git(root, "config", "core.autocrlf", "false")
    project = Project(root.resolve())
    build(project, scan_corpus=True)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "Quickstart before the review")
    session = prepare(project, batch.ALL)["session"]
    return root, session


def opened(pristine, session, temporary, name):
    root = shutil.copytree(pristine, Path(temporary) / name, symlinks=True)
    return root, Review(Project(root.resolve()), Path(session).name)


def evidence_text(review, key):
    return DECISION.sub(r'\1"@date@"\2"@reviewer@"', review.evidence_text(key))


def without(record, *keys):
    return {k: v for k, v in record.items() if k not in keys}


def diff_text(root):
    # The index line names blob hashes that differ for wording written in the browser, so it is left out.
    return "".join(line for line in git(root, "diff", "--no-color", "--", "docs").splitlines(keepends=True)
                   if not line.startswith("index "))


def export():
    with TemporaryDirectory(prefix="termline-review-demo-") as temporary:
        pristine, session = prepared(temporary)
        _, first = opened(pristine, session, temporary, "first")
        state = first.state()
        items = [i["id"] for i in state["items"]]
        renames = [r["id"] for r in state["automatic_rows"] if r["action"] == "rename"]
        state.update(session="quickstart", workflow="quickstart", reviewer="", saved={}, editable=[])

        saved, evidence = {}, {}
        for row in [*state["items"], *state["automatic_rows"]]:
            evidence[row["id"]] = {"-": evidence_text(first, row["id"])}
        for key, choices in [*((i, ("A", "B")) for i in items), *((r, ("A",)) for r in renames)]:
            saved[key] = {}
            for choice in choices:
                root, review = opened(pristine, session, temporary, "decide")
                review.decide(key, choice)
                saved[key][choice] = without(review.state()["saved"][key], "date", "decided_by")
                evidence[key][choice] = evidence_text(review, key)
                shutil.rmtree(root)

        results = {}
        for combo in itertools.product(*[ITEM_CHOICES] * len(items), *[AUTO_CHOICES] * len(renames)):
            root, review = opened(pristine, session, temporary, "combo")
            for key, choice in zip([*items, *renames], combo):
                if choice != "-":
                    review.decide(key, choice)
            finish = review.summary()
            record = {"finish": {
                **{k: finish[k] for k in ("decided", "total", "left_for_later", "message", "remaining", "counts")},
                # The sentence offset and the surface as written, before any particle was fitted to it.
                "changes": [{**{k: c.get(k) for k in CHANGE_FIELDS}, "start": c["location"]["start"],
                             "surface": c["location"]["surface"]} for c in finish["changes"]],
                "kept": [{k: c.get(k) for k in KEPT_FIELDS} for c in finish["kept"]]}}
            if finish["changes"]:
                applied = review.summary(apply_token=finish["token"])
                record["applied"] = {k: applied[k] for k in ("message", "diff_summary", "gap_notice") if k in applied}
                record["diff"] = diff_text(root)
            results["".join(combo)] = record
            shutil.rmtree(root)

        # After a write, a translated passage whose wording has none of its language's registered forms is reported
        # as a gap. Only written wording can cause one here; record the engine's notice for it.
        translated = [i for i in state["items"] if i["lang"] != "en"]
        if len(translated) != 1:
            raise SystemExit("The page fills in one gap notice; the review now has a different number of translations.")
        root, review = opened(pristine, session, temporary, "gap")
        review.decide(translated[0]["id"], "Edit", text="검증 세트")
        gap = review.summary(apply_token=review.summary()["token"])["gap_notice"]
        shutil.rmtree(root)
        concepts = {row["from_concept"] for row in Project(pristine).read("changes")}
        forms = {}
        for row in Project(pristine).read("terms"):
            if row["concept_id"] in concepts:
                forms.setdefault(row["lang"], []).append(row["text"])

    return {"meta": {"source": "examples/quickstart", "placeholder": PLACEHOLDER,
                     "order": {"items": items, "renames": renames},
                     "choices": {"items": "".join(ITEM_CHOICES), "renames": "".join(AUTO_CHOICES)},
                     "forms": forms, "gap_notice": gap},
            "state": state, "saved": saved, "evidence": evidence, "results": results}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    PAGE.write_text(page(), encoding="utf-8")
    data = export()
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    # mtime=0 keeps the file identical when the recording does not change.
    args.out.write_bytes(gzip.compress(raw, mtime=0))
    print(f"{args.out.relative_to(REPO) if args.out.is_relative_to(REPO) else args.out}: "
          f"{len(data['results'])} combinations, {len(raw):,} bytes before compression")


if __name__ == "__main__":
    main()
