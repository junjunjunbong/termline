"""Kubernetes whole-word baselines and spelling tracking for the MDN change."""

import csv
import re
from bisect import bisect_right
from collections import defaultdict
from difflib import SequenceMatcher
from functools import lru_cache

from eval.baselines import BLIND, SKIP, edits, line_starts, protected_ranges

from . import CHANGE


@lru_cache(maxsize=2)
def vocabulary(vocab):
    with (vocab / "changes.csv").open(encoding="utf-8-sig", newline="") as f:
        concepts = {r["from_concept"] for r in csv.DictReader(f) if r["id"] == CHANGE}
    if len(concepts) != 1:
        raise ValueError("The MDN naming decision must identify a single concept")
    forms, preferred = defaultdict(list), {}
    with (vocab / "terms.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["concept_id"] in concepts:
                if r["status"] == "deprecated":
                    forms[r["lang"]].append(r["text"])
                elif r["status"] == "preferred":
                    preferred[r["lang"]] = r["text"]
    return forms, preferred


@lru_cache(maxsize=32)
def old_words(lang, vocab):
    forms, _ = vocabulary(vocab)
    patterns = []
    for form in sorted(set(forms[lang] + forms["en"]), key=lambda s: (-len(s), s)):
        word = re.escape(form)
        if lang.split("-")[0] in {"ja", "zh", "ko"}:
            patterns.append(r"(?a:(?<!\w)" + word + r"(?!\w))" if form.isascii() else word)
        else:
            patterns.append(r"(?<!\w)" + word + r"(?!\w)")
    return re.compile("|".join(patterns) or "(?!)", re.I)


class Readback:
    """Track source offsets through actual edits, including edits earlier on the line."""

    def __init__(self, path, before, after, mentions):
        self.path, self.before, self.after = path, before, after
        self.starts = line_starts(before)
        self.edits = edits(before, mentions)

    def offset(self, pos, *, right):
        delta = 0
        for a, b, replacement in self.edits:
            if pos <= a:
                break
            if pos < b:
                # The requested form can be part of an edited identifier.
                matcher = SequenceMatcher(None, self.before[a:b], replacement, autojunk=False)
                for _, i, j, x, y in matcher.get_opcodes():
                    if i < pos - a < j:
                        if self.before[a+i:a+j] == replacement[x:y]:
                            return a + delta + x + pos - a - i
                        return a + delta + (y if right else x)
                    if pos - a == j:
                        return a + delta + y
            delta += len(replacement) - (b - a)
        return pos + delta

    def proof(self, line, col, form):
        if not form or not 1 <= line < len(self.starts) or col < 1:
            raise ValueError("Invalid retained coordinate")
        lo = self.starts[line-1] + col - 1
        hi = lo + len(form)
        if lo >= self.starts[line] or self.before[lo:hi] != form:
            raise ValueError("Retained coordinate does not match the original parent token")
        a, b = self.offset(lo, right=False), self.offset(hi, right=True)
        applied = self.after[a:b]
        # As in the registered spelling check, underscores can delimit a token.
        def alnum(body, pos):
            return 0 <= pos < len(body) and body[pos].isascii() and body[pos].isalnum()
        joined_left = not alnum(self.before, lo-1) and alnum(self.after, a-1)
        joined_right = not alnum(self.before, hi) and alnum(self.after, b)
        return dict(path=self.path, line=line, col=col, original=form, applied=applied,
                    preserved=(applied == form and not joined_left and not joined_right))


def spelling_checks(path, body, applied, mentions, vocab):
    readback = Readback(path, body, applied, mentions)
    forms, _ = vocabulary(vocab)
    # Inventory old English names even in unrecognized API identifiers, URLs and headers.
    patterns = [r"(?:document\.)?feature[\s_-]*polic(?:y|ies)", r"feature[\s_-]*polic(?:y|ies)",
                *(re.escape(f) for f in forms["en"])]
    tokens = sorted({(m.start(), m[0]) for pattern in patterns for m in re.finditer(pattern, body, re.I)})
    checks = []
    for start, form in tokens:
        line = bisect_right(readback.starts, start)
        checks.append(readback.proof(line, start - readback.starts[line-1] + 1, form))
    return checks


def baseline_plans(page, body, vocab):
    methods = {name: {"mentions": [], "spelling": []} for name in (BLIND, SKIP)}
    applied = {}
    if body is None:
        return methods, applied
    _, preferred = vocabulary(vocab)
    starts = line_starts(body)
    protected = protected_ranges(body)
    for m in old_words(page.lang, vocab).finditer(body):
        line = bisect_right(starts, m.start())
        skip = any(a < m.end() and m.start() < b for a, b in protected)
        for name, result in methods.items():
            result["mentions"].append(dict(lang=page.lang, path=page.path, line=line,
                                           col=m.start()-starts[line-1]+1, surface=m[0],
                                           replacement=preferred.get(page.lang),
                                           action="keep" if name == SKIP and skip else "rename"))
    if page.kind == "english":
        for name, result in methods.items():
            patched = body
            mentions = result["mentions"]
            for a, b, replacement in reversed(edits(body, mentions)):
                patched = patched[:a] + replacement + patched[b:]
            applied[name] = patched
            result["spelling"] = spelling_checks(page.path, body, patched, mentions, vocab)
    return methods, applied
