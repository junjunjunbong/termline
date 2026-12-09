# /// script
# requires-python = ">=3.10"
# dependencies = ["sacrebleu==2.4.1"]
# ///
"""Score controls on every chapter and reproduce two published system scores.

Controls: the reference, a copy of the source, the reference with the target forms of every scored
glossary entry deleted, and a source copy with the glossary targets appended.
With --fetch, the two teams' pinned proper-mode submissions and the published score table are
downloaded into the ignored folder next to the WMT25 download and checked against their Git blob IDs.
Writes controls.json (aggregate numbers only).
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import time
import urllib.request

import track2lib as lib

RAW = f"https://raw.githubusercontent.com/wmt-conference/wmt25-terminology/{lib.PIN}/"
TEAMS = ("CommandA_MT", "organizers_gpt-4.1-nano")
# Git blob IDs at the pinned commit (`git ls-tree -r <pin>`), so a fetch needs no Git history.
BLOBS = {
    "ranking/metric_track2/track2_score_dict.json": "fdf1da86eb5d5ea67ada438ccfe75baf831e18e2",
    "CommandA_MT.2015": "cb66d38d8d76f3e6b06e2fe85c46e2c62146b995",
    "CommandA_MT.2016": "957da1a13ec199de2d21631819da56fb29611784",
    "CommandA_MT.2017": "1b9cc70651f5cd7c446cdd9a79fcea6db3e8f0dd",
    "CommandA_MT.2018": "b2f9d93e0ab2c1892ef7f9787aa092295f6b1447",
    "CommandA_MT.2019": "d93d9358829943e0ca2886ae9e1116e222913041",
    "CommandA_MT.2020": "7b8f8b64f3eece9bbb2498c5983775a2246c9dce",
    "CommandA_MT.2021": "b9858803573f23d60b39efb7923880ec0e75cc86",
    "CommandA_MT.2022": "f0613e42b6cbffa9496472ff48181e183916abc1",
    "CommandA_MT.2023": "79fea1deada1ca1f9c6f24d95f58c5bbb6a5c357",
    "CommandA_MT.2024": "78fe644ff0691df8fb17eb3cf8d2ded0b2ea9fa9",
    "organizers_gpt-4.1-nano.2015": "5d826edfa29c046108167e0e9b606beed9a46518",
    "organizers_gpt-4.1-nano.2016": "c65807eae0a01df2130b5aefb480c0e724bdb660",
    "organizers_gpt-4.1-nano.2017": "7091c20f241ef1479a023cc250fbbae464dd00fc",
    "organizers_gpt-4.1-nano.2018": "44c641811c7eda17d09f88ea6e890f6b1daf6ec3",
    "organizers_gpt-4.1-nano.2019": "ec3c152d325aef81c064ed59e43cd6481634c84d",
    "organizers_gpt-4.1-nano.2020": "840329a2c5ce7853afb10de8954ed1122d539577",
    "organizers_gpt-4.1-nano.2021": "ee363200c402bb0e6591b8e7f748e1b2c82066e3",
    "organizers_gpt-4.1-nano.2022": "4164424171d395f080f419cebe751f3adb4712b6",
    "organizers_gpt-4.1-nano.2023": "f23058f64bb26dbcf967d8e2bee098f1df2671fe",
    "organizers_gpt-4.1-nano.2024": "a622c462068be7036a4dc00a3a8077113bb83f54",
}


def submission_path(team, year):
    s, t = lib.direction(year)
    return f"ranking/submissions/track2/{team}/{team}.{year}.{s}{t}.proper.jsonl"


def published_files():
    files = {"ranking/metric_track2/track2_score_dict.json": BLOBS["ranking/metric_track2/track2_score_dict.json"]}
    files.update({submission_path(team, y): BLOBS[f"{team}.{y}"] for team in TEAMS for y in lib.YEARS})
    return files


def blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def fetch(folder):
    for rel, expected in published_files().items():
        path = folder / rel
        if path.is_file() and blob_id(path.read_bytes()) == expected:
            continue
        with urllib.request.urlopen(RAW + rel, timeout=60) as r:
            data = r.read()
        if blob_id(data) != expected:
            raise ValueError(f"{rel} does not match its pinned blob")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def appended(c):
    """Source copy followed by glossary targets; uses only what a translation system sees."""
    low = c["src"].lower()
    extra = [v[0].strip() for k, v in c["proper"].items() if k.strip() for _ in range(low.count(k.strip().lower()))]
    return c["src"] + "\n\n" + " ".join(extra)


def shortfall(chapters, details):
    """Explain reference entries below 1, with the first matching cause."""
    by = {c["id"]: c for c in chapters}
    causes, lost = Counter(), Counter()
    for e in details:
        if e["ratio"] >= 1:
            continue
        c = by[e["id"]]
        term = e["source"].strip().lower()
        src = c["src"].lower()
        targets = {t.strip().lower() for t in e["targets"]}
        keys = c["proper"]
        if any(k.strip().lower() == term and {t.strip().lower() for t in v} != targets
               for k, v in keys.items() if k != e["source"]):
            cause = "same_key_in_other_case_with_other_target"
        elif c["src_lang"] == "en" and lib.english_word_hits(term, src) < e["n_src"]:
            cause = "source_key_matched_inside_longer_words"
        elif any(term in k.strip().lower() and k.strip().lower() != term and k.strip().lower() in src for k in keys):
            cause = "source_key_inside_longer_glossary_key"
        else:
            cause = "reference_uses_target_fewer_times"
        causes[cause] += 1
        lost[cause] += 1 - e["ratio"]
    n = len(details)
    return {"eligible_entries": n, "entries_below_one": sum(causes.values()),
            "points_lost": round(100 * sum(lost.values()) / n, 2),
            "by_cause": {k: {"entries": causes[k], "points_lost": round(100 * lost[k] / n, 2)}
                         for k in sorted(causes)}}


def copy_hits(details):
    hits = [e for e in details if e["ratio"] > 0]
    han = sum(any(any("㐀" <= ch <= "鿿" for ch in t) for t in e["targets"]) for e in hits)
    return {"entries_with_credit": len(hits), "credited_entries_whose_targets_contain_han": han,
            "examples": Counter(e["targets"][0] for e in hits).most_common(5)}


def random_dict_effect(chapters, hyps):
    """Official loop on the random dictionaries, with and without empty target strings."""
    out = {}
    for name in lib.DIRECTIONS:
        rows = [c for c in chapters if c["direction"] == name]
        args = ([c["src"] for c in rows], [hyps[c["id"]].strip() for c in rows], [c["ref"] for c in rows])
        total, valid = lib.official_term_loop(*args, [c["random"] for c in rows])
        cleaned = [{k: [t for t in v if t.strip()] for k, v in c["random"].items() if any(t.strip() for t in v)}
                   for c in rows]
        total2, valid2 = lib.official_term_loop(*args, cleaned)
        out[name] = {"rate": total / valid, "official": round(100 * total / valid, 2), "official_eligible": int(valid),
                     "without_empty_targets": round(100 * total2 / valid2, 2), "eligible_without": int(valid2)}
    return out


def reproduce(folder, chapters):
    published = json.loads((folder / "ranking/metric_track2/track2_score_dict.json").read_text())
    result = {}
    for team in TEAMS:
        hyps = {}
        for year in lib.YEARS:
            s, t = lib.direction(year)
            path = folder / submission_path(team, year)
            if blob_id(path.read_bytes()) != BLOBS[f"{team}.{year}"]:
                raise ValueError(f"{path} does not match its pinned blob")
            rows = [json.loads(x) for x in path.read_text().splitlines() if x.strip()]
            mine = [c for c in chapters if c["year"] == year]
            if len(rows) != len(mine):
                raise ValueError(f"{path}: {len(rows)} rows, expected {len(mine)}")
            for row, c in zip(rows, mine):
                if row[s].strip() != c["src"]:
                    raise ValueError(f"{path}: source differs for {c['id']}")
                hyps[c["id"]] = row[t]
        scored = lib.score(hyps)
        rand = random_dict_effect(chapters, hyps)
        result[team] = {}
        for name, block in scored["directions"].items():
            pub = published[name.replace("-", "")]["proper"][team]
            rows = {"proper_term_success_rate": block["term_success"], "chrf2++": block["chrf2++"],
                    "bleu4": block["bleu4"]}
            result[team][name] = {k: {"ours": v, "published": pub[k], "identical": v == pub[k]} for k, v in rows.items()}
            result[team][name]["random_term_success_rate"] = {
                "ours": rand[name]["rate"], "published": pub["random_term_success_rate"],
                "identical": rand[name]["rate"] == pub["random_term_success_rate"],
                "percent_without_empty_targets": rand[name]["without_empty_targets"]}
    return result


def rounded(block):
    keep = ("chapters", "eligible_entries", "term_success", "diagnostic_nonoverlapping_term_success",
            "entries_inflated_by_overlapping_targets", "chrf2++", "bleu4")
    out = {k: block[k] for k in keep if k in block}
    for k in ("term_success", "diagnostic_nonoverlapping_term_success"):
        out[k + "_percent"] = round(100 * out.pop(k), 2)
    for k in ("chrf2++", "bleu4"):
        if k in out:
            out[k] = round(out[k], 2)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="download the two pinned submissions first")
    parser.add_argument("--published", type=Path, default=None,
                        help="folder with the pinned submissions (default: track2_published next to the download)")
    args = parser.parse_args()
    start = time.monotonic()
    folder = args.published or lib.local_dir("track2_published")
    if args.fetch:
        fetch(folder)
    chapters = lib.chapters()
    arms = {"reference": {c["id"]: c["ref"] for c in chapters},
            "source_copy": {c["id"]: c["src"] for c in chapters}}
    removed = {}
    stripped = {}
    for c in chapters:
        stripped[c["id"]], removed[c["id"]] = lib.strip_scored_targets(c)
    arms["reference_without_scored_targets"] = stripped
    # Presence-only metric: append each in-source entry's first target as often as its source term occurs.
    arms["source_copy_plus_appended_targets"] = {c["id"]: appended(c) for c in chapters}
    result = {"pin": lib.PIN, "license": lib.LICENSE, "sacrebleu": lib.SACREBLEU, "controls": {}}
    details = {}
    for arm, hyps in arms.items():
        details[arm] = []
        scored = lib.score(hyps, details=details[arm])
        result["controls"][arm] = {k: rounded(v) for k, v in scored["directions"].items()}
    for name in lib.DIRECTIONS:
        ids = [c["id"] for c in chapters if c["direction"] == name]
        share = sum(removed[i] for i in ids) / sum(len(arms["reference"][i]) for i in ids)
        result["controls"]["reference_without_scored_targets"][name]["removed_reference_chars_percent"] = round(100 * share, 2)
    by = lib.by_id()

    def entries(arm, name):
        return [e for e in details[arm] if by[e["id"]]["direction"] == name]

    result["reference_shortfall"] = {name: shortfall(chapters, entries("reference", name)) for name in lib.DIRECTIONS}
    result["source_copy_credit"] = {name: copy_hits(entries("source_copy", name)) for name in lib.DIRECTIONS}
    result["random_dictionary_source_copy"] = {
        name: {k: v for k, v in block.items() if k != "rate"}
        for name, block in random_dict_effect(chapters, arms["source_copy"]).items()}
    if (folder / "ranking/metric_track2/track2_score_dict.json").is_file():
        result["published_reproduction"] = reproduce(folder, chapters)
    else:
        result["published_reproduction"] = "not run: pass --fetch"
    examples = {k: v.pop("examples") for k, v in result["source_copy_credit"].items()}
    (lib.HERE / "controls.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=1))
    print("Most frequent first target among source-copy credits (local only, not written):", examples)
    print(f"Elapsed {time.monotonic() - start:.1f} s")


if __name__ == "__main__":
    main()
