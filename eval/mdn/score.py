"""Join key coordinates to completed page plans and disposable apply readbacks."""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from eval.baselines import BLIND, SKIP, line_starts
from eval.predict import ABLATION, FULL
from eval.score import Decisions, Label, display, micro

from .baselines import Readback
from .predict import Page

METHODS = (FULL, ABLATION, BLIND, SKIP)


@dataclass(frozen=True)
class Point:
    page: Page
    line: int

    @property
    def lang(self):
        return self.page.lang

    @property
    def eval_path(self):
        return self.page.path


def labels(tables):
    parents = {}
    tasks = defaultdict(list)
    for r in tables["english"]:
        parent = r["parent"]
        path = r["parent_path"]
        if parents.setdefault((r["sha"], path), parent) != parent:
            raise ValueError("Inconsistent contributor parent")
        if r["use"] in {"published", "literal_change"}:
            p = Point(Page("english", "en", parent, parent, path), int(r["before_line"]))
            task = "rename" if r["use"] == "published" else "literal_change"
            tasks[task].append(Label(p, task, form=r["old_form"]))
    for r in tables["retained"]:
        if r["eligible"] == "1":
            path = r["parent_path"]
            parent = parents[r["sha"], path]
            p = Point(Page("english", "en", parent, parent, path), int(r["parent_line"]))
            tasks["retain"].append(Label(p, "retain", int(r["parent_col"]), r["form"]))
    for r in tables["local"]:
        p = Point(Page("translation", r["lang"].lower(), r["eval_rev"], r["en_rev"], r["eval_path"]),
                  int(r["eval_line"] or 0))
        tasks["candidate"].append(Label(p, "candidate"))
        if r["use"] in {"published", "literal_change"}:
            task = "translation" if r["use"] == "published" else "literal_change"
            tasks[task].append(Label(p, task, form=r["old_form"]))
    return tasks


class PageDecisions(Decisions):
    def __init__(self, plans, method):
        self.lines = defaultdict(set)
        self.positions = {}
        self.spelling = {}
        for page, batch in plans.items():
            for m in batch["methods"][method]["mentions"]:
                if m["path"] != page.path or m["lang"] != page.lang:
                    raise ValueError("A source page leaked into the target decisions")
                p = Point(page, m["line"])
                action = m["action"]
                if action not in {"keep", "unrelated", "rename", "review"}:
                    raise ValueError(f"Unknown action {action}")
                self.lines[p].add(action)
                if self.positions.setdefault((p, m["col"]), action) != action:
                    raise ValueError("Conflicting decisions at a single position")

    def outcomes(self, rows):
        return dict(sorted(Counter(" + ".join(sorted(self.lines[r.point])) or "no_mention"
                                   for r in rows).items()))


def literal_row(label, batch, original):
    p = label.point
    starts = line_starts(original)
    matches = []
    if 0 < p.line < len(starts) and label.form:
        begin = starts[p.line-1]
        line = original[begin:starts[p.line]]
        mentions = batch["methods"][FULL]["mentions"]
        for token in re.finditer(re.escape(label.form), line, re.I):
            lo, hi = begin + token.start(), begin + token.end()
            actions = set()
            for m in mentions:
                pos = starts[m["line"]-1] + m["col"] - 1
                if pos < hi and lo < pos + len(m["surface"]):
                    actions.add(m["action"])
            matches.append(dict(col=token.start()+1, actions=sorted(actions) or ["no_mention"]))
    return dict(rev=p.page.rev, en_rev=p.page.en_rev, path=p.eval_path, lang=p.lang, line=p.line,
                old_form=label.form, matches=matches)


def score(tables, pages, batches, audit):
    tasks = labels(tables)
    plans = dict(zip(pages, batches, strict=True))
    dirs = {page: audit / str(i) for i, page in enumerate(pages)}
    for page, batch in plans.items():
        present, missing = set(batch["present"]), set(batch["missing"])
        if (batch["rev"] != page.rev or set(batch["methods"]) != set(METHODS)
                or present & missing or present | missing != {page.path, page.english_path}):
            raise ValueError("Prediction batch disagrees with the revision manifest")
    for rows in tasks.values():
        for r in rows:
            if r.point.page not in plans:
                raise ValueError(f"Key page missing from revision manifest: {r.point.page}")
    def absent(rows):
        return sum(r.point.eval_path in plans[r.point.page]["missing"] for r in rows)
    translation = {"moved_or_deleted": {"candidate_rows": absent(tasks["candidate"]),
                                        "attempted_rows": absent(tasks["translation"])}, "methods": {}}
    english = {"methods": {}}
    retained = defaultdict(list)
    for r in tasks["retain"]:
        retained[r.point.page].append(r)
    for method in METHODS:
        d = PageDecisions(plans, method)
        translation["methods"][method] = dict(**d.recall(tasks["translation"]),
                                              actions=d.outcomes(tasks["translation"]))
        if method == ABLATION:
            continue
        for page, rows in retained.items():
            before = (dirs[page] / "original").read_bytes().decode()
            after = (dirs[page] / method).read_bytes().decode()
            readback = Readback(page.path, before, after, plans[page]["methods"][method]["mentions"])
            for r in rows:
                d.spelling[r.point, r.col] = readback.proof(r.point.line, r.col, r.form)
        english["methods"][method] = dict(rename_recall=d.recall(tasks["rename"]),
                                          rename_actions=d.outcomes(tasks["rename"]),
                                          **d.retention(tasks["retain"]))
    literal = []
    for r in tasks["literal_change"]:
        page = r.point.page
        original = ((dirs[page] / "original").read_bytes().decode()
                    if page.path in plans[page]["present"] else "")
        literal.append(literal_row(r, plans[page], original))
    return dict(test1=translation, test2=english, literal_change=literal)


def markdown(report, *, registered=None, amendment=None):
    one = report["test1"]
    lines = ["# MDN Web Docs backtest", "", "## Translation rename recall", "",
             "| Method | Hits / rows | File macro | By language | Actions on scored lines |",
             "|---|---:|---:|---|---|"]
    if registered is not None:
        if amendment is None:
            raise ValueError("The comparison needs its protocol amendment number.")
        lines[:0] = [f"After-the-fact result under [Amendment {amendment}](../../PROTOCOL.md).",
                     "", "Each pair reads **registered → after the fact**.", ""]

    def counts(values):
        return ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in values.items())

    def translation(m):
        langs = ", ".join(f"{k} {v['hits']}/{v['rows']}" for k, v in m["per_language"].items())
        return [micro(m), display(m["file_macro"]["rate"]), langs, counts(m["actions"])]

    def english(m):
        recall, keep = m["rename_recall"], m["keep_accuracy"]
        return [micro(recall), display(recall["file_macro"]["rate"]), counts(m["rename_actions"]),
                micro(keep), display(keep["file_macro"]["rate"]), str(m["damage"]), str(m["review"]),
                str(m["no_mention"]), micro(m["applied_spelling"])]

    def rows(test, cells):
        for method, m in report[test]["methods"].items():
            values = cells(m)
            if registered is not None:
                original = cells(registered[test]["methods"][method])
                values = [f"{a} → {b}" for a, b in zip(original, values, strict=True)]
            yield "| " + " | ".join([method, *values]) + " |"

    lines.extend(rows("test1", translation))
    moved = one["moved_or_deleted"]
    lines += ["", f"The input page was absent for {moved['candidate_rows']} translation candidates, "
              f"including {moved['attempted_rows']} published rows.", "", "## English contributor edits", "",
              "| Method | Rename hits / rows | Rename file macro | Actions on rename lines | "
              "Keep hits / positions | Keep file macro | Damage | Review | No mention | Spelling preserved |",
              "|---|---:|---:|---|---:|---:|---:|---:|---:|---:|"]
    lines.extend(rows("test2", english))
    lines += ["", "## Literal changes outside recall", "",
              "| Revision | Page | Line | Former spelling | Termline action by column |", "|---|---|---:|---|---|"]
    for r in report["literal_change"]:
        actions = ", ".join(f"{m['col']} ({', '.join(m['actions']).replace('_', ' ')})" for m in r["matches"])
        lines.append(f"| {r['rev']} | {r['path']} | {r['line']} | {r['old_form']} | {actions or 'No matching text'} |")
    if not report["literal_change"]:
        lines += ["", "The key contains no literal changes."]
    return "\n".join(lines) + "\n"
