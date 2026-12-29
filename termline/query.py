"""Read the plan, evidence subgraph and validation denominators from the store."""
from collections import Counter, deque
from functools import lru_cache
import hashlib
import re

from .graph import EDGES, LABELS, TABLES, edge_tables, edges, nodes
from .agreement import capital, fit
from .resolve import FLAGS, spelling

ACTIONS = ("rename", "keep", "review", "unrelated")
# Characters before a mention that decide whether it opens a sentence.
HEAD = 128


def plan(db, change, lang=None, *, translation_links=True):
    decision = db.execute("SELECT rev, translation_links AS links FROM changes WHERE id = ?", (change,)).fetchone()
    if not decision:
        raise ValueError(f"No such change in the store: {change}")
    if not translation_links and decision["rev"] and not decision["links"]:
        raise ValueError("Scan this store again to compare translation-link decisions.")
    languages = [row["lang"] for row in db.execute("SELECT DISTINCT lang FROM documents ORDER BY lang")]
    if lang and lang not in languages and not db.execute("SELECT 1 FROM terms WHERE lang = ? LIMIT 1", (lang,)).fetchone():
        raise ValueError(f"Language absent from the store: {lang}")
    counts = {l: dict.fromkeys(ACTIONS, 0) for l in ([lang] if lang else languages)}
    # Without translation links, a decision made from a source passage gives way to the local one it replaced.
    rows = [dict(row) for row in db.execute(f"""
        SELECT m.id, d.lang, d.path, m.line, m.col, m.surface, m.scope, p.digest AS passage_hash,
               substr(p.text, m."end" + 1, 12) AS tail, m.start <= :head AS whole,
               substr(p.text, max(m.start - :head, 0) + 1, min(m.start, :head)) AS head,
               CASE WHEN p.digest IS NULL THEN p.text END AS legacy_text,
               CASE WHEN :local THEN coalesce(m.decision_local_action, r.action) ELSE r.action END AS action,
               CASE WHEN :local THEN coalesce(m.decision_local_concept, c.name) ELSE c.name END AS concept,
               CASE WHEN :local THEN coalesce(m.decision_local_rule, r.id) ELSE r.id END AS rule,
               CASE WHEN :local AND m.decision_local_rule IS NOT NULL THEN m.decision_local_replacement
                    WHEN r.action = 'rename' THEN coalesce(link.replacement, t.text)
                    ELSE t.text END AS replacement
        FROM mention_changes link
        JOIN mentions m ON m.id = link.mention_id
        JOIN passages p ON p.id = m.passage_id
        JOIN documents d ON d.id = p.document_id
        JOIN rules r ON r.id = m.rule_id
        JOIN concepts c ON c.id = m.concept_id
        LEFT JOIN terms t ON t.id = m.suggested_term_id
        WHERE link.change_id = :change {"AND d.lang = :lang" if lang else ""}
        ORDER BY d.lang, d.path, m.line, m.col, m.id""",
        {"change": change, "lang": lang, "local": not translation_links, "head": HEAD})]
    choices = {r["scope"]: r for r in db.execute(
        "SELECT scope, action, replacement FROM passage_decisions "
        "WHERE change_id = ? AND coalesce(applied, '') = '' ORDER BY id", (change,))}
    kept = {r["scope"]: r for r in db.execute(
        "SELECT scope, action, replacement FROM passage_decisions WHERE action = 'keep' ORDER BY id")}
    for row in rows:
        scope = row.pop("scope")
        choice = choices.get(scope) or kept.get(scope)
        if choice:
            row.update(action=choice["action"], rule="human/" + choice["action"],
                       replacement=choice["replacement"] or None)
        tail, head, whole = row.pop("tail"), row.pop("head"), row.pop("whole")
        if row["action"] == "rename" and row["replacement"]:
            edit = fit(row["surface"], row["replacement"], row["lang"],
                       capitalized=capital(row["surface"], head, whole), tail=tail or "")
            if edit != (row["surface"], row["replacement"]):
                row["edit"] = dict(zip(("surface", "replacement"), edit))
        legacy = row.pop("legacy_text")
        if legacy is not None:
            row["passage_hash"] = hashlib.sha256(legacy.encode()).hexdigest()
        counts[row["lang"]][row["action"]] += 1
    return {"change": change, "rev": decision["rev"], "counts": counts, "mentions": rows}


class Evidence:
    def __init__(self, db):
        @lru_cache(maxsize=8192)
        def fetch(label, key):
            if label not in LABELS:
                raise ValueError("Unexpected evidence label")
            props = next(nodes(db, label, "WHERE id = ?", (key,)), None)
            if props is None:
                raise ValueError(f"No such {label.lower()}: {key}")
            props.pop("vector", None)
            links = [{"label": edge[2], "id": target, "rel": edge[1], "props": values}
                     for edge in EDGES if edge[0] == label for _, target, values in edges(db, edge, key)]
            return {"label": label, **props}, sorted(links, key=lambda link: (link["rel"], link["id"]))
        self.fetch = fetch

    def why(self, mention_id):
        queue = deque([("Mention", mention_id)])
        visited = set()
        nodes, edges = [], []
        while queue:
            key = queue.popleft()
            if key in visited:
                continue
            visited.add(key)
            node, links = self.fetch(*key)
            nodes.append(node)
            for link in links:
                target = (link["label"], link["id"])
                edges.append({"from": list(key), "rel": link["rel"], "to": list(target), **link["props"]})
                queue.append(target)
        return {"nodes": nodes, "edges": edges}


def evidence(db, id):
    return Evidence(db).why(id)


def source_highlights(graph, change):
    """Code-point spans of the adopted name in each aligned source passage."""
    terms = {tuple(e["to"]) for e in graph["edges"] if e["from"] == ["Change", change] and e["rel"] == "ADOPTS"}
    sources = {e["to"][1] for e in graph["edges"] if e["rel"] == "TRANSLATION_OF"}
    names = [n for n in graph["nodes"] if (n["label"], n["id"]) in terms]
    spans = {}
    for p in graph["nodes"]:
        if p["label"] == "Passage" and p["id"] in sources:
            patterns = [spelling(n["text"], p["lang"], plural=p["lang"] == "en")
                        for n in names if n["lang"] == p["lang"]]
            if patterns:
                spans[p["id"]] = [m.span() for m in re.finditer("|".join(patterns), p["text"], FLAGS)]
    return spans


def stats(db):
    labels = {label: db.execute(f"SELECT count(*) FROM {TABLES[label]}").fetchone()[0] for label in sorted(LABELS)}
    relationships = Counter()
    for edge in sorted(EDGES, key=lambda edge: edge[1]):
        relationships[edge[1]] += db.execute(f"SELECT count(*) FROM {edge_tables(edge)[2]}").fetchone()[0]
    alignment = {r["lang"]: {k: r[k] for k in ("documents", "blocks", "aligned")} for r in db.execute(
        "SELECT lang, count(*) AS documents, coalesce(sum(blocks), 0) AS blocks, coalesce(sum(aligned), 0) AS aligned "
        "FROM documents GROUP BY lang ORDER BY lang")}
    return {"labels": {k: n for k, n in labels.items() if n},
            "relationships": {k: n for k, n in relationships.items() if n}, "alignment": alignment}
