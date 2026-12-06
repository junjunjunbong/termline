"""Extract review candidates with explicit word boundaries and passage evidence."""

import re

from .markdown import occurrences
from .resolve import spelling
from .similarity import normalize

# Prefer a bounded phrase supplied by the author to guessing word boundaries.
PHRASE = r"[^\W\d_][\w-]*(?:[ \t]+[\w-]+){0,5}"
LINK = re.compile(r"(?<!!)\[([^\[\]\n]+)\]\(([^()\s]+)\)")
STRONG = re.compile(r"\*\*(" + PHRASE + r")\*\*")


def candidate_spans(local, source, spans):
    """A matching link label, a term-only heading, or a marked local phrase."""
    text = local.prose_text()
    destinations = {m[2] for m in LINK.finditer(source.scan_text) if m.span(1) in spans}

    def destination(href):
        # MDN translates the locale of a local link but preserves its slug.
        return re.sub(r"^/[a-zA-Z]{2}(?:-[a-zA-Z]{2})?/docs/", "/docs/", href)

    targets = {destination(d) for d in destinations}
    positions = {m.span(1) for m in LINK.finditer(text) if destination(m[2]) in targets}
    positions.update(m.span(1) for m in STRONG.finditer(text))
    if local.kind.startswith("heading") and source.kind.startswith("heading"):
        if any(source.scan_text[a:b] == source.scan_text.lstrip("# ").strip() for a, b in spans):
            title = text.lstrip("# ").strip()
            a = text.index(title)
            positions.add((a, a + len(title)))
    return sorted((a, b) for a, b in positions if b - a <= 80 and re.fullmatch(PHRASE, text[a:b]))


def glosses(block, adopted, source_lang):
    """An authored bilingual gloss of the adopted name, in either marked order."""
    english = "(?ai:" + spelling(adopted, source_lang) + ")"
    matchers = [
        re.compile(english + r"[ \t]*[(（](" + PHRASE + r")[)）]", re.I),
        re.compile(r"^(?:#{1,6}[ \t]+)?(" + PHRASE + r")[ \t]*[(（]" + english + r"[)）][ \t]*$", re.M),
        re.compile(r"\*\*(" + PHRASE + r")\*\*[ \t]*[(（]" + english + r"[)）]", re.I),
    ]
    for matcher in matchers:
        for match, i, line, span in occurrences(block, matcher):
            if ("\n" not in match[0] and len(match[1]) <= 80 and not block.is_literal(*match.span())
                    and normalize(match[1]) != normalize(adopted)):
                yield match[1], i, line, span
