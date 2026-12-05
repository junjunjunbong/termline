"""Score frozen coordinates after predictions. No product or Git calls."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import mean
from urllib.parse import unquote

from .baselines import BLIND, SKIP
from .predict import ABLATION, FULL, Input


@dataclass(frozen=True)
class Label:
    point: Input
    task: str
    col: int = 0
    form: str = ""


def coordinate(row, lang):
    return Input(row["eval_rev"], unquote(row["eval_path"]), int(row["eval_line"] or 0), lang)


def project_inputs(tables):
    # No eligibility filtering. English retained positions come from the same
    # contributor/file groups as the rename candidates, including unscored rows.
    points = [coordinate(row, "ko") for row in tables["ko"]]
    points.extend(coordinate(row, row["lang"]) for row in tables["local"])
    points.extend(Input(row["parent"], unquote(row["parent_path"]), 0, "en")
                  for row in tables["english"])
    return points


def labels(tables):
    rows = []
    for r in tables["ko"]:
        if r["use"] == "score":
            task = {"master": "translation", "whitelist": "not_attempted"}[r["family"]]
            rows.append(Label(coordinate(r, "ko"), task))
    rows.extend(Label(coordinate(r, r["lang"]), "translation")
                for r in tables["local"] if r["use"] == "published")
    parents = {}
    for r in tables["english"]:
        path = unquote(r["parent_path"])
        if parents.setdefault((r["sha"], path), r["parent"]) != r["parent"]:
            raise ValueError("Inconsistent contributor parent")
        if r["use"] == "published":
            rows.append(Label(Input(r["parent"], path, int(r["before_line"]), "en"), "rename"))
    for r in tables["retained"]:
        if r["eligible"] == "1":
            path = unquote(r["parent_path"])
            # sha is a relational join key. It is never passed to Git or inference.
            parent = parents[r["sha"], path]
            rows.append(Label(Input(parent, path, int(r["parent_line"]), "en"), "retain",
                              int(r["parent_col"]), r["form"]))
    return rows


def ratio(hit, total):
    return {"hits": hit, "rows": total, "rate": hit / total if total else None}


def rates(observations):
    by_lang, by_file = defaultdict(list), defaultdict(list)
    for p, hit in observations:
        by_lang[p.lang].append(hit)
        by_file[p.lang, p.eval_path].append(hit)
    files = [mean(v) for v in by_file.values()]
    return {"micro": ratio(sum(hit for _, hit in observations), len(observations)),
            "per_language": {k: ratio(sum(v), len(v)) for k, v in sorted(by_lang.items())},
            "file_macro": {"files": len(files), "rate": mean(files) if files else None}}


class Decisions:
    def __init__(self, batches, method):
        self.lines = defaultdict(set)
        self.positions = {}
        self.spelling = {}
        for batch in batches:
            result = batch["methods"][method]
            for m in result["mentions"]:
                point = Input(batch["rev"], m["path"], m["line"], m["lang"])
                action = m["action"]
                if action not in {"rename", "keep", "unrelated", "review"}:
                    raise ValueError(f"Unknown action {action}")
                self.lines[point].add(action)
                if self.positions.setdefault((point, m["col"]), action) != action:
                    raise ValueError("Conflicting actions at one position")
            for s in result.get("spelling", []):
                p = Input(batch["rev"], s["path"], s["line"], "en")
                self.spelling[p, s["col"]] = s

    def recall(self, rows):
        return rates([(r.point, "rename" in self.lines[r.point]) for r in rows])

    def retention(self, rows):
        actions = Counter()
        correct, spellings = [], []
        for r in rows:
            key = r.point, r.col
            action = self.positions.get(key, "no_mention")
            actions[action] += 1
            correct.append((r.point, action in {"keep", "unrelated"}))
            proof = self.spelling.get(key)
            if proof is None or proof["original"] != r.form:
                raise ValueError("Retained coordinate does not match the original parent token")
            spellings.append((r.point, proof["preserved"] and proof["applied"] == r.form))
        return {"keep_accuracy": rates(correct), "damage": actions["rename"],
                "review": actions["review"], "no_mention": actions["no_mention"],
                "actions": dict(sorted(actions.items())), "applied_spelling": rates(spellings)}


def score(tables, batches, *, include_ablation=True):
    batches = list(batches)
    present = {b["rev"]: set(b["present"]) for b in batches}
    tasks = defaultdict(list)
    for row in labels(tables):
        tasks[row.task].append(row)
    candidates = [coordinate(r, "ko") for r in tables["ko"]]
    candidates.extend(coordinate(r, r["lang"]) for r in tables["local"])

    def absent(p):
        return p.eval_path not in present[p.eval_rev]

    report = {
        "test1": {"not_attempted": {"family": "whitelist", "rows": len(tasks["not_attempted"])},
                  "moved_or_deleted": {
                      "candidate_rows": sum(map(absent, candidates)),
                      "attempted_rows": sum(absent(r.point) for r in tasks["translation"])},
                  "methods": {}},
        "test2": {"methods": {}},
    }
    methods = (FULL, ABLATION, BLIND, SKIP) if include_ablation else (FULL, BLIND, SKIP)
    for method in methods:
        availability = {method in b["methods"] for b in batches}
        if method == ABLATION and availability == {False}:
            report["test1"]["methods"][method] = {"status": "unavailable"}
            continue
        if availability != {True}:
            raise ValueError(f"Incomplete predictions for {method}")
        decisions = Decisions(batches, method)
        report["test1"]["methods"][method] = decisions.recall(tasks["translation"])
        if method != ABLATION:
            report["test2"]["methods"][method] = {
                "rename_recall": decisions.recall(tasks["rename"]), **decisions.retention(tasks["retain"])}
    return report


def display(rate):
    return "n/a" if rate is None else f"{rate:.1%}"


def micro(metric):
    m = metric["micro"]
    return f"{m['hits']}/{m['rows']} ({display(m['rate'])})"


def markdown(report, *, heading="# Kubernetes backtest", note=""):
    one, two = report["test1"], report["test2"]
    subheading = heading.split(" ", 1)[0] + "#"
    lines = [heading, ""]
    if note:
        lines.extend([note, ""])
    lines += [f"{subheading} Test 1. Translation rename recall", "",
             "| Method | Micro | File macro | Files |", "|---|---:|---:|---:|"]
    for name, metric in one["methods"].items():
        if metric.get("status") == "unavailable":
            lines.append(f"| {name} | unavailable | — | — |")
        else:
            f = metric["file_macro"]
            lines.append(f"| {name} | {micro(metric)} | {display(f['rate'])} | {f['files']} |")
    lines += ["", "| Language | Method | Hits / rows | Recall |", "|---|---|---:|---:|"]
    for name, metric in one["methods"].items():
        for lang, r in metric.get("per_language", {}).items():
            lines.append(f"| {lang} | {name} | {r['hits']}/{r['rows']} | {display(r['rate'])} |")
    moved = one["moved_or_deleted"]
    lines += ["", f"The run reports {one['not_attempted']['rows']} Korean whitelist rows as not attempted.",
              f"The input page was absent for {moved['candidate_rows']} candidate rows, "
              f"including {moved['attempted_rows']} attempted rows.", "",
              f"{subheading} Test 2. English contributor edits", "",
              "| Method | Rename recall | Rename file macro | Keep accuracy | Keep file macro | "
              "Damage | Review | No mention | Spelling preserved after apply |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for name, m in two["methods"].items():
        recall, keep = m["rename_recall"], m["keep_accuracy"]
        lines.append(f"| {name} | {micro(recall)} | {display(recall['file_macro']['rate'])} | "
                     f"{micro(keep)} | {display(keep['file_macro']['rate'])} | {m['damage']} | "
                     f"{m['review']} | {m['no_mention']} | {micro(m['applied_spelling'])} |")
    return "\n".join(lines) + "\n"
