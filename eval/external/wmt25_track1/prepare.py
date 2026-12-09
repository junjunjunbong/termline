"""Prepare WMT25 Track 1 inputs for the external CLI benchmark.

For each language pair this writes, under data/raw/external/wmt25_track1/<pair>/ (never committed,
CC BY-NC 4.0):
- segments.jsonl: id, src, ref and the row's own `proper` terms, in file order;
- glossary.json: the union of every row's `proper` terms, grouped by English term;
- termline/: a termline project whose store holds the same glossary, for the termline condition;
- smoke.json: a seeded sample of rows outside the registered 200 EN-RU rows, for trial runs.

Run: uv run --frozen python eval/external/wmt25_track1/prepare.py
"""
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "scripts/data_checks"), str(ROOT)]
from C_audit import w25_rows  # noqa: E402  (pinned WMT25 reader)
from eval.external.glossary_store import group, termline_project  # noqa: E402

OUT = ROOT / "data/raw/external/wmt25_track1"
SELECTION = ROOT / "data/checks/C/selection.json"
SMOKE_SEED, SMOKE_SIZE = 20261207, 40


WMT25 = ("wmt25", "https://github.com/wmt-terminology/WMT25", "pinned in data/checks/C/sources.json", "CC BY-NC 4.0")


def main():
    groups, _ = w25_rows()
    registered = set(json.loads(SELECTION.read_text())["wmt25_en_ru"])
    for tgt in ("de", "es", "ru"):
        rows = groups[f"track1/en-{tgt}"]
        folder = OUT / f"en-{tgt}"
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / "segments.jsonl").open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(dict(id=r["id"], src=r["src"], ref=r["ref"], terms=r["terms"]),
                                   ensure_ascii=False) + "\n")
        entries = group(pair for r in rows for pair in r["terms"])
        (folder / "glossary.json").write_text(json.dumps(dict(src="en", tgt=tgt, entries=entries),
                                                         ensure_ascii=False, indent=1), encoding="utf-8")
        built = termline_project(folder / "termline", entries, "en", tgt, WMT25)
        spare = sorted(r["id"] for r in rows if r["id"] not in registered)
        smoke = sorted(random.Random(SMOKE_SEED).sample(spare, SMOKE_SIZE), key=lambda i: int(i.split("#")[1]))
        (folder / "smoke.json").write_text(json.dumps(dict(seed=SMOKE_SEED, ids=smoke), indent=1), encoding="utf-8")
        print(f"en-{tgt}: {len(rows)} rows, {len(entries)} glossary entries, store {built['concepts']} concepts "
              f"/ {built['terms']} terms, smoke {len(smoke)} rows")
    if registered - {r["id"] for r in groups["track1/en-ru"]}:
        raise ValueError("Registered EN-RU ids are missing from the pinned data")


if __name__ == "__main__":
    main()
