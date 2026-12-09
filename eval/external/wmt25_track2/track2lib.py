"""Shared helpers for WMT25 Terminology Track 2 (HKMA annual-report chapters, en <-> zh-Hant).

Term success is computed by executing the pinned organizers' code, then recomputed per entry here.
The two must agree exactly. Inputs that would make the official code count a miss as a hit, or
return its -1.0 sentinel, raise instead of producing a number.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import re
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PIN = "b8aedb75b0cb37e4533ead83607367b9fb44588c"
UPSTREAM = "https://github.com/wmt-conference/wmt25-terminology"
LICENSE = "CC BY-NC 4.0 (WMT25 Terminology Shared Task). Do not commit texts, glossaries or outputs."
SACREBLEU = "2.4.1"  # Version in the signatures printed by the findings paper, footnotes 7 and 8.
YEARS = range(2015, 2025)
SCORER = "ranking/metric_track2/evaluate_track2.py"
UTILS = "ranking/metric_track2/evaluate_track2_utils.py"
# Same SHA-256 values as data/checks/C/sources.json.
SHA256 = {
    SCORER: "06732f2ed168b8e3b98b1d76bbe28143b51138149f3293299e956b2cd781a269",
    UTILS: "bd88d3d23a01ba3f9f09d7e27b7fe45abb197533e8b001ad103c770c68331e84",
    "ranking/references/track2/full_data_2015.jsonl": "9e78cd4da91fb776ec28781bd5bb3bcb8bd1cf2cd7579d27a8cda671859dc149",
    "ranking/references/track2/full_data_2016.jsonl": "ab95f75e7cf48c293b6d98015b6b21c4f4efe036a2d068d240f1e120f5a6c5d7",
    "ranking/references/track2/full_data_2017.jsonl": "b728b2f421c819b9e2076d9f57a4b046b5041fc02e492bfde49d6adbd07ddb56",
    "ranking/references/track2/full_data_2018.jsonl": "fb3b9c1644aafe76aecd64aa0248699baabbe89a1e83300c57126c17af4e3189",
    "ranking/references/track2/full_data_2019.jsonl": "251875037058207b9bb4af9b6a8408e9e827d24f6cee6cdd520ab08dec0e9350",
    "ranking/references/track2/full_data_2020.jsonl": "ff09f4810400185c47c08a28d065b937d388c6c1eb200e74ab246ebdbc198202",
    "ranking/references/track2/full_data_2021.jsonl": "1eb4f3055f24e38ddccc09d61b3c094396056f2d5d575eca586f4528e1884d89",
    "ranking/references/track2/full_data_2022.jsonl": "9765ead6df5d6ebfd351067c79daad6830cc0ae4fa7ca3d91e846013ee2f8034",
    "ranking/references/track2/full_data_2023.jsonl": "fa1f3a54807733c8fa34df5ac54927d04b6aa62c8a2b24b5dfc3f75dd885a347",
    "ranking/references/track2/full_data_2024.jsonl": "7f7b16607a8fb532094bb6a7963f80001013efae9502488860feeb944b79a450",
}
DIRECTIONS = ("en-zh", "zh-en")


class DataMissing(FileNotFoundError):
    """The ignored WMT25 download is absent."""


class ScorerHazard(ValueError):
    """The official code would return a misleading number for this input."""


def wmt25_repo() -> Path:
    return Path(os.environ.get("WMT25_REPO") or ROOT / "data/raw/WMT25/repo")


def local_dir(name: str) -> Path:
    """Ignored folder next to the download, for exports and fetched submissions."""
    return wmt25_repo().parent / name


def verified_text(rel: str) -> str:
    path = wmt25_repo() / rel
    if not path.is_file():
        raise DataMissing(f"{path} is missing. Set WMT25_REPO or fetch the pinned repository ({PIN}).")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256[rel]:
        raise ValueError(f"{path} does not match its pinned SHA-256")
    return data.decode("utf-8")


def direction(year: int) -> tuple[str, str]:
    # Odd years en->zh, even years zh->en: direction_map in evaluate_track2.py, the public_test
    # file names (2015.enzh..., 2016.zhen...) and the findings paper, section 3.2.
    return ("en", "zh") if year % 2 else ("zh", "en")


@lru_cache(maxsize=1)
def _chapters() -> tuple:
    out = []
    for year in YEARS:
        s, t = direction(year)
        lines = [x for x in verified_text(f"ranking/references/track2/full_data_{year}.jsonl").splitlines() if x.strip()]
        for i, line in enumerate(lines, 1):
            row = json.loads(line)
            # The official driver strips both sides before scoring.
            out.append(dict(id=f"full_data_{year}.jsonl#{i}", year=year, index=i, direction=f"{s}-{t}",
                            src_lang=s, tgt_lang=t, src=row[s].strip(), ref=row[t].strip(),
                            proper=row["proper"], random=row["random"]))
    return tuple(out)


def chapters(direction_name: str | None = None) -> list[dict]:
    return [c for c in _chapters() if direction_name in (None, c["direction"])]


def by_id() -> dict[str, dict]:
    return {c["id"]: c for c in _chapters()}


def approx_tokens(text: str) -> int:
    """Repository convention (scripts/data_checks/C_audit.py): UTF-8 bytes / 4, rounded up."""
    return math.ceil(len(text.encode()) / 4)


def seeded_key(seed: str, chapter_id: str) -> str:
    return hashlib.sha256(f"{seed}\n{chapter_id}".encode()).hexdigest()


PILOT_SEED = "termline-wmt25-track2-pilot-v1"
PILOT_STRATA = 5
PILOT_RULE = (f"Per direction, rank chapters by source characters (ties by ID), split the ranking into "
              f"{PILOT_STRATA} contiguous strata whose sizes differ by at most one, and take from each stratum "
              "the chapter with the smallest SHA-256 of UTF-8 seed + newline + ID. References and scores are "
              "not used.")


def select_pilot(stats: list[dict]) -> tuple[list[str], list[dict]]:
    """stats: one {"id", "source_chars"} per chapter of one direction."""
    picks, strata = [], []
    ranked = sorted(stats, key=lambda r: (r["source_chars"], r["id"]))
    size, extra = divmod(len(ranked), PILOT_STRATA)
    start = 0
    for s in range(PILOT_STRATA):
        end = start + size + (s < extra)
        group = ranked[start:end]
        pick = min(group, key=lambda r: seeded_key(PILOT_SEED, r["id"]))
        picks.append(pick["id"])
        strata.append(dict(stratum=s + 1, chapters=len(group), source_chars_min=group[0]["source_chars"],
                           source_chars_max=group[-1]["source_chars"], pick=pick["id"]))
        start = end
    return picks, strata


def english_word_hits(term: str, text: str) -> int:
    """Whole-word count of an English string (diagnostic for the official substring rule)."""
    return len(re.findall(r"(?<![0-9A-Za-z])" + re.escape(term.lower()) + r"(?![0-9A-Za-z])", text.lower()))


def strip_scored_targets(c: dict) -> tuple[str, int]:
    """Reference with every target form of the chapter's scored entries deleted, case-insensitively,
    repeated until none is left. Returns the text and the number of characters removed."""
    text = c["ref"]
    scored = entry_rows(c["src"], text, text, c["proper"])
    forms = sorted({t.strip().lower() for e in scored for t in e["targets"]}, key=len, reverse=True)
    if not forms:
        return text, 0
    pattern = re.compile("|".join(map(re.escape, forms)))
    removed = 0
    while True:
        low = text.lower()
        if len(low) != len(text):
            raise ValueError(f"{c['id']}: lowercasing changed the length; spans would not map back")
        spans = [m.span() for m in pattern.finditer(low)]
        if not spans:
            return text, removed
        for a, b in reversed(spans):
            text = text[:a] + text[b:]
            removed += b - a


# ---------------------------------------------------------------- official code


@lru_cache(maxsize=1)
def official():
    """Return the pinned get_term_success_rate scope and the compiled per-dictionary loop."""
    tree = ast.parse(verified_text(SCORER))
    func = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "get_term_success_rate"]
    loop = [n for n in ast.walk(tree) if isinstance(n, ast.For) and isinstance(n.target, ast.Tuple)
            and [getattr(e, "id", None) for e in n.target.elts] == ["src", "hyp", "ref", "term_dict"]]
    if len(func) != 1 or len(loop) != 1:
        raise RuntimeError("Pinned scorer layout changed")
    scope: dict = {}
    exec(compile(ast.Module(body=func, type_ignores=[]), "<pinned evaluate_track2.py>", "exec"), scope)
    # The module-level driver walks fixed submission folders; run only its metric loop.
    return scope, compile(ast.Module(body=loop, type_ignores=[]), "<pinned evaluate_track2.py loop>", "exec")


def official_term_loop(srcs, hyps, refs, term_dicts) -> tuple[float, float]:
    scope, loop = official()
    env = dict(scope, srcs=list(srcs), hyps=list(hyps), refs=list(refs), term_dicts=list(term_dicts),
               valid_src_terms=0.0, aggregated_success_rate=0.0)
    exec(loop, env)
    return env["aggregated_success_rate"], env["valid_src_terms"]


@lru_cache(maxsize=1)
def official_quality_functions():
    try:
        import sacrebleu
    except ImportError as e:
        raise RuntimeError("chrF2++/BLEU need sacrebleu; run through `uv run` or pass --terms-only") from e
    if sacrebleu.__version__ != SACREBLEU:
        raise RuntimeError(f"sacrebleu {sacrebleu.__version__} found, the published scores used {SACREBLEU}")
    scope = {"__name__": "evaluate_track2_utils"}
    exec(compile(verified_text(UTILS), "<pinned evaluate_track2_utils.py>", "exec"), scope)
    from sacrebleu.metrics.bleu import BLEU
    from sacrebleu.metrics.chrf import CHRF
    return scope["get_bleu"], scope["get_chrf"], BLEU, CHRF


def official_quality(hyps, refs, tgt_lang) -> dict:
    """Corpus chrF2++ and BLEU through the pinned helpers; each chapter is one segment."""
    get_bleu, get_chrf, _, _ = official_quality_functions()
    tokenize = "13a" if tgt_lang == "en" else "zh"  # as in evaluate_track2.py
    bleu = get_bleu(list(hyps), list(refs), max_ngram_order=4, tokenize=tokenize)
    chrf = get_chrf(list(hyps), list(refs), char_order=6, word_order=2)
    return {"chrf2++": chrf.score, "bleu4": bleu.score}


def quality_signatures(tgt_lang) -> dict:
    _, _, BLEU, CHRF = official_quality_functions()
    tokenize = "13a" if tgt_lang == "en" else "zh"
    out = {}
    for name, metric in (("chrf2++", CHRF(char_order=6, word_order=2)),
                         ("bleu4", BLEU(max_ngram_order=4, tokenize=tokenize))):
        metric.corpus_score(["x"], [["x"]])  # sacrebleu needs one call before it can sign
        out[name] = str(metric.get_signature())
    return out


# ---------------------------------------------------------------- strict layer


def check_term_dict(term_dict: dict, label: str) -> None:
    """Reject dictionary shapes on which the official loop silently miscounts."""
    for key, targets in term_dict.items():
        if not isinstance(targets, list) or not targets:
            raise ScorerHazard(f"{label}: {key!r} has no target list")
        for t in targets:
            if not isinstance(t, str) or not t.strip():
                raise ScorerHazard(
                    f"{label}: {key!r} has an empty target. str.count('') matches everywhere, so the "
                    "official code counts this entry as a hit for any hypothesis.")
            if t != t.strip():
                raise ScorerHazard(f"{label}: {key!r} target {t!r} has outer whitespace. The official "
                                   "eligibility test keeps it, the counter strips it.")


def nonoverlapping(text: str, needles: list[str]) -> int:
    """Leftmost-longest non-overlapping matches of any needle (diagnostic, not the official count)."""
    # Python's regex alternation takes the first listed alternative, so list the longest first.
    pattern = "|".join(re.escape(n) for n in sorted(set(needles), key=len, reverse=True))
    return len(re.findall(pattern, text))


def entry_rows(src: str, hyp: str, ref: str, term_dict: dict) -> list[dict]:
    """Per-entry view of the official rule: case-insensitive substrings, reference gate, cap at 1."""
    sl, hl, rl = src.lower(), hyp.lower(), ref.lower()
    rows = []
    for key, targets in term_dict.items():
        term = key.strip()
        if not (term and term.lower() in sl and any(t.lower() in rl for t in targets)):
            continue
        n_src = sl.count(term.lower())
        alts = [t.strip().lower() for t in targets]
        n_hyp = sum(hl.count(a) for a in alts)
        n_distinct = nonoverlapping(hl, alts)
        rows.append(dict(source=key, targets=targets, n_src=n_src, n_hyp=n_hyp,
                         ratio=min(1.0 * n_hyp / n_src, 1.0),
                         ratio_nonoverlapping=min(n_distinct / n_src, 1.0)))
    return rows


def read_hypotheses(path: Path) -> dict[str, str]:
    hyps: dict[str, str] = {}
    known = by_id()
    with Path(path).open(encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or set(row) != {"id", "hyp"}:
                raise ValueError(f"{path}:{n}: expected exactly the keys id and hyp")
            cid, hyp = row["id"], row["hyp"]
            if cid not in known:
                raise ValueError(f"{path}:{n}: unknown chapter id {cid!r}")
            if cid in hyps:
                raise ValueError(f"{path}:{n}: duplicate chapter id {cid!r}")
            if not isinstance(hyp, str):
                raise ValueError(f"{path}:{n}: hyp must be a string")
            hyps[cid] = hyp
    if not hyps:
        raise ValueError(f"{path}: no hypotheses")
    return hyps


def score(hyps: dict[str, str], *, quality: bool = True, allow_empty: bool = False,
          term_dict: str = "proper", details: list | None = None) -> dict:
    """Score {chapter id: hypothesis}. Each direction present is scored over the given chapters only."""
    known = by_id()
    unknown = sorted(set(hyps) - set(known))
    if unknown:
        raise ValueError(f"Unknown chapter ids: {unknown[:5]}")
    result = {"pin": PIN, "term_dict": term_dict, "directions": {}, "chapters": []}
    for name in DIRECTIONS:
        rows = [c for c in chapters(name) if c["id"] in hyps]
        if not rows:
            continue
        srcs = [c["src"] for c in rows]
        refs = [c["ref"] for c in rows]
        # Official strips hypotheses too.
        outs = [hyps[c["id"]].strip() for c in rows]
        dicts = [c[term_dict] for c in rows]
        for c, out in zip(rows, outs):
            check_term_dict(c[term_dict], f"{c['id']} {term_dict}")
            if not out and not allow_empty:
                raise ValueError(f"{c['id']}: empty hypothesis (use --allow-empty to score it as a miss)")
        total, valid = official_term_loop(srcs, outs, refs, dicts)
        if valid == 0:
            raise ScorerHazard(f"{name}: no eligible terms; the official code would report -1.0")
        mine = 0.0
        eligible = 0
        nonover = 0.0
        inflated = 0
        per_chapter = []
        for c, out in zip(rows, outs):
            entries = entry_rows(c["src"], out, c["ref"], c[term_dict])
            for e in entries:
                mine += e["ratio"]
                nonover += e["ratio_nonoverlapping"]
                inflated += e["ratio"] > e["ratio_nonoverlapping"]
                if details is not None:
                    details.append(dict(id=c["id"], **e))
            eligible += len(entries)
            chapter = dict(id=c["id"], direction=name, eligible=len(entries),
                           term_success=sum(e["ratio"] for e in entries) / len(entries) if entries else None)
            if quality:
                chapter["chrf2++"] = official_quality([out], [c["ref"]], c["tgt_lang"])["chrf2++"]
            per_chapter.append(chapter)
        # Same summation order as the official loop, so the floats must match exactly.
        if eligible != valid or mine != total:
            raise AssertionError(f"{name}: per-entry recomputation ({mine}/{eligible}) disagrees with "
                                 f"the pinned official loop ({total}/{valid})")
        block = {"chapters": len(rows), "eligible_entries": eligible, "sum_of_ratios": total,
                 "term_success": total / valid,
                 "diagnostic_nonoverlapping_term_success": nonover / eligible,
                 "entries_inflated_by_overlapping_targets": inflated}
        if quality:
            block.update(official_quality(outs, refs, rows[0]["tgt_lang"]))
            block["signatures"] = quality_signatures(rows[0]["tgt_lang"])
        result["directions"][name] = block
        result["chapters"].extend(per_chapter)
    return result
