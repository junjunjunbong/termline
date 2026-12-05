"""Durable human decisions over agent term proposals."""

from collections import defaultdict
from datetime import date

from .decisions import edit
from .graph import Graph, uid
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
    changed = {}
    rows = db.execute("MATCH (p:Proposal) WHERE p.status IN ['pending', 'existing'] RETURN properties(p) AS p").fetchall()
    if rows:
        catalog = Catalog(db)
        for row in rows:
            p = row["p"]
            status, _ = assess(db, catalog, p)
            if status != p["status"]:
                changed[p["id"]] = status
    return changed


def propose(store, text, definition, lang, proposed_by):
    if not all(s and s.strip() for s in (text, lang, proposed_by)):
        raise ValueError("A proposal needs text, language and author")
    form = normalize(text)
    submission_id = uid("proposal", form, definition, lang, proposed_by)
    lang = normalize(lang)
    key = uid("proposal", form, lang)
    with edit(store) as (project, db, save):
        catalog = Catalog(db)
        rows = db.execute("MATCH (p:Proposal) WHERE p.key=$key OR p.key IS NULL "
                          "RETURN properties(p) AS p ORDER BY p.id", {"key": key})
        siblings = [r["p"] for r in rows if normalize(r["p"]["lang"]) == lang
                    and normalize(r["p"]["text"]) == form]
        meaning = normalize(definition or "")
        proposal = next((p for p in siblings if normalize(p["definition"] or "") == meaning), None)
        # A name-only inquiry can retrieve a unique, already reviewed decision.
        if not meaning and proposal is None and len(siblings) == 1 and siblings[0]["status"] in {"approved", "rejected"}:
            proposal = siblings[0]
        if proposal is None:
            # Public IDs reproduce the first submission in saved transcripts.
            proposal = dict(id=submission_id, text=text.strip(), definition=definition or "",
                            proposed_by=proposed_by.strip(), lang=lang, status="pending", key=key)
            db.execute("CREATE (p:Proposal) SET p += $props", {"props": proposal})
        else:
            authors = (proposal["proposed_by"] or "").split("; ")
            additions = [author for author in proposed_by.strip().split("; ") if author not in authors]
            if additions and normalize(proposal["definition"] or "") == meaning:
                proposal["proposed_by"] = "; ".join(filter(None, [*authors, *additions]))
                db.execute("MATCH (p:Proposal {id:$id}) SET p.proposed_by=$authors",
                           {"id": proposal["id"], "authors": proposal["proposed_by"]})
        pid = proposal["id"]
        waiting = any(p["id"] != pid and p["status"] == "pending" for p in siblings)
        if proposal["status"] == "rejected":
            persist(project, db, save, pid)
            return {"proposal_id": pid, "status": "rejected", "similar": [], "message": "Rejected by a reviewer."}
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
        persist(project, db, save, pid)
    message = (
        "This already exists as " + similar[0]["preferred"] + "."
        if status == "existing" and similar
        else "Queued for vocabulary review."
    )
    if status == "pending" and len(catalog.active_owners(text)) == 1:
        message = "The name already exists, but the definition differs. Queued for vocabulary review."
    if waiting:
        message += " Another proposal with the same name is waiting for review."
    return {"proposal_id": pid, "status": status, "similar": similar, "message": message}


def approve(store, proposal_id, concept_id=None, *, text=None, definition=None, force_new=False, pending_only=False,
            decided_by=""):
    with edit(store) as (project, db, save):
        p = db.execute(
            "MATCH (p:Proposal {id:$id}) RETURN properties(p) AS p", {"id": proposal_id}
        ).fetchone()
        if not p:
            raise ValueError(f"No such proposal: {proposal_id}")
        p = p["p"]
        if pending_only and p["status"] not in ("pending", "existing"):
            raise ValueError("This proposal is no longer pending.")
        if p["status"] == "rejected":
            raise ValueError("Proposal was rejected.")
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
        edited = text is not None or definition is not None
        if edited:
            text = p["text"] if text is None else text.strip()
            definition = p["definition"] if definition is None else definition.strip()
            if not text or not definition:
                raise ValueError("Edited wording needs a term and definition.")
            p.update(text=text, definition=definition)
        if pending_only and edited:
            owners = {cid for cid, term in catalog.exact[normalize(p["text"])] if term["lang"] == p["lang"]}
            if owners and concept_id not in owners:
                if concept_id or len(owners) > 1:
                    raise ValueError("Choose the existing concept that owns this spelling.")
                concept_id, = owners
            if owners:
                force_new = False
        if not force_new and not concept_id and p["status"] == "existing":
            status, ranked = catalog.proposal_match(p["text"], p["definition"])
            if status == "existing":
                concept_id = ranked[0][0]
        cid = concept_id or uid("c", p["lang"], normalize(p["text"]))
        if not concept_id and cid in catalog.concepts and p["status"] == "pending":
            # A reviewer can adopt independent definitions of a homonym.
            cid = uid("c", p["lang"], normalize(p["text"]), normalize(p["definition"]))
        if cid not in catalog.concepts:
            concept = dict(
                id=cid, name=p["text"], definition=p["definition"], status="active", proposal_id=p["id"]
            )
            db.execute("CREATE (c:Concept) SET c += $props", {"props": concept})
        else:
            concept = catalog.concepts[cid]
        if force_new and cid in catalog.concepts:
            raise ValueError("This concept already exists. Choose it as the merge target.")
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
            from .project import translation_pairs
            pairs = translation_pairs([*catalog.terms[cid], props])
            db.execute("MATCH (:Concept {id:$id})<-[:NAMES]-(:Term)-[e:TRANSLATES]->(:Term) DELETE e", {"id": cid})
            db.execute("UNWIND $rows AS row MATCH (a:Term {id:row.a}), (b:Term {id:row.b}) "
                       "CREATE (a)-[:TRANSLATES]->(b)", {"rows": [{"a": a, "b": b} for a, b in pairs]})
            words.append(p["text"])
        db.execute(
            "MATCH (c:Concept {id:$id}) SET c.vector=$vec",
            {"id": cid, "vec": concept_vector(concept, words)},
        )
        db.execute(
            "MATCH (p:Proposal {id:$p}), (t:Term {id:$t}) CREATE (p)-[:BECAME]->(t) SET p.status='approved'",
            {"p": proposal_id, "t": tid},
        )
        decision = ("edit-" if edited else "") + ("merge" if concept_id else "add")
        db.execute("MATCH (p:Proposal {id:$id}) SET p.decision=$decision, p.decided_on=$day, "
                   "p.edited_text=$text, p.edited_definition=$definition, p.decided_by=$person", {
                       "id": proposal_id, "decision": decision, "day": date.today().isoformat(), "person": decided_by,
                       "text": text if edited else "", "definition": definition if edited else ""})
        persist(project, db, save, proposal_id)
        changed = refresh_proposals(db)
        if changed and project is not None:
            rows = project.read("proposals")
            for row in rows:
                row["status"] = changed.get(row["id"], row["status"])
            save("proposals", rows)
    return {"term_id": tid, "concept_id": cid}


def persist(project, db, save, pid, *, migration=None):
    """Copy the original submission, the human choice and its adopted spelling to CSV."""
    if project is None:
        return
    from .project import HEADERS
    p = db.execute("MATCH (p:Proposal {id:$id}) RETURN properties(p) AS p", {"id": pid}).fetchone()["p"]
    row = {key: p.get(key) or "" for key in HEADERS["proposals"].split(",")}
    rows = migration if migration is not None else {r["id"]: r for r in project.read("proposals")}
    row["date"] = row["date"] or rows.get(pid, {}).get("date") or date.today().isoformat()
    if row["status"] == "approved":
        adopted = db.execute("MATCH (:Proposal {id:$id})-[:BECAME]->(t:Term)-[:NAMES]->(c:Concept) "
                             "RETURN properties(t) AS t, properties(c) AS c", {"id": pid}).fetchone()
        t, c = adopted["t"], adopted["c"]
        row.update(term_id=t["id"], concept_id=c["id"])
        row["decision"] = row["decision"] or ("add" if c.get("proposal_id") == pid else "merge")
        concepts, terms = project.read("concepts"), project.read("terms")
        if not any(r["id"] == c["id"] for r in concepts):
            save("concepts", [*concepts, {k: c[k] for k in HEADERS["concepts"].split(",")}])
        if not any(r["concept_id"] == c["id"] and r["lang"] == t["lang"] and
                   normalize(r["text"]) == normalize(t["text"]) for r in terms):
            save("terms", [*terms, {k: t.get(k, "") for k in HEADERS["terms"].split(",")}])
    if rows.get(pid) != row:
        rows[pid] = row
        if migration is None:
            save("proposals", list(rows.values()))


def migrate_legacy(project, db, save=None):
    if not (project.vocab / "proposals.csv").exists():
        publish = save or project.save
        rows = {}
        for row in db.execute("MATCH (p:Proposal) RETURN p.id AS id ORDER BY id").fetchall():
            persist(project, db, publish, row["id"], migration=rows)
        # The ledger marks migration complete. Publish it after all adopted terms are on disk.
        if rows:
            publish("proposals", list(rows.values()))


def reject(store, proposal_id, *, from_review=False, decided_by=""):
    with edit(store) as (project, db, save):
        row = db.execute("MATCH (p:Proposal {id:$id}) RETURN p.status AS status", {"id": proposal_id}).fetchone()
        reviewable = ("pending", "existing", "rejected") if from_review else ("pending", "rejected")
        if not row or row["status"] not in reviewable:
            raise ValueError("Expected a pending proposal.")
        if row["status"] == "rejected":
            return {"proposal_id": proposal_id, "status": "rejected"}
        db.execute("MATCH (p:Proposal {id:$id}) SET p.status='rejected', p.decision='reject', "
                   "p.decided_on=$day, p.decided_by=$person",
                   {"id": proposal_id, "day": date.today().isoformat(), "person": decided_by})
        persist(project, db, save, proposal_id)
    return {"proposal_id": proposal_id, "status": "rejected"}


def restore_detached(db, graph):
    """Preserve store-only decisions when rebuilding a detached copy."""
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
