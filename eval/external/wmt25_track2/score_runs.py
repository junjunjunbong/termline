# /// script
# requires-python = ">=3.10"
# dependencies = ["sacrebleu==2.4.1"]
# ///
"""Score CLI translation runs on WMT25 Track 2 with the validated wrapper in track2lib.py.

Runs live in <root>/<report>/<stage>/<model>/<condition>/translations.jsonl. For each direction, model and
condition this combines the chapters of every report and scores them together (official micro average over
eligible chapter/entry pairs, corpus chrF2++ and BLEU). An untranslated chapter counts as an empty hypothesis.
Writes <root>/_scores/<stage>/<direction>/<model>/<condition>/scores.json, whose per_row holds each chapter's
sum of entry ratios and eligible entries, so eval/external/compare.py can pair chapters.

Run: uv run eval/external/wmt25_track2/score_runs.py --root data/raw/external/runs/wmt25_track2 --stage pilot,rest
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import track2lib as lib  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--stage", required=True, help="stage folder name, or several joined by commas (pilot,rest)")
    args = p.parse_args(argv)
    runs = defaultdict(list)
    stages = args.stage.split(",")
    for folder in sorted(f for stage in stages for f in args.root.glob(f"*/{stage}/*/*")):
        # A stopped attempt kept beside its rerun (folder.stopped-<time>) is reported separately, not scored.
        if (folder / "translations.jsonl").is_file() and ".stopped-" not in folder.name:
            direction = folder.parents[2].name.split("_")[0]
            runs[(direction, folder.parent.name, folder.name)].append(folder)
    print("| direction | model | condition | chapters | term success | chrF2++ | BLEU | calls | tool calls | seconds |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for (direction, model, cond), folders in sorted(runs.items()):
        hyps, missing, calls = {}, 0, []
        for folder in folders:
            for r in map(json.loads, (folder / "translations.jsonl").read_text(encoding="utf-8").splitlines()):
                hyps[r["id"]] = r["hyp"] or ""
                missing += r["hyp"] is None
            calls += json.loads((folder / "calls.json").read_text())
        details = []
        result = lib.score(hyps, allow_empty=True, details=details)
        block = result["directions"][direction]
        per_chapter = defaultdict(lambda: dict(matched=0.0, eligible=0))
        for d in details:
            per_chapter[d["id"]]["matched"] += d["ratio"]
            per_chapter[d["id"]]["eligible"] += 1
        per_row = [dict(id=c["id"], translated=bool(hyps[c["id"]]), **per_chapter[c["id"]])
                   for c in result["chapters"]]
        usage = defaultdict(float)
        for c in calls:
            for k, v in (c.get("usage") or {}).items():
                if isinstance(v, (int, float)):
                    usage[k] += v
        s = dict(chapters=len(hyps), untranslated=missing,
                 term_success=dict(percent=round(100 * block["term_success"], 2), eligible=block["eligible_entries"],
                                   nonoverlapping_percent=round(100 * block["diagnostic_nonoverlapping_term_success"], 2)),
                 chrf2pp=round(block["chrf2++"], 2), bleu4=round(block["bleu4"], 2), calls=len(calls),
                 tool_calls=sum(len(c.get("tools") or []) for c in calls),
                 seconds=round(sum(c.get("seconds") or 0 for c in calls), 1), usage=dict(usage),
                 pin=result["pin"], per_row=per_row)
        out = args.root / "_scores" / "+".join(stages) / direction / model / cond
        out.mkdir(parents=True, exist_ok=True)
        (out / "scores.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"| {direction} | {model} | {cond} | {len(hyps) - missing}/{len(hyps)} | {s['term_success']['percent']}% | "
              f"{s['chrf2pp']} | {s['bleu4']} | {s['calls']} | {s['tool_calls']} | {s['seconds']} |", flush=True)


if __name__ == "__main__":
    main()
