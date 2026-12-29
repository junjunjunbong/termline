"""Read a project, import term tables, and compile the vocabulary into the store."""

import csv
import io
import json
import os
import re
from collections import defaultdict
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python 3.10
    from ._vendor import tomli as tomllib

from .integrity import read_rows
from .graph import Graph, UnreadableStore, connect, uid, writer
from . import proposals
from .atomic import atomic_open
from .similarity import concept_vector, normalize

SPELLING_FIELDS = "spelling_kind,evidence_ids,change_targets"

HEADERS = {
    "concepts": "id,name,definition,status",
    "terms": "concept_id,lang,text,status,note,source_id",
    "rules": "id,action,kind,pattern,concept_id,rationale,source_id",
    "sources": "id,url,rev,license",
    "proposals": "id,text,lang,definition,proposed_by,date,status,decision,concept_id,term_id,edited_text,edited_definition,decided_on,decided_by," + SPELLING_FIELDS,
    "findings": "id,kind,text,lang,definition,forms,meanings,status,decision,date,decided_by",
    "passages": "id,change_id,scope,path,lang,sentence,occurrence,occurrences,start,surface,action,replacement,date,decided_by",
    "changes": "id,from_concept,from_term,lang,to_term,decided_by,date,note",
}

ALL_DECISIONS = "@all-decisions"
REVIEW_DIR = ".cache/termline-review"
PLUGIN_SELECTION = REVIEW_DIR + "/active-project"


def apply_marker(root, change):
    return Path(root) / REVIEW_DIR / uid("applied", change)


def apply_generation(root, change):
    # A combined apply seals earlier glossary and passage snapshots as well.
    markers = [apply_marker(root, ALL_DECISIONS)]
    if change and change != ALL_DECISIONS:
        markers.append(apply_marker(root, change))
    values = [p.read_text(encoding="utf-8") for p in markers if p.is_file()]
    return ":".join(values) or None


def csv_text(name, rows):
    fields = HEADERS[name].split(",")
    extra = sorted({k for row in rows for k in row} - set(fields))
    stream = io.StringIO(newline="")
    out = csv.DictWriter(stream, fields + extra, lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
    return stream.getvalue()


def local_review_dir(root):
    directory = Path(root) / REVIEW_DIR
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    ignore = directory / ".gitignore"
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    return directory


CONTEXT_INJECTION = ("on_demand", "auto")


def context_injection(config):
    """How lifecycle hooks supply vocabulary, from termline.toml's [agent] table.

    "on_demand" (the default) leaves lookups to the agent's tools; "auto" adds the
    vocabulary relevant to each request. Any other value or key is refused.
    """
    agent = config.get("agent", {})
    if not isinstance(agent, dict):
        raise ValueError("termline.toml: [agent] must be a table.")
    unknown = sorted(set(agent) - {"context_injection"})
    if unknown:
        raise ValueError(f"termline.toml: unknown [agent] setting {', '.join(unknown)}; "
                         "the only setting is context_injection.")
    mode = agent.get("context_injection", "on_demand")
    if mode not in CONTEXT_INJECTION:
        raise ValueError(f"termline.toml: [agent] context_injection must be \"on_demand\" or \"auto\", "
                         f"not {json.dumps(mode, ensure_ascii=False, default=str)}.")
    return mode


def plugin_project(open_folder):
    """Resolve the folder explicitly selected by the plugin's start command."""
    root = Path(open_folder).resolve()
    marker = root / PLUGIN_SELECTION
    if marker.is_file():
        selected = (root / marker.read_text(encoding="utf-8")).resolve()
        if selected.is_relative_to(root) and (selected / "termline.toml").is_file():
            return selected
    return root


class Project:
    def __init__(self, root, store=None):
        self.root = Path(root)
        with (self.root / "termline.toml").open("rb") as f:
            self.config = tomllib.load(f)
        self.store = Path(store) if store else self.root / self.config.get("store", "termline.db")
        self.vocab = self.root / self.config.get("vocab", "vocab")
        self.owns_store = self.store.resolve() == (self.root / self.config.get("store", "termline.db")).resolve()

    def read(self, name):
        if name in ("proposals", "passages", "findings") and not (self.vocab / f"{name}.csv").exists():
            return []
        required = HEADERS[name]
        if name == "proposals":
            required = required.removesuffix("," + SPELLING_FIELDS)
        rows = read_rows(self.vocab / f"{name}.csv", name, required)
        if name == "proposals":
            for row in rows:
                for field in SPELLING_FIELDS.split(","):
                    row.setdefault(field, "")
        return rows

    def save(self, name, rows):
        path = self.vocab / f"{name}.csv"
        with atomic_open(path, "w", encoding="utf-8", newline="") as f:
            f.write(csv_text(name, rows))


def init(root, store=None, *, corpus_root="docs", language="en"):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / "termline.toml"
    if not path.exists():
        store_name = os.path.relpath(store, root) if store else "termline.db"
        includes = ["**/*.md", "**/*.markdown"] if language == "auto" else ["**/*.md"]
        pairing = ('\n[corpus.pairing]\nsource_lang = "en"\nrule = "same-path-after-lang-prefix"\n'
                   if language == "auto" else "")
        path.write_text(
            f'store = {json.dumps(store_name)}\nvocab = "vocab"\n\n[[corpus]]\nroot = {json.dumps(corpus_root)}\n'
            f'include = {json.dumps(includes)}\nlang = {json.dumps(language)}\n' + pairing,
            encoding="utf-8",
        )
        (root / corpus_root).mkdir(exist_ok=True)
    project = Project(root)
    project.vocab.mkdir(parents=True, exist_ok=True)
    if project.store.is_file() and not (project.vocab / "proposals.csv").exists():
        with writer(project.store, timeout=1), previous_store(project) as db:
            proposals.migrate_legacy(project, db)
    for name in HEADERS:
        if not (project.vocab / f"{name}.csv").exists():
            project.save(name, [])
    return {"project": str(root)}


def markdown_table(body, columns):
    """Yield source line and selected cells for every matching Markdown table."""

    def cells(line):
        return [s.strip().replace(r"\|", "|") for s in re.split(r"(?<!\\)\|", line.strip().strip("|"))]

    lines = body.splitlines()
    for i, line in enumerate(lines[:-1]):
        header = cells(line)
        if not set(columns) <= set(header):
            continue
        sep = cells(lines[i + 1])
        if not all(re.fullmatch(r":?-{3,}:?", s) for s in sep):
            continue
        indices = [header.index(c) for c in columns]
        for j in range(i + 2, len(lines)):
            if "|" not in lines[j]:
                break
            row = cells(lines[j])
            if len(row) > max(indices) and all(row[k] for k in indices):
                yield j + 1, [row[k] for k in indices]


def import_table(project, file, columns, kind, source_id=None):
    with writer(project.store):
        return _merge_table(project, Path(file), columns, kind, source_id)


def _merge_table(project, file, columns, kind, source_id):
    concepts, terms, sources = (project.read(k) for k in ("concepts", "terms", "sources"))
    source_id = source_id or uid("source", file.name)
    known = {(t["lang"], normalize(t["text"])): t["concept_id"] for t in terms}
    concept_ids = {c["id"] for c in concepts}
    seen = {(t["concept_id"], t["lang"], normalize(t["text"])) for t in terms}
    preferred = {(t["concept_id"], t["lang"]) for t in terms if t["status"] == "preferred"}
    with file.open(encoding="utf-8-sig", newline="") as f:
        if kind == "markdown-table":
            rows = list(markdown_table(f.read(), columns))
        else:
            reader = csv.DictReader(f)
            if not set(columns) <= set(reader.fieldnames or []):
                raise ValueError("Dictionary headers must include the requested columns")
            rows = [
                (reader.line_num, [r[k].strip() for k in columns])
                for r in reader
                if all(r.get(k) and r[k].strip() for k in columns)
            ]
    if not rows:
        raise ValueError("No complete term rows matched the requested columns")
    langs = list(columns.values())
    if len(set(langs)) != len(langs):
        raise ValueError("Use distinct languages for the term columns")
    if not any(s["id"] == source_id for s in sources):
        sources.append(dict(id=source_id, url=file.name, rev="", license=""))
    added = 0
    for line, words in rows:
        cid = known.get((langs[0], normalize(words[0])))
        if not cid:
            cid = uid("c", langs[0], normalize(words[0]))
            if cid not in concept_ids:
                concepts.append(dict(id=cid, name=words[0], definition="", status="active"))
                concept_ids.add(cid)
            known[langs[0], normalize(words[0])] = cid
        for lang, word in zip(langs, words):
            key = cid, lang, normalize(word)
            if key in seen:
                continue
            status = "allowed" if (cid, lang) in preferred else "preferred"
            terms.append(
                dict(
                    concept_id=cid,
                    lang=lang,
                    text=word,
                    status=status,
                    note=f"line {line}",
                    source_id=source_id,
                )
            )
            seen.add(key)
            preferred.add((cid, lang))
            added += 1
    for name, records in (("sources", sources), ("concepts", concepts), ("terms", terms)):
        project.save(name, records)
    return {"rows": len(rows), "terms_added": added, "source_id": source_id}


def translation_pairs(terms):
    by_lang = defaultdict(list)
    for term in terms:
        by_lang[term["lang"]].append(term)
    for term in terms:
        for lang, options in by_lang.items():
            if lang < term["lang"]:
                peers = [t for t in options if t["status"] == term["status"]]
                for peer in peers or [t for t in options if t["status"] == "preferred"]:
                    yield term["id"], peer["id"]


def compile_vocab(project):
    from .resolve import rules_for

    g = Graph()
    concepts = g.nodes["Concept"]
    for label, filename in (("Concept", "concepts"), ("Source", "sources"), ("Proposal", "proposals"), ("PassageDecision", "passages"), ("Finding", "findings")):
        for row in project.read(filename):
            if not row["id"] or row["id"] in g.nodes[label]:
                raise ValueError(f"Missing or duplicate {label} id: {row['id']}")
            if label == "PassageDecision":
                for field in ("occurrence", "occurrences", "start"):
                    row[field] = int(row[field])
                expected = uid("span", row["path"], row["lang"], row["sentence"], row["occurrence"] - 1,
                               row["occurrences"], row["start"], row["surface"])
                if (expected != row["scope"] or row["action"] not in ("keep", "rename")
                        or (row["action"] == "rename" and not row["replacement"].strip())):
                    raise ValueError(f"Invalid scoped passage decision: {row['id']}")
            g.node(label, **row)
    changes = project.read("changes")
    for change in changes:
        prior = g.nodes["Change"].get(change["id"])
        if prior and (not change.get("from_term") or any(prior[k] != change[k] for k in ("from_concept", "decided_by", "date"))):
            raise ValueError(f"Conflicting rows for change {change['id']}")
        if not prior:
            g.node("Change", **change)
    for c in concepts.values():
        if not c["name"].strip() or c["status"] not in {"active", "retired"}:
            raise ValueError(f"Invalid concept: {c['id']}")

    def source(label, key, sid):
        if sid:
            if sid not in g.nodes["Source"]:
                raise ValueError(f"Unknown source: {sid}")
            g.edge(label, "FROM", "Source", key, sid)

    groups = defaultdict(list)
    for t in project.read("terms"):
        cid, lang, word = t["concept_id"], t["lang"], t["text"]
        if cid not in concepts or not lang or not word.strip():
            raise ValueError(f"Invalid term: {word}")
        if t["status"] not in {"preferred", "allowed", "deprecated", "forbidden"}:
            raise ValueError(f"Unknown status for term: {word}")
        tid = uid("t", cid, lang, normalize(word))
        if tid in g.nodes["Term"]:
            raise ValueError(f"Duplicate term: {word}")
        g.node("Term", tid, **t)
        groups[cid, lang].append(g.nodes["Term"][tid])
        source("Term", tid, t["source_id"])
        g.edge("Term", "NAMES", "Concept", tid, cid)

    # A table can already reflect a decision, or list the incoming term as allowed.
    for change in changes:
        for (cid, lang), terms in groups.items():
            if cid != change["from_concept"] or change.get("from_term"):
                continue
            target = next((t for t in terms if t["text"] == change["to_term"]), None)
            if target and target["status"] == "allowed":
                former = [t for t in terms if t["status"] == "preferred"]
                if len(former) != 1:
                    raise ValueError(f"Cannot identify the retiring term for {cid}/{lang}")
                former[0]["status"] = "deprecated"
                target["status"] = "preferred"
    by_concept = defaultdict(list)
    approved_spellings = {p["term_id"] for p in g.nodes["Proposal"].values()
                          if p.get("spelling_kind") and p["status"] == "approved"}
    for (cid, lang), terms in groups.items():
        pref = [t for t in terms if t["status"] == "preferred"]
        awaiting_standard = not pref and all(t["id"] in approved_spellings for t in terms)
        if len(pref) != 1 and not awaiting_standard:
            raise ValueError(f"Expected exactly one preferred term for {cid}/{lang}")
        by_concept[cid].extend(terms)
        for t in terms:
            if pref and t["status"] in {"deprecated", "forbidden"}:
                g.edge("Term", "REPLACED_BY", "Term", t["id"], pref[0]["id"])
    for cid, c in concepts.items():
        terms = by_concept[cid]
        c["vector"] = concept_vector(c, (t["text"] for t in terms))
        # One direction per language pair. Connect matching statuses (or preferred
        # counterparts when no term in that status is registered).
        for source_id, target_id in translation_pairs(terms):
            g.edge("Term", "TRANSLATES", "Term", source_id, target_id)
    markup = project.config.get("markdown")
    if markup:
        for key, values in markup.items():
            if key == "html_comments" and isinstance(values, bool):
                continue
            if key not in {"frontmatter_prose", "literal_patterns", "literal_blocks", "callouts"} or not (
                isinstance(values, list) and all(isinstance(v, str) for v in values)
            ):
                raise ValueError(f"Invalid Markdown option: {key}")
        for pattern in [*markup.get("literal_patterns", []), *markup.get("callouts", [])]:
            re.compile(pattern)
        g.node("Rule", "builtin/markup", action="keep", kind="markup", order=-2,
               options=json.dumps(markup), pattern="", concept_id="", source_id="",
               rationale="The project preserves this part of the document format.")
    for r in rules_for(project.read("rules")):
        if r["id"] == "builtin/history" and "history" in project.config:
            cues = project.config["history"].get("cues", {})
            if not isinstance(cues, dict) or not all(isinstance(v, list) and
                    all(isinstance(cue, str) and cue for cue in v) for v in cues.values()):
                raise ValueError("History cues must be lists of regular expressions by language.")
            for patterns in cues.values():
                for cue in patterns:
                    re.compile(cue, re.IGNORECASE | re.ASCII)
            r["options"] = json.dumps(cues)
        if r["id"] == "builtin/historical-record" and "paths" in project.config.get("history", {}):
            paths = project.config["history"]["paths"]
            if not isinstance(paths, list) or not all(isinstance(p, str) and p.strip() for p in paths):
                raise ValueError("History paths must be a list of repository path globs.")
            r["options"] = json.dumps(paths)
        cid = r["concept_id"]
        if any(k and k not in concepts for k in (cid, r.get("referent_id"))):
            raise ValueError(f"Unknown concept on rule {r['id']}")
        if cid:
            g.edge("Rule", "APPLIES_TO", "Concept", r["id"], cid)
        source("Rule", r["id"], r["source_id"])
        g.node("Rule", **r)
    for change in changes:
        cid = change["from_concept"]
        terms = by_concept[cid]
        scoped = bool(change.get("from_term"))
        targets = [t for t in terms if t["text"] == change["to_term"] and (
            t["lang"] == change["lang"] if scoped else t["status"] == "preferred")]
        old = [t for t in terms if t["status"] == "deprecated"]
        if scoped:
            old = [t for t in terms if t["lang"] == change["lang"] and t["text"] == change["from_term"]]
        if not targets or not old:
            raise ValueError(f"Change {change['id']} needs a preferred target and deprecated forms")
        g.nodes["Change"][change["id"]]["rev"] = ""
        for rel, forms in (("ADOPTS", targets), ("RETIRES", old)):
            for t in forms:
                props = {"replacement": change["to_term"]} if scoped and rel == "RETIRES" else {}
                g.edge("Change", rel, "Term", change["id"], t["id"], **props)
        bases = {t["source_id"] for t in targets + old if t["source_id"]}
        for sid in project.config.get("change_sources", {}).get(change["id"], sorted(bases)):
            source("Change", change["id"], sid)
    for p in g.nodes["Proposal"].values():
        p["key"] = uid("proposal", normalize(p["text"]), normalize(p["lang"]))
        if p["status"] == "approved":
            if p["term_id"] not in g.nodes["Term"]:
                raise ValueError(f"Approved proposal references a missing term: {p['id']}")
            g.edge("Proposal", "BECAME", "Term", p["id"], p["term_id"])
            if p.get("spelling_kind") == "old-spelling":
                for change, target in json.loads(p.get("change_targets") or "{}").items():
                    if change in g.nodes["Change"]:
                        g.edge("Change", "RETIRES", "Term", change, p["term_id"], replacement=target or None)
    return g


def include_reviewed_spellings(project, new_changes, save):
    """Attach already approved old local names when a person records a later rename."""
    if not new_changes:
        return
    rows = project.read("proposals")
    spellings = [p for p in rows if p["status"] == "approved" and p.get("spelling_kind") == "old-spelling"
                 and p["concept_id"] in new_changes]
    if not spellings:
        return
    terms = project.read("terms")
    preferred = {(t["concept_id"], t["lang"]): t["text"] for t in terms if t["status"] == "preferred"}
    deprecated = {(t["concept_id"], t["lang"], normalize(t["text"])) for t in terms if t["status"] == "deprecated"}
    for p in spellings:
        cid, lang = p["concept_id"], p["lang"]
        if (cid, lang, normalize(p["edited_text"] or p["text"])) in deprecated:
            targets = json.loads(p["change_targets"] or "{}")
            for change in new_changes[cid]:
                targets[change] = preferred.get((cid, lang), "")
            p["change_targets"] = json.dumps(targets, ensure_ascii=False, sort_keys=True)
    save("proposals", rows)


def explicit_changes(project, cid, terms, changes):
    # Freeze a legacy multilingual change before updating the current spellings.
    if any(c["from_concept"] == cid and not c.get("from_term") for c in changes):
        effective = compile_vocab(project).nodes["Term"]
        for term in terms:
            if term["concept_id"] == cid:
                tid = uid("t", cid, term["lang"], normalize(term["text"]))
                term["status"] = effective[tid]["status"]
    expanded = []
    for previous in changes:
        if previous["from_concept"] != cid or previous.get("from_term"):
            expanded.append(previous)
            continue
        for retiring in terms:
            if retiring["concept_id"] == cid and retiring["status"] == "deprecated":
                preferred = next((t for t in terms if t["concept_id"] == cid and t["lang"] == retiring["lang"]
                                  and t["status"] == "preferred"), None)
                if not preferred:
                    continue
                expanded.append({**previous, "lang": retiring["lang"], "from_term": retiring["text"],
                                 "to_term": preferred["text"]})
    return expanded


def previous_store(project):
    """Open a store whose decisions may be missing from the vocabulary files."""
    try:
        return connect(project.store)
    except UnreadableStore as exc:
        raise ValueError(f"{project.store} may hold decisions that the vocabulary files lack, and this version of termline "
                         "cannot read it. Convert it with scripts/migrate_rl_to_sqlite.py from the termline repository, "
                         "or move it away to build without them.") from exc


def build(project, *, scan_corpus=False):
    with writer(project.store, timeout=1):
        # With proposals.csv the vocabulary files hold every decision, so any version's store can be replaced.
        if project.owns_store and project.store.is_file() and not (project.vocab / "proposals.csv").exists():
            with previous_store(project) as db:
                proposals.migrate_legacy(project, db)
        return build_locked(project, scan_corpus=scan_corpus)


def build_locked(project, *, scan_corpus=False):
    """Publish a fresh store while the caller holds its writer lock."""
    from .ingest import populate, resolve_translation_links

    graph = compile_vocab(project)
    if not project.owns_store and project.store.is_file():
        with previous_store(project) as db:
            proposals.restore_detached(db, graph)
    corpora = project.config.get("corpus", [])
    scan_now = bool(corpora and (scan_corpus or graph.nodes["PassageDecision"] or all(
        not c.get("rev") and (project.root / c["root"]).is_dir() for c in corpora)))
    if scan_now:
        populate(project, graph)

    def finish(db):
        if scan_now:
            resolve_translation_links(db)
        proposals.refresh_proposals(db)
    graph.publish(project.store, after_write=finish)
    return {
        "store": str(project.store),
        "concepts": len(graph.nodes["Concept"]),
        "terms": len(graph.nodes["Term"]),
    }
