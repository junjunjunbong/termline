"""Shared glossary grouping and termline store building for the external benchmarks."""
from collections import Counter, defaultdict
import csv
from pathlib import Path

from termline.similarity import normalize

TERMLINE_TOML = 'store = "termline.rl"\nvocab = "vocab"\n'


def group(pairs):
    """Group (source term, target form) pairs by source term; the most frequent target form is preferred.

    Ties keep the order of first appearance. Forms termline treats as one term (case variants) are merged.
    """
    targets, spelling, order = defaultdict(Counter), {}, {}
    for src, tgt in pairs:
        key = src.strip().lower()
        spelling.setdefault(key, src.strip())
        targets[key][tgt.strip()] += 1
        order.setdefault((key, tgt.strip()), len(order))
    entries = []
    for i, key in enumerate(sorted(targets), 1):
        ranked, seen = [], set()
        for form, _ in sorted(targets[key].items(), key=lambda kv: (-kv[1], order[(key, kv[0])])):
            if normalize(form) not in seen:
                seen.add(normalize(form))
                ranked.append(form)
        entries.append(dict(id=f"t{i:04d}", source=spelling[key], preferred=ranked[0], allowed=ranked[1:]))
    return entries


def write_csv(path, header, rows):
    with Path(path).open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f)
        out.writerow(header.split(","))
        out.writerows(rows)


def termline_project(folder, entries, src, tgt, source):
    """Write a termline project holding the glossary and build its store. source = (id, url, rev, license)."""
    folder = Path(folder)
    vocab = folder / "vocab"
    vocab.mkdir(parents=True, exist_ok=True)
    (folder / "termline.toml").write_text(TERMLINE_TOML, encoding="utf-8")
    write_csv(vocab / "concepts.csv", "id,name,definition,status", [(e["id"], e["source"], "", "active") for e in entries])
    terms = []
    for e in entries:
        terms.append((e["id"], src, e["source"], "preferred", "", source[0]))
        terms.append((e["id"], tgt, e["preferred"], "preferred", "", source[0]))
        terms += [(e["id"], tgt, form, "allowed", "", source[0]) for form in e["allowed"]]
    write_csv(vocab / "terms.csv", "concept_id,lang,text,status,note,source_id", terms)
    write_csv(vocab / "sources.csv", "id,url,rev,license", [source])
    write_csv(vocab / "rules.csv", "id,action,kind,pattern,concept_id,rationale,source_id", [])
    write_csv(vocab / "changes.csv", "id,from_concept,from_term,lang,to_term,decided_by,date,note", [])
    from termline.project import Project, build
    return build(Project(folder))
