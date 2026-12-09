"""Count the WMT21 English-Korean data and export segments and the glossary for termline.

Reads the verified downloads under RAW/WMT21 and writes, beside them in RAW/WMT21/export:
  test.en-ko.jsonl, dev.en-ko.jsonl   {id, doc, src, ref, terms: [[en, ko], ...], term_ids}
  glossary.en-ko.csv                  id,en,ko  (one row per Korean alternative, preferred first)
  glossary.en-ko.jsonl                {id, en, ko, ko_alternatives}
The counts and export hashes go to inventory.json next to this script.
"""
import argparse
from collections import Counter
import csv
import hashlib
import html
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
INVENTORY = HERE / "inventory.json"
SPLITS = {"test": "data/TEST/test.en-ko", "dev": "data/DEV/dev.en-ko"}
GLOSSARY = "data/terminologies/terminology.en-ko.tsv"
SEG = re.compile(r'\s*<seg id="([^"]+)">(.*)</seg>\s*$')
DOC = re.compile(r'<doc [^>]*docid="([^"]+)"')
TERM = re.compile(r'<term id="([^"]*)" type="([^"]*)" src="([^"]*)" tgt="([^"]*)">(.*?)</term>')
TAG = re.compile(r"<[^>]+>")


def text(markup):
    # Same view as the scorer: BeautifulSoup text, whitespace-split and rejoined.
    return " ".join(html.unescape(TAG.sub(" ", markup)).split())


def segments(path):
    doc, out = None, []
    for line in path.read_text(encoding="utf-8").splitlines():
        if m := DOC.search(line):
            doc = m.group(1)
        if "</seg>" in line:
            m = SEG.match(line)
            if not m:
                raise ValueError(f"Unparsed segment line in {path}: {line[:80]}")
            terms = [dict(id=t[0], type=t[1], en=html.unescape(t[2]).strip(),
                          ko=html.unescape(t[3]).strip(), surface=text(t[4])) for t in TERM.findall(m.group(2))]
            out.append(dict(id=m.group(1), doc=doc, text=text(m.group(2)), terms=terms))
    return out


def split_rows(wmt21, split):
    src, ref = (segments(wmt21 / f"{SPLITS[split]}.{lang}.sgm") for lang in ("en", "ko"))
    if [s["id"] for s in src] != [r["id"] for r in ref]:
        raise ValueError(f"{split}: source and reference segment IDs are not line-aligned")
    if len({s["id"] for s in src}) != len(src):
        raise ValueError(f"{split}: duplicate segment IDs")
    rows = []
    for s, r in zip(src, ref):
        if sorted(t["id"] for t in s["terms"]) != sorted(t["id"] for t in r["terms"]):
            raise ValueError(f"{split} {s['id']}: source and target carry different term IDs")
        # The scorer iterates target-side tags, so keep their order and attributes.
        rows.append(dict(id=s["id"], doc=s["doc"], src=s["text"], ref=r["text"],
                         terms=[[t["en"], t["ko"]] for t in r["terms"]],
                         term_ids=[t["id"] for t in r["terms"]],
                         _src_terms=s["terms"], _ref_terms=r["terms"]))
    return rows


def glossary_rows(wmt21):
    rows = []
    for line in (wmt21 / GLOSSARY).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        gid, sl, tl, en, ko = line.split("\t")
        if (sl, tl) != ("en", "ko"):
            raise ValueError(f"Unexpected language columns: {line}")
        alternatives = [a.strip() for a in ko.split("|") if a.strip()]
        rows.append(dict(id=gid, en=en.strip(), ko=alternatives[0], ko_alternatives=alternatives))
    return rows


def split_counts(rows, glossary):
    tags = [t for r in rows for t in r["_ref_terms"]]
    by_id = {g["id"]: g for g in glossary}
    joined = [t for t in tags if t["id"] in by_id]
    same = [t for t in joined if by_id[t["id"]]["en"] == t["en"]
            and by_id[t["id"]]["ko_alternatives"] == [a.strip() for a in t["ko"].split("|")]]
    return dict(
        segments=len(rows), documents=len({r["doc"] for r in rows}),
        segments_with_terms=sum(1 for r in rows if r["terms"]),
        term_occurrences=len(tags), term_types=dict(Counter(t["type"] for t in tags)),
        distinct_term_ids=len({t["id"] for t in tags}),
        distinct_en_ko_pairs=len({(t["en"], t["ko"]) for t in tags}),
        segments_with_repeated_term=sum(1 for r in rows if len(set(r["term_ids"])) < len(r["term_ids"])),
        segments_where_source_and_target_tag_order_differ=sum(
            1 for r in rows if [t["id"] for t in r["_src_terms"]] != r["term_ids"]),
        occurrences_whose_id_is_a_glossary_row=len(joined),
        occurrences_matching_that_glossary_row_exactly=len(same),
        reference_surface_among_tag_alternatives=sum(
            1 for t in tags if t["surface"] in [a.strip() for a in t["ko"].split("|")]),
    )


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"),
                        help="ignored download root containing WMT21/ (default: data/raw)")
    args = parser.parse_args()
    wmt21 = args.raw / "WMT21"
    out = wmt21 / "export"
    out.mkdir(parents=True, exist_ok=True)
    glossary = glossary_rows(wmt21)
    inventory = {"splits": {}, "exports": {}}
    for split in SPLITS:
        rows = split_rows(wmt21, split)
        inventory["splits"][split] = split_counts(rows, glossary)
        path = out / f"{split}.en-ko.jsonl"
        write_jsonl(path, [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows])
    en = Counter(g["en"] for g in glossary)
    folded = Counter(g["en"].casefold() for g in glossary)
    inventory["glossary"] = dict(
        rows=len(glossary), distinct_en=len(en), distinct_en_casefolded=len(folded),
        en_with_several_rows=sorted(e for e, n in en.items() if n > 1),
        rows_with_korean_alternatives=sum(1 for g in glossary if len(g["ko_alternatives"]) > 1),
        korean_alternatives=sum(len(g["ko_alternatives"]) for g in glossary))
    with (out / "glossary.en-ko.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "en", "ko"])
        for g in glossary:
            for alternative in g["ko_alternatives"]:
                w.writerow([g["id"], g["en"], alternative])
    write_jsonl(out / "glossary.en-ko.jsonl", glossary)
    for path in sorted(out.iterdir()):
        inventory["exports"][path.name] = sha(path)
    INVENTORY.write_text(json.dumps(inventory, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(inventory, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
