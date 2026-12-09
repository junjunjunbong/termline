"""Prepare WMT25 Track 2 inputs for the external CLI runner (eval/external/cli_translate.py).

One folder per report (direction and year) under data/raw/external/wmt25_track2/ (never committed, CC BY-NC 4.0):
- segments.jsonl: one record per chapter (id, src, ref, and for the oracle condition the glossary entries
  whose source term occurs in the chapter);
- glossary.json: the report's whole glossary, the input the official task gives with every chapter;
- termline/: a termline project whose store holds the same glossary;
- pilot.json and rest.json: the report's chapters in the registered pilot (possibly none) and the others;
- smoke.json: for 2015 (en-zh) and 2016 (zh-en), one non-pilot chapter for harness tests.

Run after export.py: uv run --frozen python eval/external/wmt25_track2/prepare_runs.py
"""
import csv
from collections import defaultdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from eval.external.glossary_store import group, termline_project  # noqa: E402

EXPORT = ROOT / "data/raw/WMT25/track2_export"
OUT = ROOT / "data/raw/external/wmt25_track2"
PILOT = json.loads((Path(__file__).with_name("pilot.json")).read_text())
WMT25 = ("wmt25", "https://github.com/wmt-conference/wmt25-terminology", "b8aedb75b0cb37e4533ead83607367b9fb44588c",
         "CC BY-NC 4.0")
SMOKE = {"full_data_2015.jsonl#1", "full_data_2016.jsonl#1"}


def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return sorted(csv.DictReader(f), key=lambda r: (r["source"], int(r["target_rank"])))


def main():
    reports = defaultdict(list)
    for line in (EXPORT / "index.jsonl").read_text(encoding="utf-8").splitlines():
        c = json.loads(line)
        reports[c["slug"].rsplit("-", 1)[0]].append(c)
    pilot = set(PILOT["en-zh"]) | set(PILOT["zh-en"])
    for report, chapters in sorted(reports.items()):
        src, tgt = chapters[0]["direction"].split("-")
        folder = OUT / report
        folder.mkdir(parents=True, exist_ok=True)
        glossaries, segments = set(), []
        for c in chapters:
            inputs = EXPORT / "inputs" / c["slug"]
            # Every chapter of a report carries the same glossary; only the per-chapter source_count differs.
            glossaries.add(tuple((r["source"], r["target"], r["target_rank"]) for r in rows(inputs / "glossary.csv")))
            in_source = defaultdict(list)
            for r in rows(inputs / "glossary_in_source.csv"):
                in_source[r["source"]].append(r["target"])
            segments.append(dict(id=c["id"], src=(inputs / "source.txt").read_text(encoding="utf-8"),
                                 ref=(EXPORT / "references" / f"{c['slug']}.txt").read_text(encoding="utf-8"),
                                 terms=[[s, " / ".join(t)] for s, t in in_source.items()]))
        if len(glossaries) != 1:
            raise ValueError(f"{report}: chapters carry different glossaries")
        entries = group((r["source"], r["target"]) for r in rows(EXPORT / "inputs" / chapters[0]["slug"] / "glossary.csv"))
        (folder / "segments.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in segments),
                                               encoding="utf-8")
        (folder / "glossary.json").write_text(json.dumps(dict(src=src, tgt=tgt, report=report, entries=entries),
                                                         ensure_ascii=False, indent=1), encoding="utf-8")
        built = termline_project(folder / "termline", entries, src, tgt, WMT25)
        ids = [s["id"] for s in segments]
        (folder / "pilot.json").write_text(json.dumps(dict(ids=[i for i in ids if i in pilot]), indent=1))
        (folder / "rest.json").write_text(json.dumps(dict(ids=[i for i in ids if i not in pilot]), indent=1))
        if SMOKE & set(ids):
            (folder / "smoke.json").write_text(json.dumps(dict(ids=sorted(SMOKE & set(ids))), indent=1))
        print(f"{report}: {len(segments)} chapters, {len(entries)} glossary entries, store {built['concepts']} "
              f"concepts / {built['terms']} terms, pilot {sum(i in pilot for i in ids)}")


if __name__ == "__main__":
    main()
