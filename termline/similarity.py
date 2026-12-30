"""Small deterministic character embeddings and vocabulary-neighbor scoring."""

import hashlib
import math
import re
import unicodedata
from collections import Counter, defaultdict
from functools import cached_property, lru_cache
from operator import mul

from .graph import nodes, unpack_vector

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


_FUNCTION_WORDS = set("a an the of to in on by for as with at from that is are one which be and".split())
_EQUIVALENTS = {
    "mark": "score", "marks": "score", "marking": "score", "scoring": "score", "scored": "score", "graded": "score",
    "handbook": "guide", "manual": "guide", "collection": "group", "set": "group",
    "grouped": "group", "grouping": "group", "samples": "example", "sample": "example",
    "evaluated": "assessed", "assessment": "evaluation",
}


def content_words(text):
    words = re.findall(r"[^\W_]+", normalize(text))
    return {_EQUIVALENTS.get(w, w.removesuffix("s") if len(w) > 3 else w)
            for w in words if w not in _FUNCTION_WORDS}


def denominator(text):
    text = normalize(text)
    # An explicit divisor takes precedence over the population in a numerator.
    marker = re.search(r"\bdivided by\b|/", text) or re.search(r"\b(?:per|out of|over)\b", text)
    population = re.search(r"\b(?:share|fraction) of\b", text)
    if marker or population:
        phrase = text[(marker or population).end():]
        phrase = re.split(r"[,.;!?()]|\b(?:that|who|which|in which|during)\b", phrase, maxsplit=1)[0]
        # In compressed wording ("share of photos flagged"), the unit before
        # the trailing predicate is clear even when its modifiers are ambiguous.
        reduced = not marker and re.search(r"\s+\w+(?:ed|ing)\s*$", phrase)
        if reduced:
            unit = phrase[:reduced.start()].split()
            if unit:
                return content_words(unit[-1]), False
        return content_words(phrase) - {"number", "count", "total", "all"}, True
    marker = re.search(r"(?:으?로\s*나[눈눠]|당(?=\s|\d|$)|중(?:에서)?(?=\s|$))", text)
    if marker:
        phrase = re.split(r"(?:[을를]\s+|[,.;])", text[:marker.start()])[-1]
        return content_words(phrase) - {"수", "전체"}, True
    return set(), False


def definitions_disagree(original, proposed):
    if not original.strip() or not proposed.strip() or normalize(original) == normalize(proposed):
        return False
    # Lack of shared wording across scripts provides no evidence of disagreement.
    def scripts(text):
        return {unicodedata.name(c, "").split(" ")[0] for c in text if c.isalpha()}
    if scripts(original).isdisjoint(scripts(proposed)):
        return False
    old_base, old_complete = denominator(original)
    new_base, new_complete = denominator(proposed)
    if old_base and new_base:
        if old_complete and new_complete and old_base != new_base:
            return True
        if old_base.isdisjoint(new_base):
            return True
    shared = content_words(original) & content_words(proposed)
    return not shared - {"group", "number", "count"}


class Catalog:
    def __init__(self, db):
        self.db = db
        self.concepts = {
            r["id"]: dict(r)
            for r in db.execute(
                "SELECT id, name, definition, status FROM concepts ORDER BY id"
            )
        }
        self.active_ids = {cid for cid, c in self.concepts.items() if c["status"] == "active"}
        self.terms = defaultdict(list)
        self.exact = defaultdict(list)
        self.preferred = defaultdict(dict)
        self.neighbors = defaultdict(set)
        self.translations = defaultdict(set)
        for t in nodes(db, "Term", "ORDER BY lang, text, rowid"):
            cid = t["concept_id"]
            self.terms[cid].append(t)
            self.exact[normalize(t["text"])].append((cid, t))
            self.neighbors[cid].add(t["text"])
            if t["status"] == "preferred":
                self.preferred[cid][t["lang"]] = t["text"]
        for row in db.execute(
            "SELECT t.concept_id AS id, s.text FROM term_translates e "
            "JOIN terms t ON t.id = e.src_term_id JOIN terms s ON s.id = e.dst_term_id "
            "UNION SELECT s.concept_id, t.text FROM term_translates e "
            "JOIN terms t ON t.id = e.src_term_id JOIN terms s ON s.id = e.dst_term_id"
        ):
            self.neighbors[row["id"]].add(row["text"])
            self.translations[row["id"]].add(row["text"])

    @cached_property
    def vectors(self):
        rows = self.db.execute("SELECT id, vector FROM concepts WHERE vector IS NOT NULL ORDER BY id")
        vectors = ((row["id"], unpack_vector(row["vector"])) for row in rows)
        # A vector without any letters or digits behind it has no direction to compare.
        return {cid: vector for cid, vector in vectors if cid in self.concepts and any(vector)}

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

    def active_owners(self, text):
        form = normalize(text)
        owners = self.active_ids.intersection(cid for cid, _ in self.exact.get(form, ()))
        owners.update(cid for cid in self.active_ids if normalize(self.concepts[cid]["name"]) == form)
        return owners

    def proposal_match(self, text, definition):
        definition = definition or ""
        owners = self.active_owners(text)
        if not owners:
            ranked = self.rank(text, definition)
            return ("existing" if unambiguous(ranked) else "pending"), ranked

        # Preserve the similarity scores as evidence. Name ownership decides
        # the match. Include every owner and the challenger even outside top-k.
        scores = dict(self.rank(text, definition, limit=None))
        for cid in owners:
            scores.setdefault(cid, 1.0)
        required = sorted(owners, key=lambda cid: (-scores[cid], cid))
        differs = False
        if len(required) == 1:
            owner = self.concepts[required[0]]
            differs = definitions_disagree(owner["definition"], definition)
            challenger = self._definition_challenger(required[0], definition, self.active_ids)
            if challenger is not None:
                required.append(challenger)
                if challenger not in scores:
                    scores[challenger] = lexical(grams(definition), grams(self.concepts[challenger]["definition"]))
        ranked = [(cid, scores[cid]) for cid in required]
        others = [(cid, score) for cid, score in scores.items() if cid not in required]
        status = "existing" if len(required) == 1 and not differs else "pending"
        return status, ranked + others[:max(0, 5 - len(ranked))]

    @cached_property
    def _spelling_index(self):
        """Neighbor spellings by gram. The vocabulary stays as it was read when the catalog was made."""
        entries, postings, names = [], defaultdict(list), defaultdict(set)
        for cid, spellings in self.neighbors.items():
            for text in spellings:
                counts = grams(text)
                for gram, count in counts.items():
                    postings[gram].append((len(entries), count))
                entries.append((cid, sum(counts.values()), text in self.translations[cid]))
                names[normalize(text)].add(cid)
        return entries, postings, names

    def rank(self, text, definition="", limit=5):
        form = normalize(text)
        if not self.concepts or not form:
            return []
        query = grams(text)
        definition_grams = grams(definition)
        # Both vectors have unit length, so their dot product is the cosine. A phrase fills few of the dimensions.
        weights = [(i, x) for i, x in enumerate(embedding(text + " " + definition)) if x]
        if not weights:
            return []
        entries, postings, names = self._spelling_index
        # Spellings that share no gram with the phrase score zero, so only the others are compared.
        overlaps = defaultdict(int)
        for gram, count in query.items():
            for entry, other in postings.get(gram, ()):
                overlaps[entry] += min(count, other)
        size = sum(query.values())
        nearest, nearest_translation = {}, {}
        for entry, overlap in overlaps.items():
            cid, total, translation = entries[entry]
            score = 2 * overlap / max(1, size + total)
            nearest[cid] = max(score, nearest.get(cid, 0.0))
            if translation:
                nearest_translation[cid] = max(score, nearest_translation.get(cid, 0.0))
        same_name = names.get(form, ())
        dimensions, values = zip(*weights)
        ranked = []
        for cid, vector in self.vectors.items():
            if self.concepts[cid]["status"] != "active" or not self.terms[cid]:
                continue
            neighbor = nearest.get(cid, 0.0)
            translated = nearest_translation.get(cid, 0.0)
            cosine = max(0.0, sum(map(mul, values, [vector[i] for i in dimensions])))
            score = max(0.68 * neighbor + 0.32 * cosine, 0.88 * neighbor, 0.82 * cosine)
            score += 0.035 * translated * (1 - score)
            if cid in same_name:
                score = 1.0
            if definition_grams:
                agreement = lexical(definition_grams, grams(self.concepts[cid]["definition"]))
                score = 0.8 * score + 0.2 * agreement
            ranked.append((cid, round(score, 5)))
        return sorted(ranked, key=lambda pair: (-pair[1], pair[0]))[:limit]
