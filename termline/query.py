"""Read the plan, evidence subgraph and validation denominators from Relate."""
from collections import Counter, deque
from urllib.parse import unquote

from .graph import LABELS

ACTIONS = ("rename", "keep", "review", "unrelated")


def plan(db, change, lang=None):
    decision = db.execute("MATCH (c:Change {id:$id}) RETURN c.rev AS rev", {"id": change}).fetchall()
    if not decision:
        raise ValueError(f"No such change in the store: {change}")
    languages = sorted(row["lang"] for row in db.execute("MATCH (d:Document) RETURN DISTINCT d.lang AS lang"))
    if lang and lang not in languages:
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


def evidence(db, id):
    if not db.execute("MATCH (m:Mention {id:$id}) RETURN m", {"id": id}).fetchall():
        raise ValueError(f"No such mention in the store: {id}")
    queue = deque([("Mention", id)])
    visited = set()
    nodes, edges = [], []
    while queue:
        label, key = queue.popleft()
        if (label, key) in visited:
            continue
        if label not in LABELS:
            raise ValueError("Unexpected label in evidence subgraph")
        visited.add((label, key))
        params = {"id": key}
        props = db.execute(f"MATCH (n:{label} {{id:$id}}) RETURN properties(n) AS props", params).fetchone()["props"]
        nodes.append({"label": label, **props})
        for row in db.execute(f"MATCH (n:{label} {{id:$id}})-[e]->(b) RETURN labels(b) AS labels, "
                              "b.id AS id, type(e) AS rel, properties(e) AS props ORDER BY rel, id", params):
            target = (row["labels"][0], row["id"])
            edges.append({"from": [label, key], "rel": row["rel"], "to": list(target), **row["props"]})
            queue.append(target)
    return {"nodes": nodes, "edges": edges}


def stats(db):
    nodes = {r["label"]: r["n"] for r in db.execute(
        "MATCH (n) RETURN labels(n)[0] AS label, count(n) AS n ORDER BY label")}
    edges = {r["rel"]: r["n"] for r in db.execute(
        "MATCH ()-[e]->() RETURN type(e) AS rel, count(e) AS n ORDER BY rel")}
    ko_docs = db.execute("MATCH (d:Document {lang:$lang}) RETURN d.blocks AS blocks, d.aligned AS aligned, "
                         "d.paired AS paired", {"lang": "ko"}).fetchall()
    blocks = {r["id"] for r in db.execute("MATCH (:Mention)-[:IN]->(p:Passage {lang:$lang}) "
                                          "RETURN DISTINCT p.id AS id", {"lang": "ko"})}
    aligned = {r["id"] for r in db.execute("MATCH (p:Passage)-[:TRANSLATION_OF]->() RETURN p.id AS id")}
    return {"labels": nodes, "relationships": edges, "alignment": {
        "ko_documents": len(ko_docs), "paired_documents": sum(d["paired"] for d in ko_docs),
        "ko_blocks": sum(d["blocks"] for d in ko_docs),
        "paired_ko_blocks": sum(d["blocks"] for d in ko_docs if d["paired"]),
        "aligned_blocks": sum(d["aligned"] for d in ko_docs),
        "ko_old_blocks": len(blocks), "aligned_ko_old_blocks": len(blocks & aligned),
    }}


def development(plan_rows, audit_rows, rule_kinds):
    positions = {(unquote(r["path"]), r["line"], r["col"], r["surface"]): r for r in plan_rows}
    keeps = {"branch/url", "flag/option", "identifier", "api key", "code", "history"}
    counts = Counter()
    for a in audit_rows:
        counts["audited"] += 1
        if a["family"] != "master":
            counts["other_family"] += 1
            continue
        counts["eligible"] += 1
        r = positions.get((unquote(a["path"]), int(a["line"]), int(a["col"]), a["term"]))
        if r is None:
            continue
        counts["found"] += 1
        reference = a["review"]
        expected = "keep" if reference in keeps else "rename" if reference == "plain" else reference
        counts["same_action"] += r["action"] == expected
        kind = rule_kinds[r["rule"]]
        counts["same_category"] += ("plain" if kind == "node-role prose" else kind) == reference
        counts["predicted_keep"] += r["action"] == "keep"
        counts["confirmed_keep"] += r["action"] == expected == "keep"
    return dict(counts)
