"""Paired comparisons of term success between conditions of one model (Amendment 6).

Reads scores.json from <model folder>/<condition>/ and reports, for each registered pair of conditions,
the difference in term success rate with a 95% interval from bootstrap resamples of rows.

Run: uv run --frozen python eval/external/compare.py [--scores scores-registered.json] data/raw/external/runs/.../claude-medium ...
"""
import argparse
import json
from pathlib import Path
import random

PAIRS = (("termline", "none"), ("termline", "glossary"), ("glossary", "none"), ("oracle", "termline"))
RESAMPLES, SEED = 10_000, 20261208


def rate(rows):
    eligible = sum(r["eligible"] for r in rows)
    return sum(r["matched"] for r in rows) / eligible if eligible else float("nan")


def compare(a, b):
    by_id = {r["id"]: r for r in b}
    paired = [(r, by_id[r["id"]]) for r in a if r["id"] in by_id]
    if len(paired) != len(a) or len(paired) != len(b):
        raise ValueError("Conditions cover different rows")
    diff = rate([x for x, _ in paired]) - rate([y for _, y in paired])
    rng, draws = random.Random(SEED), []
    for _ in range(RESAMPLES):
        sample = [paired[rng.randrange(len(paired))] for _ in paired]
        draws.append(rate([x for x, _ in sample]) - rate([y for _, y in sample]))
    draws.sort()
    return diff, draws[int(0.025 * RESAMPLES)], draws[int(0.975 * RESAMPLES) - 1]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scores", default="scores.json", help="score file name in each condition folder")
    p.add_argument("models", type=Path, nargs="+")
    args = p.parse_args(argv)
    print("| model | comparison | difference (points) | 95% interval |")
    print("|---|---|---|---|")
    for folder in args.models:
        scores = {c.name: json.loads((c / args.scores).read_text())["per_row"]
                  for c in folder.iterdir() if (c / args.scores).is_file()}
        for x, y in PAIRS:
            if x in scores and y in scores:
                d, lo, hi = compare(scores[x], scores[y])
                print(f"| {folder.name} | {x} − {y} | {100 * d:+.1f} | [{100 * lo:+.1f}, {100 * hi:+.1f}] |")


if __name__ == "__main__":
    main()
