"""The local decisions and graph inputs needed to replay translation resolution."""

from importlib.metadata import version

from .graph import Graph
from .resolve import TRANSLATION_STATEMENTS


def translation_graph(db):
    # Include every plan mention so totals can be read back from the database.
    # Only translated passages containing mentions and their sources need text.
    graph = Graph.read(db, {"Mention", "Rule", "Term", "Concept", "Change", "PassageDecision"})
    for row in db.execute("""
        MATCH (m:Mention)-[i:IN]->(p:Passage)-[e:TRANSLATION_OF]->(s:Passage)
        RETURN m.id AS mid, properties(i) AS location, properties(p) AS passage,
               properties(e) AS link, properties(s) AS source
    """):
        pid = graph.node("Passage", **row["passage"])
        sid = graph.node("Passage", **row["source"])
        graph.edge("Mention", "IN", "Passage", row["mid"], pid, **row["location"])
        link = row["link"]
        # Before consistency checks were recorded, all saved pairs were eligible.
        link.setdefault("consistent", True)
        graph.edge("Passage", "TRANSLATION_OF", "Passage", pid, sid, **link)
    for row in db.execute("""
        MATCH (:Mention)-[:IN]->(:Passage)-[:TRANSLATION_OF]->(s:Passage)-[u:USES]->(t:Term)
        RETURN DISTINCT s.id AS src, t.id AS dst, properties(u) AS props
    """):
        graph.edge("Passage", "USES", "Term", row["src"], row["dst"], **row["props"])
    nodes = graph.nodes
    planned = {mid for mid, _ in graph.edges["Mention", "FOR_CHANGE", "Change"]}
    aligned = {mid for mid, _ in graph.edges["Mention", "IN", "Passage"]}
    nodes["Mention"] = {mid: nodes["Mention"][mid] for mid in planned | aligned}
    decisions = graph.edges["Mention", "DECIDED_BY", "Rule"]
    referents = graph.edges["Mention", "REFERS_TO", "Concept"]
    suggestions = graph.edges["Mention", "SUGGESTS", "Term"]
    forms = dict(graph.edges["Mention", "HAS_FORM", "Term"].keys())
    current_refs = dict(referents.keys())
    current_suggestions = dict(suggestions.keys())
    unplanned = {}
    for (mid, rid), decision in list(decisions.items()):
        if mid in aligned and mid not in planned:
            target = current_suggestions.get(mid)
            unplanned[mid] = dict(rule=rid, action=nodes["Rule"][rid]["action"],
                                  concept=nodes["Concept"][current_refs[mid]]["name"],
                                  replacement=nodes["Term"][target]["text"] if target else None)
        if "local_rule" not in decision:
            continue
        rule = nodes["Rule"][decision["local_rule"]]
        form = nodes["Term"][forms[mid]]
        cid = rule.get("referent_id") or form["concept_id"]
        if (nodes["Concept"][cid]["name"], rule["action"]) != (decision["local_concept"], decision["local_action"]):
            raise ValueError("The recorded local decision does not match its vocabulary.")
        del decisions[mid, rid], referents[mid, current_refs[mid]]
        decisions[mid, rule["id"]] = {}
        referents[mid, cid] = {}
        if mid in current_suggestions:
            del suggestions[mid, current_suggestions[mid]]
        if decision.get("local_replacement") is not None:
            target = nodes["Mention"][mid]["target_term"]
            if nodes["Term"][target]["text"] != decision["local_replacement"]:
                raise ValueError("The recorded local suggestion does not match its term.")
            suggestions[mid, target] = {}

    for concept in nodes["Concept"].values():
        concept.pop("vector", None)

    relations = {"IN", "TRANSLATION_OF", "USES", "DECIDED_BY", "REFERS_TO", "HAS_FORM",
                 "SUGGESTS", "FOR_CHANGE", "ADOPTS", "NAMES", "REVIEWED_BY"}
    edges = {}
    for (src, rel, dst), pairs in graph.edges.items():
        if rel not in relations:
            continue
        rows = [{"src": a, "dst": b, "props": props} for (a, b), props in sorted(pairs.items())
                if a in nodes[src] and b in nodes[dst]]
        if rows:
            edges[rel] = rows
    return {
        "relate_version": version("relate-db"),
        "statements": TRANSLATION_STATEMENTS,
        "unplanned": unplanned,
        "nodes": {label: [rows[k] for k in sorted(rows)] for label, rows in nodes.items() if rows},
        "edges": edges,
    }
