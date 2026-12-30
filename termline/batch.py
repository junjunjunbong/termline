"""Combine graph decisions and draft findings into a single, scoped document preview."""
import hashlib
import json
import re
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path

from . import query
from .check import Vocabulary, check_draft
from .graph import uid
from .agreement import capital, fit
from .korean import particle_forms
from .markdown import blocks, stored_markdown_options
from .passages import Sentences
from .project import ALL_DECISIONS as ALL
from .resolve import FLAGS, spelling
from .review_undo import read
from .project import REVIEW_DIR


class DocumentsChanged(ValueError):
    pass


def deferred_file(project):
    return project.root / REVIEW_DIR / "deferred.json"


def preserve_pending(project, db, plan):
    path = deferred_file(project)
    if not path.is_file():
        return plan
    pending = {(r["change_id"], r["scope"]) for r in read(path)}
    scopes = {}
    if plan["change"] != ALL:
        scopes = {r["id"]: r["scope"] for r in db.execute(
            "SELECT m.id, m.scope FROM mention_changes c JOIN mentions m ON m.id = c.mention_id WHERE c.change_id = ?",
            (plan["change"],))}
    for row in plan["mentions"]:
        key = row.get("change_id", plan["change"]), row.get("scope") or scopes.get(row["id"])
        if key in pending and row["action"] == "rename" and not row["rule"].startswith("human/"):
            count = plan["counts"][row["lang"]]
            count["rename"] -= 1
            count["review"] += 1
            row.update(action="review", deferred=True)
            row.pop("edit", None)
    return plan


def review_plan(project, db, change, limit=None):
    if change == ALL:
        return plan(project, db, limit)
    return preserve_pending(project, db, query.plan(db, change))


def limit_path(project, path):
    if not path:
        return None
    target = (project.root / path).resolve()
    if not target.is_relative_to(project.root.resolve()) or not target.exists():
        raise ValueError("Choose an existing file or folder inside the project.")
    return target.relative_to(project.root.resolve()).as_posix()


def plan(project, db, limit=None, *, only=None):
    """Plan every document inside limit, or just those whose project paths are in `only`.

    Each document inside limit must still match its scan, also when `only` leaves it out of the plan.
    """
    from .review import review_root
    root = review_root(project)
    rows = defaultdict(list)
    # Resolve chains to the current preferred spelling in a single document edit.
    standards = {(t["cid"], t["lang"]): t["text"] for t in db.execute(
        "SELECT concept_id AS cid, lang, text FROM terms WHERE status = 'preferred'")}
    changes = {c["id"]: c["from_concept"] for c in project.read("changes")}
    for change, cid in changes.items():
        for m in query.plan(db, change)["mentions"]:
            rows[m["path"]].append({**m, "change_id": change, "standard": standards.get((cid, m["lang"]))})
    saved = {(r["change_id"], r["scope"]): r for r in project.read("passages")
             if not (r["action"] == "rename" and r.get("applied"))}
    kept = {scope: r for (_, scope), r in saved.items() if r["action"] == "keep"}
    splits = []
    terms = project.read("terms")
    definitions = {c["id"]: c["definition"] for c in project.read("concepts")}
    for r in project.read("findings"):
        if r["kind"] == "meanings" and r["status"] == "approved":
            decision = json.loads(r["decision"])
            if decision["choice"] == "Split":
                lang = r["lang"]
                names = decision["names"]
                ids = decision.get("concept_ids", [])
                meanings = json.loads(r["meanings"])
                if ids:
                    names = [standards.get((cid, lang), name) for cid, name in zip(ids, names)]
                    for cid, meaning in zip(ids, meanings):
                        meaning["definition"] = definitions.get(cid, meaning["definition"])
                # Match complete registered names first. A split of "rate" into "hit rate"
                # and "alert rate" must never ask about the word inside either result.
                shared = spelling(r["text"], lang)
                patterns = {spelling(t["text"], lang) for t in terms if t["lang"] == lang}
                patterns = [("(?P<shared>" + p + ")") if p == shared else p
                            for p in sorted(patterns | {shared}, key=lambda p: (-len(p), p))]
                splits.append((r, names, meanings, re.compile("|".join(patterns), FLAGS)))
    mentions, counts, digests = [], {}, {}
    markup = stored_markdown_options(db)
    vocabulary = Vocabulary(db)
    for doc in db.execute("SELECT path, project_path AS file, lang, digest FROM documents ORDER BY path"):
        path, lang = doc["path"], doc["lang"]
        file = Path(doc["file"])
        if limit and not file.is_relative_to(limit):
            continue
        target = (root / path).resolve()
        if not target.is_relative_to(project.root.resolve()) or target != (project.root / file).absolute():
            raise ValueError("Document is outside the project corpus.")
        raw = target.read_bytes()
        if hashlib.sha256(raw).hexdigest() != doc["digest"]:
            raise DocumentsChanged("Document changed since scan. Prepare a new apply preview: " + str(file))
        digests[path] = doc["digest"]
        if only is not None and file.as_posix() not in only:
            continue
        body = raw.decode()
        sentences = Sentences(body)
        hashes, block_starts = {}, {}
        for block in blocks(path, body, markup):
            digest = hashlib.sha256(block.text.encode()).hexdigest()
            block_start = sentences.lines[block.line - 1]
            for line in range(block.line, block.line + len(block.text.splitlines())):
                hashes[line] = digest
                block_starts[line] = block_start
        candidates = []

        def add(offset, surface, action, rule, reason, replacement, change, *, names=None, meanings=None, graph=None,
                finding=None):
            where = sentences.location(file.as_posix(), lang, offset, surface)
            decision = kept.get(where["scope"]) or saved.get((change, where["scope"]))
            if decision:
                action = decision["action"]
                replacement = decision["replacement"] or None
                rule = "human/" + action
            tail = body[offset+len(surface):offset+len(surface)+3]
            forms = particle_forms(lang, tail)
            line = bisect_right(sentences.lines, offset)
            head = body[block_starts[line]:offset] if line in block_starts else where["sentence"][:where["start"]]
            row = dict(id=uid("apply", change, where["scope"]), change_id=change, path=path, lang=lang,
                       line=line, col=offset-sentences.lines[line-1]+1, surface=surface, action=action,
                       rule=rule, reason=reason, replacement=replacement, scope=where["scope"],
                       passage_hash=hashes.get(line), location=where, particle=forms,
                       capital=capital(surface, head))
            if names:
                row["names"] = names
                row["meanings"] = meanings
            if graph:
                row["mention_id"] = graph
            if finding:
                row["finding"] = finding
            if replacement and action == "rename":
                old, new = fit(surface, replacement, lang, capitalized=row["capital"], tail=tail)
                if (old, new) != (surface, replacement):
                    row["edit"] = {"surface": old, "replacement": new}
                if old == new:
                    if row["rule"].startswith("human/"):
                        row.update(action="keep", rule="human/keep", replacement=None)
                        row.pop("edit", None)
                    else:
                        return
            candidates.append((offset, offset+len(surface), row))

        for m in rows[path]:
            offset = sentences.lines[m["line"]-1] + m["col"]-1
            choice = m["replacement"] if m["rule"].startswith("human/") else m["standard"] or m["replacement"]
            add(offset, m["surface"], m["action"], m["rule"], m.get("reason", ""), choice, m["change_id"], graph=m["id"])
        for split, names, meanings, matcher in splits:
            for hit in matcher.finditer(body):
                if hit.lastgroup != "shared":
                    continue
                add(hit.start(), hit[0], "review", "split", "Choose the meaning used in this sentence.",
                    names[1], split["id"], names=names, meanings=meanings)
        for f in check_draft(db, body, lang, str(file), include_kept=True, vocabulary=vocabulary)["findings"]:
            action = "rename" if f["suggest"] and f["kind"] in ("synonym_drift", "deprecated", "forbidden") else "review"
            add(f["start"], f["surface"], action, f["rule"], f["message"], f["suggest"], "check/"+f["rule"], finding=f)
        # A protected occurrence takes precedence, then a split, graph evidence, and finally a draft finding.
        def priority(entry):
            lo, hi, row = entry
            return (row["action"] not in ("keep", "unrelated"), "names" not in row,
                    "mention_id" not in row, lo, lo-hi)
        chosen = []
        for lo, hi, row in sorted(candidates, key=priority):
            if not any(lo < end and start < hi for start, end, _ in chosen):
                chosen.append((lo, hi, row))
        count = counts.setdefault(lang, dict.fromkeys(query.ACTIONS, 0))
        for _, _, row in sorted(chosen, key=lambda e: e[0]):
            mentions.append(row)
            count[row["action"]] += 1
    return preserve_pending(project, db, {"change": ALL, "counts": counts, "mentions": mentions, "digests": digests})


def card(project, db, row, evidence, load_document=None):
    from .review import human_reason, rename_card
    extra = {}
    if row.get("mention_id"):
        mid = row["mention_id"]
        extra = rename_card(project, db, {**row, "id": mid}, row["change_id"], evidence.why(mid), load_document)
    elif row["lang"] != "en":
        alignment = db.execute("""
            SELECT p.line, p.text AS local, s.text AS source, link.method, link.basis, d.project_path AS file,
                   s.line AS source_line
            FROM documents own
            JOIN passages p ON p.document_id = own.id
            JOIN translation_links link ON link.passage_id = p.id
            JOIN passages s ON s.id = link.source_passage_id AND s.lang = 'en'
            JOIN documents d ON d.id = s.document_id
            WHERE own.path = ? AND p.digest = ? AND p.line <= ? ORDER BY p.line DESC LIMIT 1""",
            (row["path"], row["passage_hash"], row["line"])).fetchone()
        if alignment:
            alignment = dict(alignment)
            local, english = Sentences(alignment["local"]), Sentences(alignment["source"]).sentences
            offset = local.lines[row["line"]-alignment["line"]] + row["col"]-1
            index = bisect_right(local.starts, offset)-1
            if len(english) == len(local.sentences) and 0 <= index < len(english):
                extra["english"] = english[index]
            else:
                extra["english_passage"] = alignment["source"]
            extra["why"] = {"rule": row["rule"], "alignment": alignment}
            extra["steps"] = [f"Translation of {alignment['file']}:{alignment['source_line']} "
                              f"(paired by {alignment['method']}: {alignment['basis']})."]
    if row.get("finding"):
        finding = row["finding"]
        raw = extra.setdefault("why", {})
        raw["check"] = finding
        if finding.get("concept_id"):
            raw["concept"], _ = evidence.fetch("Concept", finding["concept_id"])
            raw["names"] = [dict(r) for r in db.execute(
                "SELECT text, lang, status FROM terms WHERE concept_id = ? ORDER BY lang, text", (finding["concept_id"],))]
        if finding["kind"] in ("deprecated", "forbidden", "synonym_drift"):
            extra["group"] = "Preferred glossary spelling"
            extra["reason"] = f'The glossary uses “{finding["suggest"]}” as the standard name in this language.'
    if row.get("names"):
        raw = extra.setdefault("why", {})
        raw["finding"], _ = evidence.fetch("Finding", row["change_id"])
    if row["rule"].startswith("human/"):
        extra.update(reason=human_reason(row["action"], row["replacement"]), group="Earlier passage decision")
    extra.setdefault("why", {"location": row["location"], "rule": row["rule"], "reason": row["reason"],
                             "meanings": row.get("meanings"), "replacement": row["replacement"]})
    return {**extra, **row, **row["location"], "reason": extra.get("reason") or row["reason"],
            "replacement": row["replacement"] or extra.get("replacement")}
