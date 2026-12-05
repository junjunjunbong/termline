"""Small deterministic character embeddings and vocabulary-neighbor scoring."""

import hashlib
import math
import re
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache

DIMENSIONS = 256
COINED_THRESHOLD = 0.56
EXISTING_THRESHOLD = 0.78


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

    def rank(self, text, definition="", limit=5):
        if not self.concepts or not normalize(text):
            return []
        query = grams(text)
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
            ranked.append((cid, round(score, 5)))
        return sorted(ranked, key=lambda pair: (-pair[1], pair[0]))[:limit]
