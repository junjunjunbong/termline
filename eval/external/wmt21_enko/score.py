# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#   "stanza==1.11.0", "torch==2.15.0", "numpy==2.5.5",
#   "beautifulsoup4==4.15.0", "lxml==6.2.1", "sacremoses==0.2.0",
# ]
# ///
"""Score English-to-Korean translations with the pinned WMT21 terminology metric.

The term functions of the organizers' evaluate_term_wmt.py run unchanged. Only its module
setup is replaced: the Korean Stanza pipeline loads from hash-checked local models and any
failure stops the run, where upstream silently continues without lemmas and then counts
every unmatched term as correct.
"""
import argparse
import ast
from collections import Counter
from contextlib import redirect_stdout
from functools import lru_cache
import html
import io
import json
import locale
from pathlib import Path
import re
import string
import sys
import tempfile
import time

from bs4 import BeautifulSoup
from sacremoses import MosesTokenizer
import stanza
import torch

from export import SPLITS
from fetch import LOCK, sha

HERE = Path(__file__).resolve().parent
CONTROLS = HERE / "controls.json"
SCORER = "scorer/evaluate_term_wmt.py"
FUNCTIONS = {"read_reference_data_wmt", "read_outputs_wmt", "compare_EXACT", "exact_match",
             "compare_exact_window_overlap", "exact_window_overlap_match"}
WINDOWS = (2, 3)  # upstream `windows`
PLACEHOLDER = "[TERM]"
PROBE = "당뇨병 이 있습니까 ?"


def checked(wmt21, rel):
    path = wmt21 / rel
    for s in json.loads(LOCK.read_text()):
        for name, expected in s["files"].items():
            if rel == f'{s["folder"]}/{name}':
                if sha(path) != expected:
                    raise ValueError(f"Unexpected content in {path}; run fetch.py")
                return path
    raise ValueError(f"Unrecorded input {rel}")


def korean_pipeline(wmt21):
    """Build the Korean lemmatizer, or raise. There is deliberately no fallback."""
    for rel in ["stanza-resources/resources_1.11.0.json", "stanza/ko/tokenize/kaist.pt",
                "stanza/ko/pos/kaist_nocharlm.pt", "stanza/ko/lemma/kaist_nocharlm.pt",
                "stanza/ko/pretrain/conll17.pt"]:
        checked(wmt21, rel)
    # Upstream: processors 'tokenize,pos,lemma,depparse', use_gpu=True, tokenize_pretokenized=True.
    # depparse runs after lemma and only sets heads and relations, which the metric never reads.
    nlp = stanza.Pipeline("ko", dir=str(wmt21 / "stanza"),
                          resources_filepath=str(wmt21 / "stanza-resources/resources_1.11.0.json"),
                          download_method=None, processors="tokenize,pos,lemma", use_gpu=False,
                          tokenize_pretokenized=True, verbose=False)
    lemmas = [w.lemma for s in nlp(PROBE).sentences for w in s.words]
    if len(lemmas) != len(PROBE.split()) or not all(lemmas):
        raise RuntimeError(f"Korean Stanza pipeline returned no usable lemmas: {lemmas}")
    return lru_cache(maxsize=None)(nlp)


def load_metric(wmt21, nlp, supported=True):
    """Execute the pinned upstream function definitions with the given Stanza state."""
    path = checked(wmt21, SCORER)
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in FUNCTIONS]
    if {n.name for n in nodes} != FUNCTIONS:
        raise ValueError("Pinned scorer lacks expected functions")
    if supported and nlp is None:
        raise RuntimeError("Lemma matching requires a Korean Stanza pipeline")
    scope = dict(re=re, string=string, BeautifulSoup=BeautifulSoup, SUPPORTED=supported, l2_stanza=nlp)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), scope)
    return scope


def gold(wmt21, split):
    en, ko = (checked(wmt21, f"{SPLITS[split]}.{lang}.sgm") for lang in ("en", "ko"))
    return en, ko


class Scorer:
    def __init__(self, wmt21, split="test", nlp=None, supported=True):
        self.metric = load_metric(wmt21, nlp, supported)
        self.supported = supported
        self.en, self.ko = gold(wmt21, split)
        _, _, self.refs = self.metric["read_reference_data_wmt"](str(self.ko), str(self.en))
        self.ids = list(self.refs)
        self.tokenizer = MosesTokenizer(lang="ko")

    def tokenize(self, text):
        return self.tokenizer.tokenize(text, escape=False, return_str=True, aggressive_dash_splits=False)

    def score(self, hyps, tokenize="moses", allow_missing=False):
        unknown = set(hyps) - set(self.refs)
        if unknown:
            raise ValueError(f"{len(unknown)} hypothesis IDs are not in the gold set, e.g. {sorted(unknown)[:3]}")
        missing = [i for i in self.ids if i not in hyps]
        if missing and not allow_missing:
            raise ValueError(f"{len(missing)} gold segments lack a hypothesis, e.g. {missing[:3]}. "
                             "Upstream silently drops their terms from the denominator.")
        ids = [i for i in self.ids if i in hyps]
        with tempfile.TemporaryDirectory() as tmp:
            sgm, log = Path(tmp) / "hyp.sgm", Path(tmp) / "log.txt"
            with sgm.open("w", encoding="utf-8") as f:
                f.write('<tstset trglang="ko" setid="tico-19" srclang="any">\n<doc sysid="hyp" docid="all">\n')
                for i in ids:
                    text = " ".join(str(hyps[i]).split())
                    if tokenize == "moses":
                        text = self.tokenize(text)
                    f.write(f'<seg id="{html.escape(i)}">{html.escape(text, quote=False)}</seg>\n')
                f.write("</doc>\n</tstset>\n")
            out_ids, outputs = self.metric["read_outputs_wmt"](str(sgm))
            assert out_ids == ids
            per_segment, totals = {}, Counter()
            for i, output in zip(ids, outputs):
                counts = dict(zip(("correct", "wrong", "correct_lemma", "wrong_lemma"),
                                  self.metric["compare_EXACT"](output, self.refs[i])))
                totals.update(counts)
                if self.refs[i][4]:
                    per_segment[i] = counts
            terms = sum(totals.values())
            hits = totals["correct"] + totals["correct_lemma"]
            # The upstream aggregates print their results; run them as the cross-check.
            printed = io.StringIO()
            with redirect_stdout(printed):
                self.metric["exact_match"]("ko", self.refs, outputs, ids, str(log))
                for window in WINDOWS:
                    self.metric["exact_window_overlap_match"]("ko", self.refs, outputs, ids, window, str(log))
        accuracy = float(re.search(r"Exact-Match Accuracy: (\S+)", printed.getvalue()).group(1))
        if accuracy != hits / terms:
            raise AssertionError("Wrapper and upstream exact-match totals disagree")
        overlap = [float(v) for v in re.findall(r"Exact Window Overlap Accuracy: (\S+)", printed.getvalue())]
        return dict(segments=len(ids), segments_missing=len(missing),
                    segments_with_terms=sum(1 for i in ids if self.refs[i][4]), terms=terms,
                    exact_match=dict(hits=hits, accuracy=hits / terms, percent=round(100 * hits / terms, 2),
                                     **dict(totals)),
                    window_overlap={str(w): v for w, v in zip(WINDOWS, overlap)},
                    tokenize=tokenize, stanza_lemmas=self.supported, per_segment=per_segment)


def particle(word):
    # Subject particle chosen by the final syllable's coda; non-Hangul endings take 가.
    last = word[-1]
    return word + ("이" if "가" <= last <= "힣" and (ord(last) - 0xAC00) % 28 else "가")


def control_hypotheses(scorer, ids=None):
    """Reference, source copy and reference variants with the annotated Korean terms altered."""
    def lines(path):
        for line in path.read_text(encoding="utf-8").splitlines():
            if "</seg>" in line:
                yield BeautifulSoup(line, "lxml")

    variants = {"reference": None, "terms_removed": "", "terms_placeholder": f" {PLACEHOLDER} ",
                "terms_with_particle": particle}
    out = {k: {} for k in ["reference", "source_copy", *list(variants)[1:]]}
    for soup in lines(scorer.en):
        out["source_copy"][soup.seg["id"]] = " ".join(soup.text.split())
    for line in scorer.ko.read_text(encoding="utf-8").splitlines():
        if "</seg>" not in line:
            continue
        for name, change in variants.items():
            soup = BeautifulSoup(line, "lxml")
            for term in soup.find_all("term"):
                if change is None:
                    break
                term.replace_with(f" {change(term.text.strip())} " if callable(change) else change)
            out[name][soup.seg["id"]] = " ".join(soup.text.split())
    if ids is not None:
        out = {k: {i: v[i] for i in ids} for k, v in out.items()}
    return out


def run_controls(wmt21, nlp, ids=None):
    scorer = Scorer(wmt21, "test", nlp)
    hyps = control_hypotheses(scorer, ids)
    result = {}
    for name, h in hyps.items():
        for tokenize in ("none", "moses"):
            r = scorer.score(h, tokenize, allow_missing=ids is not None)
            result.setdefault(name, {})[tokenize] = r
    # The upstream fallback when Stanza is unavailable (SUPPORTED = False).
    fallback = Scorer(wmt21, "test", None, supported=False)
    for name in ("source_copy", "terms_removed"):
        result[name]["none_with_stanza_disabled"] = fallback.score(hyps[name], "none", allow_missing=ids is not None)
    return result


def summary(result):
    return {name: {k: {key: r[key] for key in ("segments", "terms", "exact_match", "window_overlap")}
                   for k, r in arms.items()} for name, arms in result.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hypotheses", type=Path, help="JSONL with one {\"id\", \"hyp\"} object per test segment")
    parser.add_argument("--controls", action="store_true", help="score the reference and degraded controls")
    parser.add_argument("--split", choices=sorted(SPLITS), default="test")
    parser.add_argument("--tokenize", choices=["moses", "none"], default="moses",
                        help="Moses-tokenize hypotheses first, as the official pipeline did (default)")
    parser.add_argument("--allow-missing", action="store_true",
                        help="score a subset; missing segments leave the denominator")
    parser.add_argument("--raw", type=Path, default=Path("data/raw"),
                        help="ignored download root containing WMT21/ (default: data/raw)")
    parser.add_argument("--out", type=Path, help="write the full JSON result, with per-segment counts")
    args = parser.parse_args()
    if not (args.hypotheses or args.controls):
        parser.error("give --hypotheses FILE or --controls")
    if locale.getpreferredencoding(False).lower().replace("-", "") != "utf8":
        raise SystemExit("Run in a UTF-8 locale: upstream reads hypotheses with the default encoding.")
    start = time.monotonic()
    torch.set_num_threads(1)
    wmt21 = args.raw / "WMT21"
    nlp = korean_pipeline(wmt21)
    if args.controls:
        result = run_controls(wmt21, nlp)
        CONTROLS.write_text(json.dumps(summary(result), indent=2, ensure_ascii=False) + "\n")
        printable = summary(result)
    else:
        hyps = {}
        for n, line in enumerate(args.hypotheses.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                row = json.loads(line)
                key = str(row["id"])
                if key in hyps:
                    raise ValueError(f"Duplicate hypothesis id {key} on line {n}")
                hyps[key] = row["hyp"]
        result = Scorer(wmt21, args.split, nlp).score(hyps, args.tokenize, args.allow_missing)
        printable = {k: v for k, v in result.items() if k != "per_segment"}
    if args.out:
        args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(printable, indent=2, ensure_ascii=False))
    print(f"Scoring elapsed {time.monotonic() - start:.1f} s", file=sys.stderr)


if __name__ == "__main__":
    main()
