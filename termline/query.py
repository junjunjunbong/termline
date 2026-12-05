"""Read the plan, evidence subgraph and validation denominators from Relate."""
from collections import deque
from functools import lru_cache

from .graph import LABELS

ACTIONS = ("rename", "keep", "review", "unrelated")


def plan(db, change, lang=None):
    decision = db.execute("MATCH (c:Change {id:$id}) RETURN c.rev AS rev", {"id": change}).fetchall()
    if not decision:
        raise ValueError(f"No such change in the store: {change}")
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
        "MATCH (m:Mention)-[:FOR_CHANGE]->(:Change {id:$change}) "
        "MATCH (m)-[:IN]->(p:Passage)-[:IN]->(d:Document) " + predicate +
        "MATCH (m)-[:DECIDED_BY]->(r:Rule) MATCH (m)-[:REFERS_TO]->(c:Concept) "
        "OPTIONAL MATCH (m)-[:SUGGESTS]->(t:Term) "
        "RETURN m.id AS id, d.lang AS lang, d.path AS path, m.line AS line, m.col AS col, "
        "m.surface AS surface, r.action AS action, c.name AS concept, r.id AS rule, t.text AS replacement "
        "ORDER BY lang, path, line, col", params).fetchall()
    for row in rows:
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
