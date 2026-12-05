"""Run from the repository root with uv run python eval/run.py --dry-run."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from time import perf_counter
from urllib.parse import unquote

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "eval"

from .predict import (ANALYSES, CACHE, CURRENT, FULL, HISTORY, PIN, ROOT, Input, corpus_paths,
                      has_ablation, method_digest, predict, snapshot, write_raw)
from .score import Decisions, markdown, project_inputs, score

EVAL = ROOT / "eval"
KEYS = {
    "ko": ("B/ko_fix_commits.csv", "eval_rev eval_path eval_line family use"),
    "local": ("D/local_fixes.csv.gz", "eval_rev eval_path eval_line lang use"),
    "english": ("D/english_renames.csv.gz", "sha parent parent_path before_line use"),
    "retained": ("D/english_retained.csv.gz", "sha parent_path parent_line parent_col form eligible"),
}
TIMING_PATHS = corpus_paths(["content/ko/docs/concepts/overview/components.md"])


def require_release():
    if os.environ.get("TERMLINE_SCORED_RUN") != "1":
        raise SystemExit("Scored mode requires the reviewer's TERMLINE_SCORED_RUN=1")


def projected_rows(raw, path, columns, expected_digest):
    if hashlib.sha256(raw).hexdigest() != expected_digest:
        raise ValueError(f"Frozen SHA-256 mismatch for {path}")
    body = gzip.decompress(raw) if path.suffix == ".gz" else raw
    rows = csv.DictReader(io.StringIO(body.decode("utf-8-sig"), newline=""))
    fields = columns.split()
    if not set(fields) <= set(rows.fieldnames or []):
        raise ValueError(f"Missing required columns in {path}")
    return [{k: r[k] for k in fields} for r in rows]


def frozen_tables():
    require_release()
    freeze = (ROOT / "docs/EVAL_FREEZE.md").read_text()
    receipts = dict(re.findall(r"`(data/checks/[^`]+)` \| `([0-9a-f]{64})`", freeze))
    tables, digests = {}, {}
    for key, (name, columns) in KEYS.items():
        path = Path("data/checks") / name
        digest = receipts[str(path)]
        tables[key] = projected_rows((ROOT / path).read_bytes(), path, columns, digest)
        digests[str(path)] = digest
    return tables, digests


def read_raw(path):
    with gzip.open(path, "rt", encoding="utf8") as stream:
        return [json.loads(line) for line in stream]


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                    encoding="utf8")


def fixture_tables():
    ko = "content/ko/docs/cluster.md"
    en = "content/en/docs/cluster.md"
    common = dict(eval_rev="fixture", eval_path=ko, eval_line="3", use="score")
    english = dict(sha="contributor", parent="fixture", parent_path=en, before_line="3", use="published")
    body = (EVAL / "fixtures" / en).read_text().splitlines()
    spanish = dict(eval_rev="fixture", eval_path="content/es/docs/cluster.md", lang="es", use="published")
    return {"ko": [dict(common, family="master"), dict(common, family="whitelist")],
            "local": [dict(spanish, eval_line=str(line)) for line in (3, 5)],
            "english": [english], "retained": [
                dict(sha="contributor", parent_path=en, parent_line=str(n),
                     parent_col=str(body[n-1].rindex("master")+1), eligible="1", form="master")
                for n in (3, 7)]}


def evaluate(tables, repo, cache, out, *, fixture=False):
    inputs = project_inputs(tables)
    reports = {}
    sections = ["# Kubernetes backtest\n"]
    stem = "fixture" if fixture else "scores"
    for name, (vocab, label) in ANALYSES.items():
        raw = out / name / ("fixture.jsonl.gz" if fixture else "predictions.jsonl.gz")
        write_raw(raw, predict(inputs, repo, cache, vocab))
        batches = read_raw(raw)
        if any(b["analysis"] != name or b["label"] != label for b in batches):
            raise ValueError("Prediction provenance disagrees with the requested analysis")
        registered = name == "registered"
        report = score(tables, batches, include_ablation=registered)
        if not fixture:
            check_denominators(report)
        reports[name] = {"label": label, "vocabulary": str(vocab.relative_to(ROOT)), **report}
        heading = "## Registered result" if registered else "## Sensitivity analysis"
        sections.append(markdown(report, heading=heading, note=label))
    write_json(out / f"{stem}.json", reports)
    (out / f"{stem}.md").write_text("\n".join(sections), encoding="utf8")
    return reports


def run_dev(out, vocab, name):
    path = ROOT / "data/checks/B/keep_audit.csv"
    with path.open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    inputs = [Input(PIN, unquote(r["path"]), int(r["line"]), r["lang"]) for r in rows]
    paths = corpus_paths({p.eval_path for p in inputs})
    start = perf_counter()
    with snapshot(CURRENT, PIN, paths, out / "current-stores", vocab, fresh=True) as project:
        store_bytes = (project / "termline.rl").stat().st_size
    built = perf_counter()
    raw = out / name / "development.jsonl.gz"
    write_raw(raw, predict(inputs, CURRENT, out / "current-stores", vocab))
    predicted = perf_counter()
    batches = read_raw(raw)
    counts = {}
    for method in batches[0]["methods"]:
        d = Decisions(batches, method)
        actions = Counter()
        for p, r in zip(inputs, rows):
            action = (d.positions.get((p, int(r["col"])), "no_mention")
                      if r["family"] == "master" else "not_attempted")
            actions[action] += 1
        counts[method] = dict(sorted(actions.items()))
    return {"input_rows": len(inputs), "files": len({p.eval_path for p in inputs}), "actions": counts,
            "build_seconds": round(built - start, 3), "predict_seconds": round(predicted - built, 3),
            "store_bytes": store_bytes, "raw_bytes": raw.stat().st_size}


def timing_revision():
    # Sort by Git committer time (UTC), then SHA for equal timestamps.
    result = subprocess.check_output(["git", "-C", HISTORY, "rev-list", "--timestamp",
                                      "--since=2021-06-01T00:00:00Z", PIN], text=True)
    return min((int(t), sha) for t, sha in (line.split() for line in result.splitlines()))[1]


def timed_build(repo, rev, cache, vocab):
    start = perf_counter()
    with snapshot(repo, rev, TIMING_PATHS, cache, vocab, fresh=True) as project:
        size = (project / "termline.rl").stat().st_size
    elapsed = perf_counter() - start
    return {"rev": rev, "seconds": round(elapsed, 3), "requested_files": len(TIMING_PATHS),
            "store_bytes": size}


def dry_run():
    out = CACHE / "dry-run"
    out.mkdir(parents=True, exist_ok=True)
    evaluate(fixture_tables(), EVAL / "fixtures", out / "fixture-stores", out, fixture=True)
    historical = timing_revision()
    result = {}
    for name, (vocab, label) in ANALYSES.items():
        result[name] = {"label": label, "development": run_dev(out, vocab, name),
                        "timing_builds": [timed_build(CURRENT, PIN, out / "timing", vocab),
                                          timed_build(HISTORY, historical, out / "timing", vocab)]}
    result["registered"]["ablation"] = "available" if has_ablation() else "unavailable"
    write_json(out / "dry-run.json", result)
    print(json.dumps(result, indent=2))


def check_denominators(report):
    translation = report["test1"]["methods"][FULL]
    english = report["test2"]["methods"][FULL]
    ko = translation["per_language"].get("ko", {}).get("rows", 0)
    counts = (ko, translation["micro"]["rows"] - ko, report["test1"]["not_attempted"]["rows"],
              english["rename_recall"]["micro"]["rows"], english["keep_accuracy"]["micro"]["rows"])
    if counts != (76, 126, 9, 110, 58):
        raise ValueError(f"Observed denominators {counts} disagree with eval/PROTOCOL.md")


def scored_run():
    require_release()
    out = EVAL / "results"
    if out.exists():
        raise SystemExit("eval/results already exists. Preserve the registered run.")
    head = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip()
    changes = subprocess.check_output(["git", "-C", ROOT, "status", "--porcelain", "--",
                                       ":(glob)eval/*.py", "eval/k8s_history", "eval/PROTOCOL.md",
                                       "docs/EVAL_FREEZE.md", "termline", "uv.lock", "pyproject.toml"])
    if changes:
        raise SystemExit("The registered run needs a committed method. See eval/PROTOCOL.md.")
    out.mkdir()  # exclusive reservation before reading any keys
    tables, digests = frozen_tables()
    inputs = project_inputs(tables)
    write_json(out / "run.json", {"code_revision": head, "method_digest": method_digest(),
                                  "keys_sha256": digests, "registered_ablation_available": has_ablation(),
                                  "analyses": {k: {"label": label, "vocabulary": str(v.relative_to(ROOT))}
                                               for k, (v, label) in ANALYSES.items()},
                                  "input_revisions": len({p.eval_rev for p in inputs})})
    evaluate(tables, HISTORY, CACHE / "scored", out)
    print("Wrote eval/results/scores.md")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        dry_run()
    else:
        scored_run()


if __name__ == "__main__":
    main()
