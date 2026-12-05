"""Whole-word replacements, with and without Markdown protection."""

import bisect
import csv
import re
from collections import defaultdict
from functools import lru_cache

from .predict import VOCAB

BLIND = "find-and-replace"
SKIP = "skip URLs and code"
ENGLISH = re.compile(r"(?<!\w)masters?(?!\w)", re.I | re.ASCII)
# Retained coordinates count underscores as delimiters.
SPELLING_TOKEN = re.compile(r"(?<![A-Za-z0-9])masters?(?![A-Za-z0-9])", re.I | re.ASCII)


@lru_cache(maxsize=2)
def vocabulary(vocab):
    forms = defaultdict(list)
    preferred = {}
    with (vocab / "terms.csv").open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["status"] == "preferred":
                preferred[row["lang"]] = row["text"]
            elif row["status"] == "deprecated":
                forms[row["lang"]].append(row["text"])
    return forms, preferred


@lru_cache(maxsize=None)
def old_words(lang, vocab=VOCAB):
    forms, _ = vocabulary(vocab)
    patterns = []
    for form in sorted(set(forms[lang] + forms["en"]), key=lambda s: (-len(s), s)):
        if form.casefold() == "master":
            patterns.append("(?a:" + ENGLISH.pattern + ")" if lang in {"ko", "ja", "zh-cn"}
                            else ENGLISH.pattern)
        elif lang in {"ko", "ja", "zh-cn"} and not form.isascii():
            patterns.append(re.escape(form))
        else:
            patterns.append(r"(?<!\w)" + re.escape(form) + r"(?!\w)")
    return re.compile("|".join(patterns), re.I)


FENCE = re.compile(r"(?m)^ {0,3}(`{3,}|\x7e{3,})([^\n]*)")
URL_START = re.compile(r"\b[a-z][a-z0-9.+-]*://|(?<!\w)//|\bwww\.|\bmailto:", re.I)
DESTINATION = re.compile(r"""(?ix)
    \b(?:src|href)\s*=\s*(?P<attribute>"[^"]*"|'[^']*'|[^\s>]+)
    |^[ ]{0,3}\[[^\]\n]+\]:[ \t]*(?P<reference><[^>\n]+>|\S+)
""", re.M)


def destination_end(body, start):
    i = start
    depth = 0
    while i < len(body) and not body[i].isspace():
        char = body[i]
        if char in "<>\"'`" or (char == ")" and not depth):
            break
        if char == "\\":
            i += 2
            continue
        depth += (char == "(") - (char == ")")
        i += 1
    return i


def protected_ranges(body):
    ranges = [m.span(m.lastgroup) for m in DESTINATION.finditer(body)]
    ranges.extend((m.start(), destination_end(body, m.end())) for m in URL_START.finditer(body))
    ranges.extend(m.span() for m in re.finditer(r"<code\b[^>]*>.*?</code\s*>", body, re.I | re.S))
    # Inline Markdown destinations can contain balanced parentheses or a title.
    for dest in re.finditer(r"\]\([ \t]*", body):
        start = dest.end()
        if body[start:start+1] == "<":
            end = body.find(">", start + 1)
            if end >= 0:
                ranges.append((start, end + 1))
            continue
        ranges.append((start, destination_end(body, start)))
    # Identify complete fences first, including an unclosed fence through EOF.
    fence = None
    code = []
    for match in FENCE.finditer(body):
        run, tail = match.groups()
        if fence is None:
            if run[0] != "`" or "`" not in tail:
                fence = match
        elif run[0] == fence[1][0] and len(run) >= len(fence[1]) and not tail.strip():
            code.append((fence.start(), match.end()))
            fence = None
    if fence:
        code.append((fence.start(), len(body)))
    # Match equal-length backtick delimiters only within the same prose block.
    begin = 0
    for lo, hi in [*code, (len(body), len(body))]:
        for block in re.finditer(r"[^\n]+(?:\n(?![ \t]*\n)[^\n]+)*", body[begin:lo]):
            runs = list(re.finditer(r"`+", block[0]))
            next_by_size = {}
            pairs = {}
            for i in reversed(range(len(runs))):
                size = len(runs[i][0])
                if size in next_by_size:
                    pairs[i] = next_by_size[size]
                next_by_size[size] = i
            i = 0
            while i < len(runs):
                if i in pairs:
                    j = pairs[i]
                    base = begin + block.start()
                    ranges.append((base + runs[i].start(), base + runs[j].end()))
                    i = j + 1
                else:
                    i += 1
        begin = hi
    return sorted(ranges + code)


def line_starts(body):
    starts = [0]
    for line in body.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    return starts


def edits(body, mentions):
    starts = line_starts(body)
    spans = []
    for m in mentions:
        if m["action"] != "rename":
            continue
        lo = starts[m["line"] - 1] + m["col"] - 1
        hi = lo + len(m["surface"])
        if body[lo:hi] != m["surface"]:
            raise ValueError("Plan coordinates disagree with the input")
        spans.append((lo, hi, m["replacement"]))
    return sorted(spans)


def spelling_checks(originals, applied, mentions):
    """Track each original English token into the file read back after apply."""
    by_path = defaultdict(list)
    for m in mentions:
        by_path[m["path"]].append(m)
    checks = []
    for path, body in originals.items():
        starts = line_starts(body)
        spans = edits(body, by_path[path])
        delta = i = 0
        for match in SPELLING_TOKEN.finditer(body):
            lo, hi = match.span()
            while i < len(spans) and spans[i][1] <= lo:
                a, b, replacement = spans[i]
                delta += len(replacement) - (b - a)
                i += 1
            a, b = lo + delta, hi + delta
            if i < len(spans) and spans[i][0] < hi:
                left, right, replacement = spans[i]
                if (left, right) != (lo, hi):
                    raise ValueError("A rename partially overlaps an English token")
                b = a + len(replacement)
            new = applied[path][a:b]
            token = SPELLING_TOKEN.match(applied[path], a)
            preserved = bool(token and token.span() == (a, b) and new == match[0])
            line = bisect.bisect_right(starts, lo)
            checks.append(dict(path=path, line=line, col=lo - starts[line-1] + 1,
                               original=match[0], applied=new, preserved=preserved))
    return checks


def baseline_plans(texts, vocab=VOCAB):
    _, preferred = vocabulary(vocab)
    methods = {name: {"mentions": [], "spelling": []} for name in (BLIND, SKIP)}
    for path, body in texts.items():
        lang = path.split("/")[1]
        starts = line_starts(body)
        protected = protected_ranges(body)
        plan = []
        for m in old_words(lang, vocab).finditer(body):
            line = bisect.bisect_right(starts, m.start())
            skip = any(a < m.end() and m.start() < b for a, b in protected)
            plan.append((dict(lang=lang, path=path, line=line, col=m.start()-starts[line-1]+1,
                              surface=m[0], replacement=preferred.get(lang)), skip))
        for name, result in methods.items():
            mentions = [dict(m, action="keep" if name == SKIP and skip else "rename")
                        for m, skip in plan]
            result["mentions"].extend(mentions)
            if lang == "en":
                patched = body
                for a, b, replacement in reversed(edits(body, mentions)):
                    patched = patched[:a] + replacement + patched[b:]
                result["spelling"].extend(spelling_checks({path: body}, {path: patched}, mentions))
    return methods
