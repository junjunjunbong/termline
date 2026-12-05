"""Durable human decisions over agent term proposals."""

from collections import defaultdict

from .graph import Graph, transaction, uid
from .similarity import Catalog, concept_vector, normalize


def saved_candidates(db, pid):
    return [(r["id"], r["score"]) for r in db.execute(
        "MATCH (:Proposal {id:$id})-[e:SIMILAR_TO]->(c:Concept) "
        "RETURN c.id AS id, e.score AS score ORDER BY score DESC, id", {"id": pid}
    )]


def assess(db, catalog, proposal):
    pid = proposal["id"]
    status, ranked = catalog.proposal_match(proposal["text"], proposal["definition"])
    if status != proposal["status"]:
        db.execute("MATCH (p:Proposal {id:$id}) SET p.status=$status", {"id": pid, "status": status})
    if dict(ranked) != dict(saved_candidates(db, pid)):
        db.execute("MATCH (:Proposal {id:$id})-[e:SIMILAR_TO]->() DELETE e", {"id": pid})
        db.execute(
            "UNWIND $rows AS row MATCH (p:Proposal {id:$id}), (c:Concept {id:row.id}) "
            "CREATE (p)-[:SIMILAR_TO {score:row.score, method:'vector, term neighbors and definition'}]->(c)",
            {"id": pid, "rows": [{"id": cid, "score": score} for cid, score in ranked]},
        )
    return status, ranked


def refresh_proposals(db):
    rows = db.execute("MATCH (p:Proposal) WHERE p.status <> 'approved' RETURN properties(p) AS p").fetchall()
    if rows:
        catalog = Catalog(db)
        for row in rows:
            assess(db, catalog, row["p"])


def propose(store, text, definition, lang, proposed_by):
    if not all(s and s.strip() for s in (text, lang, proposed_by)):
        raise ValueError("A proposal needs text, language and author")
    form = normalize(text)
    submission_id = uid("proposal", form, definition, lang, proposed_by)
    lang = normalize(lang)
    key = uid("proposal", form, lang)
    with transaction(store) as db:
        catalog = Catalog(db)
        prior = db.execute(
            "MATCH (p:Proposal {key:$key}) RETURN properties(p) AS p", {"key": key}
        ).fetchone()
        if prior:
            proposal = prior["p"]
        else:
            # Preserve older author-specific IDs so outstanding approvals still work.
            legacy = db.execute("MATCH (p:Proposal) WHERE p.key IS NULL "
                                "RETURN properties(p) AS p ORDER BY p.id")
            proposal = next((r["p"] for r in legacy if normalize(r["p"]["lang"]) == lang
                             and normalize(r["p"]["text"]) == form), None)
            if proposal is None:
                # Public IDs reproduce the first submission in saved transcripts.
                # The separate key makes later authors reuse that same record.
                proposal = dict(id=submission_id, text=text.strip(), definition=definition, proposed_by=proposed_by,
                                lang=lang, status="pending", key=key)
                db.execute("CREATE (p:Proposal) SET p += $props", {"props": proposal})
            else:
                db.execute("MATCH (p:Proposal {id:$id}) SET p.key=$key", {"id": proposal["id"], "key": key})
        pid = proposal["id"]
        if proposal["status"] == "approved":
            row = db.execute(
                "MATCH (:Proposal {id:$id})-[:BECAME]->(:Term)-[:NAMES]->(c:Concept) RETURN c.id AS id",
                {"id": pid},
            ).fetchone()
            ranked = [(row["id"], 1.0), *(pair for pair in saved_candidates(db, pid) if pair[0] != row["id"])]
            status = "existing"
        else:
            # Compare the original submission against today's vocabulary. A new
            # competing concept can make yesterday's confident match ambiguous.
            status, ranked = assess(db, catalog, proposal)
        similar = [
            {
                "concept_id": cid,
                "concept": catalog.concepts[cid]["name"],
                "preferred": catalog.preferred[cid].get(lang, catalog.concepts[cid]["name"]),
                "score": score,
            }
            for cid, score in ranked
        ]
    message = (
        "This already exists as " + similar[0]["preferred"] + "."
        if status == "existing" and similar
        else "Queued for vocabulary review."
    )
    return {"proposal_id": pid, "status": status, "similar": similar, "message": message}


def approve(store, proposal_id, concept_id=None):
    with transaction(store) as db:
        p = db.execute(
            "MATCH (p:Proposal {id:$id}) RETURN properties(p) AS p", {"id": proposal_id}
        ).fetchone()
        if not p:
            raise ValueError(f"No such proposal: {proposal_id}")
        p = p["p"]
        done = db.execute(
            "MATCH (:Proposal {id:$id})-[:BECAME]->(t:Term)-[:NAMES]->(c:Concept) "
            "RETURN t.id AS term_id, c.id AS concept_id",
            {"id": proposal_id},
        ).fetchone()
        if done:
            if concept_id and done["concept_id"] != concept_id:
                raise ValueError("Proposal already approved for a different concept")
            return dict(done)
        catalog = Catalog(db)
        if concept_id and concept_id not in catalog.concepts:
            raise ValueError(f"No such concept: {concept_id}")
        if not concept_id and p["status"] == "existing":
            status, ranked = catalog.proposal_match(p["text"], p["definition"])
            if status == "existing":
                concept_id = ranked[0][0]
        cid = concept_id or uid("c", p["lang"], normalize(p["text"]))
        if cid not in catalog.concepts:
            concept = dict(
                id=cid, name=p["text"], definition=p["definition"], status="active", proposal_id=p["id"]
            )
            db.execute("CREATE (c:Concept) SET c += $props", {"props": concept})
        else:
            concept = catalog.concepts[cid]
        tid = uid("t", cid, p["lang"], normalize(p["text"]))
        words = [t["text"] for t in catalog.terms[cid]]
        if not any(t["id"] == tid for t in catalog.terms[cid]):
            status = "allowed" if p["lang"] in catalog.preferred[cid] else "preferred"
            props = dict(
                id=tid,
                text=p["text"],
                lang=p["lang"],
                status=status,
                note="Approved proposal",
                source_id="",
                concept_id=cid,
            )
            db.execute(
                "MATCH (c:Concept {id:$id}) CREATE (t:Term)-[:NAMES]->(c) SET t += $props",
                {"id": cid, "props": props},
            )
            db.execute(
                "MATCH (a:Term {id:$id})-[:NAMES]->(c)<-[:NAMES]-(b:Term) "
                "WHERE b.lang <> a.lang AND b.status = 'preferred' MERGE (a)-[:TRANSLATES]->(b)",
                {"id": tid},
            )
            words.append(p["text"])
        db.execute(
            "MATCH (c:Concept {id:$id}) SET c.vector=$vec",
            {"id": cid, "vec": concept_vector(concept, words)},
        )
        db.execute(
            "MATCH (p:Proposal {id:$p}), (t:Term {id:$t}) CREATE (p)-[:BECAME]->(t) SET p.status='approved'",
            {"p": proposal_id, "t": tid},
        )
    return {"term_id": tid, "concept_id": cid}


def restore(db, graph):
    """Reapply stored approvals to a new CSV build. CSV edits to a form take precedence."""
    if not db.execute("MATCH (p:Proposal) RETURN p.id AS id LIMIT 1").fetchone():
        return
    previous = Graph.read(db, {"Proposal", "Term", "Concept"})
    graph.nodes["Proposal"].update(previous.nodes["Proposal"])
    adopted = previous.edges["Proposal", "BECAME", "Term"]
    adopted_ids = sorted(
        {tid for _, tid in adopted},
        key=lambda tid: (previous.nodes["Term"][tid]["status"] != "preferred", tid),
    )
    restored = []
    for tid in adopted_ids:
        t = previous.nodes["Term"][tid]
        cid = t["concept_id"]
        if cid not in graph.nodes["Concept"]:
            c = previous.nodes["Concept"][cid]
            if not c.get("proposal_id"):
                raise ValueError(f"Approved term references removed concept {cid}")
            graph.node("Concept", **c)
        if tid not in graph.nodes["Term"]:
            lang_has_preferred = any(
                other["lang"] == t["lang"] and other["status"] == "preferred" and other["concept_id"] == cid
                for other in graph.nodes["Term"].values()
            )
            graph.node("Term", **{**t, "status": "allowed" if lang_has_preferred else "preferred"})
            restored.append(tid)
        graph.edge("Term", "NAMES", "Concept", tid, cid)
    for edge in (
        ("Proposal", "BECAME", "Term"),
        ("Proposal", "SIMILAR_TO", "Concept"),
    ):
        for (a, b), props in previous.edges[edge].items():
            if a in graph.nodes[edge[0]] and b in graph.nodes[edge[2]]:
                graph.edge(*edge, a, b, **props)
    for tid in restored:
        t = graph.nodes["Term"][tid]
        for peer in graph.nodes["Term"].values():
            if (
                peer["concept_id"] == t["concept_id"]
                and peer["lang"] != t["lang"]
                and peer["status"] == "preferred"
            ):
                graph.edge("Term", "TRANSLATES", "Term", tid, peer["id"])
    words = defaultdict(list)
    for t in graph.nodes["Term"].values():
        words[t["concept_id"]].append(t["text"])
    for cid, c in graph.nodes["Concept"].items():
        c["vector"] = concept_vector(c, words[cid])
