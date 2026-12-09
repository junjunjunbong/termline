# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#   "stanza==1.11.0", "torch==2.15.0", "numpy==2.5.5", "fuzzywuzzy==0.18.0",
#   "kiwipiepy==0.22.2", "kiwipiepy-model==0.22.1", "sacrebleu>=2.4,<3",
# ]
# ///
"""Score CLI translation runs with the pinned WMT25 Track 1 metric code.

Term success uses the official per-sentence matching loop (lemma or surface match of each `proper` term whose
source side occurs in the source) on the rows a run covers; BLEU and chrF2++ use the official helpers. A row the
run did not translate counts as an empty hypothesis. Writes scores.json into each run folder and prints a table.
With --registered it scores only the 200 registered English-Russian rows (the primary measure of Amendment 6)
and writes scores-registered.json instead.

Run: uv run eval/external/wmt25_track1/score.py --pair data/raw/external/wmt25_track1/en-ru [--registered] RUN_DIR...
"""
import argparse
import ast
from functools import lru_cache
from importlib.metadata import version
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/data_checks"))
from C_score import RAW, checked, defined, language, official_loop, run_nodes  # noqa: E402
from sacrebleu.metrics.bleu import BLEU  # noqa: E402
from sacrebleu.metrics.chrf import CHRF  # noqa: E402

PROCESSORS = {"en": "tokenize,mwt,pos,lemma", "de": "tokenize,mwt,pos,lemma", "es": "tokenize,mwt,pos,lemma",
              "ru": "tokenize,pos,lemma"}  # as in evaluate_track1.py: no mwt for Russian
METRIC = RAW / "WMT25/repo/ranking/metric_track1"
SELECTION = ROOT / "data/checks/C/selection.json"


class Scorer:
    def __init__(self, tgt):
        self.tgt = tgt
        tree = ast.parse(checked(METRIC / "evaluate_track1.py"))
        self.scope = {}
        run_nodes(defined(tree, {"get_lemmatized_dict_lists"}), self.scope)
        self.count = official_loop(tree, "lemmatized_src_line")
        self.helpers = {"BLEU": BLEU, "CHRF": CHRF}
        run_nodes(defined(ast.parse(checked(METRIC / "evaluate_track1_utils.py")), {"get_bleu", "get_chrf"}),
                  self.helpers)
        self.nlp = {lang: lru_cache(maxsize=4096)(language(lang, PROCESSORS[lang])) for lang in ("en", tgt)}

    def lemmas(self, lang, s):
        return "|||".join(w.lemma for sent in self.nlp[lang](s).sentences for w in sent.words).lower()

    def terms(self, seg, hyp):
        dicts = [[tuple(t) for t in seg["terms"]]]
        inputs = dict(lemmatized_shared_task_src=[self.lemmas("en", seg["src"])],
                      lemmatized_participant_hyp=[self.lemmas(self.tgt, hyp) if hyp.strip() else ""],
                      lemmatized_dict_lists=self.scope["get_lemmatized_dict_lists"](self.tgt, dicts, self.nlp),
                      shared_task_src=[seg["src"]], participant_hyp=[hyp], dict_lists=dicts,
                      total_terms=0, matched_terms=0)
        exec(self.count, inputs)
        return inputs["matched_terms"], inputs["total_terms"]

    def run(self, folder, segments, keep=None):
        rows = [json.loads(l) for l in (folder / "translations.jsonl").read_text(encoding="utf-8").splitlines()]
        if keep is not None:
            rows = [r for r in rows if r["id"] in keep]
            if len(rows) != len(keep):
                raise ValueError(f"{folder}: covers {len(rows)} of the {len(keep)} registered rows")
        per_row, hyps, refs = [], [], []
        for r in rows:
            seg, hyp = segments[r["id"]], r["hyp"] or ""
            matched, eligible = self.terms(seg, hyp)
            per_row.append(dict(id=r["id"], translated=r["hyp"] is not None, matched=matched, eligible=eligible))
            hyps.append(hyp)
            refs.append(seg["ref"])
        matched, eligible = sum(p["matched"] for p in per_row), sum(p["eligible"] for p in per_row)
        bleu = self.helpers["get_bleu"](hyps, refs, max_ngram_order=4, verbose=False, tokenize="13a").score
        chrf = self.helpers["get_chrf"](hyps, refs, char_order=6, word_order=2, verbose=False).score
        # Calls, tool calls, time and usage always describe the whole run, which also covered unregistered rows.
        calls = json.loads((folder / "calls.json").read_text())
        usage = {}
        for c in calls:
            for k, v in (c.get("usage") or {}).items():
                if isinstance(v, (int, float)):
                    usage[k] = usage.get(k, 0) + v
        return dict(rows=len(rows), translated=sum(p["translated"] for p in per_row),
                    term_success=dict(matched=matched, eligible=eligible, percent=round(100 * matched / eligible, 2)),
                    bleu4=round(bleu, 2), chrf2pp=round(chrf, 2), calls=len(calls),
                    tool_calls=sum(len(c.get("tools") or []) for c in calls),
                    seconds=round(sum(c.get("seconds") or 0 for c in calls), 1), usage=usage,
                    packages={p: version(p) for p in ("stanza", "sacrebleu")}, per_row=per_row)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pair", type=Path, required=True)
    p.add_argument("--registered", action="store_true", help="score only the 200 registered English-Russian rows")
    p.add_argument("runs", type=Path, nargs="+")
    args = p.parse_args(argv)
    keep = set(json.loads(SELECTION.read_text())["wmt25_en_ru"]) if args.registered else None
    name = "scores-registered.json" if args.registered else "scores.json"
    glossary = json.loads((args.pair / "glossary.json").read_text(encoding="utf-8"))
    segments = {s["id"]: s for s in map(json.loads, (args.pair / "segments.jsonl").read_text(encoding="utf-8")
                                       .splitlines())}
    scorer = Scorer(glossary["tgt"])
    print("| run | translated | term success | chrF2++ | BLEU | calls | tool calls | seconds |")
    print("|---|---|---|---|---|---|---|---|")
    for folder in args.runs:
        s = scorer.run(folder, segments, keep)
        (folder / name).write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
        t = s["term_success"]
        print(f"| {folder} | {s['translated']}/{s['rows']} | {t['percent']}% ({t['matched']}/{t['eligible']}) | "
              f"{s['chrf2pp']} | {s['bleu4']} | {s['calls']} | {s['tool_calls']} | {s['seconds']} |", flush=True)


if __name__ == "__main__":
    main()
