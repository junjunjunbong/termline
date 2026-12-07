"""Find aligned passages that lack a registered local spelling."""

import json
import re
from functools import lru_cache

from .graph import connect
from .korean import HANGUL, PARTICLES, RIGHT_BOUNDARY, base_language
from .markdown import Block, occurrences
from .spellings import candidate_spans, glosses
from .resolve import FLAGS, Policy, spelling, stored_history_names


# Sparse stores retain the passage text but omit mentions of preferred and
# allowed forms. Test both sides in Relate against the same NAMES vocabulary.
# USES is narrower: it records evidence eligible for a rename.
CANDIDATES = """
MATCH (t:Term)-[:NAMES]->(c:Concept)
WHERE $concepts IS NULL OR c.id IN $concepts
WITH c, collect({id:t.id, lang:t.lang, pattern:$patterns[t.id], plural:$plurals[t.id]}) AS forms
MATCH (p:Passage)-[link:TRANSLATION_OF]->(s:Passage)-[:IN]->(sd:Document), (p)-[:IN]->(d:Document)
WHERE ($lang IS NULL OR d.lang=$lang) AND ($ids IS NULL OR p.id IN $ids)
  AND ($word IS NULL OR p.text =~ $word)
  AND ($path IS NULL OR d.project_path=$path OR d.project_path STARTS WITH $path + '/')
WITH c, forms, p, s, d, sd, link, coalesce(d.english_plurals, true) AS plurals
WITH c, forms, p, s, d, sd, link, plurals, [f IN forms WHERE coalesce(s.content, s.text) =~
    CASE WHEN plurals THEN f.plural ELSE f.pattern END | f.id] AS source_terms
WHERE size(source_terms)>0
RETURN c.id AS concept_id, c.name AS concept, d.lang AS lang, d.path AS path,
       p.id AS id, p.line AS line, p.kind AS kind, p.text AS text, s.id AS source_id,
       p.literal_spans AS literals, s.literal_spans AS source_literals, p.content AS content, s.content AS source_content,
       sd.path AS source_path, sd.lang AS source_lang, s.line AS source_line, s.kind AS source_kind, s.text AS source_text,
       source_terms, plurals, [f IN forms WHERE f.lang=d.lang AND coalesce(p.content, p.text) =~
           CASE WHEN plurals THEN f.plural ELSE f.pattern END | f.id] AS local_terms,
       link.method AS method, link.basis AS basis, link.consistent AS consistent, link.check AS check
ORDER BY concept_id, lang, path, line, id
"""


@lru_cache(maxsize=4096)
def patterns(text, lang, plural=False, *, verbatim=False):
    """Render scanner boundaries as consuming boundaries for Relate's regex engine."""
    original = spelling(text, lang, plural=plural and base_language(lang) == "en", compounds=True)
    unicode_words = original.startswith("(?u:")
    inner = original[4:-1] if unicode_words else original
    word = r"\p{L}\p{N}_" if unicode_words else "a-zA-Z0-9_"
    left = right = ""
    if inner.startswith(r"(?<!\w)"):
        inner = inner.removeprefix(r"(?<!\w)")
        left = f"(?:^|[^{word}])"
    if inner.endswith(r"(?!\w)"):
        inner = inner.removesuffix(r"(?!\w)")
        right = f"(?:$|[^{word}])"
    # A single Hangul syllable keeps its particle boundary, even in compound mode.
    if inner.startswith(f"(?<!{HANGUL})"):
        inner = inner.removeprefix(f"(?<!{HANGUL})").removesuffix(RIGHT_BOUNDARY)
        other = "[^" + HANGUL[1:]
        left, right = f"(?:^|{other})", f"(?:{PARTICLES})(?:$|{other})"
    flags = "i" if unicode_words else "i-u"
    body = re.escape(text) if verbatim else f"(?{flags}:{inner})"
    return re.compile(original, FLAGS), f"(?s).*{left}{body}{right}.*"


def vocabulary(db, concepts):
    terms = {r["id"]: (r["text"], r["lang"]) for r in db.execute(
        "MATCH (t:Term)-[:NAMES]->(c:Concept) WHERE $concepts IS NULL OR c.id IN $concepts "
        "RETURN t.id AS id, t.text AS text, t.lang AS lang", {"concepts": concepts})}
    return terms, {"concepts": concepts, "patterns": {k: patterns(*v)[1] for k, v in terms.items()},
                   "plurals": {k: patterns(*v, True)[1] for k, v in terms.items()}}


def prose_spans(policy, path, block, term_ids, terms, plurals, lang, successors):
    """Classify the match at its scanned line and column, before applying term status."""
    for term_id in term_ids:
        matcher = patterns(*terms[term_id], plurals)[0]
        for match, index, line, span in occurrences(block, matcher):
            decision = policy.decide(path, block, line, span, index, lang=lang, successor=successors.get(term_id))
            if decision["action"] not in {"keep", "unrelated"}:
                yield match.span()


def gap_rows(db, concepts, *, lang=None, ids=None, word=None, path=None, suggest=False):
    terms, params = vocabulary(db, concepts)
    successors = stored_history_names(db)
    params.update(lang=lang, ids=ids, path=path, word=patterns(word, lang, verbatim=True)[1] if word else None)
    rules = [r["rule"] for r in db.execute("MATCH (r:Rule) RETURN properties(r) AS rule")]
    policies = {}
    for row in db.execute(CANDIDATES, params):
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
    changes = db.execute("MATCH (c:Change) WHERE $id IS NULL OR c.id=$id "
                         "RETURN DISTINCT c.from_concept AS cid", {"id": change})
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
    names = list(db.execute("MATCH (c:Change {id:$change})-[:ADOPTS]->(t:Term) "
                       "WHERE t.text=c.to_term RETURN DISTINCT t.text AS word, t.lang AS lang, "
                       "c.from_concept AS cid", {"change": change}))
    rules = [r["rule"] for r in db.execute("MATCH (r:Rule) RETURN properties(r) AS rule")]
    suggestions = []
    for name in names:
        known = db.execute("MATCH (t:Term {concept_id:$cid,lang:$lang}) RETURN t.text AS text, t.status AS status",
                           {"cid": name["cid"], "lang": lang})
        known = list(known)
        if any(r["status"] == "preferred" for r in known):
            continue
        policy = Policy(rules, name["cid"])
        for row in db.execute("MATCH (p:Passage)-[:IN]->(d:Document {lang:$lang}) "
                              "RETURN d.path AS path, properties(p) AS passage ORDER BY d.path, p.line",
                              {"lang": lang}):
            p = row["passage"]
            block = Block(p["line"], p["kind"], p["text"], json.loads(p.get("literal_spans") or "[]"),
                          p.get("content"))
            for word, i, line, span in glosses(block, name["word"], name["lang"]):
                if any(r["text"].casefold() == word.casefold() for r in known):
                    continue
                decision = policy.decide(row["path"], block, line, span, i, lang=lang)
                if decision["action"] not in {"keep", "unrelated"}:
                    suggestions.append(dict(spelling=word, concept_id=name["cid"], lang=lang,
                                            path=row["path"], line=p["line"] + i, passage=p["id"], text=line))
    return suggestions


def gaps(store, change_id=None, lang=None, limit=None, *, suggest=False):
    if suggest and not (change_id and lang):
        raise ValueError("Choose a change and language to suggest spellings.")
    with connect(store) as db:
        cid = None
        if change_id is not None:
            change = db.execute("MATCH (c:Change {id:$id}) RETURN c.from_concept AS cid",
                                {"id": change_id}).fetchone()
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
