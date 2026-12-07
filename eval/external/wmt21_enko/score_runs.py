# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#   "stanza==1.11.0", "torch==2.15.0", "numpy==2.5.5",
#   "beautifulsoup4==4.15.0", "lxml==6.2.1", "sacremoses==0.2.0", "sacrebleu>=2.4,<3",
# ]
# ///
"""Score CLI translation runs on WMT21 English-Korean with the validated wrapper in score.py.

Exact match (primary) counts every annotated term of the run's rows; rows the run did not translate count as
empty hypotheses. chrF2++ and BLEU are computed with sacrebleu on the same rows. Writes scores.json (the same
shape as the WMT25 scorer, so eval/external/compare.py reads it) and prints a table.

Run: uv run eval/external/wmt21_enko/score_runs.py --pair data/raw/external/wmt21_enko/en-ko RUN_DIR...
"""
import argparse
from importlib.metadata import version
import json
from pathlib import Path
import sys

import torch
from sacrebleu.metrics.bleu import BLEU
from sacrebleu.metrics.chrf import CHRF

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from score import Scorer, korean_pipeline  # noqa: E402

RAW = HERE.parents[2] / "data/raw"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pair", type=Path, required=True)
    p.add_argument("runs", type=Path, nargs="+")
    args = p.parse_args(argv)
    split = json.loads((args.pair / "glossary.json").read_text())["split"]
    refs = {s["id"]: s["ref"] for s in map(json.loads, (args.pair / "segments.jsonl").read_text().splitlines())}
    torch.set_num_threads(1)
    scorer = Scorer(RAW / "WMT21", split, korean_pipeline(RAW / "WMT21"))
    print("| run | translated | exact match | chrF2++ | BLEU | calls | tool calls | seconds |")
    print("|---|---|---|---|---|---|---|---|")
    for folder in args.runs:
        rows = [json.loads(l) for l in (folder / "translations.jsonl").read_text(encoding="utf-8").splitlines()]
        hyps = {r["id"]: r["hyp"] or "" for r in rows}
        result = scorer.score(hyps, "moses", allow_missing=True)
        per_row = [dict(id=i, translated=hyps[i] != "", matched=c["correct"] + c["correct_lemma"],
                        eligible=sum(c.values())) for i, c in result["per_segment"].items()]
        ordered = [r["id"] for r in rows]
        bleu = BLEU().corpus_score([hyps[i] for i in ordered], [[refs[i] for i in ordered]]).score
        chrf = CHRF(word_order=2).corpus_score([hyps[i] for i in ordered], [[refs[i] for i in ordered]]).score
        calls = json.loads((folder / "calls.json").read_text())
        usage = {}
        for c in calls:
            for k, v in (c.get("usage") or {}).items():
                if isinstance(v, (int, float)):
                    usage[k] = usage.get(k, 0) + v
        em = result["exact_match"]
        s = dict(rows=len(rows), translated=sum(1 for r in rows if r["hyp"] is not None),
                 term_success=dict(matched=em["hits"], eligible=result["terms"], percent=em["percent"]),
                 exact_match=em, chrf2pp=round(chrf, 2), bleu4=round(bleu, 2), calls=len(calls),
                 tool_calls=sum(len(c.get("tools") or []) for c in calls),
                 seconds=round(sum(c.get("seconds") or 0 for c in calls), 1), usage=usage,
                 packages={k: version(k) for k in ("stanza", "sacrebleu", "sacremoses")}, per_row=per_row)
        (folder / "scores.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"| {folder} | {s['translated']}/{s['rows']} | {em['percent']}% ({em['hits']}/{result['terms']}) | "
              f"{s['chrf2pp']} | {s['bleu4']} | {s['calls']} | {s['tool_calls']} | {s['seconds']} |", flush=True)


if __name__ == "__main__":
    main()
