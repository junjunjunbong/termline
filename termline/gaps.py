"""Find aligned passages that lack a registered local spelling."""

import json
import re
from functools import lru_cache

from .graph import connect, nodes
from .korean import base_language
from .markdown import Block, occurrences
from .spellings import candidate_spans, glosses
from .resolve import ASCII_LOWER, FLAGS, Policy, spelling, stored_history_names


# Sparse stores retain the passage text but omit mentions of preferred and
# allowed forms, so both sides are searched for the same registered vocabulary.
# passage_uses is narrower: it records evidence eligible for a rename.
PAIRS = """
SELECT d.lang, d.path, p.id, p.line, p.kind, p.text, s.id AS source_id,
       p.literal_spans AS literals, s.literal_spans AS source_literals, p.content, s.content AS source_content,
       sd.path AS source_path, sd.lang AS source_lang, s.line AS source_line, s.kind AS source_kind,
       s.text AS source_text, coalesce(d.english_plurals, 1) AS plurals,
       link.method, link.basis, link.consistent, link.check_detail AS "check"
FROM translation_links link
JOIN passages p ON p.id = link.passage_id
JOIN documents d ON d.id = p.document_id
JOIN passages s ON s.id = link.source_passage_id
JOIN documents sd ON sd.id = s.document_id
WHERE (:lang IS NULL OR d.lang = :lang)
  AND (:path IS NULL OR d.project_path = :path
       OR substr(d.project_path, 1, length(:path) + 1) = :path || '/')
ORDER BY d.lang, d.path, p.line, p.id, s.id
"""


@lru_cache(maxsize=4096)
def patterns(text, lang, plural=False, *, verbatim=False):
    """The scanner's spelling, and the test for a passage. A verbatim test needs the exact text at that spelling."""
    original = spelling(text, lang, plural=plural and base_language(lang) == "en", compounds=True)
    matcher = re.compile(original, FLAGS)
    return matcher, re.compile(f"(?=(?-i:{re.escape(text)})){original}", FLAGS) if verbatim else matcher


def vocabulary(db, concepts):
    """Registered spellings by term ID, and the term IDs and name of each requested concept."""
    terms, names = {}, {}
    wanted = None if concepts is None else set(concepts)
    for r in db.execute("SELECT t.id, t.text, t.lang, c.id AS cid, c.name FROM terms t "
                        "JOIN concepts c ON c.id = t.concept_id ORDER BY c.id, t.lang, t.text"):
        if wanted is None or r["cid"] in wanted:
            terms[r["id"]] = (r["text"], r["lang"])
            names.setdefault(r["cid"], (r["name"], []))[1].append(r["id"])
    return terms, names


def literal_word(text, lang):
    """A word that every match contains, to skip most regular expressions. Unicode case folding rules it out."""
    return "" if spelling(text, lang).startswith("(?u:") else max(text.split(), key=len).translate(ASCII_LOWER)


def candidates(db, terms, names, *, lang, ids, word, path):
    """Pair each concept with the aligned passages whose source uses one of its names."""
    literals = {tid: literal_word(*term) for tid, term in terms.items()}
    exact = patterns(word, lang, verbatim=True)[1] if word else None
    wanted = None if ids is None else set(ids)

    def present(text, plurals):
        lower = text.translate(ASCII_LOWER)
        return {tid for tid, literal in literals.items()
                if literal in lower and patterns(*terms[tid], plurals)[1].search(text)}

    found = {cid: [] for cid in names}
    for pair in db.execute(PAIRS, {"lang": lang, "path": path}) if names else ():
        if (wanted is not None and pair["id"] not in wanted) or (exact and not exact.search(pair["text"])):
            continue
        plurals = bool(pair["plurals"])
        source = present(pair["source_text"] if pair["source_content"] is None else pair["source_content"], plurals)
        local = present(pair["text"] if pair["content"] is None else pair["content"], plurals) if source else ()
        for cid, (_, forms) in names.items():
            if source_terms := [tid for tid in forms if tid in source]:
                local_terms = [tid for tid in forms if tid in local and terms[tid][1] == pair["lang"]]
                found[cid].append((pair, source_terms, local_terms))
    for cid, pairs in found.items():
        for pair, source_terms, local_terms in pairs:
            row = dict(pair)
            row.update(plurals=bool(row["plurals"]),
                       consistent=None if row["consistent"] is None else bool(row["consistent"]))
            yield {"concept_id": cid, "concept": names[cid][0], **row,
                   "source_terms": source_terms, "local_terms": local_terms}


def prose_spans(policy, path, block, term_ids, terms, plurals, lang, successors):
    """Classify the match at its scanned line and column, before applying term status."""
    for term_id in term_ids:
        matcher = patterns(*terms[term_id], plurals)[0]
        for match, index, line, span in occurrences(block, matcher):
            decision = policy.decide(path, block, line, span, index, lang=lang, successor=successors.get(term_id))
            if decision["action"] not in {"keep", "unrelated"}:
                yield match.span()


def gap_rows(db, concepts, *, lang=None, ids=None, word=None, path=None, suggest=False):
    terms, names = vocabulary(db, concepts)
    successors = stored_history_names(db)
    rules = list(nodes(db, "Rule"))
    policies = {}
    for row in candidates(db, terms, names, lang=lang, ids=ids, word=word, path=path):
        cid = row["concept_id"]
        if cid not in policies:
            policies[cid] = Policy(rules, cid)
        policy = policies[cid]
        plurals = row.pop("plurals")
        local = Block(row["line"], row.pop("kind"), row["text"], json.loads(row.pop("literals") or "[]"),
                      row.pop("content"))
        if any(prose_spans(policy, row["path"], local, row.pop("local_terms"), terms, plurals, row["lang"], successors)):
            continue
        source = Block(row.pop("source_line"), row.pop("source_kind"), row["source_text"],
                       json.loads(row.pop("source_literals") or "[]"), row.pop("source_content"))
        source_path = row.pop("source_path")
        spans = sorted(set(prose_spans(policy, source_path, source, row.pop("source_terms"), terms,
                                       plurals, row.pop("source_lang"), successors)))
        if spans:
            if suggest:
                row.update(source_path=source_path, source_line=source.line, spellings=[])
                for a, b in candidate_spans(local, source, spans):
                    i = local.text.count("\n", 0, a)
                    start = local.text.rfind("\n", 0, a) + 1
                    line = local.scan_text.splitlines()[i]
                    decision = policy.decide(row["path"], local, line, (a-start, b-start), i, lang=row["lang"])
                    if decision["action"] not in {"keep", "unrelated"}:
                        row["spellings"].append(dict(spelling=local.text[a:b], line=local.line+i))
            row["source_spans"] = [list(span) for span in spans]
            yield row


def remaining_message(db, change=None, path=None):
    changes = db.execute("SELECT DISTINCT from_concept AS cid FROM changes WHERE :id IS NULL OR id = :id",
                         {"id": change})
    rows = gap_rows(db, [r["cid"] for r in changes], path=path if path != "." else None)
    n = len({row["id"] for row in rows})
    if n:
        label = "passage has" if n == 1 else "passages have"
        return f"{n} translated {label} no registered local spelling. Run review to propose and decide spellings."
    return ""


def find(db, *, concepts=None, lang=None, ids=None, word=None, limit=None, suggest=False):
    if limit is not None and limit < 0:
        raise ValueError("Use a nonnegative passage limit.")
    groups = {}
    shown = 0
    for row in gap_rows(db, concepts, lang=lang, ids=ids, word=word, suggest=suggest):
        cid, concept, language = row.pop("concept_id"), row.pop("concept"), row.pop("lang")
        group = groups.setdefault((cid, language), dict(concept_id=cid, concept=concept, lang=language,
                                                        count=0, passages=[]))
        group["count"] += 1
        if limit is None or shown < limit:
            row["marked_source"] = marked(row["source_text"], row["source_spans"])
            group["passages"].append(row)
            shown += 1
    return {"groups": list(groups.values())}


def successor_suggestions(db, change, lang):
    names = db.execute("SELECT DISTINCT t.text AS word, t.lang, c.from_concept AS cid FROM changes c "
                       "JOIN change_adopts a ON a.change_id = c.id JOIN terms t ON t.id = a.term_id "
                       "WHERE c.id = ? AND t.text = c.to_term ORDER BY t.lang", (change,)).fetchall()
    rules = list(nodes(db, "Rule"))
    suggestions = []
    for name in names:
        known = db.execute("SELECT text, status FROM terms WHERE concept_id = ? AND lang = ?",
                           (name["cid"], lang)).fetchall()
        if any(r["status"] == "preferred" for r in known):
            continue
        policy = Policy(rules, name["cid"])
        for p in db.execute("SELECT d.path, p.id, p.line, p.kind, p.text, p.literal_spans, p.content FROM passages p "
                            "JOIN documents d ON d.id = p.document_id WHERE d.lang = ? ORDER BY d.path, p.line", (lang,)):
            block = Block(p["line"], p["kind"], p["text"], json.loads(p["literal_spans"] or "[]"), p["content"])
            for word, i, line, span in glosses(block, name["word"], name["lang"]):
                if any(r["text"].casefold() == word.casefold() for r in known):
                    continue
                decision = policy.decide(p["path"], block, line, span, i, lang=lang)
                if decision["action"] not in {"keep", "unrelated"}:
                    suggestions.append(dict(spelling=word, concept_id=name["cid"], lang=lang,
                                            path=p["path"], line=p["line"] + i, passage=p["id"], text=line))
    return suggestions


def gaps(store, change_id=None, lang=None, limit=None, *, suggest=False):
    if suggest and not (change_id and lang):
        raise ValueError("Choose a change and language to suggest spellings.")
    with connect(store) as db:
        cid = None
        if change_id is not None:
            change = db.execute("SELECT from_concept AS cid FROM changes WHERE id = ?", (change_id,)).fetchone()
            if not change:
                raise ValueError(f"No such change: {change_id}")
            cid = change["cid"]
        result = find(db, concepts=[cid] if cid else None, lang=lang, limit=limit, suggest=suggest)
        if suggest:
            result["suggestions"] = successor_suggestions(db, change_id, lang)
        return result


def marked(text, spans):
    # Several registered forms can overlap. Mark their union in the transcript.
    merged = []
    for start, end in sorted(spans):
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    for start, end in reversed(merged):
        text = text[:start] + "[" + text[start:end] + "]" + text[end:]
    return text


def link_label(p):
    status = {True: "passed", False: "contradicted", None: "not recorded"}[p["consistent"]]
    return f'{p["method"]} ({p["basis"]}), content check {status}'


def print_gaps(result):
    for row in result.get("suggestions", []):
        print(f'Possible local successor: {row["spelling"]} ({row["path"]}, line {row["line"]})')
    if not result["groups"]:
        print("No missing local spellings found.")
    for group in result["groups"]:
        count = group["count"]
        print(f'{group["concept"]} ({group["lang"]}): {count} passage' + ("" if count == 1 else "s"))
        for p in group["passages"]:
            print(f'  {p["path"]}, line {p["line"]}: {p["text"]}')
            if p.get("spellings"):
                print("  Possible spellings:", ", ".join(dict.fromkeys(s["spelling"] for s in p["spellings"])))
            print("  Source:", p["marked_source"])
            print("  Link:", link_label(p) + ".", p["check"] or "")
