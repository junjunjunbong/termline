"""Score archived answers with the registered line, position and spelling measures."""

import json
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import TemporaryDirectory

from eval.baselines import BLIND, SKIP
from eval.predict import FULL, ROOT, predict
from eval.run import EVAL, check_denominators, read_raw
from eval.score import Decisions, labels, markdown, project_inputs, score

from .calls import EFFORT, MODEL, completed, read_receipt, run_lock
from .inputs import digest, prompt_bytes, read_manifest, tables_for, target_lines, targets
from .responses import predictions

ALONE = "model alone"


def reference_batches(tables, fixture):
    if not fixture:
        return read_raw(EVAL / "results/registered/predictions.jsonl.gz")
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=cache) as temp:
        return list(predict(project_inputs(tables), EVAL / "fixtures", Path(temp)))


def verify_selection(manifest, tables, batches):
    present = {b["rev"]: set(b["present"]) for b in batches}
    expected = {(rev, path) for rev, paths in targets(tables).items() for path in paths}
    found = {(rev, path) for rev, path in expected if path in present[rev]}
    for key, wanted in (("documents", found), ("absent", expected - found)):
        actual = {(doc["revision"], doc["path"]) for doc in manifest[key]}
        if actual != wanted:
            raise ValueError("The archived documents differ from the registered selection.")


def read_answer(answers, doc):
    stem = answers / doc["id"]
    answer = stem.with_suffix(".answer.json")
    receipt = read_receipt(stem)
    if receipt and (receipt["prompt_sha256"] != doc["prompt_sha256"] or receipt["document"] != doc["id"]):
        raise ValueError(f"Call receipt does not match the prompt for {doc['path']}.")
    if receipt and not completed(receipt):
        return receipt, None, "The CLI call failed or was interrupted."
    if not answer.is_file():
        if receipt.get("answer_sha256"):
            raise ValueError(f"The recorded answer is missing for {doc['path']}.")
        if receipt:
            return receipt, None, "The CLI returned no answer."
        raise ValueError(f"No call or answer recorded for {doc['path']}. Resume the run before scoring.")
    raw = answer.read_bytes()
    if "answer_sha256" in receipt and receipt["answer_sha256"] != digest(raw):
        raise ValueError(f"Answer differs from its receipt for {doc['path']}.")
    return receipt, raw, None


def cost_note(answers):
    path = answers / "cost.json"
    if not path.exists():
        return "No monetary cost supplied."
    cost = json.loads(path.read_bytes())
    basis = cost["basis"].strip()
    if not basis:
        raise ValueError("The cost record needs a billing basis.")
    if cost["usd"] is None:
        return f"Per-run charge unavailable. {basis}"
    try:
        amount = Decimal(str(cost["usd"]))
    except InvalidOperation:
        raise ValueError("The cost record needs a decimal USD amount.") from None
    if not amount.is_finite() or amount < 0:
        raise ValueError("The cost record needs a nonnegative USD amount.")
    return f"USD {amount} ({basis})"


def compare(answers, manifest, tables, batches):
    verify_selection(manifest, tables, batches)
    report = score(tables, batches, include_ablation=False)
    if not manifest["fixture"]:
        check_denominators(report)
    model_batches = []
    failures, activities = [], []
    extra = unknown_usage = bad_events = 0
    total_usage = Counter()
    cli_versions = set()
    for doc in manifest["documents"]:
        prompt = prompt_bytes(answers / "prompts", doc)
        lines = target_lines(prompt, doc["target_lines"])
        receipt, raw, error = read_answer(answers, doc)
        if receipt.get("cli_version"):
            cli_versions.add(receipt["cli_version"])
        result, outside, failure = predictions(doc, lines, raw, error)
        extra += outside
        model_batches.append({"rev": doc["revision"], "methods": {ALONE: result}})
        if failure:
            failures.append(dict(path=doc["path"], revision=doc["revision"], reason=failure))
        if receipt.get("usage"):
            total_usage.update(receipt["usage"])
        else:
            unknown_usage += 1
        if receipt.get("other_activity"):
            activities.append(dict(path=doc["path"], revision=doc["revision"], items=receipt["other_activity"]))
        bad_events += receipt.get("unreadable_events", 0)

    tasks = defaultdict(list)
    for label in labels(tables):
        tasks[label.task].append(label)
    model = Decisions(model_batches, ALONE)
    report["test1"]["methods"][ALONE] = model.recall(tasks["translation"])
    report["test2"]["methods"][ALONE] = {
        "rename_recall": model.recall(tasks["rename"]), **model.retention(tasks["retain"])}
    reviews = {}
    for name in (FULL, BLIND, SKIP, ALONE):
        decisions = model if name == ALONE else Decisions(batches, name)
        reviews[name] = {
            task: sum("review" in decisions.lines[r.point] and "rename" not in decisions.lines[r.point]
                      for r in tasks[task]) for task in ("translation", "rename")
        }
        reviews[name]["retain"] = report["test2"]["methods"][name]["review"]
    report["reviews"] = reviews
    report["model_run"] = dict(model=MODEL, reasoning_effort=EFFORT, cli_versions=sorted(cli_versions),
                               method_revision=manifest["method_revision"], template_sha256=manifest["template_sha256"],
                               documents=len(model_batches), extra_rewritten_lines=extra,
                               failed_answers=failures, token_usage=dict(total_usage),
                               documents_without_usage=unknown_usage, other_activity=activities,
                               unreadable_events=bad_events, cost=cost_note(answers))
    return report


def score_archive(answers, fixture):
    with run_lock(answers, shared=True):
        manifest = read_manifest(answers / "prompts")
        if manifest["fixture"] is not fixture:
            raise ValueError("Use --fixture only with an archive of fixture prompts.")
        tables = tables_for(fixture)
        return compare(answers, manifest, tables, reference_batches(tables, fixture))


def format_report(report, fixture):
    heading = "# Fixture comparison" if fixture else "# Registered methods and model-alone baseline"
    lines = [markdown(report, heading=heading), "## Review counts", "",
             "| Method | Translated rows | English rename rows | English retained positions |",
             "|---|---:|---:|---:|"]
    for name, row in report["reviews"].items():
        lines.append(f"| {name} | {row['translation']} | {row['rename']} | {row['retain']} |")
    run = report["model_run"]
    lines += ["", "A rename takes precedence when a scored line has both a rename and a review.",
              "", "## Model answers", "", f"Model: {run['model']} with {run['reasoning_effort']} reasoning.",
              f"Documents: {run['documents']}.",
              f"Failed answers: {len(run['failed_answers'])}.",
              f"Rewritten lines with no registered old term: {run['extra_rewritten_lines']}.",
              f"Documents without token usage: {run['documents_without_usage']}.",
              f"Monetary cost: {run['cost']}", ""]
    for key, count in sorted(run["token_usage"].items()):
        lines.append(f"- {key.replace('_', ' ').capitalize()}: {count}")
    for row in run["failed_answers"]:
        lines.append(f"- Failed answer for {row['path']} at {row['revision']}: {row['reason']}")
    for row in run["other_activity"]:
        items = ", ".join(s.replace("_", " ") for s in row["items"])
        lines.append(f"- Check CLI activity for {row['path']} at {row['revision']}: {items}")
    if run["unreadable_events"]:
        lines.append(f"Unreadable CLI events: {run['unreadable_events']}.")
    return "\n".join(lines) + "\n"
