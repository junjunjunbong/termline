"""Fit a replacement to the words around it: sentence case, then a Korean particle."""

import re

from .korean import agree, particle_forms

# Inline openers that can come directly before the first word of a sentence on the same line.
OPEN_INLINE = re.compile(r"[ \t*_~`(\[\"'“‘«]*\Z")
# Closing inline markup or punctuation that can trail sentence-ending punctuation.
CLOSE_INLINE = re.compile(r"[*_~`)\]'\"”’»]*\Z")
# Line-start Markdown markers (bullets/headings/numbers need trailing space so wrapped **bold** is not a bullet).
LINE_OPEN = re.compile(r"[ \t]*(?:(?:[-+*]|#{1,6}|\d+[.)])[ \t]+|[|][ \t]*)")
QUOTE_OPEN = re.compile(r"[ \t]*>[ \t]*")
CALLOUT_LINE = re.compile(r"^[ \t]*>[ \t]*\[![A-Za-z]+\][ \t]*$")
SENTENCE_END = ".!?。！？"
ABBREV = re.compile(
    r"(?:\b(?:e\.g|i\.e|vs|etc|fig|no|dr|mr|mrs|ms|prof|st|dept|est|approx|inc|ltd|corp|co|vol|ch|sec|pp|ref)"
    r"|(?:\b[A-Za-z]\.){1,3}[A-Za-z])\Z",
    re.IGNORECASE,
)


def _ends_sentence(text):
    stem = text[:CLOSE_INLINE.search(text).start()]
    if not stem or stem[-1] not in SENTENCE_END:
        return False
    if stem[-1] == "." and ABBREV.search(stem[:-1]):
        return False
    return True


def opens_sentence(head, complete=True):
    """Whether only markup or opening punctuation separate a span from the start of its sentence.

    head is the text before the span. It is complete when it starts at a passage boundary.
    """
    prev, newline, line = head.rpartition("\n")
    cut = OPEN_INLINE.search(line).start()
    prefix, openers = line[:cut], line[cut:]
    if prefix.endswith("|"):
        return True
    rest, quoted = line, False
    while match := QUOTE_OPEN.match(rest):
        quoted = True
        rest = rest[match.end():]
    if marker := LINE_OPEN.match(rest):
        after_marker = rest[marker.end():]
        if OPEN_INLINE.fullmatch(after_marker):
            return True
    if not prefix or OPEN_INLINE.fullmatch(rest):
        if not newline:
            return complete
        prev_clean = prev.rstrip()
        if not prev_clean:
            return complete
        last_prev = prev_clean.rsplit("\n", 1)[-1]
        if quoted and not QUOTE_OPEN.match(last_prev):
            return True
        if quoted and CALLOUT_LINE.match(last_prev):
            return True
        return _ends_sentence(prev_clean)
    return any(c.isspace() for c in openers) and _ends_sentence(prefix)


def capital(surface, head, complete=True):
    """A capitalized span that opens its sentence gives a lowercase replacement a capital."""
    return surface[:1].isupper() and opens_sentence(head, complete)


def capitalize(word):
    """Capitalize a dictionary-form name. Names such as iOS keep their own spelling."""
    first = word.split(maxsplit=1)[0] if word.strip() else ""
    prefix, sep, _ = first.partition("-")
    head = prefix if sep and len(prefix) > 1 else first
    if word[:1].islower() and head == head.lower():
        return word[:1].upper() + word[1:]
    return word


def fit(surface, replacement, lang, *, capitalized=False, tail=""):
    """The (surface, replacement) edit that puts a replacement in its sentence."""
    if not replacement:
        return surface, replacement
    word = capitalize(replacement) if capitalized else replacement
    return agree(surface, word, particle_forms(lang, tail))
