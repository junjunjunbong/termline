"""Rehearse or score MDN Amendment 4. Object listing needs no answer key."""

import argparse
import json
import platform
import shutil
import sqlite3
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version

from eval.predict import FULL, ROOT, write_raw
from eval.run import write_json
from termline.graph import uid
from termline.project import Project, csv_text
from termline.similarity import normalize

from . import CHANGE
from .predict import CACHE, HERE, PACK, REPOS, page_bytes, print_objects, predict, read_manifest
from .run import (KEY_DIR, METHOD_PATHS, digest, freeze_map, git, input_hashes, load_tables,
                  registered_scores, scored_output)
from .score import METHODS, PageDecisions, labels

FIXTURE = HERE / "fixtures/translations"
ACTIONS = ("rename", "review", "keep", "no mention")


def action(actions):
    return next((a for a in ACTIONS[:2] if a in actions), "keep" if actions else "no mention")


def measure(plans, rows):
    methods = {}
    for method in METHODS:
        decisions = PageDecisions(plans, method)
        outcomes = [action(decisions.lines[r.point]) for r in rows]
        counts = Counter(outcomes)
        methods[method] = dict(**decisions.recall(rows), actions=dict(counts), rows=outcomes,
                               visible=counts["rename"] + counts["review"])
    return methods


def registered_methods(report):
    methods = {}
    for method, original in report["test1"]["methods"].items():
        counts = Counter()
        for combination, n in original["actions"].items():
            actions = set(combination.split(" + ")) - {"no_mention"}
            counts[action(actions)] += n
        methods[method] = dict(original, actions=dict(counts), visible=counts["rename"] + counts["review"])
    return methods


def inspect_finder(plans, rows, actions, before, team):
    """Simulate reading only the independently returned passages and proposed words."""
    known = {(t["concept_id"], t["lang"], normalize(t["text"])) for t in team}
    approvals, details = {}, []
    for number, (label, verdict) in enumerate(zip(rows, actions, strict=True), 1):
        page, line = label.point.page, label.point.line
        matches, accepted = [], []
        for group in plans[page]["finder"]["groups"]:
            if group["lang"] != page.lang:
                raise ValueError("Finder returned evidence for a different language.")
            for p in group["passages"]:
                lines = p["text"].splitlines()
                offset = line - p["line"]
                if p["path"] != page.path or not 0 <= offset < len(lines) or verdict == "rename":
                    continue
                matches.append(p["id"])
                if lines[offset] != before(page, line):
                    raise ValueError("Finder evidence disagrees with the frozen before-line.")
                for candidate in p["spellings"]:
                    word = candidate["spelling"]
                    key = group["concept_id"], page.lang, normalize(word)
                    if (candidate["line"] != line or word != label.form or word not in lines[offset]
                            or key in known or verdict != "no mention"):
                        continue
                    entry = approvals.setdefault(key, dict(concept_id=key[0], lang=page.lang, spelling=word,
                                                           passages=set(), rows=set()))
                    entry["passages"].add(p["id"])
                    entry["rows"].add(number)
                    accepted.append(word)
        details.append(dict(row=number, **asdict(page), line=line, pairing=verdict,
                            passages=sorted(set(matches)), approved=sorted(set(accepted))))
    return details, [dict(a, rows=sorted(a["rows"]), passages=sorted(a["passages"]))
                     for a in approvals.values()]


def choices(plans, team):
    """Pool only evidence at the same two revisions. Abstain on ambiguity."""
    candidates = defaultdict(set)
    known = {(t["concept_id"], t["lang"], normalize(t["text"])) for t in team}
    for page, batch in plans.items():
        for s in batch["finder"]["suggestions"]:
            if (s["concept_id"], page.lang, normalize(s["spelling"])) not in known:
                candidates[page.rev, page.en_rev, page.lang].add(s["spelling"])
    selected = {}
    for page in plans:
        words = candidates[page.rev, page.en_rev, page.lang]
        if len(words) == 1:
            selected[page], = words
    return selected


def approved_vocab(approvals, standards, team, cid):
    """Prepare a private compiler input. Baselines always use the original team terms."""
    def prepare(project, page, stage):
        standard = standards.get(page)
        local = [a for a in approvals if a["lang"] == page.lang]
        if not (local or standard):
            return
        folder = stage / "approved-vocab"
        shutil.copytree(project.vocab, folder)
        project.vocab = folder
        terms = project.read("terms")
        proposals = project.read("proposals")
        if standard:
            # The registered compiler drops a shared English form only while there is no standard.
            terms = [r for r in terms if (r["concept_id"], r["lang"]) != (cid, page.lang)]
            terms.extend(r for r in team if (r["concept_id"], r["lang"]) == (cid, page.lang))
            terms.append(dict(concept_id=cid, lang=page.lang, text=standard, status="preferred",
                              note="Simulated successor approval.", source_id=""))
        preferred = next((t["text"] for t in terms if (t["concept_id"], t["lang"], t["status"])
                          == (cid, page.lang, "preferred")), "")
        for a in local:
            word, lang = a["spelling"], a["lang"]
            terms.append(dict(concept_id=cid, lang=lang, text=word, status="deprecated",
                              note="Simulated old spelling approval.", source_id=""))
            proposals.append(dict(id=uid("spelling", cid, lang, "old-spelling", normalize(word)), text=word,
                                  lang=lang, concept_id=cid, term_id=uid("t", cid, lang, normalize(word)),
                                  status="approved", decision="approve-spelling", decided_by="Simulation",
                                  spelling_kind="old-spelling", evidence_ids=json.dumps(a["passages"]),
                                  change_targets=json.dumps({CHANGE: preferred}, ensure_ascii=False)))
        for name, values in (("terms", terms), ("proposals", proposals)):
            (folder / f"{name}.csv").write_text(csv_text(name, values), encoding="utf8")
    return prepare


def markdown(report):
    stages = report["stages"]
    lines = ["Exploratory after-the-fact comparison under MDN Amendment 4.", "",
             "## Translation rename recall", "",
             "| Method | Registered | With pairing | Simulated old spelling approvals | "
             "Separate simulation with successor approvals |", "|---|---:|---:|---:|---:|"]
    for method in METHODS:
        cells = [f'{s[method]["micro"]["hits"]}/{s[method]["micro"]["rows"]}' for s in stages.values()]
        lines.append("| " + " | ".join([method, *cells]) + " |")
    lines.extend(["", "## Actions on the published translation lines", "",
                  "| Method | Stage | Rename | Review | Keep | No mention | Visible (rename or review) |",
                  "|---|---|---:|---:|---:|---:|---:|"])
    for method in METHODS:
        for stage, result in stages.items():
            m = result[method]
            cells = [str(m["actions"].get(a, 0)) for a in ACTIONS]
            lines.append("| " + " | ".join([method, stage, *cells, str(m["visible"])]) + " |")
    rows = report["rows"]
    pairing = report["pairing"]
    lines += ["", f'Of {pairing["translations"]} translated pages, {pairing["missing_by_path"]} '
              f'lacked a same-path English page. Redirects recovered {pairing["recovered"]}.']
    lines.extend(["", "## What the spelling finder showed", "",
                  f'The finder showed {sum(bool(r["passages"]) for r in rows)} of '
                  f'{sum(r["pairing"] != "rename" for r in rows)} lines missed with pairing. '
                  f'Distinct old spellings approved in the simulation: {len(report["old_approvals"])}.', "",
                  "A successor match means exact agreement with the later spelling. "
                  "The separate approval simulation accepts a unique suggestion before that comparison.", "",
                  "Each cell shows the actions with pairing → after the old spelling "
                  "approvals → after both approvals.", "",
                  "| Row | Language | Path and line | Finder showed passage | Successor match | "
                  + " | ".join(METHODS) + " |",
                  "|---:|---|---|---|---|" + "---|" * len(METHODS)])
    for i, r in enumerate(rows):
        cells = [str(r["row"]), r["lang"], f'`{r["path"]}` line {r["line"]}',
                 "yes" if r["passages"] else "no", r["successor_match"]]
        for method in METHODS:
            cells.append(" → ".join(stages[name][method]["rows"][i] for name in
                                    ("With pairing", "Old spelling approvals", "Successor approvals")))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def run(fixture=False):
    if fixture:
        repos, base, out = FIXTURE, FIXTURE, CACHE / "translations-fixture"
        tables, hashes = load_tables(base / "key")
    else:
        out = scored_output("translations")
        repos, base = REPOS, HERE
        tables, hashes = load_tables(ROOT / KEY_DIR, freeze_map(HERE / "freeze.json"))
    manifest, vocab = base / "revisions.csv", base / "vocab"
    inputs = input_hashes(manifest, vocab, hashes)
    original = None if fixture else registered_methods(registered_scores(inputs))
    pages = [p for p in read_manifest(manifest, fixture=fixture) if p.kind == "translation"]
    rows = labels(tables)["translation"]
    if not rows or not {r.point.page for r in rows} <= set(pages):
        raise ValueError("A scored translation is missing from the revision manifest.")
    vocabulary = Project(PACK)
    vocabulary.vocab = vocab
    team = vocabulary.read("terms")
    change, = (r for r in vocabulary.read("changes") if r["id"] == CHANGE)
    out.mkdir(parents=True, exist_ok=fixture)
    meta = dict(mode="fixture" if fixture else "exploratory", amendment=4, code_revision=git("rev-parse", "HEAD"),
                uncommitted_method=bool(git("status", "--porcelain", "--", *METHOD_PATHS)),
                started=datetime.now(timezone.utc).isoformat(), predictions_sha256={}, timings={},
                versions=dict(python=platform.python_version(), termline=version("termline"),
                              sqlite=sqlite3.sqlite_version, git=git("--version")), **inputs)
    write_json(out / "run.json", meta)

    def stage(name, **kwargs):
        timings = []
        batches = list(predict(pages, repos, vocab, CACHE, fixture=fixture, analysis=name, timings=timings, **kwargs))
        meta["timings"][name] = timings
        raw = out / f"predictions-{name}.jsonl.gz"
        write_raw(raw, batches)
        meta["predictions_sha256"][raw.name] = digest(raw.read_bytes())
        return dict(zip(pages, batches, strict=True))

    if fixture:
        original = measure(stage("same-path"), rows)
    if any(m["micro"]["rows"] != len(rows) for m in original.values()):
        raise ValueError("Registered and amended translation denominators differ.")
    paired = stage("pairing", follow_moves=True, discover=True)
    stages = {"Registered": original, "With pairing": measure(paired, rows)}

    def before(page, line):
        data = page_bytes(repos / "translated-content", page.rev, page.path, fixture=fixture)
        return data.decode("utf8").splitlines()[line - 1]

    details, approvals = inspect_finder(paired, rows, stages["With pairing"][FULL]["rows"], before, team)
    suggestions = choices(paired, team)
    retired = {(a["lang"], normalize(a["spelling"])) for a in approvals}
    standards = {page: word for page, word in suggestions.items() if (page.lang, normalize(word)) not in retired}
    for name, slug, decisions in [("Old spelling approvals", "old", {}),
                                  ("Successor approvals", "successor", standards)]:
        prepare = approved_vocab(approvals, decisions, team, change["from_concept"])
        stages[name] = measure(stage(slug, follow_moves=True, prepare_vocab=prepare), rows)
    published = [r for r in tables["local"] if r["use"] == "published"]
    for d, label, r in zip(details, rows, published, strict=True):
        suggestion = suggestions.get(label.point.page)
        d["successor_approved_in_simulation"] = label.point.page in standards
        d["successor_match"] = ("no suggestion" if suggestion is None else
                                "yes" if suggestion == r["new_form"] else "no")
    moved = sum(b["english_path"] != p.english_path for p, b in paired.items())
    absent = sum(b["english_path"] in b["missing"] for b in paired.values())
    report = dict(stages=stages, rows=details, old_approvals=approvals,
                  pairing=dict(translations=len(pages), missing_by_path=moved + absent, recovered=moved))
    write_json(out / "scores.json", report)
    (out / "scores.md").write_text(markdown(report), encoding="utf8")
    meta["finished"] = datetime.now(timezone.utc).isoformat()
    write_json(out / "run.json", meta)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", action="store_true", help="Use only the synthetic translation fixture.")
    parser.add_argument("--list-objects", action="store_true", help="List repository and revision:path before scoring.")
    args = parser.parse_args()
    if args.list_objects:
        base = FIXTURE if args.fixture else HERE
        print_objects(base / "revisions.csv", FIXTURE if args.fixture else REPOS, fixture=args.fixture)
    else:
        out = run(args.fixture)
        print(f"Wrote {(out / 'scores.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
