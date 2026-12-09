"""Build the Amendment 10 glossaries: WMT25 Track 1 English-German with real entries the rows do not need.

The WMT25 en-de glossary (234 entries) holds only terms that occur in the test rows, while a real termbase holds
mostly terms a given text never uses. This adds English-German term pairs from the WMT23 terminology task
(German-English medical abstracts, the `term` hints of each row), reversed to English -> German:
- pairs are grouped by English term as in Amendment 6 (most frequent German form preferred, others allowed);
- an English term that is already a WMT25 glossary source (case-insensitive) is dropped, so no added entry
  contradicts a WMT25 entry;
- en-de-plus2000 adds a seeded sample of 2,000 entries, en-de-plusall adds all of them;
- entries are listed alphabetically by English term, so the WMT25 entries sit among the added ones.

Each folder gets the WMT25 en-de rows and harness-test ids unchanged, glossary.json and a termline store built
from the same glossary.
The data stay uncommitted under data/raw/ (WMT25: CC BY-NC 4.0; WMT23: Creative Commons per its dataset card).

Download (pinned): curl -L -o data/raw/external/wmt23/test.json \
  https://huggingface.co/datasets/zouhar/wmt-terminology-2023/resolve/2e913e4cd5dbcf495fe97d2455e7130b374ea5c6/test.json
Run: uv run --frozen python eval/external/wmt25_track1/dilute.py
"""
import ast
import hashlib
import json
from pathlib import Path
import random
import shutil
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from eval.external.glossary_store import group, termline_project  # noqa: E402

BASE = ROOT / "data/raw/external/wmt25_track1/en-de"
WMT23 = ROOT / "data/raw/external/wmt23/test.json"
WMT23_SHA256 = "ddcef3f27df8007195c060e3b1c795064934912aafaedf8ca7ff106b212b9344"
SEED, SAMPLE = 20261209, 2000
SOURCE = ("wmt25+wmt23", "https://huggingface.co/datasets/zouhar/wmt-terminology-2023",
          "2e913e4cd5dbcf495fe97d2455e7130b374ea5c6", "WMT25 CC BY-NC 4.0; WMT23 Creative Commons")


def wmt23_pairs():
    raw = WMT23.read_bytes()
    if hashlib.sha256(raw).hexdigest() != WMT23_SHA256:
        raise SystemExit(f"{WMT23} does not match the pinned hash")
    pairs = []
    for row in json.loads(raw):
        if row["langs"] != "de-en":
            continue
        hints = row["hints"] if isinstance(row["hints"], dict) else ast.literal_eval(row["hints"])
        pairs += [(t["en"].strip(), t["de"].strip()) for t in hints.get("term", []) if t["en"].strip() and t["de"].strip()]
    return pairs


def build(name, base, added):
    folder = BASE.parent / name
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    for file in ("segments.jsonl", "smoke.json"):  # smoke rows test the harness only
        shutil.copy(BASE / file, folder / file)
    entries = sorted(base + added, key=lambda e: (e["source"].casefold(), e["id"]))
    glossary = dict(src="en", tgt="de", entries=entries, base_entries=len(base), added_entries=len(added))
    (folder / "glossary.json").write_text(json.dumps(glossary, ensure_ascii=False, indent=1), encoding="utf-8")
    termline_project(folder / "termline", entries, "en", "de", SOURCE)
    return folder, entries


def main():
    base = json.loads((BASE / "glossary.json").read_text(encoding="utf-8"))["entries"]
    taken = {e["source"].casefold() for e in base}
    added = [dict(e, id=f"d{i:05d}") for i, e in enumerate(
        (e for e in group(wmt23_pairs()) if e["source"].casefold() not in taken), 1)]
    sample = sorted(random.Random(SEED).sample(added, SAMPLE), key=lambda e: e["id"])
    for name, extra in (("en-de-plus2000", sample), ("en-de-plusall", added)):
        folder, entries = build(name, base, extra)
        lines = "\n".join(f"- {e['source']} → {e['preferred']}" for e in entries)
        print(f"{name}: {len(entries)} entries ({len(base)} WMT25 + {len(extra)} added), "
              f"glossary list {len(lines):,} characters, store {folder / 'termline/termline.rl'}")


if __name__ == "__main__":
    main()
