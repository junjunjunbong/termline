"""Exploratory spelling-finder measurement for Amendment 5. Run with --fixture to rehearse."""

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import subprocess
from collections import Counter, defaultdict
from dataclasses import asdict
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from eval import predict as registered
from eval import run
from eval.baselines import BLIND, SKIP
from eval.predict import CHANGE, FULL, OBSERVED, ROOT, VOCAB, corpus_paths, grouped, snapshot
from eval.score import Decisions, coordinate, labels, micro, project_inputs, score
from scripts.data_checks.D_terms import combined
from termline.gaps import gaps, patterns
from termline.graph import uid
from termline.project import csv_text
from termline.similarity import normalize

COHORTS = ("no mention", "review")
ACTIONS = ("rename", "review", "keep or unrelated", "no mention")
CLASSES = ("known missing local spelling", "another concept term", "neither")
NOTE = "Exploratory post-hoc simulation of old-spelling approvals on recovered no-mention rows."
CONCEPT = "role"  # from_concept of master=control plane in the registered changes table
FIXTURES = run.EVAL / "fixtures"
POSTHOC = run.EVAL / "posthoc"
ARCHIVE = run.EVAL / "results/registered/predictions.jsonl.gz"


def line_action(decisions, point):
    actions = decisions.lines[point]
    for action in ("rename", "review"):
        if action in actions:
            return action
    return "keep or unrelated" if actions & {"keep", "unrelated"} else "no mention"


def search(repo, targets, languages, cache):
    """Only revision, document and language selection cross the finder boundary."""
    passages, timings = [], []
    for rev, langs in sorted(languages.items()):
        paths = corpus_paths(targets[rev])
        start = perf_counter()
        with snapshot(repo, rev, paths, cache, VOCAB, fresh=True) as project:
            built = perf_counter()
            searches = {}
            for lang in sorted(langs):
                begin = perf_counter()
                result = gaps(project / "termline.rl", change_id=CHANGE, lang=lang, limit=None)
                searches[lang] = perf_counter() - begin
                for group in result["groups"]:
                    if (group["concept_id"], group["lang"]) != (CONCEPT, lang):
                        raise ValueError("Finder returned a different concept or language.")
                    for passage in group["passages"]:
                        passages.append(dict(rev=rev, lang=lang, **passage))
        timings.append(dict(rev=rev, paths=paths, build_seconds=built - start, search_seconds=searches))
    return passages, timings


def concept_terms(folder):
    with (folder / "terms.csv").open(encoding="utf8", newline="") as f:
        return [r for r in csv.DictReader(f) if r["concept_id"] == CONCEPT]


def missing_local_forms(team, observed):
    known = {(r["lang"], normalize(r["text"])) for r in team}
    return [r for r in observed if (r["lang"], normalize(r["text"])) not in known]


def classify(text, lang, missing, all_terms):
    def matches(terms):
        return sorted({r["text"] for r in terms if patterns(r["text"], r["lang"], True)[0].search(text)})

    forms = matches(r for r in missing if r["lang"] == lang)
    if forms:
        return CLASSES[0], forms
    forms = matches(all_terms)
    return (CLASSES[1] if forms else CLASSES[2]), forms


def match_passages(passages, points, team, observed):
    by_document = defaultdict(list)
    for point in points:
        by_document[point.eval_rev, point.eval_path].append(point)
    missing = missing_local_forms(team, observed)
    hits, leads = defaultdict(list), []
    seen = set()
    for p in passages:
        identity = (p["rev"], p["id"])
        if identity in seen:
            continue
        seen.add(identity)
        start = p["line"]
        end = start + len(p["text"].splitlines()) - 1
        passage = dict(p, end_line=end)
        matched = [pt for pt in by_document[p["rev"], p["path"]] if start <= pt.eval_line <= end]
        if matched:
            for point in dict.fromkeys(matched):
                hits[point].append(passage)
        else:
            category, terms = classify(p["text"], p["lang"], missing, team + observed)
            leads.append(dict(passage, category=category, matched_terms=terms))
    return hits, leads


def before_lines(wanted, digests, fixture):
    if fixture:
        return {p: (FIXTURES / p.eval_path).read_text(encoding="utf8").splitlines()[p.eval_line - 1]
                for p in wanted}
    run.require_release()
    result = {}
    for key, text_column in (("ko", "before_line"), ("local", "x")):
        name, columns = run.KEYS[key]
        path = Path("data/checks") / name
        rows = run.projected_rows((ROOT / path).read_bytes(), path, columns + " " + text_column,
                                  digests[str(path)])
        for row in rows:
            if key == "ko" and (row["use"], row["family"]) != ("score", "master"):
                continue
            if key == "local" and row["use"] != "published":
                continue
            point = coordinate(row, row.get("lang", "ko"))
            if point in wanted and result.setdefault(point, row[text_column]) != row[text_column]:
                raise ValueError("A recovered coordinate has conflicting before-lines.")
    if result.keys() != wanted:
        raise ValueError("A recovered coordinate lacks its frozen before-line.")
    return result


def account(members, hits, before, team):
    known = {(t["lang"], normalize(t["text"])) for t in team}
    decisions, rows = {}, []
    for number, point in members:
        found = hits.get(point, [])
        evidence = {p["id"]: p["text"].splitlines()[point.eval_line - p["line"]] for p in found}
        row = dict(row=number, **asdict(point), passages=sorted(evidence), spellings=[])
        rows.append(row)
        if not found:
            continue
        old_forms = (re.compile(r"마스터|\bmaster\b", re.ASCII | re.I) if point.lang == "ko"
                     else combined(point.lang))
        for match in old_forms.finditer(before[point]):
            word = match[0]
            key = point.lang, normalize(word)
            if key in known:
                continue
            matcher = patterns(word, point.lang)[0]
            cited = [pid for pid, line in evidence.items() if any(m[0] == word for m in matcher.finditer(line))]
            if not cited:
                continue
            d = decisions.setdefault(key, dict(lang=point.lang, spelling=word, rows=[], passage_ids=set()))
            d["passage_ids"].update(cited)
            if number not in d["rows"]:
                d["rows"].append(number)
                row["spellings"].append(d["spelling"])
    recovered = [r for r in rows if r["passages"]]
    return dict(total=len(rows), recovered=len(recovered), rows=rows,
                without_spelling=[r["row"] for r in recovered if not r["spellings"]],
                decisions=[dict(d, passage_ids=sorted(d["passage_ids"])) for _, d in sorted(decisions.items())])


def add_approvals(folder, decisions, team):
    preferred = {r["lang"]: r["text"] for r in team if r["status"] == "preferred"}
    terms, proposals = [], []
    for d in decisions:
        lang, word = d["lang"], d["spelling"]
        kind = "old-spelling"
        term_id = uid("t", CONCEPT, lang, normalize(word))
        terms.append(dict(concept_id=CONCEPT, lang=lang, text=word, status="deprecated",
                          note="Simulated approval under Amendment 5.", source_id=""))
        proposals.append(dict(id=uid("spelling", CONCEPT, lang, kind, normalize(word)), text=word,
                              lang=lang, concept_id=CONCEPT, term_id=term_id, spelling_kind=kind,
                              status="approved", decision="approve-spelling", decided_by="Simulation",
                              evidence_ids=json.dumps(d["passage_ids"]),
                              change_targets=json.dumps({CHANGE: preferred.get(lang, "")}, ensure_ascii=False)))
    if terms:
        with (folder / "terms.csv").open("a", encoding="utf8", newline="") as f:
            csv.DictWriter(f, terms[0].keys(), lineterminator="\n").writerows(terms)
        (folder / "proposals.csv").write_text(csv_text("proposals", proposals), encoding="utf8")


def predict_after(inputs, repo, scratch, output, decisions, team):
    vocab = output / "vocab"
    shutil.copytree(VOCAB, vocab)
    add_approvals(vocab, decisions, team)
    # Carry the published additions into the registered compiler's view. It
    # omits the shared Spanish 'master' and predates local spelling approvals.
    compiled = registered.product_vocab(VOCAB, scratch)
    if compiled == VOCAB:
        compiled = vocab
    elif decisions:
        with (vocab / "terms.csv").open("rb") as source, (compiled / "terms.csv").open("ab") as dest:
            source.seek((VOCAB / "terms.csv").stat().st_size)
            shutil.copyfileobj(source, dest)
        shutil.copyfile(vocab / "proposals.csv", compiled / "proposals.csv")
    raw = output / "predictions.jsonl.gz"
    # Scope the extra vocabulary to this invocation. The registered harness
    # otherwise accepts only its two named analyses.
    with patch.dict(registered.ANALYSES, {"approved spellings": (vocab, NOTE)}), \
         patch.object(registered, "product_vocab", return_value=compiled):
        registered.write_raw(raw, registered.predict(inputs, repo, scratch / "after", vocab))
    return run.read_raw(raw)


def english_predictions(points, batches):
    by_rev = {b["rev"]: b for b in batches}
    documents = []
    for rev, path in sorted({(p.eval_rev, p.eval_path) for p in points}):
        batch = by_rev[rev]
        methods = {method: {kind: [r for r in records if r["path"] == path]
                            for kind, records in batch["methods"][method].items()}
                   for method in (FULL, BLIND, SKIP)}
        documents.append(dict(rev=rev, path=path, present=path in batch["present"], methods=methods))
    return documents


def compare_english(points, registered_batches, after_batches):
    original, after = [english_predictions(points, batches) for batches in (registered_batches, after_batches)]
    def encoded(docs):
        return json.dumps(docs, ensure_ascii=False, sort_keys=True).encode("utf8")
    a, b = encoded(original), encoded(after)
    differences = []
    for old, new in zip(original, after):
        if old["present"] != new["present"]:
            differences.append(dict(rev=old["rev"], path=old["path"], field="present",
                                    registered=old["present"], after=new["present"]))
        for method, fields in old["methods"].items():
            for kind in sorted(fields.keys() | new["methods"][method].keys()):
                left, right = fields.get(kind), new["methods"][method].get(kind)
                if left == right:
                    continue
                # Keep order differences and show the first differing record, including its fields.
                left_rows, right_rows = left or [], right or []
                i = next((i for i, (x, y) in enumerate(zip(left_rows, right_rows)) if x != y),
                         min(len(left_rows), len(right_rows)))
                x = left_rows[i] if i < len(left_rows) else {}
                y = right_rows[i] if i < len(right_rows) else {}
                keys = sorted(k for k in x.keys() | y.keys() if x.get(k) != y.get(k) or (k in x) != (k in y))
                differences.append(dict(rev=old["rev"], path=old["path"], method=method, field=kind,
                                        registered_count=len(left_rows), after_count=len(right_rows),
                                        first_index=i, changed_fields=keys,
                                        registered={k: x[k] for k in keys if k in x},
                                        after={k: y[k] for k in keys if k in y}))
    return dict(byte_identical=a == b, documents=len(original), differences=differences,
                registered_sha256=hashlib.sha256(a).hexdigest(), after_sha256=hashlib.sha256(b).hexdigest())


def measure(tables, repo, scratch, output, baseline, digests, *, fixture):
    inputs = project_inputs(tables)
    all_labels = labels(tables)
    translation = [r for r in all_labels if r.task == "translation"]
    points = [r.point for r in translation]
    original = Decisions(baseline, FULL)
    groups, languages = defaultdict(list), defaultdict(set)
    for n, point in enumerate(points, 1):
        action = line_action(original, point)
        if action in COHORTS:
            groups[action].append((n, point))
            languages[point.eval_rev].add(point.lang)
    registered_micro = original.recall(translation)["micro"]
    observed_counts = (registered_micro["hits"], len(points), len(groups["no mention"]), len(groups["review"]))
    if not fixture and observed_counts != (69, 202, 34, 98):
        raise ValueError("The archived predictions disagree with the registered groups.")
    passages, timings = search(repo, grouped(inputs), languages, scratch / "search")
    team, observed = concept_terms(VOCAB), concept_terms(OBSERVED)
    hits, leads = match_passages(passages, points, team, observed)
    wanted = {point for group in groups.values() for _, point in group if point in hits}
    before = before_lines(wanted, digests, fixture)
    cohorts = {c: account(groups[c], hits, before, team) for c in COHORTS}
    scopes = {c: {(p.eval_rev, p.lang) for _, p in groups[c]} for c in COHORTS}
    for lead in leads:
        lead["search_groups"] = [c for c in COHORTS if (lead["rev"], lead["lang"]) in scopes[c]]
    for c in COHORTS:
        counts = Counter(p["category"] for p in leads if c in p["search_groups"])
        cohorts[c]["lead_counts"] = {k: counts[k] for k in CLASSES}

    after = predict_after(inputs, repo, scratch, output, cohorts["no mention"]["decisions"], team)
    scores = score(tables, after, include_ablation=False)
    if not fixture:
        run.check_denominators(scores)
    new = Decisions(after, FULL)
    for c in COHORTS:
        counts = dict.fromkeys(ACTIONS, 0)
        for row, (_, point) in zip(cohorts[c]["rows"], groups[c]):
            row["after"] = line_action(new, point)
            counts[row["after"]] += 1
        cohorts[c]["after"] = counts
    english = compare_english([r.point for r in all_labels if r.task in {"rename", "retain"}], baseline, after)
    counts = Counter(p["category"] for p in leads)
    matched = {(p["rev"], p["id"]): p for found in hits.values() for p in found}
    return dict(exploratory=True, fixture=fixture,
                registered_micro=registered_micro, after_micro=scores["test1"]["methods"][FULL]["micro"],
                cohorts=cohorts, matched_passages=list(matched.values()),
                lead_counts={c: counts[c] for c in CLASSES}, leads=leads, test2=english,
                seconds=dict(build=sum(t["build_seconds"] for t in timings),
                             finder=sum(sum(t["search_seconds"].values()) for t in timings)),
                revisions=timings, keys_sha256=digests, after_scores=scores)


def markdown(report):
    fixture = report["fixture"]
    detail = "fixture.json" if fixture else "gap_misses.json"
    lines = ["# Spelling finder on synthetic fixtures" if fixture else "# Would the spelling finder catch the missed translations?",
             "", "Exploratory, post hoc. Recovery means the finder showed the translated passage containing the key line.",
             "", "| Registered action | Rows | Recovered | Distinct spelling decisions | Recovered without a new spelling |",
             "|---|---:|---:|---:|---:|"]
    for c, g in report["cohorts"].items():
        lines.append(f"| {c.capitalize()} | {g['total']} | {g['recovered']} | {len(g['decisions'])} | {len(g['without_spelling'])} |")
    lines += ["", "## Simulated human decisions", "",
              "The frozen before-line stands in for a person reading the passage. Row numbers follow Test 1 key order. "
              "Only approvals from the no-mention group enter the vocabulary copy.", "",
              "| Registered action | Language | Old spelling | Rows covered | Test 1 row numbers |",
              "|---|---|---|---:|---|"]
    for c, g in report["cohorts"].items():
        if not g["decisions"]:
            lines.append(f"| {c.capitalize()} | — | — | 0 | — |")
        for d in g["decisions"]:
            numbers = ", ".join(map(str, d["rows"]))
            lines.append(f"| {c.capitalize()} | {d['lang']} | {d['spelling']} | {len(d['rows'])} | {numbers} |")
    lines += ["", "## Leads outside the key", "",
              "A shared revision and language contributes to both groups. The last column counts each passage once.",
              "", "| Translated passage contains | No-mention searches | Review searches | Both groups combined |",
              "|---|---:|---:|---:|"]
    for kind, count in report["lead_counts"].items():
        counts = [str(report["cohorts"][c]["lead_counts"][kind]) for c in COHORTS]
        lines.append("| " + " | ".join([kind.capitalize(), *counts, str(count)]) + " |")
    if report["leads"]:
        lines += ["", "<details><summary>Read every passage outside the key</summary>", ""]
        for p in report["leads"]:
            lines += [f"<p><code>{escape(p['rev'])} {escape(p['path'])} "
                      f"(lines {p['line']}-{p['end_line']})</code> · {p['category']}</p>",
                      "<p>Translation</p><pre>" + escape(p["text"]) + "</pre>",
                      "<p>English source</p><pre>" + escape(p["source_text"]) + "</pre>", ""]
        lines.append("</details>")
    if not fixture:
        lines += ["", f"[Inspect the passage matches, matched terms, and coordinates for each Test 1 row in the two groups]({detail})."]
    lines += ["", "## After approval", "",
              "| Registered action | Rename | Review | Keep or unrelated | No mention |", "|---|---:|---:|---:|---:|"]
    for c, g in report["cohorts"].items():
        lines.append("| " + " | ".join([c.capitalize(), *(str(g["after"][a]) for a in ACTIONS)]) + " |")
    lines += ["", "| Test 1 micro recall | Hits / rows |", "|---|---:|",
              f"| {'Fixture baseline' if fixture else 'Registered'} | {micro({'micro': report['registered_micro']})} |",
              f"| After simulated approval | {micro({'micro': report['after_micro']})} |"]
    if not fixture:
        lines += ["", "The [earlier sensitivity analysis](../results/scores.md) scored 75/202 with the whole observed vocabulary. "
                  "Here the current product uses only additions traced to recovered no-mention rows. "
                  "The product has also changed since registration."]
    english = report["test2"]
    if english["byte_identical"]:
        lines += ["", f"Test 2 predictions were byte-identical across {english['documents']} English documents at their contributor parents."]
    else:
        changes = sorted({d["field"] + (" (" + ", ".join(d["changed_fields"]) + ")" if d.get("changed_fields") else "")
                          for d in english["differences"]})
        lines += ["", "Test 2 predictions differed in " + ", ".join(changes) + ". "
                  f"The [comparison]({detail}) gives the revision, document and values at the first difference in each field."]
    sec = report["seconds"]
    lines += ["", f"Code revision `{report['code_revision']}`. Fresh stores took {sec['build']:.3f} s in total. "
              f"Finder calls took {sec['finder']:.3f} s.", ""]
    return "\n".join(lines)


def execute(scratch, output, *, fixture):
    if not fixture:
        run.require_release()
    revision = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip()
    if fixture:
        tables, digests = run.fixture_tables(), {}
        sample = dict(eval_rev="fixture", eval_path="content/es/docs/aligned.md", lang="es", use="published")
        tables["local"].extend(dict(sample, eval_line=str(n)) for n in (1, 2, 10))
        tables["local"].append(dict(sample, eval_path="content/fr/docs/aligned.md", lang="fr", eval_line="1"))
        repo = FIXTURES
        baseline = list(registered.predict(project_inputs(tables), repo, scratch / "baseline"))
    else:
        tables, digests = run.frozen_tables()
        repo = registered.HISTORY
        baseline = run.read_raw(ARCHIVE)
    report = measure(tables, repo, scratch, output, baseline, digests, fixture=fixture)
    report["code_revision"] = revision
    stem = output.parent / ("fixture" if fixture else "gap_misses")
    run.write_json(stem.with_suffix(".json"), report)
    stem.with_suffix(".md").write_text(markdown(report), encoding="utf8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", action="store_true", help="Use only the synthetic documents and print their report.")
    fixture = parser.parse_args(argv).fixture
    if not fixture:
        run.require_release()
        changed = subprocess.check_output(["git", "-C", ROOT, "status", "--porcelain", "--",
                                           "eval/PROTOCOL.md", "eval/posthoc/gap_misses.py",
                                           "eval/tests/test_gap_misses.py", "eval/*.py", "scripts/data_checks/D_terms.py",
                                           "eval/k8s_history", "termline", "uv.lock", "pyproject.toml"])
        if changed:
            raise SystemExit("Commit the method before running the scored measurement.")
        output = POSTHOC / "gap_misses"
        if any(output.with_suffix(s).exists() for s in (".md", ".json")) or output.exists():
            raise SystemExit("A spelling-finder run already exists. Preserve its outputs.")
        output.mkdir()  # Reserve the attempt before opening keys. Preserve a partial run on failure.
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="gap-misses-", dir=cache) as tmp, patch.dict(os.environ, GIT_NO_LAZY_FETCH="1"):
        scratch = Path(tmp)
        if fixture:
            output = scratch / "fixture-output"
            output.mkdir()
        report = execute(scratch, output, fixture=fixture)
        if fixture:
            print(markdown(report))
            return report
        print("Wrote eval/posthoc/gap_misses.md and eval/posthoc/gap_misses.json.")


if __name__ == "__main__":
    main()
