"""Count Track 2 chapters, lengths and glossary coverage, and fix the seeded pilot IDs.

Writes inventory.json (numbers and IDs only) and pilot.json (seed, rule and IDs). Standard library only.
"""
import argparse
from collections import Counter
import json
from statistics import median

import track2lib as lib


def spread(values):
    return dict(min=min(values), median=median(values), max=max(values))


def is_abbreviation(form):
    letters = [ch for ch in form if ch.isalpha()]
    upper = sum(ch.isupper() for ch in letters)
    return " " not in form and upper >= 2 and 2 * upper >= len(letters)


def variant_flags(targets):
    """Heuristic, non-exclusive labels for an entry with several target forms."""
    forms = [t.strip() for t in targets]
    low = [t.lower() for t in forms]
    flags = dict(case_only_duplicate=len(set(low)) < len(low),
                 abbreviation_and_full_form=any(map(is_abbreviation, forms)) and any(" " in t for t in forms),
                 one_form_inside_another=any(a != b and a in b for a in low for b in low))
    flags["none_of_these"] = not any(flags.values())
    return flags


def chapter_stats(c):
    src, ref = c["src"], c["ref"]
    proper = c["proper"]
    # The scorer's rules: case-insensitive substrings of the stripped key and of any target form.
    in_source = [k for k in proper if k.strip() and k.strip().lower() in src.lower()]
    eligible = [k for k in in_source if any(t.lower() in ref.lower() for t in proper[k])]
    row = dict(id=c["id"], year=c["year"], direction=c["direction"],
               source_chars=len(src), reference_chars=len(ref),
               source_tokens_approx=lib.approx_tokens(src), reference_tokens_approx=lib.approx_tokens(ref),
               english_words=len((src if c["src_lang"] == "en" else ref).split()),
               paragraphs=len([p for p in src.split("\n\n") if p.strip()]),
               glossary_entries_in_source=len(in_source), eligible_entries=len(eligible))
    if c["src_lang"] == "en":
        row["in_source_only_inside_longer_words"] = sum(lib.english_word_hits(k.strip(), src) == 0
                                                        for k in in_source)
    return row


def report_stats(rows):
    first = rows[0]
    proper, random = first["proper"], first["random"]
    assert all(r["proper"] == proper and r["random"] == random for r in rows), "glossary differs within a report"
    lowered = Counter(k.strip().lower() for k in proper)
    multi = [v for v in proper.values() if len(v) > 1]
    flags = Counter()
    for targets in multi:
        flags.update(k for k, on in variant_flags(targets).items() if on)
    return dict(year=first["year"], chapters=len(rows), entries=len(proper),
                target_forms=sum(len(v) for v in proper.values()),
                entries_with_several_targets=len(multi), several_target_flags=dict(sorted(flags.items())),
                case_variant_source_keys=sum(n for n in lowered.values() if n > 1),
                random_entries=len(random),
                random_entries_with_empty_target=sum(any(not t.strip() for t in v) for v in random.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare with the committed JSON instead of writing")
    args = parser.parse_args()
    inventory = {"source": f"{lib.UPSTREAM} at {lib.PIN}", "license": lib.LICENSE,
                 "token_estimate": "ceil(UTF-8 bytes / 4), as in scripts/data_checks/C_audit.py",
                 "directions": {}, "chapters": []}
    selection = {"seed": lib.PILOT_SEED, "rule": lib.PILOT_RULE}
    for name in lib.DIRECTIONS:
        rows = lib.chapters(name)
        stats = [chapter_stats(c) for c in rows]
        reports = [report_stats([c for c in rows if c["year"] == y]) for y in sorted({c["year"] for c in rows})]
        picks, strata = lib.select_pilot(stats)
        totals = {k: sum(s[k] for s in stats) for k in (
            "source_chars", "source_tokens_approx", "reference_tokens_approx",
            "glossary_entries_in_source", "eligible_entries")}
        if name == "en-zh":
            totals["in_source_only_inside_longer_words"] = sum(s["in_source_only_inside_longer_words"] for s in stats)
        block = dict(chapters=len(rows), years=[r["year"] for r in reports])
        block.update({key: spread([s[key] for s in stats]) for key in (
            "source_chars", "reference_chars", "source_tokens_approx", "reference_tokens_approx",
            "english_words", "paragraphs", "glossary_entries_in_source", "eligible_entries")})
        block.update(totals=totals, glossary_entries_per_report=spread([r["entries"] for r in reports]),
                     reports=reports, pilot_strata=strata)
        inventory["directions"][name] = block
        inventory["chapters"].extend(stats)
        selection[name] = picks
    outputs = {lib.HERE / "inventory.json": inventory, lib.HERE / "pilot.json": selection}
    for path, value in outputs.items():
        text = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if path.read_text() != text:
                raise SystemExit(f"{path.name} differs from a fresh run")
        else:
            path.write_text(text)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk not in ("reports", "pilot_strata")}
                      for k, v in inventory["directions"].items()}, ensure_ascii=False, indent=1))
    print(json.dumps(selection, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
