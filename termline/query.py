"""Read the plan, evidence subgraph and validation denominators from Relate."""
from collections import deque
from functools import lru_cache
import hashlib
import re

from .graph import LABELS
from .agreement import capital, fit
from .resolve import FLAGS, spelling

ACTIONS = ("rename", "keep", "review", "unrelated")
# Characters before a mention that decide whether it opens a sentence.
HEAD = 128


def plan(db, change, lang=None, *, translation_links=True):
    decision = db.execute("MATCH (c:Change {id:$id}) RETURN c.rev AS rev, "
                          "c.translation_links AS links", {"id": change}).fetchall()
    if not decision:
        raise ValueError(f"No such change in the store: {change}")
    if not translation_links and decision[0]["rev"] and not decision[0]["links"]:
        raise ValueError("Scan this store again to compare translation-link decisions.")
    languages = sorted(row["lang"] for row in db.execute("MATCH (d:Document) RETURN DISTINCT d.lang AS lang"))
    if lang and lang not in languages and not db.execute(
        "MATCH (t:Term {lang:$lang}) RETURN t.id AS id LIMIT 1", {"lang": lang}
    ).fetchone():
        raise ValueError(f"Language absent from the store: {lang}")
    counts = {l: dict.fromkeys(ACTIONS, 0) for l in ([lang] if lang else languages)}
    predicate = "WHERE d.lang = $lang " if lang else ""
    params = {"change": change}
    if lang:
        params["lang"] = lang
    rows = db.execute(
        "MATCH (m:Mention)-[change_edge:FOR_CHANGE]->(:Change {id:$change}) "
        "MATCH (m)-[:IN]->(p:Passage)-[:IN]->(d:Document) " + predicate +
        "MATCH (m)-[decision:DECIDED_BY]->(r:Rule) MATCH (m)-[:REFERS_TO]->(c:Concept) "
        "OPTIONAL MATCH (m)-[:SUGGESTS]->(t:Term) "
        "RETURN m.id AS id, d.lang AS lang, d.path AS path, m.line AS line, m.col AS col, "
        "m.surface AS surface, m.scope AS scope, p.digest AS passage_hash, "
        "substring(p.text,m.end,12) AS tail, m.start <= $head AS whole, "
        "substring(p.text,CASE WHEN m.start > $head THEN m.start-$head ELSE 0 END,"
        "CASE WHEN m.start > $head THEN $head ELSE m.start END) AS head, "
        "CASE WHEN p.digest IS NULL THEN p.text END AS legacy_text, "
        "CASE WHEN $local THEN coalesce(decision.local_action,r.action) ELSE r.action END AS action, "
        "CASE WHEN $local THEN coalesce(decision.local_concept,c.name) ELSE c.name END AS concept, "
        "CASE WHEN $local THEN coalesce(decision.local_rule,r.id) ELSE r.id END AS rule, "
        "CASE WHEN $local AND decision.local_rule IS NOT NULL THEN decision.local_replacement "
        "WHEN r.action='rename' THEN coalesce(change_edge.replacement, t.text) ELSE t.text END AS replacement ORDER BY lang, path, line, col, id",
        {**params, "local": not translation_links, "head": HEAD}).fetchall()
    choices = {r["p"]["scope"]: r["p"] for r in db.execute(
        "MATCH (p:PassageDecision {change_id:$change}) WHERE coalesce(p.applied, '') = '' RETURN properties(p) AS p",
        {"change": change})}
    kept = {r["p"]["scope"]: r["p"] for r in db.execute(
        "MATCH (p:PassageDecision {action:'keep'}) RETURN properties(p) AS p")}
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
    return {"change": change, "rev": decision[0]["rev"], "counts": counts, "mentions": rows}


class Evidence:
    def __init__(self, db):
        @lru_cache(maxsize=8192)
        def fetch(label, key):
            if label not in LABELS:
                raise ValueError("Unexpected evidence label")
            params = {"id": key}
            row = db.execute(f"MATCH (n:{label} {{id:$id}}) RETURN properties(n) AS props", params).fetchone()
            if not row:
                raise ValueError(f"No such {label.lower()}: {key}")
            props = dict(row["props"])
            props.pop("vector", None)
            links = list(db.execute(f"MATCH (n:{label} {{id:$id}})-[e]->(b) RETURN labels(b)[0] AS label, "
                                    "b.id AS id, type(e) AS rel, properties(e) AS props ORDER BY rel, id", params))
            return {"label": label, **props}, links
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
    nodes = {r["label"]: r["n"] for r in db.execute(
        "MATCH (n) RETURN labels(n)[0] AS label, count(n) AS n ORDER BY label")}
    edges = {r["rel"]: r["n"] for r in db.execute(
        "MATCH ()-[e]->() RETURN type(e) AS rel, count(e) AS n ORDER BY rel")}
    alignment = {}
    for r in db.execute("MATCH (d:Document) RETURN d.lang AS lang, count(d) AS documents, "
                        "sum(d.blocks) AS blocks, sum(d.aligned) AS aligned"):
        alignment[r["lang"]] = {k: v for k, v in r.items() if k != "lang"}
    return {"labels": nodes, "relationships": edges, "alignment": alignment}
