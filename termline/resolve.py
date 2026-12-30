"""Classify a single occurrence using ordered contexts and project vocabulary rules."""

import json
import re
from collections import defaultdict
from pathlib import PurePosixPath

from .korean import HANGUL, RIGHT_BOUNDARY, base_language
from .paths import matches_glob

FLAGS = re.IGNORECASE | re.ASCII
# These flags fold the case of ASCII letters only.
ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
URL = re.compile(
    r"""(?:https?|ftp)://[^\s()<>"'\]]+|(?:\]\(|(?:href|src)=["']|^\s*\[[^\]]+\]:\s*)[^\s)<>"']+|(?:^|[\s\x60"(=\[])(?:\.\.?/|/)[\w./#%?-]+""",
    FLAGS,
)
GIT_REF = re.compile(
    r"(?:/(?:blob|tree|raw|edit|commits|refs/heads)/|raw\.githubusercontent\.com/[^/\s]+/[^/\s]+/)([^/#?\s)]+)",
    FLAGS,
)
FLAG = re.compile(r"(?<![\w.-])--[a-z][a-z\d-]*", FLAGS)
KEY = re.compile(r"\b[\w.-]+\.[a-z]{2,}/[\w.-]+", FLAGS)
LOOKUP = re.compile(r"""(?:term_id|id)=["'][^"']+["']|\$\{?[a-z_]\w*""", FLAGS)
METADATA = re.compile(r"^(?:aliases|slug|id|url|redirect_from|redirect_to):", FLAGS)
IDENT = re.compile(r"\b[\w]+(?:[-.][\w]+)+\b|<[^< >]+>", FLAGS)
INLINE = re.compile(r"(\x60+)(?!\x60)(.+?)\1|<(?:code|pre)(?:\s+[^>]*)?>.*?</(?:code|pre)>", FLAGS)
QUOTED = re.compile(r"""["“][^"”\n]+["”]|(?<!\w)['‘][^'’\n]+['’](?!\w)""")
HISTORY = re.compile(
    r"historically (?:called|known)|formerly|previously (?:known|called)|used to be called|이전.{0,24}불렸|과거에는|예전에는",
    FLAGS,
)
# These cues can suggest history. Keeping the old wording also needs its successor.
# HISTORY retains the narrower test on the words before an occurrence.
SUCCESSION = {
    "en": r"\b(?:(?:superseded|replaced)\s+by|renamed\s+(?:to|from|as)|formerly|previously|"
          r"(?:was|now)\s+called|now\s+known\s+as|historically\s+(?:called|known)|used\s+to\s+be\s+called|"
          r"(?:older|earlier|original)\s+(?:[\w*-]+\s+){0,5}(?:specification|name))\b",
    "ja": r"と呼ばれていました|に取って代わられ",
    "zh": r"曾经被称为|所取代|更名为",
    "ko": r"으?로\s+(?:이름이\s+변경(?:되|된)|대체되었)",
}
SENTENCE_END = re.compile(r"""[.!?]["'”’)\]*_]*(?=\s|$)|[。！？|]""")
NAME_CONNECTOR = re.compile(r"(?:[\W_]|\b(?:the|an?|of|for|as|was|is)\b)*", re.IGNORECASE)
NAME_DESCRIPTION = re.compile(
    r"[*_]*\s*(?:[,([]|(?:is|was)\b)\s*(?:the|its|an?)\s+(?:name|title|term|spelling)\b[^,;:.!?()\n]*", FLAGS)
PASSIVE_VERB = re.compile(r"[*_\s]*(?:(?:has|had|have|was|were|is|are|been|since|later|then)\s+)+", FLAGS)
COMMENT = re.compile(r"^\s*(?:#|//)\s")
KINDS = (
    "git-ref",
    "url",
    "key",
    "literal",
    "lookup",
    "flag",
    "sense",
    "metadata",
    "code",
    "identifier",
    "context",
    "quote",
    "history",
    "translated-history",
    "prose",
    "translated",
    "fallback",
)
DEFAULTS = {
    "git-ref": ("keep", "The URL selects this Git ref."),
    "url": ("keep", "Preserve the link destination."),
    "key": ("keep", "The label or annotation key is a literal."),
    "lookup": ("keep", "The identifier is used for lookup."),
    "flag": ("keep", "The command-line option has a fixed spelling."),
    "metadata": ("keep", "This metadata field defines an identifier or redirect."),
    "code": ("keep", "Preserve the literal in code or a text asset."),
    "identifier": ("keep", "The surface is part of an identifier."),
    "quote": ("keep", "Preserve the quoted wording."),
    "history": ("keep", "The passage records the former wording."),
    "weak-history": ("review", "This passage may refer to the term by its former name."),
    "historical-record": ("review", "This page records events at the time. Check which name was in use."),
    "translated-history": ("review", "The source passage uses the earlier name historically."),
    "translated": ("rename", "The source passage uses the preferred term in prose."),
    "fallback": ("rename", "The registered former term occurs in prose."),
}


def rules_for(rows):
    ids = set()
    for i, r in enumerate(rows):
        if not r["id"] or r["id"].startswith("builtin/") or r["id"] in ids or r["kind"] not in KINDS:
            raise ValueError(f"Invalid or duplicate rule: {r['id']}")
        if r["action"] not in {"keep", "rename", "review", "unrelated"}:
            raise ValueError(f"Unknown action: {r['action']}")
        if r["pattern"]:
            re.compile(r["pattern"], FLAGS)
        ids.add(r["id"])
        yield {**r, "order": i}
    for kind, (action, rationale) in DEFAULTS.items():
        yield dict(
            id="builtin/" + kind,
            action=action,
            kind=kind,
            pattern="",
            concept_id="",
            rationale=rationale,
            source_id="",
            order=-1,
        )


def spelling(text, lang=None, *, plural=False, compounds=False):
    """Allow Korean particles and adjacent Latin literals in mixed-script docs."""
    lang = base_language(lang)
    words = [re.escape(w) for w in text.split()]
    pattern = (r"\s*" if lang == "ko" else r"(?:\s+|-)").join(words)
    if lang == "ko" and (not compounds or len(text.strip()) == 1):
        if re.match(HANGUL, text[0]):
            pattern = rf"(?<!{HANGUL})" + pattern
        if re.match(HANGUL, text[-1]):
            pattern += RIGHT_BOUNDARY
    unicode_words = not text.isascii() and lang not in {"ko", "ja", "zh"}
    flags = re.UNICODE if unicode_words else re.ASCII
    if re.match(r"\w", text[0], flags):
        pattern = r"(?<!\w)" + pattern
    if re.match(r"\w", text[-1], flags):
        if plural and text[-1].isascii() and text[-1].isalpha() and not text.endswith("s"):
            pattern += "s?"
        pattern += r"(?!\w)"
    return f"(?u:{pattern})" if unicode_words else pattern


class Lazy(dict):
    """Values made from their key on first use."""

    def __init__(self, make):
        super().__init__()
        self.make = make

    def __missing__(self, key):
        value = self[key] = self.make(key)
        return value


def compiled_patterns():
    # A document uses few of the forms, and a large vocabulary overflows the cache in re.
    return Lazy(lambda pattern: re.compile(pattern, FLAGS))


def first_word(text):
    """How every match of this text's spelling() begins, unless its pattern folds Unicode case."""
    return text.split()[0].translate(ASCII_LOWER)


class FormMatcher:
    """Find what an alternation of (pattern, prefix) forms would, in the given order of preference.

    Trying a pattern only where its lowercase prefix occurs keeps a large vocabulary from running
    the whole alternation at every character of a document.
    """

    def __init__(self, forms):
        self.patterns = []
        self.prefixes = defaultdict(list)
        self.unicode = []
        self.compiled = compiled_patterns()
        for i, (pattern, prefix) in enumerate(forms):
            self.patterns.append(pattern)
            if pattern.startswith("(?u:"):
                # Unicode case folding can match a different literal prefix.
                self.unicode.append(i)
            else:
                self.prefixes[prefix].append(i)

    def matches(self, text):
        """Yield each match and the index of its form, leftmost first and without overlaps."""
        lower = text.lower() if text.isascii() else text.translate(ASCII_LOWER)
        candidates = defaultdict(list)
        for prefix, forms in self.prefixes.items():
            at = lower.find(prefix)
            while at >= 0:
                candidates[at].extend(forms)
                at = lower.find(prefix, at + 1)
        for i in self.unicode:
            for m in self.compiled["(?=" + self.patterns[i] + ")"].finditer(text):
                candidates[m.start()].append(i)
        end = 0
        for at in sorted(candidates):
            if at >= end:
                for i in sorted(candidates[at]):
                    if m := self.compiled[self.patterns[i]].match(text, at):
                        yield m, i
                        end = m.end()
                        break


def covers(pattern, line, span):
    return any(m.start() <= span[0] and span[1] <= m.end() for m in pattern.finditer(line))


def prose_name(text, span):
    return not any(covers(p, text, span) for p in (URL, INLINE, FLAG, KEY, LOOKUP, IDENT))


def alternative_label(text, former, successor):
    """Both names must occupy the entire heading, label or table cell."""
    label = re.sub(r"^\s*(?:#{1,6}|[-*+])\s+", "", text.strip())
    label = re.sub(r"\s+#+$", "", label)
    label = re.sub(r"\[([^\]\n]+)\]\([^()\s]+\)", r"\1", label)
    now = None
    pair = re.fullmatch(r"(.+?)\s*[(（]\s*(now\s+)?(.+?)\s*[)）]", label, FLAGS)
    if pair:
        left, now, right = pair.groups()
    else:
        parts = re.split(r"[/／]", label, maxsplit=1)
        if len(parts) != 2:
            return False
        left, right = parts
    left, right = (s.strip().strip("*_") for s in (left, right))
    return bool((former.fullmatch(left) and successor.fullmatch(right))
                or (not now and successor.fullmatch(left) and former.fullmatch(right)))


def visible_successors(text, span, successor):
    return [m.span() for m in successor.finditer(text)
            if (m.end() <= span[0] or m.start() >= span[1]) and prose_name(text, m.span())]


def between(text, a, b):
    left, right = sorted((a, b))
    return text[left[1]:right[0]]


def sentence_context(block, span):
    text = block.prose_text()
    lo, hi = span
    start, stop = 0, len(text)
    if block.kind == "frontmatter":
        start = block.text.rfind("\n", 0, lo) + 1
        stop = block.text.find("\n", hi)
        if stop == -1:
            stop = len(text)
    previous = ""
    for boundary in SENTENCE_END.finditer(text, start, lo):
        previous = "" if boundary[0] == "|" else text[start:boundary.start()]
        start = boundary.end()
    end = SENTENCE_END.search(text, hi, stop)
    return text[start:end.start() if end else stop], (lo - start, hi - start), previous


def succession(sentence, span, successor, cues):
    """Return the strength of a cue connected to this particular occurrence."""
    visible = visible_successors(sentence, span, successor)
    weak = False
    for cue in cues:
        for m in cue.finditer(sentence):
            if any(covers(p, sentence, m.span()) for p in (URL, INLINE)):
                continue
            gap = between(sentence, span, m.span())
            connected = NAME_CONNECTOR.fullmatch(gap)
            if visible and (connected or any(NAME_CONNECTOR.fullmatch(between(sentence, new, m.span()))
                                             for new in visible)):
                return "keep"
            describes_old = span[1] <= m.start() and (PASSIVE_VERB.fullmatch(gap) or NAME_DESCRIPTION.fullmatch(gap))
            if not successor.search(sentence) and (connected or describes_old):
                weak = True
    return "review" if weak else None


def history_names(rows):
    """Index the adopted and localized successors by retired term ID."""
    names = defaultdict(set)
    for old, replacement, adopted, localized in rows:
        patterns = names[old["id"]]
        if replacement:
            patterns.add(spelling(replacement, old["lang"]))
        else:
            for term in (adopted, *localized):
                patterns.add(spelling(term["text"], term["lang"]))
    return {tid: re.compile("|".join(sorted(patterns)), FLAGS) for tid, patterns in names.items()}


def stored_history_names(db):
    rows = db.execute("""
        SELECT old.id, old.lang, r.replacement, new.text AS adopted_text, new.lang AS adopted_lang,
               p.text AS local_text, p.lang AS local_lang
        FROM change_retires r
        JOIN change_adopts a ON a.change_id = r.change_id
        JOIN terms old ON old.id = r.term_id
        JOIN terms new ON new.id = a.term_id
        JOIN terms p ON p.concept_id = old.concept_id AND p.status = 'preferred' AND p.id <> old.id
    """)
    return history_names(({"id": r["id"], "lang": r["lang"]}, r["replacement"],
                          {"text": r["adopted_text"], "lang": r["adopted_lang"]},
                          [{"text": r["local_text"], "lang": r["local_lang"]}]) for r in rows)


class Policy:
    def __init__(self, rules, cid):
        groups = defaultdict(list)
        self.markup = None
        self.weak_history = self.record = None
        self.record_paths = ()
        self.cues = {lang: [re.compile(regex, FLAGS)] for lang, regex in SUCCESSION.items()}
        for row in sorted(rules, key=lambda r: r["order"]):
            if row["id"] == "builtin/history":
                for lang, cues in json.loads(row.get("options") or "{}").items():
                    self.cues.setdefault(lang.lower(), []).extend(re.compile(cue, FLAGS) for cue in cues)
            if row["id"] == "builtin/markup":
                self.markup = row
            if row["id"] == "builtin/weak-history":
                self.weak_history = row
            if row["id"] == "builtin/historical-record":
                self.record = row
                self.record_paths = [PurePosixPath(p).parts for p in json.loads(row.get("options") or "[]")]
            if row["order"] >= -1 and row["concept_id"] in ("", cid):
                groups[row["kind"]].append(row)
        self.rules = []
        self.translated = {}
        self.prose = []
        for kind in KINDS:
            rows = groups[kind]
            custom = [r for r in rows if r["order"] >= 0]
            for r in custom or rows:
                pattern = re.compile(r["pattern"], FLAGS) if r["pattern"] else None
                if kind in {"translated", "translated-history"}:
                    self.translated.setdefault(kind, []).append((r, pattern))
                    continue
                self.rules.append((r, pattern))
                if kind == "prose" and pattern:
                    self.prose.append(pattern)
        # A linked source gets the same literal and context checks. An empty
        # translated-history pattern inherits the source's local history cues.
        self.source_rules = []
        for rule, pattern in self.rules:
            if rule["kind"] == "history":
                self.source_rules.extend((source, override or pattern)
                                         for source, override in self.translated["translated-history"])
            else:
                self.source_rules.append((rule, pattern))

    def history(self, block, span, lang, successor, pattern=None):
        sentence, (lo, hi), previous = sentence_context(block, span)
        before = re.split(r"[;\n]", sentence[:lo])[-1]
        if (pattern or HISTORY).search(before):
            return "keep"
        if not successor:
            return None
        locale = (lang or "").lower()
        language = base_language(locale)
        cues = self.cues.get(language, [])
        if locale != language:
            cues = cues + self.cues.get(locale, [])
        cues = [pattern] if pattern else cues
        evidence = succession(sentence, (lo, hi), successor, cues)
        if evidence:
            return evidence
        former = re.compile(spelling(sentence[lo:hi], lang), FLAGS)
        label = sentence if block.kind in {"table", "frontmatter"} else block.prose_text()
        if block.kind not in {"code", "asset", "link definition"} and alternative_label(label, former, successor):
            return "keep"
        if any(prose_name(block.heading, old.span()) and visible_successors(block.heading, old.span(), successor)
               for old in former.finditer(block.heading)):
            return "review"
        if block.kind in {"paragraph", "list"} and any(
                prose_name(clause, m.span()) and succession(clause, m.span(), successor, cues) == "keep"
                for clause in re.split(r"[;；]", previous) for m in former.finditer(clause)):
            return "review"
        return None

    def is_record(self, path, project_path):
        return any(matches_glob(PurePosixPath(name).parts, pattern)
                   for pattern in self.record_paths for name in (path, project_path) if name)

    def decide(self, path, block, line, span, index, *, lang="en", successor=None, source=False, project_path=None):
        quoted_line = line
        start = sum(map(len, block.text.splitlines(keepends=True)[:index])) if index else 0
        if block.literals:
            if block.is_literal(start + span[0], start + span[1]):
                return self.markup
            if block.kind == "frontmatter":
                quoted_line = block.prose_text()[start:start + len(line)]
        history_review = None
        for rule, pattern in (self.source_rules if source else self.rules):
            kind = rule["kind"]
            if kind == "context":
                matched = pattern and pattern.search(f"{path}\n{block.kind}\n{line}")
                if matched and rule["action"] == "unrelated":
                    matched = not any(covers(p, line, span) for p in self.prose)
            elif kind in {"history", "translated-history"}:
                evidence = self.history(block, (start + span[0], start + span[1]), lang, successor, pattern)
                matched = evidence == "keep"
                if evidence == "review" and self.weak_history:
                    history_review = rule if source else self.weak_history
                elif successor and self.is_record(path, project_path):
                    history_review = rule if source else self.record
            elif pattern:
                matched = covers(pattern, line, span)
            elif kind == "git-ref":
                matched = covers(URL, line, span) and any(
                    m.start(1) <= span[0] and span[1] <= m.end(1) for m in GIT_REF.finditer(line)
                )
            elif kind in ("url", "flag", "key", "lookup"):
                matched = covers({"url": URL, "flag": FLAG, "key": KEY, "lookup": LOOKUP}[kind], line, span)
                if not matched and kind == "key":
                    indent = len(line) - len(line.lstrip())
                    parents = (
                        s
                        for s in reversed(block.text.splitlines()[:index])
                        if s.strip() and len(s) - len(s.lstrip()) < indent
                    )
                    matched = re.fullmatch(r"\s*(?:labels|annotations):\s*", next(parents, "")) and covers(
                        re.compile(r"^\s*[^:\s]+(?=\s*:)"), line, span
                    )
            elif kind == "metadata":
                fields = (
                    s for s in reversed(block.text.splitlines()[: index + 1]) if re.match(r"^[\w-]+:", s)
                )
                matched = block.kind == "frontmatter" and METADATA.match(next(fields, ""))
            elif kind == "code":
                matched = (
                    (block.kind in {"code", "asset"} and not COMMENT.match(line))
                    or covers(INLINE, line, span)
                    or re.match(r"^\s+root\s+\d+\s", line)
                )
            elif kind == "identifier":
                matched = any(
                    m.start() <= span[0]
                    and span[1] <= m.end()
                    and not any(p.fullmatch(m[0]) for p in self.prose)
                    for m in IDENT.finditer(line)
                )
            elif kind == "quote":
                matched = (
                    block.kind == "quote"
                    or covers(QUOTED, quoted_line, span)
                    or re.match(r"^\s*<blockquote\b", line)
                )
            else:
                matched = kind in {"fallback", "prose"}
            if matched:
                if history_review and kind in {"prose", "fallback"} and rule["action"] == "rename":
                    return history_review
                return rule
        raise ValueError("No fallback rule matched")


def prose_successor(block, old, new, *, frontmatter_prose=False):
    if block.kind in {"code", "asset", "quote"} or (block.kind == "frontmatter" and not frontmatter_prose):
        return False
    text = block.scan_text
    if any(not block.is_literal(*m.span()) for m in old.finditer(text)):
        return False
    quoted_text = block.prose_text() if block.kind == "frontmatter" else text
    return any(
        not block.is_literal(*m.span())
        and not covers(QUOTED, quoted_text, m.span())
        and not any(covers(p, text, m.span()) for p in (URL, FLAG, INLINE, KEY, LOOKUP, IDENT))
        for m in new.finditer(text)
    )


def resolve_translation_links(db):
    """Let the aligned source passage decide the translated mentions that the local text leaves open.

    A pair whose content disagrees asks a person. Otherwise the source's own history of the name takes precedence
    over an adopted term in its prose. Each decision records both ends of the alignment and the local decision that
    it replaces, for plan(translation_links=False). The viewer applies the same steps in web/live.js.
    """
    rules = {r["id"]: r for r in db.execute("SELECT id, action, referent_id FROM rules")}
    history = defaultdict(set)
    for r in db.execute("SELECT u.passage_id, u.history_rule, t.concept_id FROM passage_uses u "
                        "JOIN terms t ON t.id = u.term_id WHERE u.history_rule IS NOT NULL"):
        history[r["passage_id"], r["concept_id"]].add(r["history_rule"])
    adopted = {tuple(r) for r in db.execute("""
        SELECT DISTINCT m.id, u.passage_id
        FROM mentions m
        JOIN translation_links l ON l.passage_id = m.passage_id
        JOIN mention_changes c ON c.mention_id = m.id
        JOIN change_adopts a ON a.change_id = c.change_id
        JOIN passage_uses u ON u.passage_id = l.source_passage_id AND u.term_id = a.term_id
        WHERE m.translation_rule IS NOT NULL""")}

    def deciding_rule(row):
        if not row["consistent"]:
            return "builtin/reordered" if row["translation_rule"] else None
        told = history[row["source"], row["form_concept"]]
        for rule in json.loads(row["history_candidates"] or "[]"):
            if rule in told:
                return rule
        return row["translation_rule"] if (row["id"], row["source"]) in adopted else None

    decided = {}
    for row in db.execute("""
        SELECT m.id, m.translation_rule, m.history_candidates, m.passage_id, l.source_passage_id AS source,
               l.consistent, form.concept_id AS form_concept, target.id AS target, m.rule_id AS local_rule,
               local.action AS local_action, original.name AS local_concept, suggested.text AS local_replacement
        FROM mentions m
        JOIN translation_links l ON l.passage_id = m.passage_id
        JOIN rules local ON local.id = m.rule_id
        JOIN concepts original ON original.id = m.concept_id
        JOIN terms form ON form.id = m.form_term_id
        LEFT JOIN terms suggested ON suggested.id = m.suggested_term_id
        LEFT JOIN terms target ON target.id = m.target_term
        WHERE l.consistent IS NOT NULL AND m.decision_source_passage IS NULL
        ORDER BY m.id, l.consistent, l.source_passage_id"""):
        rule = rules.get(deciding_rule(row))
        if rule and row["id"] not in decided:
            decided[row["id"]] = (
                rule["id"], rule["referent_id"] or row["form_concept"],
                row["target"] if rule["action"] == "rename" else None, row["source"], row["passage_id"],
                row["local_rule"], row["local_action"], row["local_concept"], row["local_replacement"], row["id"])
    db.executemany("""
        UPDATE mentions SET rule_id = ?, concept_id = ?, suggested_term_id = ?, decision_source_passage = ?,
               decision_translated_passage = ?, decision_local_rule = ?, decision_local_action = ?,
               decision_local_concept = ?, decision_local_replacement = ? WHERE id = ?""", decided.values())
