"""Small deterministic character embeddings and vocabulary-neighbor scoring."""

import hashlib
import math
import re
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache

DIMENSIONS = 256
COINED_THRESHOLD = 0.56
EXISTING_THRESHOLD = 0.92
EXISTING_MARGIN = 0.12
DEFINITION_THRESHOLD = 0.75


def unambiguous(ranked):
    return bool(ranked and ranked[0][1] >= EXISTING_THRESHOLD and (
        len(ranked) == 1 or ranked[0][1] - ranked[1][1] >= EXISTING_MARGIN
    ))


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


@lru_cache(maxsize=16384)
def bucket(gram):
    digest = hashlib.blake2s(gram.encode(), digest_size=4).digest()
    return int.from_bytes(digest[:2], "big") % DIMENSIONS, 1 if digest[2] & 1 else -1


def grams(text):
    words = re.findall(r"[^\W_]+", normalize(text))
    out = Counter()
    for word in words:
        word = "^" + word + "$"
        for n in (2, 3, 4):
            out.update(word[i : i + n] for i in range(len(word) - n + 1))
    return out


def embedding(text):
    vector = [0.0] * DIMENSIONS
    for gram, count in grams(text).items():
        i, sign = bucket(gram)
        vector[i] += sign * count
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [round(x / norm, 7) for x in vector]


def concept_vector(concept, terms):
    return embedding(" ".join([concept["name"], concept["definition"], *sorted(terms)]))


def lexical(left, right):
    overlap = sum((left & right).values())
    return 2 * overlap / max(1, sum(left.values()) + sum(right.values()))


class Catalog:
    def __init__(self, db):
        self.db = db
        self.concepts = {
            r["id"]: dict(r)
            for r in db.execute(
                "MATCH (c:Concept) RETURN c.id AS id, c.name AS name, c.definition AS definition, c.status AS status"
            )
        }
        self.terms = defaultdict(list)
        self.exact = defaultdict(list)
        self.preferred = defaultdict(dict)
        self.neighbors = defaultdict(dict)
        self.translations = defaultdict(set)
        for row in db.execute("MATCH (t:Term)-[:NAMES]->(c:Concept) RETURN properties(t) AS t, c.id AS id"):
            t, cid = row["t"], row["id"]
            self.terms[cid].append(t)
            self.exact[normalize(t["text"])].append((cid, t))
            self.neighbors[cid][t["text"]] = grams(t["text"])
            if t["status"] == "preferred":
                self.preferred[cid][t["lang"]] = t["text"]
        for row in db.execute(
            "MATCH (c:Concept)<-[:NAMES]-(t:Term)-[:TRANSLATES]-(s:Term) "
            "RETURN DISTINCT c.id AS id, s.text AS text"
        ):
            self.neighbors[row["id"]].setdefault(row["text"], grams(row["text"]))
            self.translations[row["id"]].add(row["text"])

    def _definition_challenger(self, named, definition, active):
        """Find stronger definition evidence for a different active concept."""
        proposed = normalize(definition)
        original = self.concepts[named]["definition"]
        if not proposed or proposed == normalize(original):
            return None
        query = grams(proposed)
        named_score = lexical(query, grams(original))
        best, best_score = None, 0.0
        for cid in sorted(active - {named}):
            other = self.concepts[cid]["definition"]
            if normalize(other) == proposed:
                return cid
            score = lexical(query, grams(other))
            if score >= DEFINITION_THRESHOLD and score - named_score >= EXISTING_MARGIN and score > best_score:
                best, best_score = cid, score
        return best

    def proposal_match(self, text, definition):
        definition = definition or ""
        form = normalize(text)
        active = {cid for cid, c in self.concepts.items() if c["status"] == "active"}
        owners = active.intersection(cid for cid, _ in self.exact.get(form, ()))
        owners.update(cid for cid in active if normalize(self.concepts[cid]["name"]) == form)
        if not owners:
            ranked = self.rank(text, definition)
            return ("existing" if unambiguous(ranked) else "pending"), ranked

        # Preserve the similarity scores as evidence. Name ownership decides
        # the match. Include every owner and the challenger even outside top-k.
        scores = dict(self.rank(text, definition, limit=None))
        for cid in owners:
            scores.setdefault(cid, 1.0)
        required = sorted(owners, key=lambda cid: (-scores[cid], cid))
        if len(required) == 1:
            challenger = self._definition_challenger(required[0], definition, active)
            if challenger is not None:
                required.append(challenger)
                if challenger not in scores:
                    scores[challenger] = lexical(grams(definition), grams(self.concepts[challenger]["definition"]))
        ranked = [(cid, scores[cid]) for cid in required]
        others = [(cid, score) for cid, score in scores.items() if cid not in required]
        return ("existing" if len(required) == 1 else "pending"), ranked + others[:max(0, 5 - len(ranked))]

    def rank(self, text, definition="", limit=5):
        if not self.concepts or not normalize(text):
            return []
        query = grams(text)
        definition_grams = grams(definition)
        rows = self.db.execute(
            "MATCH (c:Concept) SEARCH c IN (VECTOR INDEX concept_vector FOR $vec LIMIT $n) "
            "SCORE AS score RETURN c.id AS id, score",
            {"vec": embedding(text + " " + definition), "n": len(self.concepts)},
        )
        ranked = []
        for row in rows:
            cid = row["id"]
            if self.concepts[cid]["status"] != "active" or not self.terms[cid]:
                continue
            scores = {s: lexical(query, g) for s, g in self.neighbors[cid].items()}
            neighbor = max(scores.values(), default=0.0)
            translated = max((scores[s] for s in self.translations[cid]), default=0.0)
            cosine = max(0.0, 2 * row["score"] - 1)
            score = max(0.68 * neighbor + 0.32 * cosine, 0.88 * neighbor, 0.82 * cosine)
            score += 0.035 * translated * (1 - score)
            if any(normalize(s) == normalize(text) for s in self.neighbors[cid]):
                score = 1.0
            if definition_grams:
                agreement = lexical(definition_grams, grams(self.concepts[cid]["definition"]))
                score = 0.8 * score + 0.2 * agreement
            ranked.append((cid, round(score, 5)))
        return sorted(ranked, key=lambda pair: (-pair[1], pair[0]))[:limit]
