"""Fit a replacement to the words around it: sentence case, then a Korean particle."""

import re

from .korean import agree, particle_forms

# Markdown markers and opening punctuation that can come before the first word of a sentence.
LEAD = re.compile(r"[\s#>*_~`(\[\"'“‘«+\-]*\Z")
LINE_MARKER = re.compile(r"[ \t]*(?:[-+*#>]|\d+[.)])")
SENTENCE_END = ".!?。！？"


def opens_sentence(head, complete=True):
    """Whether only markup or opening punctuation separate a span from the start of its sentence.

    head is the text before the span. It is complete when it starts at a passage boundary.
    """
    cut = LEAD.search(head).start()
    before, lead = head[:cut], head[cut:]
    if not before:
        return complete
    if before[-1] in SENTENCE_END and any(c.isspace() for c in lead):
        return True
    _, newline, line = lead.rpartition("\n")
    return bool(newline and LINE_MARKER.match(line))


def capital(surface, head, complete=True):
    """A capitalized span that opens its sentence gives a lowercase replacement a capital."""
    return surface[:1].isupper() and opens_sentence(head, complete)


def capitalize(word):
    """Capitalize a dictionary-form name. Names such as iOS keep their own spelling."""
    first = word.split(maxsplit=1)[0] if word.strip() else ""
    if word[:1].islower() and first == first.lower():
        return word[:1].upper() + word[1:]
    return word


def fit(surface, replacement, lang, *, capitalized=False, tail=""):
    """The (surface, replacement) edit that puts a replacement in its sentence."""
    if not replacement:
        return surface, replacement
    word = capitalize(replacement) if capitalized else replacement
    return agree(surface, word, particle_forms(lang, tail))
