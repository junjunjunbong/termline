"""Export chapters locally for building termline vocabularies. Never commit the output.

Layout under --out (default: track2_export next to the WMT25 download, inside the ignored data/raw):
  inputs/<direction>_<year>-<nn>/source.txt               chapter source, as the official driver strips it
  inputs/<direction>_<year>-<nn>/glossary.csv             whole report glossary, one row per target form
  inputs/<direction>_<year>-<nn>/glossary_in_source.csv   rows whose source term occurs in this source
  inputs/<direction>_<year>-<nn>/meta.json                IDs, hashes, counts and the termline import command
  references/<direction>_<year>-<nn>.txt                  reference, kept apart from the translation inputs
  index.jsonl, NOTICE.txt
Inputs contain nothing derived from the reference. Standard library only.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

import track2lib as lib

COLUMNS = ["source", "target", "source_lang", "target_lang", "target_rank", "target_forms", "source_count"]


def slug(c):
    return f"{c['direction']}_{c['year']}-{c['index']:02d}"


def glossary_rows(c):
    low = c["src"].lower()
    for key, targets in c["proper"].items():
        term = key.strip()
        count = low.count(term.lower()) if term else 0  # the scorer's source rule
        for rank, target in enumerate(targets, 1):
            yield dict(source=term, target=target.strip(), source_lang=c["src_lang"], target_lang=c["tgt_lang"],
                       target_rank=rank, target_forms=len(targets), source_count=count)


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--pilot", action="store_true", help="export only the 10 pilot chapters")
    args = parser.parse_args()
    out = args.out or lib.local_dir("track2_export")
    pilot = json.loads((lib.HERE / "pilot.json").read_text())
    pilot_ids = {i for name in lib.DIRECTIONS for i in pilot[name]}
    rows = [c for c in lib.chapters() if not args.pilot or c["id"] in pilot_ids]
    (out / "references").mkdir(parents=True, exist_ok=True)
    index = []
    for c in rows:
        folder = out / "inputs" / slug(c)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "source.txt").write_text(c["src"] + "\n", encoding="utf-8")
        (out / "references" / f"{slug(c)}.txt").write_text(c["ref"] + "\n", encoding="utf-8")
        glossary = list(glossary_rows(c))
        write_csv(folder / "glossary.csv", glossary)
        in_source = [r for r in glossary if r["source_count"] > 0]
        write_csv(folder / "glossary_in_source.csv", in_source)
        meta = dict(id=c["id"], year=c["year"], index=c["index"], direction=c["direction"],
                    source_lang=c["src_lang"], target_lang=c["tgt_lang"], pilot=c["id"] in pilot_ids,
                    source_sha256=hashlib.sha256(c["src"].encode()).hexdigest(),
                    reference_sha256=hashlib.sha256(c["ref"].encode()).hexdigest(),
                    glossary_entries=len(c["proper"]), glossary_rows=len(glossary),
                    entries_in_source=len({r["source"] for r in in_source}), rows_in_source=len(in_source),
                    termline_import=(f"termline import csv-dictionary glossary_in_source.csv --from-col source "
                                     f"--to-col target --from-lang {c['src_lang']} --lang {c['tgt_lang']}"),
                    upstream=f"{lib.UPSTREAM} at {lib.PIN}", license=lib.LICENSE)
        (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        index.append(dict(id=c["id"], slug=slug(c), direction=c["direction"], pilot=meta["pilot"]))
    with (out / "index.jsonl").open("w", encoding="utf-8") as f:
        for row in index:
            f.write(json.dumps(row) + "\n")
    (out / "NOTICE.txt").write_text(
        "Derived from the WMT25 Terminology Shared Task test data (Track 2), "
        f"{lib.UPSTREAM} at {lib.PIN}.\nLicensed CC BY-NC 4.0: https://creativecommons.org/licenses/by-nc/4.0/\n"
        "Changes: chapters split into files, outer whitespace stripped, glossaries flattened to one row per "
        "target form with a source occurrence count.\n", encoding="utf-8")
    print(json.dumps(dict(out=str(out), chapters=len(index), pilot=sum(r["pilot"] for r in index)), indent=1))


if __name__ == "__main__":
    main()
