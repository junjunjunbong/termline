# /// script
# requires-python = ">=3.10"
# dependencies = ["sacrebleu==2.4.1"]
# ///
"""Score Track 2 chapter translations with the pinned official metric.

Input: JSONL, one object per chapter with exactly {"id": "full_data_<year>.jsonl#<n>", "hyp": "..."}.
Each direction present is scored over the given chapters only: proper-glossary term success
(official micro average over eligible chapter/entry pairs), corpus chrF2++ and BLEU.
Any input on which the official code would silently mis-score raises an error.
"""
import argparse
import json
from pathlib import Path
import sys

import track2lib as lib


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hypotheses", type=Path, required=True, help="JSONL with id and hyp per chapter")
    parser.add_argument("--out", type=Path, help="write the summary JSON here as well")
    parser.add_argument("--details", type=Path,
                        help="write one JSONL row per eligible chapter/entry (contains glossary terms: keep local)")
    parser.add_argument("--terms-only", action="store_true", help="skip chrF2++ and BLEU (no sacrebleu needed)")
    parser.add_argument("--allow-empty", action="store_true", help="score empty hypotheses as misses")
    args = parser.parse_args(argv)
    try:
        hyps = lib.read_hypotheses(args.hypotheses)
        details = [] if args.details else None
        result = lib.score(hyps, quality=not args.terms_only, allow_empty=args.allow_empty, details=details)
    except (lib.DataMissing, lib.ScorerHazard, ValueError, RuntimeError) as e:
        sys.exit(f"error: {e}")
    result["hypotheses"] = str(args.hypotheses)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(text + "\n")
    if details is not None:
        with args.details.open("w", encoding="utf-8") as f:
            for row in details:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(text)


if __name__ == "__main__":
    main()
