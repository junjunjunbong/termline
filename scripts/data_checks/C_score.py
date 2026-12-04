# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#   "stanza==1.11.0", "torch==2.15.0", "numpy==2.5.5", "fuzzywuzzy==0.18.0",
#   "kiwipiepy==0.22.2", "kiwipiepy-model==0.22.1",
# ]
# ///
"""Execute the published term counters on the frozen IDs and the two controls."""
import ast
from functools import lru_cache
from importlib.metadata import distribution, version
import json
from pathlib import Path
import re
import time
import unicodedata

import numpy as np
import stanza
import torch
from fuzzywuzzy import fuzz
from kiwipiepy import Kiwi

from C_audit import ATTRIBUTION, N_SANITY, OUT, korean_rows, seeded, w23_rows, w25_rows, write_json
from C_sources import LOCK, RAW, sha


def checked(path):
    rel = path.relative_to(RAW)
    for s in json.loads(LOCK.read_text()):
        for name, expected in s["files"].items():
            if rel.as_posix() == f'{s["folder"]}/{name}':
                if sha(path) != expected:
                    raise ValueError(f"Unexpected scorer content in {path}")
                return path.read_text()
    raise ValueError(f"Unrecorded scorer {path}")


def defined(tree, names):
    return [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]


def run_nodes(nodes, scope):
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<pinned upstream metric>", "exec"), scope)


def language(lang, processors, **kwargs):
    return stanza.Pipeline(lang, dir=str(RAW / "stanza"),
                           resources_filepath=str(RAW / "stanza-resources/repo/resources_1.11.0.json"),
                           download_method=None, processors=processors, use_gpu=False,
                           verbose=False, **kwargs)


def ratio(hits, total):
    if not total:
        raise ValueError("Empty denominator")
    return dict(hits=hits, denominator=total, rate=hits / total, percent=round(100 * hits / total, 2))


def score_kuest(groups):
    kiwi = Kiwi(num_workers=1)

    def normalize(s):
        return "".join(c for c in s if not c.isspace() and not unicodedata.category(c).startswith("P"))

    def nouns(s):
        return [t.form for t in kiwi.tokenize(s) if t.tag in {"NNG", "NNP", "SL"}]

    def stage(hyp, target):
        if normalize(target) and normalize(target) in normalize(hyp):
            return "surface"
        needle, sequence = nouns(target), nouns(hyp)
        if needle and any(sequence[i:i + len(needle)] == needle for i in range(len(sequence))):
            return "nouns"
        return "miss"

    # Synthetic regression for the otherwise unexercised lemma branch.
    assert stage("가방의 손잡이", "가방 손잡이") == "nouns"
    assert stage("가방의 무게", "가방 손잡이") == "miss"
    result = {}
    for category, rows in groups.items():
        result[category] = {}
        for arm, key in [("ref", "ref"), ("copy", "src")]:
            stages = [stage(r[key], r["terms"][0][1]) for r in rows]
            result[category][arm] = {**ratio(len(rows) - stages.count("miss"), len(rows)),
                                     "surface": stages.count("surface"), "nouns": stages.count("nouns")}
    return result


def morphology_files():
    release = json.loads((RAW / "Kiwi/release.json").read_text())
    archive, = [item for item in release["urls"] if item["packagetype"] == "sdist"]
    package = distribution("kiwipiepy-model")
    return dict(archive_url=archive["url"], archive_sha256_from_registry=archive["digests"]["sha256"],
                license=package.metadata["License"],
                installed_model_sha256={str(p): sha(Path(package.locate_file(p)))
                                        for p in sorted(package.files)
                                        if str(p).startswith("kiwipiepy_model/")
                                        and p.suffix in {".dict", ".mdl", ".morph", ".txt"}})


def score_23(rows):
    path = RAW / "WMT23/scoring.ipynb"
    notebook = json.loads(checked(path))
    names = {"stanza_lemmatize", "find_match", "process_keywords_for_sentence", "compute_success_rate"}
    scope = dict(re=re, json=json, np=np, fuzz=fuzz)
    for cell in notebook["cells"]:
        code = "".join(cell["source"])
        if code.startswith("def ") or "def stanza_lemmatize(" in code:
            run_nodes(defined(ast.parse(code), names), scope)
    assert names <= scope.keys()
    nlp = lru_cache(maxsize=512)(language("en", "tokenize,lemma", lemma_pretagged=True))
    result = {}
    for arm, key in [("ref", "ref"), ("copy", "src")]:
        totals = []
        misses = []
        for r in rows:
            fields = json.dumps([{"en": target} for _, target in r["terms"]], ensure_ascii=False)
            process = scope["process_keywords_for_sentence"]
            n, regex, fuzzy = process(r[key], fields, "en")
            _, lem_regex, lem_fuzzy = process(r[key], fields, "en", lemmatize=True, tokenizer=nlp)
            totals.append([n, regex, fuzzy, lem_regex, lem_fuzzy])
            if lem_regex < n:
                misses.append(r["id"])
        columns = ["kw_count", "regex", "fuzzy90", "lem_regex", "lem_fuzzy90"]
        df = dict(zip(columns, np.array(totals).T))
        rates = scope["compute_success_rate"](df)
        n = int(df["kw_count"].sum())
        result[arm] = {k: ratio(int(df[k].sum()), n) for k in columns[1:]}
        assert all(result[arm][k]["rate"] == rate for k, rate in zip(columns[1:], rates))
        result[arm]["lemma_regex_rows_with_misses"] = misses
    return result


def official_loop(tree, first):
    # Both published drivers have a corpus loop at module level and assert a
    # fixed submission size. Run only the metric block with subset inputs.
    node, = [n for n in ast.walk(tree) if isinstance(n, ast.For) and isinstance(n.target, ast.Tuple)
             and isinstance(n.target.elts[0], ast.Name) and n.target.elts[0].id == first]
    return compile(ast.Module(body=[node], type_ignores=[]), "<pinned WMT25 term loop>", "exec")


def score_25_sentences(rows):
    path = RAW / "WMT25/repo/ranking/metric_track1/evaluate_track1.py"
    tree = ast.parse(checked(path))
    scope = {}
    run_nodes(defined(tree, {"get_lemmatized_dict_lists"}), scope)
    count = official_loop(tree, "lemmatized_src_line")
    nlp = {lang: lru_cache(maxsize=256)(language(lang, processors))
           for lang, processors in [("en", "tokenize,mwt,pos,lemma"), ("ru", "tokenize,pos,lemma")]}

    def lemmas(lang, s):
        return "|||".join(w.lemma for sent in nlp[lang](s).sentences for w in sent.words).lower()

    per_row = []
    for r in rows:
        dicts = [r["terms"]]
        lemma_dicts = scope["get_lemmatized_dict_lists"]("ru", dicts, nlp)
        entry = {"id": r["id"], "attached": len(r["terms"])}
        for arm, key in [("ref", "ref"), ("copy", "src")]:
            inputs = dict(lemmatized_shared_task_src=[lemmas("en", r["src"])],
                          lemmatized_participant_hyp=[lemmas("ru", r[key])],
                          lemmatized_dict_lists=lemma_dicts, shared_task_src=[r["src"]],
                          participant_hyp=[r[key]], dict_lists=dicts, total_terms=0, matched_terms=0)
            exec(count, inputs)
            entry[arm] = inputs["matched_terms"]
            entry["eligible"] = inputs["total_terms"]
        per_row.append(entry)
    answer = {}
    for size, part in [("sanity", per_row[:N_SANITY]), ("demo", per_row)]:
        den = sum(i["eligible"] for i in part)
        answer[size] = {arm: ratio(sum(i[arm] for i in part), den) for arm in ("ref", "copy")}
        answer[size].update(rows=len(part), attached=sum(i["attached"] for i in part),
                            reference_miss_ids=[r["id"] for r in part if r["ref"] < r["eligible"]],
                            source_gate_skip_ids=[r["id"] for r in part if r["eligible"] < r["attached"]])
    return answer


def score_25_documents(groups):
    path = RAW / "WMT25/repo/ranking/metric_track2/evaluate_track2.py"
    tree = ast.parse(checked(path))
    scope = {}
    run_nodes(defined(tree, {"get_term_success_rate"}), scope)
    count = official_loop(tree, "src")
    result = {}
    for name, rows in groups.items():
        if not name.startswith("track2/"):
            continue
        # These records are chapters. Keep the official reference gate and macro average.
        result[name] = {}
        for arm, key in [("ref", "ref"), ("copy", "src")]:
            inputs = dict(scope, srcs=[r["src"].strip() for r in rows],
                          hyps=[r[key].strip() for r in rows], refs=[r["ref"].strip() for r in rows],
                          term_dicts=[dict(r["terms"]) for r in rows], valid_src_terms=0, aggregated_success_rate=0.0)
            exec(count, inputs)
            result[name][arm] = ratio(inputs["aggregated_success_rate"], inputs["valid_src_terms"])
    return result


def main():
    start = time.monotonic()
    torch.set_num_threads(1)
    _, ko = korean_rows()
    _, w23 = w23_rows()
    w25, _ = w25_rows()
    selection = json.loads((OUT / "selection.json").read_text())
    lookup = {r["id"]: r for r in w25["track1/en-ru"]}
    demo = [lookup[i] for i in selection["wmt25_en_ru"]]
    sanity = seeded(w23["zh-en"], N_SANITY)
    results = {"credit": ATTRIBUTION,
               "packages": {p: version(p) for p in ["stanza", "torch", "numpy", "fuzzywuzzy", "kiwipiepy", "kiwipiepy-model"]},
               "kiwi_model": morphology_files(), "KUEST": score_kuest(ko), "WMT23_zh_en": score_23(sanity),
               "WMT23_sanity_ids": [r["id"] for r in sanity], "WMT25_en_ru": score_25_sentences(demo),
               "WMT25_documents": score_25_documents(w25)}
    write_json(OUT / "scores.json", results)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    print(f"Scoring elapsed {time.monotonic() - start:.1f} s")


if __name__ == "__main__":
    main()
