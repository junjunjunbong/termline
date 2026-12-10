"""Public JSON-serializable operations over a store path or shared MCP connection."""

import difflib
from copy import copy
import gzip
import hashlib
import io
import json
import os
import posixpath
import re
import stat
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from . import proposals, query
from .atomic import atomic_open, restore_file
from .check import check_draft
from .decisions import project_for
from .graph import connect, writer
from .gaps import gaps
from .markdown import blocks, stored_markdown_options
from .similarity import Catalog, normalize
from .task_context import kept_text
from .viewer_export import translation_graph

__all__ = ["lookup", "gaps", "propose", "approve", "check", "check_document", "plan", "why", "apply", "export"]


def lookup(store, text, lang=None):
    with connect(store) as db:
        catalog = Catalog(db)
        exact = catalog.exact.get(normalize(text), [])
        names = [
            cid
            for cid, c in catalog.concepts.items()
            if normalize(text) in {normalize(c["name"]), normalize(cid)}
        ]
        ids = sorted(set(names) | {cid for cid, _ in exact})
        ranked = [(cid, 1.0) for cid in ids] if ids else catalog.rank(text)
        matches = []
        for cid, score in ranked:
            c = catalog.concepts[cid]
            forms = [t for cc, t in exact if cc == cid]
            local = [t for t in forms if t["lang"] == lang]
            status = (local or forms)[0]["status"] if forms else "unknown"
            keep_forms = set()
            for row in db.execute(
                "MATCH (r:Rule)-[:APPLIES_TO]->(:Concept {id:$id}) "
                "WHERE r.action='keep' RETURN r.pattern AS p",
                {"id": cid},
            ):
                if re.fullmatch(r"[\w /-]+", row["p"]):
                    keep_forms.add(row["p"])
            observed = defaultdict(set)
            for row in db.execute(
                "MATCH (t:Term)-[:NAMES]->(:Concept {id:$id}) "
                "MATCH (m:Mention)-[:HAS_FORM]->(t) MATCH (m)-[:DECIDED_BY]->(r:Rule) "
                "WHERE r.action='keep' AND r.id <> 'builtin/registered' MATCH (m)-[:IN]->(p:Passage) "
                "RETURN m.start AS lo, m.end AS hi, p.text AS text, r.id AS rule",
                {"id": cid},
            ):
                observed[row["rule"]].add(kept_text(row["text"], row["lo"], row["hi"]))
            for values in observed.values():
                keep_forms.update(sorted(values, key=lambda s: (len(s), s))[:5])
            matches.append(
                dict(
                    concept_id=cid,
                    concept=c["name"],
                    definition=c["definition"],
                    query_status=status,
                    use=dict(sorted(catalog.preferred[cid].items())),
                    keep_forms=sorted(keep_forms),
                    score=score,
                )
            )
    return {"query": text, "matches": matches}


def propose(store, text, definition=None, lang=None, proposed_by=None, *, concept_id=None, kind=None, evidence_ids=None):
    return proposals.propose(store, text, definition, lang, proposed_by, concept_id=concept_id,
                             kind=kind, evidence_ids=evidence_ids)


def approve(store, proposal_id, concept_id=None, *, decided_by=""):
    return proposals.approve(store, proposal_id, concept_id, decided_by=decided_by)


def check(store, text, lang, path=None, before=None, *, annotate=False):
    if path:
        project = project_for(store)
        file = Path(path)
        if project and (file.is_absolute() or (file.is_file() and not (project.root / file).is_file())):
            path = Path(os.path.relpath(file.resolve(), project.root.resolve())).as_posix()
        else:
            path = posixpath.normpath(str(path).replace("\\", "/"))
    with connect(store) as db:
        return check_draft(db, text, lang, path, before=before, annotate=annotate)


MAX_DOCUMENT_BYTES = 4 * 1024 * 1024


def check_document(store, path, lang=None, before=None):
    """Check a saved document that the project's termline.toml manages, read from disk.

    The language defaults to the document's configured one. Findings carry their
    line number, and the result names the checked path, language and SHA-256 digest.
    """
    from .check import managed_document
    from .ingest import decoded

    project = project_for(store)
    if project is None:
        raise ValueError("Checking a saved document needs a termline project; pass the draft as text instead.")
    file, configured = managed_document(project, path)
    with os.fdopen(os.open(file, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)), "rb") as stream:
        raw = stream.read(MAX_DOCUMENT_BYTES + 1)
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise ValueError(f"{path}: larger than {MAX_DOCUMENT_BYTES // (1024 * 1024)} MiB; "
                         "check it with the termline check command.")
    text = decoded(raw)
    if text is None:
        raise ValueError(f"{path}: not UTF-8 text.")
    relative = Path(os.path.relpath(file, project.root.resolve())).as_posix()
    language = lang or configured
    result = check(store, text, language, relative, before=before)
    for finding in result["findings"]:
        finding["line"] = text.count("\n", 0, finding["start"]) + 1
    return {"path": relative, "lang": language, "digest": hashlib.sha256(raw).hexdigest(), **result}


def plan(store, change_id, lang=None, *, translation_links=True):
    with connect(store) as db:
        return query.plan(db, change_id, lang, translation_links=translation_links)


def why(store, mention_id):
    with connect(store) as db:
        return query.evidence(db, mention_id)


class StalePlan(ValueError):
    def __init__(self, stale):
        self.stale = stale
        details = "\n".join(f"{path}: {', '.join(ids)}" for path, ids in stale.items())
        super().__init__("Document changed since scan. Rescan before applying these mentions:\n" + details)


def _file_bytes(path):
    if not path.is_file() or path.is_symlink():
        return None
    try:
        return path.read_bytes()
    except (FileNotFoundError, IsADirectoryError):
        return None


def refresh_after_apply(project, change_id, updates, offsets, deferred=()):
    """Publish the working corpus and keep decisions together under the caller's store lock."""
    from .passages import move_kept_spans, protect_chosen_wording
    from .project import apply_marker, build_locked
    from .batch import deferred_file
    from .review_undo import dump, read

    with ExitStack() as rollback:
        marker = apply_marker(project.root, change_id)
        if marker.parent.is_dir():
            rollback.callback(restore_file, marker, _file_bytes(marker))
            restore_file(marker, uuid4().hex.encode())
        if updates:
            rows = project.read("passages")
            pending_path = deferred_file(project)
            existing = read(pending_path) if pending_path.is_file() else []
            pending = {(r["scope"], r["change_id"]): r for r in [*existing, *deferred]}
            for row in rows:
                pending.pop((row["scope"], row["change_id"]), None)
            decisions_changed = False
            with ExitStack() as reading:
                stores = []

                def flagged(text, lang, path):
                    # The edits leave the vocabulary unchanged, so the current store checks the new text.
                    if not stores:
                        stores.append(reading.enter_context(connect(project.store)))
                    return check_draft(stores[0], text, lang, path, include_kept=True, nonstandard=True)["findings"]

                for target, (old, new) in updates.items():
                    path = Path(os.path.relpath(target, project.root.resolve())).as_posix()
                    before, after = old.decode(), new.decode()
                    move_kept_spans(pending.values(), path, before, after, offsets[target])
                    if move_kept_spans(rows, path, before, after, offsets[target]):
                        decisions_changed = True
                    if protect_chosen_wording(rows, path, before, after, offsets[target],
                                              lambda text, lang, path=path: flagged(text, lang, path)):
                        decisions_changed = True
            if decisions_changed:
                file = project.vocab / "passages.csv"
                rollback.callback(restore_file, file, file.read_bytes())
                project.save("passages", rows)
            if existing or pending:
                rollback.callback(restore_file, pending_path, _file_bytes(pending_path))
                dump(pending_path, list(pending.values()))
            # A pre-ledger store can still contain submissions from older clients.
            if not (project.vocab / "proposals.csv").exists():
                with connect(project.store) as db:
                    proposals.migrate_legacy(project, db)
            working = copy(project)
            working.config = {**project.config, "corpus": [
                {**corpus, "rev": ""} for corpus in project.config.get("corpus", [])
            ]}
            build_locked(working, scan_corpus=True)
        rollback.pop_all()


def apply(store, change_id, root, lang=None, write=False, *, expected_plan=None, planner=None, deferred=()):
    root = Path(root).resolve()
    groups = defaultdict(list)
    review = []
    with connect(store) as db:
        current = planner(db) if planner else query.plan(db, change_id, lang)
        markup = stored_markdown_options(db)
        if expected_plan is not None and current != expected_plan:
            raise ValueError("Plan changed. Confirm the new preview.")
        for m in current["mentions"]:
            if m["action"] == "rename":
                groups[m["path"]].append({**m, **m.get("edit", {})})
            elif m["action"] == "review":
                review.append(m["id"])
        digests = {
            r["path"]: r["digest"]
            for r in db.execute("MATCH (d:Document) RETURN d.path AS path, d.digest AS digest")
        }
    patches, updates, stale, offsets = [], {}, {}, {}
    for path, mentions in groups.items():
        target = (root / path).resolve()
        if not target.is_relative_to(root) or target != root / path:
            raise ValueError(f"Unsafe document path: {path}")
        raw = _file_bytes(target)
        if raw is None or digests[path] != hashlib.sha256(raw).hexdigest():
            stale[path] = [m["id"] for m in mentions]
            continue
        original = raw.decode()
        passage_hashes = {}
        for block in blocks(path, original, markup):
            digest = hashlib.sha256(block.text.encode()).hexdigest()
            for line in range(block.line, block.line + len(block.text.splitlines())):
                passage_hashes[line] = digest
        refused = [m["id"] for m in mentions if passage_hashes.get(m["line"]) != m["passage_hash"]]
        if refused:
            stale[path] = refused
            continue
        original_lines = original.splitlines(keepends=True)
        starts, pos = [], 0
        for line in original_lines:
            starts.append(pos)
            pos += len(line)
        edited = original
        offsets[target] = []
        for m in reversed(mentions):
            start = starts[m["line"] - 1] + m["col"] - 1
            end = start + len(m["surface"])
            if original[start:end] != m["surface"]:
                stale.setdefault(path, []).append(m["id"])
                continue
            edited = edited[:start] + m["replacement"] + edited[end:]
            offsets[target].append((start, end, len(m["replacement"]) - len(m["surface"])))
        delta = difflib.unified_diff(
            original_lines, edited.splitlines(keepends=True), "a/" + path, "b/" + path
        )
        diff = "".join(
            s if s.endswith(("\n", "\r")) else s + "\n\\ No newline at end of file\n" for s in delta
        )
        patches.append(dict(lang=mentions[0]["lang"], path=path, diff=diff))
        updates[target] = original.encode(), edited.encode()
    if stale:
        raise StalePlan(stale)
    if write:
        project = project_for(store)
        if project:
            corpora = project.config.get("corpus", [])
            source_root = project.root / corpora[0]["root"] if len(corpora) == 1 else project.root
            if root != source_root.resolve() or not isinstance(store, (str, os.PathLike)):
                project = None
        with ExitStack() as cleanup:
            store_locked = project is not None or expected_plan is not None
            if store_locked:
                cleanup.enter_context(writer(store, timeout=1))
                with connect(store) as db:
                    latest = planner(db) if planner else query.plan(db, change_id, lang)
                if latest != current:
                    raise ValueError("Plan changed. Confirm the new preview.")
            if not store_locked or not isinstance(store, (str, os.PathLike)) or Path(store).resolve().parent != root:
                cleanup.enter_context(writer(root / ".apply"))
            staged = {}
            published = []
            for target, versions in updates.items():
                path = target.relative_to(root).as_posix()
                if _file_bytes(target) != versions[0]:
                    stale[path] = [m["id"] for m in groups[path]]
                    continue
                staged[target] = []
                for data in versions:
                    with NamedTemporaryFile(dir=target.parent, delete=False) as f:
                        temp = Path(f.name)
                        cleanup.callback(temp.unlink, missing_ok=True)
                        staged[target].append(temp)
                        f.write(data)
                        os.fchmod(f.fileno(), stat.S_IMODE(target.stat().st_mode))
            if stale:
                raise StalePlan(stale)
            try:
                for target, (_, new) in staged.items():
                    if _file_bytes(target) != updates[target][0]:
                        path = target.relative_to(root).as_posix()
                        raise StalePlan({path: [m["id"] for m in groups[path]]})
                    os.replace(new, target)
                    published.append(target)
                if project:
                    refresh_after_apply(project, change_id, updates, offsets, deferred)
            except BaseException:
                for target in reversed(published):
                    if _file_bytes(target) == updates[target][1]:
                        os.replace(staged[target][0], target)
                raise
    return {"patches": patches, "review": review}


def export(store, out, *, drafts=(), live=False):
    path = Path(out)
    source = Path(store).resolve()
    if path.resolve() == source:
        raise ValueError("Choose a viewer output distinct from the store")
    snapshot = source.stat() if live else None
    with connect(store) as db:
        data = {}
        data["checks"] = [
            {"path": name, "lang": lang, "findings": check_draft(db, body, lang, name)["findings"]}
            for name, lang, body in drafts
        ]
        for label, key in (
            ("Concept", "concepts"),
            ("Term", "terms"),
            ("Rule", "rules"),
            ("Source", "sources"),
            ("Change", "changes"),
            ("Proposal", "proposals"),
        ):
            rows = [
                r["p"] for r in db.execute(f"MATCH (n:{label}) RETURN properties(n) AS p ORDER BY n.id")
            ]
            for row in rows:
                row.pop("vector", None)
            data[key] = rows
        data["documents"] = list(
            db.execute(
                "MATCH (d:Document) RETURN d.id AS id, d.lang AS lang, d.path AS path ORDER BY lang, path"
            )
        )
        for p in data["proposals"]:
            p["similar"] = list(
                db.execute(
                    "MATCH (:Proposal {id:$id})-[e:SIMILAR_TO]->(c:Concept) RETURN "
                    "c.id AS concept_id, c.name AS concept, e.score AS score, e.method AS method "
                    "ORDER BY score DESC, concept_id",
                    {"id": p["id"]},
                )
            )
        data["plans"], data["evidence"] = {}, {}
        evidence = query.Evidence(db)
        aligned = {row["id"] for row in db.execute(
            "MATCH (m:Mention)-[:IN]->(:Passage)-[:TRANSLATION_OF]->(:Passage) RETURN DISTINCT m.id AS id"
        )}
        keeps = Counter()
        for change in data["changes"]:
            p = query.plan(db, change["id"])
            p["translation_comparison"] = bool(change.get("translation_links"))
            data["plans"][change["id"]] = p
            for m in p["mentions"]:
                if m["id"] not in data["evidence"]:
                    if m["action"] == "keep" and keeps[m["rule"]] < 50:
                        keeps[m["rule"]] += 1
                    elif m["action"] not in {"rename", "review"} and m["id"] not in aligned:
                        continue
                    data["evidence"][m["id"]] = evidence.why(m["id"])
                if m["id"] in aligned:
                    m["source_highlights"] = query.source_highlights(data["evidence"][m["id"]], change["id"])
        revisions = [
            r["rev"] for r in db.execute("MATCH (d:Document) RETURN DISTINCT d.rev AS rev ORDER BY rev")
        ]
        store_path = source.relative_to(Path.cwd()) if source.is_relative_to(Path.cwd()) else source.name
        data["meta"] = dict(
            name=path.name.removesuffix(".json.gz"),
            rev=", ".join(revisions),
            built_at=datetime.fromtimestamp(source.stat().st_mtime, timezone.utc).isoformat(),
            store=str(store_path),
        )
        if live:
            with source.open("rb") as stream:
                if not os.path.samestat(snapshot, os.fstat(stream.fileno())):
                    raise ValueError("The store was replaced during export. Run the export again.")
                digest = hashlib.sha256()
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            data["meta"]["store_sha256"] = digest.hexdigest()
            data["translation_run"] = translation_graph(db)
        data["stats"] = query.stats(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    with atomic_open(path) as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz:
        with io.TextIOWrapper(gz, encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return {"path": str(path), "bytes": path.stat().st_size}
