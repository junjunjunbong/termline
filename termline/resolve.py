"""Classify a single occurrence using ordered contexts and project vocabulary rules."""

import json
import re
from collections import defaultdict
from pathlib import PurePosixPath

from .korean import HANGUL, RIGHT_BOUNDARY, base_language
from .paths import matches_glob

FLAGS = re.IGNORECASE | re.ASCII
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
        MATCH (old:Term)<-[r:RETIRES]-(:Change)-[:ADOPTS]->(new:Term)
        MATCH (old)-[:NAMES]->(:Concept)<-[:NAMES]-(p:Term {status:'preferred'})
        RETURN properties(old) AS old, r.replacement AS replacement, properties(new) AS adopted,
               collect(properties(p)) AS localized
    """)
    return history_names((r["old"], r["replacement"], r["adopted"], r["localized"]) for r in rows)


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


# Source history takes precedence over an adopted term in prose.
_TRANSLATION_BASE = """
        MATCH (m:Mention)-[:IN]->(p:Passage)-[link:TRANSLATION_OF]->(s:Passage)
        MATCH (m)-[decision:DECIDED_BY]->(local:Rule)
        MATCH (m)-[ref:REFERS_TO]->(original:Concept)
        MATCH (m)-[:HAS_FORM]->(form:Term)
    """

_TRANSLATION_RECORD = """
        MATCH (concept:Concept {id: CASE WHEN rule.referent_id IS NULL OR rule.referent_id=''
                                    THEN form.concept_id ELSE rule.referent_id END})
        OPTIONAL MATCH (m)-[suggestion:SUGGESTS]->(prev:Term)
        CREATE (m)-[:DECIDED_BY {translated_passage:p.id, source_passage:s.id,
                local_rule:local.id, local_action:local.action, local_concept:original.name,
                local_replacement:prev.text}]->(rule)
        CREATE (m)-[:REFERS_TO]->(concept)
        DELETE decision, ref, suggestion
    """

TRANSLATION_STATEMENTS = (
    _TRANSLATION_BASE + """
        MATCH (rule:Rule {id:'builtin/reordered'})
        WHERE link.consistent=false AND m.translation_rule IS NOT NULL
        WITH DISTINCT m, p, s, decision, local, ref, original, form, rule
    """ + _TRANSLATION_RECORD,
    _TRANSLATION_BASE + """
        MATCH (s)-[use:USES]->(:Term)-[:NAMES]->(:Concept {id:form.concept_id})
        MATCH (rule:Rule {id:use.history_rule}) WHERE rule.id IN m.history_candidates AND link.consistent=true
        WITH DISTINCT m, p, s, decision, local, ref, original, form, rule
    """ + _TRANSLATION_RECORD,
    _TRANSLATION_BASE + """
        MATCH (m)-[:FOR_CHANGE]->(:Change)-[:ADOPTS]->(term:Term)<-[:USES]-(s)
        MATCH (rule:Rule {id:m.translation_rule})
        WHERE decision.source_passage IS NULL AND link.consistent=true
        WITH DISTINCT m, p, s, decision, local, ref, original, form, rule
    """ + _TRANSLATION_RECORD,
    """
        MATCH (m:Mention)-[decision:DECIDED_BY]->(rule:Rule {action:'rename'})
        WHERE decision.source_passage IS NOT NULL
        MATCH (t:Term {id:m.target_term})
        CREATE (m)-[:SUGGESTS]->(t)
    """,
)
