"""Prepare the model-alone prompts or rescore saved answers."""

import argparse
import json
from pathlib import Path

from eval.predict import HISTORY
from eval.run import EVAL

from .inputs import prepare, tables_for
from .report import format_report, score_archive


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    prep = modes.add_parser("prepare", help="Write the complete numbered prompts and manifest.")
    prep.add_argument("--out", required=True, type=Path)
    scoring = modes.add_parser("score", help="Compare saved answers with the registered methods.")
    scoring.add_argument("--answers", required=True, type=Path)
    scoring.add_argument("--json", action="store_true", help="Print machine-readable results.")
    for mode in (prep, scoring):
        mode.add_argument("--fixture", action="store_true", help="Use the synthetic backtest.")
    args = parser.parse_args()
    try:
        if args.mode == "prepare":
            repo = EVAL / "fixtures" if args.fixture else HISTORY
            plan = prepare(args.out, tables_for(args.fixture), repo, fixture=args.fixture)
            print(f"Prepared {len(plan['documents'])} prompts. Absent documents: {len(plan['absent'])}.")
        else:
            report = score_archive(args.answers, args.fixture)
            if args.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                print(format_report(report, args.fixture), end="")
    except (ValueError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
