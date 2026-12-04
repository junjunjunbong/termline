"""Count published constraints and select example IDs without publishing the texts."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
from statistics import median
import time

from C_sources import RAW

OUT = Path("data/checks/C")
REFERENCES = RAW / "WMT25/repo/ranking/references"
SEED = "termline-C-v1"
N_DEMO = 200
N_SANITY = 32
ATTRIBUTION = ("Choi et al., KUEST and the CDDA and Wesnoth contributors. "
               "Semenov et al., WMT23. WMT25 Terminology Shared Task organizers. "
               "See sources.json for revisions, licenses and credits.")
HOURS = {"obtain_and_join_ko_annotations": 2, "check_ko_metric_against_author_outputs": 2,
         "wire_paired_translation_and_results": 2}


def jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def seeded(rows, count):
    def order(row):
        return hashlib.sha256((SEED + "\n" + row["id"]).encode()).digest()
    return sorted(rows, key=order)[:count]


def w23_rows():
    rows = json.loads((RAW / "WMT23/test.json").read_text())
    groups = defaultdict(list)
    for i, row in enumerate(rows, 1):
        pair = row["langs"]
        src, tgt = pair.split("-")
        hints = row["hints"]
        groups[pair].append(dict(id=f"WMT23/{pair}/{i:05d}", src=row["src"], ref=row["ref"],
                                 terms=[(t[src], t[tgt]) for t in hints["term"]],
                                 random=len(hints["rand"] or [])))
    return rows, groups


def w25_rows():
    groups = defaultdict(list)
    schemas = defaultdict(set)
    for path in sorted(REFERENCES.glob("track?/*.jsonl")):
        track = path.parent.name
        if track == "track1":
            src, tgt = "en", path.stem[-2:]
        else:
            year = int(path.stem.split("_")[-1])
            src, tgt = ("en", "zh") if year % 2 else ("zh", "en")
        group = f"{track}/{src}-{tgt}"
        for i, row in enumerate(jsonl(path), 1):
            schemas[group].update(row)
            groups[group].append(dict(id=f"{path.name}#{i}", src=row[src], ref=row[tgt],
                                      terms=list(row["proper"].items()), random=len(row["random"]),
                                      noterm=len(row["noterm"])))
    return groups, {k: sorted(v) for k, v in schemas.items()}


def korean_rows():
    raw = jsonl(RAW / "KUEST/KUEST.jsonl")
    # Read each printed label from the authors' PDF at run time.
    pdf = subprocess.check_output(["pdftotext", "-layout", RAW / "KUEST/paper.pdf", "-"], text=True)
    glossary, rest = pdf.split("Table 4: Examples of Glossary Compliance")[-1].split("Table 5:", 1)
    sense = rest.split("Table 6:", 1)[0]
    lookup = {r["doc_id"].split("_#_")[-1]: r for r in raw}
    assert len(lookup) == len(raw)
    groups = {}
    for name, table in [("glossary_compliance", glossary), ("polysemy", sense)]:
        selected = []
        for line in table.splitlines():
            if not re.match(r"^\s*\d{3}\s{2,}", line):
                continue
            printed_id, src_term, tgt_term, _, english = re.split(r"\s{2,}", line.strip())
            fragment = english.removeprefix("(").removesuffix(")").removesuffix("-")
            if name == "glossary_compliance":
                row = lookup[f"TA-{name}-{printed_id}"]
                assert row["src_text"].startswith(fragment)
            else:
                # The paper uses different IDs here. Require a unique exact English join.
                row, = [r for r in raw if "TA-polysemy-" in r["doc_id"] and r["src_text"] in (english, fragment)]
            assert src_term.casefold() in row["src_text"].casefold()
            selected.append(dict(id=row["doc_id"], paper_id=printed_id, src=row["src_text"],
                                 ref=row["ref_text"], terms=[(src_term, tgt_term)]))
        assert len(selected) == (5 if name == "glossary_compliance" else 8)
        groups[name] = selected
    return raw, groups


def profile(rows):
    pairs = set()
    target_forms = 0
    identity = 0
    for r in rows:
        for src, target in r["terms"]:
            alternatives = target if isinstance(target, list) else [target]
            target_forms += len(alternatives)
            pairs.update((src, t) for t in alternatives)
            identity += any(src.casefold() == t.casefold() for t in alternatives)
    return dict(rows=len(rows), with_terms=sum(bool(r["terms"]) for r in rows),
                entries=sum(len(r["terms"]) for r in rows), target_forms=target_forms,
                distinct_pairs=len(pairs), same_spelling_entries=identity,
                random_entries=sum(r.get("random", 0) for r in rows))


def cost(rows, unknown_terms=False):
    def tokens(s):
        return math.ceil(len(s.encode()) / 4)
    result = Counter()
    for r in rows:
        src = tokens(r["src"])
        base = 60 + src
        tool_prompt = base + 80
        arguments = 16 + src
        output = tokens(r["ref"])
        glossary = 24 if unknown_terms else tokens(json.dumps(r["terms"], ensure_ascii=False))
        result.update(rows=1, calls=3, lookups=1, bare_input=base, bare_output=output,
                      mcp_input=tool_prompt * 2 + arguments + 8 + glossary,
                      mcp_output=arguments + output)
    result["input_tokens"] = result["bare_input"] + result["mcp_input"]
    result["output_tokens"] = result["bare_output"] + result["mcp_output"]
    return dict(result)


def published_comparison():
    data = json.loads((REFERENCES.parent / "metric_track1/track1_score_dict.json").read_text())["ru"]
    metric = "proper_term_success_rate"
    paired = {team: 100 * (score[metric] - data["noterm"][team][metric])
              for team, score in data["proper"].items()
              if metric in score and metric in data["noterm"].get(team, {})}
    return dict(paired=len(paired), improved=sum(v > 0 for v in paired.values()),
                tied=sum(v == 0 for v in paired.values()), median_pp=round(median(paired.values()), 2),
                minimum_pp=round(min(paired.values()), 2), maximum_pp=round(max(paired.values()), 2))


def annual_glossaries(rows):
    by_file = {}
    for row in rows:
        file = row["id"].split("#")[0]
        glossary = dict(row["terms"])
        if by_file.setdefault(file, glossary) != glossary:
            raise ValueError(f"Chapter-specific glossary in {file}")
    return dict(annual_files=len(by_file), entries_once_per_year=sum(map(len, by_file.values())))


def example_handles(w23, w25, ko):
    return [*ko["glossary_compliance"][:3], w23["zh-en"][0], w23["en-cs"][0], w23["de-en"][0],
            w25["track1/en-de"][0], w25["track1/en-es"][1], w25["track1/en-ru"][0]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--examples", action="store_true", help="print original rows locally")
    args = parser.parse_args()
    start = time.monotonic()
    raw, ko = korean_rows()
    original, w23 = w23_rows()
    w25, schemas = w25_rows()
    examples = example_handles(w23, w25, ko)
    if args.examples:
        for r in examples:
            print(r["id"], r["src"][:160], r["ref"][:150], r["terms"])
        if (OUT / "scores.json").exists():
            scores = json.loads((OUT / "scores.json").read_text())
            missed = set(scores["WMT23_zh_en"]["ref"]["lemma_regex_rows_with_misses"]
                         + scores["WMT25_en_ru"]["demo"]["source_gate_skip_ids"])
            for r in w23["zh-en"] + w25["track1/en-ru"]:
                if r["id"] in missed:
                    print("Audit", r["id"], r["terms"], r["src"], r["ref"])
        print(f"Examples elapsed {time.monotonic() - start:.1f} s")
        return
    ku_fields = sorted({k for r in raw for k in r})
    categories = Counter(r["doc_id"].split("_#_")[-1].split("-")[0] for r in raw)
    glossary = [r for r in raw if "TA-glossary_compliance-" in r["doc_id"]]
    # Inspect every TA prompt as well as the full key union for implicit annotations.
    prompts = Counter(r["prompt"] for r in raw if "_TA-" in r["doc_id"])
    assert list(prompts) == ["Translate from en to ko_KR."]
    assert set(ku_fields) == {"dataset_id", "doc_id", "src_lang", "tgt_lang", "prompt",
                              "src_text", "ref_text", "source", "license"}
    korean_demo = seeded(ko["glossary_compliance"], N_DEMO)
    wmt_demo = seeded([r for r in w25["track1/en-ru"] if r["terms"]], N_DEMO)
    w23_alternate = seeded(w23["zh-en"], N_DEMO)
    conditional = seeded([dict(id=r["doc_id"], src=r["src_text"], ref=r["ref_text"])
                          for r in glossary], N_DEMO)
    alternatives = defaultdict(set)
    for r in wmt_demo:
        for src, target in r["terms"]:
            alternatives[src.casefold()].add(target.casefold())
    sel = {"credit": ATTRIBUTION, "seed": SEED,
           "korean_glossary": [r["id"] for r in korean_demo],
           "korean_sense_diagnostic": [r["id"] for r in ko["polysemy"]],
           "wmt25_en_ru": [r["id"] for r in wmt_demo],
           "wmt23_zh_en_alternate": [r["id"] for r in w23_alternate],
           "conditional_korean_ids_without_key": [r["id"] for r in conditional]}
    write_json(OUT / "selection.json", sel)
    inventory = {
        "credit": ATTRIBUTION, "seed": SEED, "sanity_limit": N_SANITY, "demo_limit": N_DEMO,
        "low_copy_threshold": 0.10, "maximum": 1.0, "example_ids": [r["id"] for r in examples],
        "KUEST": {"rows": len(raw), "fields": ku_fields, "categories": categories,
                  "hub_split": json.loads((RAW / "KUEST/splits.json").read_text())["splits"][0]["split"],
                  "hub_files": [r["path"] for r in json.loads((RAW / "KUEST/tree.json").read_text())],
                  "companion_files": subprocess.check_output(
                      ["git", "-C", RAW / "KUEST/repo", "ls-tree", "-r", "--name-only", "HEAD"],
                      text=True).splitlines(),
                  "language_pairs": dict(Counter(r["src_lang"] + "-" + r["tgt_lang"] for r in raw)),
                  "licenses": dict(Counter(r["license"] for r in raw)), "ta_prompts": prompts,
                  "glossary_rows": len(glossary), "polysemy_rows": categories["TA"] - len(glossary),
                  "embedded_term_entries": 0, "paper_glossary": profile(ko["glossary_compliance"]),
                  "paper_sense": profile(ko["polysemy"])},
        "WMT23": {"fields": sorted({k for r in original for k in r}),
                  "hub_files": [r["path"] for r in json.loads((RAW / "WMT23/tree.json").read_text())],
                  "hints": sorted({k for r in original for k in r["hints"]}),
                  "systems_modes": sorted({k for r in original for s in r["systems"].values() for k in s}),
                  "rows": len(original), "null_rand": sum(r["hints"]["rand"] is None for r in original),
                  "pairs": {p: profile(rs) for p, rs in sorted(w23.items())}},
        "WMT25": {"fields": schemas, "pairs": {p: profile(rs) for p, rs in sorted(w25.items())},
                  "annual_glossaries": {p: annual_glossaries(rs) for p, rs in w25.items() if p.startswith("track2/")},
                  "published_en_ru": published_comparison(),
                  "noterm_entries": sum(r["noterm"] for rs in w25.values() for r in rs)},
        "demo": {"korean": profile(korean_demo), "wmt": profile(wmt_demo),
                 "wmt_repeated_sources": len(wmt_demo) - len({r["src"] for r in wmt_demo}),
                 "wmt_ambiguous_keys": sum(len(vals) > 1 for vals in alternatives.values()),
                 "estimate": {"ko": cost(korean_demo), "wmt": cost(wmt_demo),
                              "wmt23_alternate": cost(w23_alternate),
                              "ready_combined": cost(korean_demo + wmt_demo),
                              "conditional_ko_only": cost(conditional, unknown_terms=True)},
                 "assumptions": {"bytes_per_token": 4, "prompt": 60, "tool_schema": 80,
                                 "tool_argument_framing": 16, "reply_framing": 8,
                                 "unseen_glossary_tokens": 24}, "hours_estimate": HOURS,
                 "ko_patch_hours_estimate": HOURS["obtain_and_join_ko_annotations"]
                 + HOURS["check_ko_metric_against_author_outputs"]},
    }
    write_json(OUT / "inventory.json", inventory)
    print(json.dumps(inventory, ensure_ascii=False, indent=2))
    print(f"Inventory elapsed {time.monotonic() - start:.1f} s")


if __name__ == "__main__":
    main()
