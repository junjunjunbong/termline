"""Prepare WMT21 English-Korean inputs for the external CLI runner (eval/external/cli_translate.py).

Reads the hash-checked export written by export.py and writes, under data/raw/external/wmt21_enko/ (never
committed; the Korean references carry no license):
- en-ko/: the test segments with at least one annotated term (the rows the exact-match metric counts);
- en-ko-dev/: the annotated dev segments, with a seeded 40-row sample in smoke.json for harness tests.
Both folders hold the whole TICO-19 glossary (glossary.json) and a termline store built from it.

Run: uv run --frozen python eval/external/wmt21_enko/prepare_runs.py
"""
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from eval.external.glossary_store import group, termline_project  # noqa: E402

EXPORT = ROOT / "data/raw/WMT21/export"
OUT = ROOT / "data/raw/external/wmt21_enko"
SMOKE_SEED, SMOKE_SIZE = 20261207, 40
TICO = ("tico19", "https://tico-19.github.io/", "pinned in eval/external/wmt21_enko/sources.json", "CC0 1.0")


def rows(split):
    out = []
    for line in (EXPORT / f"{split}.en-ko.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["terms"]:
            # Korean alternatives arrive separated by "|"; the prompt shows them separated by " / ".
            terms = [[en, " / ".join(k.strip() for k in ko.split("|"))] for en, ko in r["terms"]]
            out.append(dict(id=r["id"], src=r["src"], ref=r["ref"], terms=terms))
    return out


def main():
    pairs = []
    for line in (EXPORT / "glossary.en-ko.jsonl").read_text(encoding="utf-8").splitlines():
        g = json.loads(line)
        pairs += [(g["en"], ko) for ko in g["ko_alternatives"]]
    entries = group(pairs)
    for name, split in (("en-ko", "test"), ("en-ko-dev", "dev")):
        folder = OUT / name
        folder.mkdir(parents=True, exist_ok=True)
        segs = rows(split)
        (folder / "segments.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in segs),
                                               encoding="utf-8")
        (folder / "glossary.json").write_text(json.dumps(dict(src="en", tgt="ko", split=split, entries=entries),
                                                         ensure_ascii=False, indent=1), encoding="utf-8")
        built = termline_project(folder / "termline", entries, "en", "ko", TICO)
        if split == "dev":
            smoke = sorted(random.Random(SMOKE_SEED).sample([s["id"] for s in segs], SMOKE_SIZE), key=int)
            (folder / "smoke.json").write_text(json.dumps(dict(seed=SMOKE_SEED, ids=smoke), indent=1))
        print(f"{name}: {len(segs)} annotated {split} segments, {len(entries)} glossary entries, "
              f"store {built['concepts']} concepts / {built['terms']} terms")


if __name__ == "__main__":
    main()
