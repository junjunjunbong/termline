"""Prepare review cards, record human decisions and preview confirmed edits."""

import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from datetime import date
from functools import lru_cache, partial
from collections import defaultdict
from contextlib import contextmanager
from .graph import uid
from uuid import uuid4

from . import api, proposals, findings, batch
from .decisions import using_project, vocabulary_edit
from .gaps import find, link_label, marked, patterns, remaining_message
from .graph import connect, nodes, writer
from .agreement import capital, capitalize
from .korean import particle_forms
from .passages import Sentences, save_choice
from .project import REVIEW_DIR, apply_generation, csv_text, local_review_dir
from .query import Evidence, source_highlights
from .similarity import normalize
from .review_undo import Undo, dump, read


# The start command's own submissions stay in the queue when a similar name exists.
QUEUED_PROPOSALS = (
    "(status = 'pending' OR (status = 'existing' "
    f"AND instr('; ' || proposed_by || '; ', '; {findings.AUTHOR}; ') > 0))"
)


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def pending(db):
    items = []
    for p in list(nodes(db, "Proposal", f"WHERE {QUEUED_PROPOSALS} ORDER BY id")):
        if p.get("spelling_kind"):
            ids = json.loads(p["evidence_ids"])
            evidence = proposals.cited_gaps(db, p["concept_id"], p["lang"], ids, p["text"])
            for passage in evidence:
                source = passage["source_text"]
                sentences = Sentences(source)
                cited = defaultdict(list)
                for start, end in passage["source_spans"]:
                    location = sentences.location("", "", start, source[start:end])
                    offset = location["start"]
                    cited[start - offset, location["sentence"]].append((offset, offset + end - start))
                passage["source_sentences"] = [marked(sentence, spans) for (_, sentence), spans in cited.items()]
                passage["link_label"] = link_label(passage)
            exact = patterns(p["text"], p["lang"], verbatim=True)[1]
            places = sum(bool(exact.search(r["text"])) for r in db.execute(
                "SELECT text FROM passages WHERE lang = ?", (p["lang"],)))
            items.append({k: p[k] for k in ("id", "text", "lang", "definition", "proposed_by",
                                               "spelling_kind", "concept_id")} |
                         dict(kind="spelling", evidence=evidence, missing_evidence=len(ids)-len(evidence),
                              places=places, similar=[], number=len(items)+1))
            continue
        similar = [dict(r) for r in db.execute(
            "SELECT c.id AS concept_id, c.name AS concept, s.score FROM proposal_similar s "
            "JOIN concepts c ON c.id = s.concept_id WHERE s.proposal_id = ? ORDER BY s.score DESC, c.id", (p["id"],))]
        items.append({k: p[k] for k in ("id", "text", "lang", "definition", "proposed_by")} |
                     {"similar": similar, "number": len(items) + 1})
    return items


def review_root(project):
    corpora = project.config.get("corpus", [])
    return project.root / corpora[0]["root"] if len(corpora) == 1 else project.root


def configured_reviewer(project):
    try:
        result = subprocess.run(["git", "-C", str(project.root), "config", "--get", "user.name"],
                                capture_output=True, text=True, check=False)
    except OSError:
        return ""
    name = result.stdout.strip()
    return name if result.returncode == 0 and len(name.splitlines()) == 1 else ""


def review_concepts(db):
    concepts = {r["id"]: {**r, "preferred": {}, "forms": []} for r in db.execute(
        "SELECT id, name, definition, status FROM concepts ORDER BY id")}
    for r in db.execute("SELECT concept_id AS id, lang, text, status FROM terms ORDER BY concept_id, lang, text"):
        concept = concepts[r["id"]]
        concept["forms"].append({"lang": r["lang"], "text": r["text"]})
        if r["status"] == "preferred":
            concept["preferred"][r["lang"]] = r["text"]
    return concepts


def document_sentences(project, path, digest):
    raw = (project.root / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Document changed since scan: {path}")
    return Sentences(raw.decode())


def rename_card(project, db, mention, change, evidence, load_document=None):
    nodes = {(n["label"], n["id"]): n for n in evidence["nodes"]}
    def target(source, relation):
        for edge in evidence["edges"]:
            if tuple(edge["from"]) == source and edge["rel"] == relation:
                return nodes[tuple(edge["to"])]
        return {}
    m = nodes["Mention", mention["id"]]
    passage = target(("Mention", m["id"]), "IN")
    doc = target(("Passage", passage["id"]), "IN")
    path = doc.get("project_path") or os.path.relpath(review_root(project) / doc["path"], project.root)
    sentences = (load_document or partial(document_sentences, project))(path, doc["digest"])
    offset = sentences.lines[m["line"] - 1] + m["col"] - 1
    where = sentences.location(path, mention["lang"], offset, m["surface"])
    if m.get("scope") != where["scope"]:
        raise ValueError(f"Rescan the project before reviewing {path}.")
    decision = next(e for e in evidence["edges"] if e["from"] == ["Mention", m["id"]] and e["rel"] == "DECIDED_BY")
    link = next((e for e in evidence["edges"] if e["from"] == ["Passage", passage["id"]]
                 and e["rel"] == "TRANSLATION_OF" and
                 (not decision.get("source_passage") or e["to"][1] == decision["source_passage"])), None)
    source = nodes[tuple(link["to"])] if link else {}
    english = None
    english_passage = None
    if source.get("lang") == "en":
        parts = Sentences(source["text"]).sentences
        local = Sentences(passage["text"])
        index = next((i for i, s in enumerate(local.starts) if s <= m["start"] < s + len(local.sentences[i])), 0)
        if len(parts) == 1 or len(parts) == len(local.sentences):
            english = parts[0 if len(parts) == 1 else index]
        else:
            from .resolve import FLAGS, spelling
            forms = db.execute("SELECT t.text FROM mentions m JOIN terms form ON form.id = m.form_term_id "
                               "JOIN terms t ON t.concept_id = form.concept_id AND t.lang = 'en' AND t.id <> form.id "
                               "WHERE m.id = ?", (m["id"],))
            patterns = [re.compile(spelling(row["text"], "en"), FLAGS) for row in forms]
            hits = [sentence for sentence in parts if any(p.search(sentence) for p in patterns)]
            if len(hits) == 1:
                english = hits[0]
            else:
                english_passage = source["text"]
    replacement = mention.get("replacement")
    if not replacement and mention["action"] == "review":
        retired = db.execute(
            "SELECT r.replacement FROM mentions m JOIN terms t ON t.id = m.form_term_id "
            "JOIN change_retires r ON r.term_id = t.id WHERE m.id = ? AND r.change_id = ? AND t.lang = ?",
            (m["id"], change, mention["lang"])).fetchone()
        replacement = retired["replacement"] if retired else None
    if not replacement and mention["action"] == "review":
        replacement = db.execute("SELECT t.text FROM mentions m JOIN terms form ON form.id = m.form_term_id "
                                 "JOIN terms t ON t.concept_id = form.concept_id AND t.status = 'preferred' "
                                 "WHERE m.id = ? AND t.lang = ?", (m["id"], mention["lang"])).fetchone()
        replacement = replacement["text"] if replacement else None
    end = offset + len(m["surface"])
    particle = particle_forms(mention["lang"], sentences.text[end:end + 3])
    rule = target(("Mention", m["id"]), "DECIDED_BY")
    reason = rule["rationale"]
    group = reason
    comparison = {}
    steps = list(dict.fromkeys(r for r in (mention.get("reason"), m.get("reason"), decision.get("reason"))
                               if r and r != reason))
    if source:
        source_doc = target(("Passage", source["id"]), "IN")
        pairing = ": ".join(s for s in (link.get("method"), link.get("basis")) if s)
        steps.append(f"Translation of {source_doc.get('project_path') or source_doc['path']}:{source['line']}"
                     + (f" (paired by {pairing})." if pairing else "."))
        if link.get("reason"):
            steps.append(link["reason"])
        if link.get("consistent") is False and link.get("check"):
            steps.append(link["check"])
        adopted = {tuple(e["to"]) for e in evidence["edges"] if e["from"] == ["Change", change] and e["rel"] == "ADOPTS"}
        for e in evidence["edges"]:
            if e["from"] == ["Passage", source["id"]] and e["rel"] == "USES" and tuple(e["to"]) in adopted:
                steps.append(f'The source passage already uses “{nodes[tuple(e["to"])]["text"]}”.')
    if mention["rule"].startswith("human/"):
        steps.append(reason)
        group = "Earlier passage decision"
        reason = human_reason(mention["action"], mention.get("replacement"))
    elif rule["kind"] == "translated":
        group = "Translation of a source using the new name"
    elif rule["kind"] in {"code", "flag", "git-ref", "identifier", "key", "literal", "lookup", "metadata", "url"}:
        group = "Protected spelling"
    if source:
        local_action, local_reason, local_replacement = mention["action"], reason, replacement
        if decision.get("local_rule") and not (mention["rule"].startswith("human/") or mention.get("deferred")):
            local_action = decision["local_action"]
            local_replacement = decision.get("local_replacement")
            local_reason = db.execute("SELECT rationale FROM rules WHERE id = ?",
                                      (decision["local_rule"],)).fetchone()["rationale"]
        comparison = {"local_action": local_action, "local_reason": local_reason, "local_replacement": local_replacement,
                      "source": {"text": source["text"], "lang": source["lang"],
                                 "spans": source_highlights(evidence, change).get(source["id"], [])}}
    return {**where, **comparison, "id": m["id"], "line": m["line"], "replacement": replacement, "particle": particle,
            "capital": capital(m["surface"], passage["text"][:m["start"]]),
            "english": english, "english_passage": english_passage,
            "action": mention["action"], "rule": mention["rule"], "reason": reason, "group": group,
            "steps": steps, "why": evidence}


def human_reason(action, replacement):
    return ("A reviewer chose to keep this passage unchanged." if action == "keep" else
            f"A reviewer chose the wording “{replacement}” for this passage.")


def prepare(project, change=None, *, limit=None, submitted=None):
    automatic_rows = []
    scope = None
    comparison_available = False
    with connect(project.store) as db:
        generation = apply_generation(project.root, change)
        if change:
            plan = batch.review_plan(project, db, change, limit)
            comparison_available = all(row["ready"] or not row["rev"] for row in db.execute(
                "SELECT id, rev, translation_links AS ready FROM changes")
                if change == batch.ALL or row["id"] == change)
            evidence = Evidence(db)
            load_document = lru_cache(maxsize=8)(partial(document_sentences, project))
            items = []
            automatic = dict.fromkeys(("rename", "keep", "unrelated"), 0)
            for m in plan["mentions"]:
                item = (batch.card(project, db, m, evidence, load_document) if change == batch.ALL else
                        rename_card(project, db, m, change, evidence.why(m["id"]), load_document))
                if alignment := item["why"].get("alignment"):
                    # Glossary-only findings can have a parallel sentence for context.
                    item.update(source={"text": alignment["source"], "lang": "en", "spans": []},
                                local_action=item["action"], local_reason=item["reason"])
                if m["action"] == "review":
                    if m.get("deferred"):
                        item["reason"] = "This passage was left for a reviewer. " + item["reason"]
                    items.append(item)
                else:
                    automatic_rows.append(item)
                    if not m["rule"].startswith("human/"):
                        automatic[m["action"]] += 1
            concepts = []
        else:
            automatic = {}
            by_id = review_concepts(db)
            concepts = list(by_id.values())
            items = pending(db)
            shared_names = defaultdict(list)
            for item in items:
                shared_names[item["lang"], normalize(item["text"])].append(item)
            for item in items:
                if item.get("kind") == "spelling":
                    item["concept"] = by_id[item["concept_id"]]["name"]
                    continue
                item["other_definitions"] = [p["definition"] for p in shared_names[item["lang"], normalize(item["text"])]
                                             if p["id"] != item["id"]]
                near = next((s for s in item["similar"] if s["concept_id"] in by_id), None)
                item["nearest"] = {**by_id[near["concept_id"]], "score": near["score"]} if near else None
                if findings.AUTHOR in (item["proposed_by"] or "").split("; "):
                    item["kind"] = "new"
            items = findings.cards(project) + sorted(items, key=lambda i: i.get("kind") == "new")
            if submitted is not None:
                items = [item for item in items if item["id"] in submitted]
            glossary_items = [item for item in items if item.get("kind") != "spelling"]
            if glossary_items or submitted is not None:
                docs = findings.documents(project, db, existing_only=submitted is None)
                if submitted is not None:
                    scope = findings.scope(project, docs)
                examples = findings.SpellingExamples(docs)
                for item in glossary_items:
                    if item.get("forms"):
                        item["forms"] = [examples.count({"text": f["text"], "lang": f["lang"]}) for f in item["forms"]]
                        item["places"] = sum(f["count"] for f in item["forms"])
                    else:
                        item["places"] = examples.count({"text": item["text"], "lang": item["lang"]})["count"]
            items.sort(key=lambda i: -i["places"])
            for number, item in enumerate(items, start=1):
                item["number"] = number
            evidence = Evidence(db)
            for item in items:
                label = "Finding" if item.get("kind") in ("variants", "meanings") else "Proposal"
                node, links = evidence.fetch(label, item["id"])
                item["why"] = {"nodes": [node, *(evidence.fetch(e["label"], e["id"])[0] for e in links)],
                               "edges": [{"from": [label, item["id"]], "rel": e["rel"], "to": [e["label"], e["id"]],
                                          **e["props"]} for e in links]}
    directory = local_review_dir(project.root) / uuid4().hex
    directory.mkdir(mode=0o700)
    session = directory.relative_to(project.root).as_posix()
    snapshot = {"session": session, "workflow": session, "change": change, "generation": generation,
                "translation_comparison": comparison_available,
                "automatic": automatic, "automatic_rows": automatic_rows, "concepts": concepts,
                "scope": scope, "items": items, "limit": limit,
                "mode": ("documents" if change == batch.ALL else "rename" if change else
                         "start" if submitted is not None else "terms"),
                "reviewer": configured_reviewer(project)}
    dump(directory / "items.json", snapshot)
    return snapshot


class Review:
    def __init__(self, project, session):
        base = project.root.resolve() / REVIEW_DIR
        supplied = Path(session)
        if supplied.parent == Path("."):
            supplied = base / supplied
        directory = (project.root / supplied).resolve()
        if directory.parent != base or not re.fullmatch(r"[0-9a-f]{32}", directory.name):
            raise ValueError("Unknown review session.")
        self.project = project
        self.directory = directory
        self.receipt = directory / "applied.json"
        if not (self.directory / "items.json").is_file():
            raise ValueError("Unknown review session.")
        self.snapshot = read(self.directory / "items.json")
        self.items = {i["id"]: i for i in self.snapshot["items"]}
        self.rows = {i["id"]: i for i in self.snapshot.get("automatic_rows", [])}
        self.change = self.snapshot["change"]
        self.configured_name = self.snapshot.get("reviewer")
        if self.configured_name is None:
            self.configured_name = configured_reviewer(project)

    def reviewer(self):
        path = self.directory / "reviewer.json"
        return self.configured_name or (read(path) if path.is_file() else "")

    def set_reviewer(self, name):
        if not isinstance(name, str) or not name.strip() or len(name.strip().splitlines()) != 1:
            raise ValueError("Enter your name to record this decision.")
        with writer(self.directory / "items.json", timeout=1):
            current = self.reviewer()
            if current and current != name.strip():
                raise ValueError("This review session already has a reviewer.")
            if not current:
                dump(self.directory / "reviewer.json", name.strip())

    def validate_suggestions(self, entries):
        if not isinstance(entries, list):
            raise ValueError("Expected an array of suggestions.")
        seen = {}
        for entry in entries:
            if not isinstance(entry, dict) or set(entry) not in ({"id", "choice", "reason"}, {"id", "choice", "reason", "values"}):
                raise ValueError("Each suggestion needs id, choice and reason.")
            item = self.items.get(entry["id"])
            choices = {"A", "B"} if self.change else {"A", "B", "Reject"}
            if item and item.get("kind") in ("variants", "meanings"):
                findings.validate_choice(item, entry["choice"], entry.get("values"))
                if entry["choice"] == "One" and "edit_approved_definition" in entry["values"]:
                    raise ValueError("Only a person can choose to replace an approved definition.")
                choices = {entry["choice"]}
            elif item and item.get("names"):
                choices = {"A", "B", "Keep"}
            elif item and (item.get("kind") == "new" or not (item.get("replacement") if self.change else item.get("nearest"))):
                choices.discard("B")
            if (not item or entry["id"] in seen or entry["choice"] not in choices
                    or not isinstance(entry["reason"], str) or not entry["reason"].strip()):
                raise ValueError("Unknown item, duplicate item, unavailable choice or missing reason.")
            seen[entry["id"]] = entry
        if seen.keys() != self.items.keys():
            raise ValueError("Supply one suggestion for every item.")
        return seen

    def suggestions(self, entries):
        self.validate_suggestions(entries)
        dump(self.directory / "suggestions.json", entries)

    def saved_decisions(self):
        """Read the current decisions without reopening or advancing a review."""
        if self.receipt.is_file():
            return read(self.receipt)["saved"]
        elif self.change:
            decisions = {(r["change_id"], r["scope"]): r for r in self.project.read("passages")
                         if not (r["action"] == "rename" and r.get("applied"))}
            saved = {}
            for key, i in (self.items | self.rows).items():
                row = decisions.get((i.get("change_id", self.change), i["scope"]))
                if row:
                    saved[key] = row
        else:
            saved = {r["id"]: r for r in self.project.read("proposals") if r["id"] in self.items
                     and r["status"] in ("approved", "rejected")}
            saved.update({r["id"]: r for r in self.project.read("findings") if r["id"] in self.items
                          and r["status"] == "approved"})
        return saved

    def continuation_fingerprint(self):
        # Other agents can add themselves or evidence to an approved proposal.
        # Only a changed terminology decision invalidates its document review.
        fields = ("status", "decision", "kind", "text", "lang", "definition", "concept_id", "term_id",
                  "edited_text", "edited_definition", "spelling_kind")
        saved = {}
        for key, row in self.saved_decisions().items():
            decision = {field: row.get(field, "") for field in fields}
            if row.get("kind"):
                decision["decision"] = json.loads(row["decision"])
                if row.get("forms"):
                    decision["forms"] = [{field: form[field] for field in ("lang", "text")}
                                         for form in json.loads(row["forms"])]
                if row.get("meanings"):
                    decision["meanings"] = [meaning["definition"] for meaning in json.loads(row["meanings"])]
            saved[key] = decision
        return fingerprint({"saved": saved, "limit": self.snapshot.get("limit"),
                            "reviewer": self.reviewer()})

    def validate_continuation(self, source=None):
        previous = self.snapshot.get("previous")
        if not previous or self.receipt.exists():
            return
        source = source or Review(self.project, previous)
        if source.change or source.continuation_fingerprint() != self.snapshot.get("source_fingerprint"):
            raise ValueError("The glossary decisions changed after this document review was prepared. "
                             "Prepare a new review and confirm its diff.")

    @contextmanager
    def continuation_guard(self):
        """Keep the source cards fixed while a linked document decision is saved."""
        previous = self.snapshot.get("previous")
        if not previous or self.receipt.exists():
            yield
            return
        source = Review(self.project, previous)
        with writer(source.directory / "items.json", timeout=1):
            self.validate_continuation(source)
            yield

    def state(self):
        self.validate_continuation()
        # A previous card can add a name that the person types on the next card.
        with connect(self.project.store) as db:
            concepts = [] if self.change else list(review_concepts(db).values())
        path = self.directory / "suggestions.json"
        suggestions = self.validate_suggestions(read(path)) if path.exists() else {}
        saved = self.saved_decisions()
        # Load the CLI transcript on disclosure. The first paint needs only the readable path.
        def browser_fields(rows):
            return [{k: v for k, v in item.items() if k not in ("why", "location")} for item in rows.values()]
        sealed = self.receipt.exists() or self.snapshot.get("generation") != apply_generation(self.project.root, self.change)
        editable = [] if sealed else [key for key in saved if not self.rows.get(key, {}).get("rule", "").startswith("human/")
                                      and Undo(self.directory, self.change, key).path.is_file()]
        return {**self.snapshot, "items": browser_fields(self.items), "automatic_rows": browser_fields(self.rows),
                "suggestions": suggestions, "saved": saved, "editable": editable,
                "concepts": concepts, "reviewer": self.reviewer()}

    def evidence_text(self, item_id):
        from .cli import evidence_text
        item = self.items.get(item_id) or self.rows.get(item_id)
        if not item:
            raise ValueError("This item is no longer in the review.")
        raw = item.get("why") or item
        mention = raw.get("nodes", [{}])[0]
        if mention.get("label") == "Mention":
            # A Keep saved on this page adds a REVIEWED_BY edge after preparation.
            if not self.receipt.exists():
                with connect(self.project.store) as db:
                    same = db.execute("SELECT scope FROM mentions WHERE id = ?", (mention["id"],)).fetchone()
                    if same and same["scope"] == item["scope"]:
                        raw = Evidence(db).why(mention["id"])
            return evidence_text(raw)
        return json.dumps(raw, ensure_ascii=False, indent=2)

    def check_open(self):
        if self.receipt.exists() or self.snapshot.get("generation") != apply_generation(self.project.root, self.change):
            raise ValueError("This review has already been applied.")

    def decide(self, item_id, choice, *, text=None, definition=None, concept=None, values=None):
        item = self.items.get(item_id) or self.rows.get(item_id)
        if not item:
            raise ValueError("Unknown item id.")
        if item_id in self.rows and (item["action"] != "rename" or item["rule"].startswith("human/") or choice != "A"):
            raise ValueError("Only an automatic rename can be changed to Keep.")
        undo = Undo(self.directory, self.change, item_id)
        with writer(self.directory / "items.json", timeout=1), self.continuation_guard(), undo.capturing(
            self.project, self.change, self.snapshot.get("generation")
        ):
            self.check_open()
            person = self.reviewer()
            if not person:
                raise ValueError("Enter your name to record this decision.")
            if item.get("kind") in ("variants", "meanings"):
                return findings.decide(self.project, item, choice, values, person)
            if self.change == batch.ALL:
                return self.batch_choice(item, choice, text)
            return self._decide(item, choice, text=text, definition=definition, concept=concept, person=person)

    def decide_each(self, decisions):
        """Save (item id, choice, fields) in order, with the result of calling decide for each."""
        # The first document passage rebuilds the store from the current files. None of the others changes
        # what a later one is checked against, so they share that check and one more rebuild.
        together = decisions[1:] if self.change == batch.ALL else []
        for item_id, choice, fields in decisions[:len(decisions) - len(together)]:
            self.decide(item_id, choice, **fields)
        if together:
            self.decide_passages(together)

    def decide_passages(self, decisions):
        failed = None
        with writer(self.directory / "items.json", timeout=1), self.continuation_guard():
            self.check_open()
            with vocabulary_edit(self.project) as save:
                self.check_open()
                items = [self.items[item_id] for item_id, _, _ in decisions]
                with connect(self.project.store) as db:
                    current = batch.plan(self.project, db, self.snapshot["limit"],
                                         only={item["location"]["path"] for item in items})
                file = self.project.vocab / "passages.csv"
                rows, before = self.project.read("passages"), file.read_bytes()
                for item, (item_id, choice, fields) in zip(items, decisions):
                    try:
                        replacement = self.batch_replacement(item, choice, fields.get("text"))
                        decision = self.batch_decision(item, replacement, current)
                    except ValueError as exc:
                        failed = exc  # The decisions before this one are saved.
                        break
                    rows = [*(r for r in rows if r["id"] != decision["id"]), decision]
                    after = csv_text("passages", rows).encode()
                    Undo(self.directory, self.change, item_id).record({file: before}, {file: after})
                    before = after
                if file.read_bytes() != before:
                    save("passages", rows)
        if failed:
            raise failed

    def batch_replacement(self, item, choice, text):
        """The chosen wording, or None to keep the passage."""
        if item.get("names"):
            options = dict(zip(("A", "B"), item["names"]))
            options["Keep"] = None
        else:
            options = {"A": None, "B": item["replacement"]}
        if choice == "Edit":
            return findings.word(text)
        if choice in options and (choice != "B" or options["B"]):
            return options[choice]
        raise ValueError("Choose an available passage decision.")

    def batch_decision(self, item, replacement, current):
        """The row to save, once the current plan still holds the card as the person saw it."""
        if not any(r["id"] == item["id"] and r["action"] == item.get("action", "review")
                   and not r["rule"].startswith("human/") and
                   (r.get("names") or r["replacement"]) == (item.get("names") or item["replacement"])
                   for r in current["mentions"]):
            raise ValueError("The passage changed or was already decided. Prepare a new review.")
        applied = capitalize(replacement) if replacement and item.get("capital") else replacement
        keep = replacement is None or applied == item["surface"]
        return dict(item["location"], id=uid("review", item["change_id"], item["scope"]), change_id=item["change_id"],
                    action="keep" if keep else "rename", replacement="" if keep else replacement,
                    date=date.today().isoformat(), decided_by=self.reviewer())

    def batch_choice(self, item, choice, text):
        replacement = self.batch_replacement(item, choice, text)
        with vocabulary_edit(self.project) as save:
            with connect(self.project.store) as db:
                current = batch.plan(self.project, db, self.snapshot["limit"], only={item["location"]["path"]})
            decision = self.batch_decision(item, replacement, current)
            existing = [r for r in self.project.read("passages") if r["id"] != decision["id"]]
            save("passages", [*existing, decision])
        return decision

    def approve_new(self, later=()):
        state = self.state()
        for item in self.items.values():
            if item.get("kind") == "new" and item["id"] not in state["saved"] and item["id"] not in later:
                self.decide(item["id"], "A")
        return self.state()

    def undo(self, item_id):
        if item_id not in self.items and item_id not in self.rows:
            raise ValueError("Unknown item id.")
        with writer(self.directory / "items.json", timeout=1), self.continuation_guard():
            if self.receipt.exists():
                raise ValueError("This review has already been applied.")
            Undo(self.directory, self.change, item_id).restore(self.project, self.change, self.snapshot.get("generation"))
        return self.state()

    def _decide(self, item, choice, *, text, definition, concept, person):
        item_id = item["id"]
        if self.change:
            if choice not in ("A", "B", "Edit"):
                raise ValueError("Unknown passage decision.")
            replacement = text if choice == "Edit" else item["replacement"]
            if choice != "A" and not (isinstance(replacement, str) and replacement.strip()):
                raise ValueError("Supply the replacement wording.")
            applied = capitalize(replacement.strip()) if replacement and item.get("capital") else (replacement or "")
            keep = choice == "A" or applied == item["surface"]
            with using_project(self.project):
                return save_choice(self.project, self.change, item_id,
                                   {k: item[k] for k in ("scope","path","lang","sentence","occurrence",
                                                         "occurrences","start","surface")},
                                   "keep" if keep else "rename", "" if keep else replacement,
                                   expected=item.get("action", "review"), decided_by=person)
        if item.get("kind") == "new" and (choice not in ("A", "Reject", "Edit") or concept):
            raise ValueError("Approve, reject or edit this new term.")
        with using_project(self.project):
            if choice == "Reject":
                return proposals.reject(self.project.store, item_id, from_review=True, decided_by=person)
            if item.get("kind") == "spelling":
                if (concept or definition is not None or choice not in ("Edit", "A")
                        or (choice == "Edit" and not isinstance(text, str)) or (choice == "A" and text is not None)):
                    raise ValueError("Approve, reject or edit the spelling.")
                return proposals.approve(self.project.store, item_id, text=text, pending_only=True, decided_by=person)
            if choice == "B":
                if not item["nearest"]:
                    raise ValueError("There is no existing concept to merge into.")
                concept = item["nearest"]["id"]
            elif choice == "A":
                concept = None
            elif choice == "merge" and concept:
                return proposals.approve(self.project.store, item_id, concept, pending_only=True, decided_by=person)
            elif choice != "Edit" or not isinstance(text, str) or not isinstance(definition, str):
                raise ValueError("Supply the edited term and definition.")
            if choice != "Edit" and (text is not None or definition is not None):
                raise ValueError("Edited wording requires the Edit choice.")
            return proposals.approve(self.project.store, item_id, concept, text=text, definition=definition,
                                     force_new=concept is None, pending_only=True, decided_by=person)

    def accept_all(self, later=()):
        state = self.state()
        self.decide_each([(key, suggestion["choice"], {"values": suggestion.get("values")})
                          for key, suggestion in state["suggestions"].items()
                          if key not in state["saved"] and key not in later])
        return self.state()

    def chat(self, line):
        decisions = []
        for part in re.split(r",\s*(?=\d+\s)", line):
            m = re.fullmatch(r"\s*([1-9]\d*)\s+(.+?)\s*", part, re.S)
            if not m or int(m[1]) > len(self.items):
                raise ValueError("Unknown review number.")
            item = list(self.items.values())[int(m[1])-1]
            choice = m[2]
            fields = {}
            if self.change:
                if choice.startswith("change to "):
                    fields["text"] = choice[len("change to "):]
                    choice = "Edit"
                else:
                    options = {"keep":"Keep", "a":"A", "b":"B"} if item.get("names") else {"keep":"A", "change":"B"}
                    choice = options.get(choice.lower())
            elif item.get("kind") in ("variants","meanings"):
                action, sep, payload = choice.partition(" ")
                choice = {"standards":"Standards","one":"One","split":"Split"}.get(action)
                if not choice or not sep:
                    raise ValueError("Supply a glossary choice and its JSON values.")
                fields = {"values": findings.validate_choice(item, choice, json.loads(payload))}
            elif choice.startswith("edit "):
                fields = json.loads(choice[5:])
                if item.get("kind") == "spelling":
                    if not isinstance(fields, dict) or set(fields) != {"text"}:
                        raise ValueError("Supply the edited spelling.")
                elif not isinstance(fields, dict) or set(fields) != {"text", "definition", "concept"}:
                    raise ValueError("Edited proposal needs text, definition, and concept.")
                choice = "Edit"
            elif choice.startswith("merge into "):
                fields = {"concept":choice[len("merge into "):]}
                choice = "merge"
            else:
                choice = {"approve":"A", "reject":"Reject"}.get(choice)
            if not choice or any(d[0] == item["id"] for d in decisions):
                raise ValueError("Invalid or duplicate decision.")
            decisions.append((item["id"], choice, fields))
        # Reject an invalid line before saving any of its decisions.
        state = self.state()
        concepts = {c["id"] for c in state["concepts"]}
        for item_id, choice, fields in decisions:
            if item_id in state["saved"]:
                raise ValueError("This item has already been decided.")
            if (choice == "merge" or fields.get("concept") is not None) and fields.get("concept") not in concepts:
                raise ValueError(f"No such concept: {fields.get('concept')}")
            if choice == "Edit":
                required = ("text",) if self.change or self.items[item_id].get("kind") == "spelling" else ("text", "definition")
                if not all(isinstance(fields[k], str) and fields[k].strip() for k in required):
                    raise ValueError("Supply the edited wording.")
            if self.change and choice == "B" and not self.items[item_id]["replacement"]:
                raise ValueError("Supply the replacement wording.")
        self.decide_each(decisions)
        return self.state()

    def summary(self, apply_token=None):
        with writer(self.directory / "items.json", timeout=1):
            if self.receipt.is_file():
                receipt = read(self.receipt)
                if apply_token is not None and apply_token != receipt["token"]:
                    raise ValueError("This review has already been applied.")
                return receipt
            with self.continuation_guard():
                result = self._summary(apply_token)
            if apply_token is not None:
                if not self.change:
                    raise ValueError("Apply requires a rename review.")
                result["applied"] = True
                dump(self.receipt, result)
            return result

    def _summary(self, apply_token):
        state = self.state()
        remaining = [k for k in self.items if k not in state["saved"]]
        overrides = sum(key in state["saved"] and not row["rule"].startswith("human/") for key, row in self.rows.items())
        total = len(self.items) + overrides
        decided = total - len(remaining)
        documents = ("Documents change only when you confirm the preview in chat." if self.change else
                     "Nothing in the documents changed.")
        # Every passage and glossary item left for later returns in the next review.
        resume = "review"
        message = f"{decided} decided, {len(remaining)} left for later. {documents}"
        if remaining:
            message += " Run review again to see the rest."
        result = {"session": self.snapshot["session"], "workflow": self.snapshot.get("workflow", self.snapshot["session"]),
                  "stage": "documents" if self.change else "terms",
                  "decided": decided, "total": total, "left_for_later": len(remaining), "message": message,
                  "resume": resume, "remaining": remaining, "saved": state["saved"],
                  "next_step": {"command": "review continue", "session": self.snapshot["session"]}}
        if self.change:
            def planner(db):
                return batch.review_plan(self.project, db, self.change, self.snapshot["limit"])
            with connect(self.project.store) as db:
                plan = planner(db)
            root = review_root(self.project)
            with connect(self.project.store) as db:
                documents = {r["path"]: r for r in db.execute(
                    "SELECT path, project_path, digest FROM documents")}
            rows, texts = [], {}
            for m in plan["mentions"]:
                doc = documents[m["path"]]
                path = doc["project_path"] or os.path.relpath(root / m["path"], self.project.root)
                row = {**m, **m.get("edit", {}), "path": path}
                if m["action"] in ("rename", "keep"):
                    if path not in texts:
                        texts[path] = document_sentences(self.project, path, doc["digest"])
                    sentences = texts[path]
                    offset = sentences.lines[m["line"] - 1] + m["col"] - 1
                    span = sentences.location(path, m["lang"], offset, row["surface"])
                    row["sentence"] = span["sentence"]
                    if m["action"] == "rename":
                        start = span["start"]
                        row["after"] = span["sentence"][:start] + row["replacement"] + span["sentence"][start+len(row["surface"]):]
                rows.append(row)
            result.update(counts=plan["counts"], changes=[r for r in rows if r["action"] == "rename"],
                          kept=[r for r in rows if r["action"] == "keep"], token=fingerprint(plan))
            result["next_step"] = ({"command": "review apply", "session": self.snapshot["session"],
                                    "token": result["token"], "requires_confirmation": True}
                                   if result["changes"] and apply_token is None else None)
            if apply_token is not None:
                if result["token"] != apply_token:
                    raise ValueError("Confirm the latest preview before applying it.")
                deferred = [{k: self.items[key][k] for k in ("scope", "path", "lang", "surface")} |
                            {"change_id": self.items[key].get("change_id", self.change)} for key in remaining]
                with using_project(self.project):
                    patches = api.apply(self.project.store, self.change, root, write=True, expected_plan=plan,
                                        planner=planner, deferred=deferred)["patches"]
                result["diff_summary"] = []
                for patch in patches:
                    lines = patch["diff"].splitlines()[2:]
                    result["diff_summary"].append({
                        "path": os.path.relpath(root / patch["path"], self.project.root),
                        "lang": patch["lang"], "added": sum(line.startswith("+") for line in lines),
                        "removed": sum(line.startswith("-") for line in lines),
                    })
            with connect(self.project.store) as db:
                notice = remaining_message(db, None if self.change == batch.ALL else self.change, self.snapshot["limit"])
            if notice:
                result["message"] += " " + notice
                result["gap_notice"] = notice
        elif self.snapshot.get("mode") == "start":
            decided = list(state["saved"].values())
            with connect(self.project.store) as db:
                remaining_plan = batch.plan(self.project, db)
            approved = [r for r in decided if r["status"] == "approved"]
            standards = []
            affected = set()
            owners = defaultdict(set)
            for concept in state["concepts"]:
                for form in concept["forms"]:
                    owners[form["lang"], normalize(form["text"])].add(concept["id"])
            for r in approved:
                if r.get("kind"):
                    selected = json.loads(r["decision"])
                    if selected["choice"] == "Standards":
                        for lang, name in selected.items():
                            if lang != "choice":
                                standards.append(name)
                                affected.update(owners[lang, normalize(name)])
                    else:
                        standards.extend(selected.get("names", [r["text"]]))
                        affected.update(selected.get("concept_ids", owners[r["lang"], normalize(r["text"])]))
                else:
                    standards.append(r["edited_text"] or r["text"])
                    affected.add(r["concept_id"])
            with connect(self.project.store) as db:
                result["gaps"] = find(db, concepts=sorted(affected), limit=50)
            former = [r["from_term"] for r in self.project.read("changes") if r.get("note") in self.items]
            former.extend(r["text"] for r in approved if r.get("kind") == "meanings"
                          and json.loads(r["decision"])["choice"] == "Split")
            result.update(standards=standards, rejected=[r["text"] for r in decided if r["status"] == "rejected"],
                          former=list(dict.fromkeys(former)),
                          places=sum(r["action"] in ("rename", "review") and ("mention_id" in r or "names" in r)
                                     for r in remaining_plan["mentions"]),
                          next="Continue this review to inspect the document changes, then confirm the diff.")
        return result
