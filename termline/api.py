"""Public JSON-serializable operations over a store path or shared MCP connection."""

import difflib
import gzip
import hashlib
import io
import json
import os
import re
import stat
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from . import proposals, query
from .check import check_draft
from .graph import connect, writer
from .markdown import blocks
from .similarity import Catalog, normalize

__all__ = ["lookup", "propose", "approve", "check", "plan", "why", "apply", "export"]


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
                body, lo, hi = row["text"], row["lo"], row["hi"]
                while lo and (body[lo - 1].isalnum() or body[lo - 1] in "._/-:"):
                    lo -= 1
                while hi < len(body) and (body[hi].isalnum() or body[hi] in "._/-:"):
                    hi += 1
                observed[row["rule"]].add(body[lo:hi])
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


def propose(store, text, definition, lang, proposed_by):
    return proposals.propose(store, text, definition, lang, proposed_by)


def approve(store, proposal_id, concept_id=None):
    return proposals.approve(store, proposal_id, concept_id)


def check(store, text, lang, path=None):
    with connect(store) as db:
        return check_draft(db, text, lang, path)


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


def apply(store, change_id, root, lang=None, write=False):
    root = Path(root).resolve()
    groups = defaultdict(list)
    review = []
    with connect(store) as db:
        for m in query.plan(db, change_id, lang)["mentions"]:
            if m["action"] == "rename":
                groups[m["path"]].append(m)
            elif m["action"] == "review":
                review.append(m["id"])
        digests = {
            r["path"]: r["digest"]
            for r in db.execute("MATCH (d:Document) RETURN d.path AS path, d.digest AS digest")
        }
    patches, updates, stale = [], {}, {}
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
        for block in blocks(path, original):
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
        for m in reversed(mentions):
            start = starts[m["line"] - 1] + m["col"] - 1
            end = start + len(m["surface"])
            if original[start:end] != m["surface"]:
                stale.setdefault(path, []).append(m["id"])
                continue
            edited = edited[:start] + m["replacement"] + edited[end:]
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
        with writer(root / ".apply"), ExitStack() as cleanup:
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
            except (OSError, StalePlan):
                for target in reversed(published):
                    if _file_bytes(target) == updates[target][1]:
                        os.replace(staged[target][0], target)
                raise
    return {"patches": patches, "review": review}


def export(store, out, *, drafts=()):
    path = Path(out)
    if path.resolve() == Path(store).resolve():
        raise ValueError("Choose a viewer output distinct from the store")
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
        keeps = Counter()
        for change in data["changes"]:
            p = query.plan(db, change["id"])
            data["plans"][change["id"]] = p
            for m in p["mentions"]:
                if m["id"] in data["evidence"]:
                    continue
                if m["action"] == "keep" and keeps[m["rule"]] < 50:
                    keeps[m["rule"]] += 1
                elif m["action"] not in {"rename", "review"}:
                    continue
                data["evidence"][m["id"]] = evidence.why(m["id"])
        revisions = [
            r["rev"] for r in db.execute("MATCH (d:Document) RETURN DISTINCT d.rev AS rev ORDER BY rev")
        ]
        source = Path(store).resolve()
        store_path = source.relative_to(Path.cwd()) if source.is_relative_to(Path.cwd()) else source.name
        data["meta"] = dict(
            name=path.name.removesuffix(".json.gz"),
            rev=", ".join(revisions),
            built_at=datetime.fromtimestamp(source.stat().st_mtime, timezone.utc).isoformat(),
            store=str(store_path),
        )
        data["stats"] = query.stats(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
    try:
        with temp.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as gz:
            with io.TextIOWrapper(gz, encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return {"path": str(path), "bytes": path.stat().st_size}
