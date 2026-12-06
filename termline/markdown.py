"""Source-preserving blocks and conservative monotone bilingual alignment."""
import json
import re
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import groupby
from math import log
from pathlib import PurePosixPath
from statistics import median

FENCE = re.compile(r"^\s*(`{3,}|\x7e{3,})")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+")
ITEM = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)")
TABLE = re.compile(r"^\s*\||\s\|(?:\s|$)")
REFERENCE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s+")
QUOTE = re.compile(r"^\s{0,3}>[ \t]?")
QUOTE_MARKER = re.compile(r"^([ \t]{0,3})>", re.MULTILINE)
YAML_QUOTED_VALUE = re.compile(r"""[ \t]*(?P<value>"(?:\\.|[^"\\])*"|'(?:''|[^'])*')[ \t]*(?:#.*)?$""")
MARKUP = {".md", ".markdown", ".html", ".txt", ""}


@dataclass(frozen=True)
class Block:
    line: int
    kind: str
    text: str
    literals: tuple = ()
    content: str | None = None
    opener_end: int = 0
    heading: str = ""

    @property
    def scan_text(self):
        return self.text if self.content is None else self.content

    @property
    def alignment_text(self):
        return self.scan_text[self.opener_end:]

    def is_literal(self, lo, hi):
        return any(a < hi and lo < b for a, b in self.literals)

    def prose_text(self):
        if not self.literals:
            return self.scan_text
        chunks = []
        end = 0
        for lo, hi in self.literals:
            chunks.extend((self.scan_text[end:lo], " " * (hi - lo)))
            end = hi
        return "".join([*chunks, self.scan_text[end:]])


def markdown_options(rules):
    return next((json.loads(r["options"]) for r in rules if r["id"] == "builtin/markup"), {})


def stored_markdown_options(db):
    rows = db.execute("MATCH (r:Rule {id:'builtin/markup'}) RETURN properties(r) AS rule")
    return markdown_options(row["rule"] for row in rows)


def metadata_literals(block, allowed):
    """Only the values of listed top-level YAML fields can contain prose."""
    offset = 0
    prose = False
    for line in block.text.splitlines(keepends=True):
        field = bool(line and not line[0].isspace())
        if field:
            key, sep, _ = line.partition(":")
            prose = bool(sep and key in allowed)
        if not prose or line.lstrip().startswith("#"):
            yield offset, offset + len(line)
        elif field:
            value = offset + len(key) + 1
            yield offset, value
            # Outer YAML string delimiters are syntax, including around a visible title.
            tail = line[len(key)+1:].rstrip("\r\n")
            scalar = YAML_QUOTED_VALUE.match(tail)
            if scalar:
                lo, hi = scalar.span("value")
                yield value + lo, value + lo + 1
                yield value + hi - 1, offset + len(line)
            elif comment := re.search(r"(?<!\S)#", tail):
                yield value + comment.start(), offset + len(line)
        offset += len(line)


def html_comments(body, protected):
    """Find comment delimiters in prose, ignoring openers shown as literal examples."""
    protected = iter(sorted(protected))
    span = next(protected, None)
    end = 0
    for opener in re.finditer(r"(\\*)<!--", body):
        pos = opener.end() - 4
        if pos < end or len(opener[1]) % 2:
            continue
        while span and span[1] <= pos:
            span = next(protected, None)
        if span and span[0] <= pos:
            continue
        close = body.find("-->", opener.end())
        if close == -1:
            break
        end = close + 3
        yield pos, end


def mark_literals(body, seq, options):
    spans = sorted(m.span() for pattern in options.get("literal_patterns", [])
                   for m in re.finditer(pattern, body))
    starts = [0]
    for line in body.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))
    if options.get("html_comments") and "<!--" in body:
        protected = list(spans)
        for block in seq:
            start = starts[block.line - 1]
            if block.kind in {"frontmatter", "code", "asset"}:
                protected.append((start, start + len(block.text)))
            else:
                for code in re.finditer(r"(?<!`)(`+)(?!`)[\s\S]*?(?<!`)\1(?!`)", block.scan_text):
                    protected.append((start + code.start(), start + code.end()))
        spans = sorted([*spans, *html_comments(body, protected)])
    marked = []
    first = 0
    for block in seq:
        start = starts[block.line - 1]
        end = start + len(block.text)
        while first < len(spans) and spans[first][1] <= start:
            first += 1
        local = [(0, block.opener_end)] if block.opener_end else []
        for i in range(first, len(spans)):
            a, b = spans[i]
            if a >= end:
                break
            if b > start:
                local.append((max(start, a) - start, min(end, b) - start))
        if block.kind in options.get("literal_blocks", []):
            local = [(0, len(block.text))]
        elif block.kind == "frontmatter" and "frontmatter_prose" in options:
            local.extend(metadata_literals(block, options["frontmatter_prose"]))
        # Merge overlapping masks before storing offsets or masking source evidence.
        merged = []
        for a, b in sorted(local):
            if merged and a <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            elif b > a:
                merged.append((a, b))
        marked.append(replace(block, literals=tuple(merged)) if merged else block)
    return marked


def callout_opener(line, patterns):
    if QUOTE.match(line):
        for pattern in patterns:
            if match := pattern.match(line):
                return match
    return None


def block_ranges(lines, document, *, callouts=(), frontmatter=True):
    """Classify lines independently of the source bytes used for edit coordinates."""
    i = 0
    while i < len(lines):
        start = i
        line = lines[i]
        i += 1
        if not line.strip():
            continue
        kind = "paragraph"
        if not document:
            kind = "asset"
        elif frontmatter and start == 0 and line.strip() in {"---", "+++"} and line in lines[i:]:
            kind = "frontmatter"
            i = lines.index(line, i) + 1
        elif match := FENCE.match(line):
            kind = "code"
            close = re.compile(r"^\s*" + match[1][0] + "{%d,}" % len(match[1]) + r"\s*$")
            while i < len(lines):
                i += 1
                if close.match(lines[i - 1]):
                    break
        elif match := HEADING.match(line):
            kind = "heading" + str(len(match[1]))
        elif REFERENCE.match(line):
            kind = "link definition"
        elif (callouts and (start == 0 or not QUOTE.match(lines[start-1]))
              and (opener := callout_opener(line, callouts))):
            # Parse the quoted contents as Markdown. Only the outer marker is
            # removed, so a nested quotation or fenced listing retains its kind.
            marker_end = QUOTE.match(line).end()
            if "marker" in opener.re.groupindex:
                marker_end = max(marker_end, opener.end("marker"))
            inner = [line[marker_end:].lstrip(" \t")]
            while i < len(lines):
                following = lines[i]
                if QUOTE.match(following):
                    inner.append(QUOTE.sub("", following, count=1))
                elif (inner[-1].strip() and following.strip()
                      and not any(p.search(following) for p in (FENCE, HEADING, ITEM, TABLE, REFERENCE))):
                    inner.append(following)  # A lazy paragraph continuation.
                else:
                    break
                i += 1
            # Attach a standalone label and any blank lines to the first
            # content block, just as for a label and body on the same line.
            children = block_ranges(inner, True, frontmatter=False)
            _, end, first_kind, _ = next(children, (0, len(inner), "paragraph", None))
            yield start, start + end, first_kind, marker_end
            for a, b, kind, _ in children:
                yield start + a, start + b, kind, 0
            continue
        elif TABLE.search(line):
            kind = "table"
        else:
            if ITEM.match(line):
                kind = "list"
            elif QUOTE.match(line):
                kind = "quote"
            while i < len(lines) and lines[i].strip():
                if ((kind != "quote" and QUOTE.match(lines[i]))
                        or any(p.search(lines[i]) for p in (FENCE, HEADING, ITEM, TABLE, REFERENCE))):
                    break
                i += 1
        yield start, i, kind, None


def blocks(path, body, options=None):
    lines = body.splitlines()
    raw_lines = body.splitlines(keepends=True)
    document = PurePosixPath(path).suffix.lower() in MARKUP
    callouts = [re.compile(p) for p in (options or {}).get("callouts", [])]
    result = []
    for start, end, kind, opener_end in block_ranges(lines, document, callouts=callouts):
        text = "".join(raw_lines[start:end-1]) + lines[end-1]
        # Spaces in place of quote markers let a name wrap across lines while
        # keeping every match offset valid in the original Markdown.
        content = QUOTE_MARKER.sub(r"\1 ", text) if opener_end is not None else None
        result.append(Block(start + 1, kind, text, content=content, opener_end=opener_end or 0))
    if options:
        result = mark_literals(body, result, options)
    heading = outer_heading = ""
    for i, block in enumerate(result):
        if block.content is None or block.opener_end:
            heading = outer_heading
        if block.kind.startswith("heading"):
            heading = block.prose_text()
            if block.content is None:
                outer_heading = heading
        elif heading and block.kind in {"paragraph", "list"}:
            result[i] = replace(block, heading=heading)
    return result


def occurrences(block, matcher):
    """Yield a match, line index and enclosing line(s), preserving hard-wrapped terms."""
    matches = ((m, None) for m in matcher.finditer(block.scan_text))
    for (match, _), index, line, span in occurrence_contexts(block, matches):
        yield match, index, line, span


def occurrence_contexts(block, matches):
    """Attach the resolver's line and span to each (match, form) pair."""
    lines = block.text.splitlines(keepends=True)
    starts, pos = [], 0
    for line in lines:
        starts.append(pos)
        pos += len(line)
    for m, form in matches:
        i = bisect_right(starts, m.start()) - 1
        j = bisect_right(starts, m.end() - 1) - 1
        end = starts[j] + len(lines[j].splitlines()[0])
        yield (m, form), i, block.scan_text[starts[i]:end], (m.start()-starts[i], m.end()-starts[i])


CUE = re.compile(
    r'https?://[^\s)>"\]]+|`([^`\n]+)`|(?:term_id|id)="([^"]+)"|'
    r'\b(?:[A-Z]{2,}[a-zA-Z0-9]*|[A-Z][a-z]+[A-Z][A-Za-z0-9]+)\b', re.ASCII
)


def cues(block):
    text = block.alignment_text
    keys = {"text:" + text.strip()} if text.strip() or block.content is None else set()
    for m in CUE.finditer(text):
        keys.add("literal:" + (m[1] or m[2] or m[0]))
    if block.kind.startswith("heading"):
        slug = re.search(r"\{#([\w-]+)\}", text)
        words = text.lstrip("# ").strip().lower()
        keys.add("heading:" + (slug[1] if slug else re.sub(r"[^\w-]+", "-", words).strip("-")))
    return keys


def monotone(pairs):
    """Longest increasing subsequence of the source positions."""
    ends, indices, parents = [], [], []
    for i, (_, en) in enumerate(pairs):
        j = bisect_left(ends, en)
        parents.append(indices[j - 1] if j else -1)
        if j == len(ends):
            ends.append(en)
            indices.append(i)
        else:
            ends[j], indices[j] = en, i
    i = indices[-1] if indices else -1
    chain = []
    while i >= 0:
        chain.append(pairs[i])
        i = parents[i]
    return chain[::-1]


def align(translation, source):
    """Return (translation index, source index, method, evidence) in document order."""
    def index(seq):
        found = defaultdict(list)
        for i, block in enumerate(seq):
            for cue in cues(block):
                found[block.kind, cue].append(i)
        return found

    ki, ei = index(translation), index(source)
    votes = defaultdict(list)
    for key, positions in ki.items():
        targets = ei.get(key, [])
        if len(positions) == len(targets) == 1:
            votes[positions[0], targets[0]].append(key[1])

    def best(groups):
        out = {}
        for i, items in groups.items():
            top = max(items)
            if sum(score == top[0] for score, _ in items) == 1:
                out[i] = top[1]
        return out

    forward, reverse = defaultdict(list), defaultdict(list)
    for (k, e), shared in votes.items():
        score = len(shared)
        forward[k].append((score, e))
        reverse[e].append((score, k))
    rb = best(reverse)
    pairs = sorted((k, e) for k, e in best(forward).items() if rb.get(e) == k)
    anchors = monotone(pairs)
    result = []
    prev_k = prev_e = -1
    for k, e in [*anchors, (len(translation), len(source))]:
        left, right = translation[prev_k + 1:k], source[prev_e + 1:e]
        if [b.kind for b in left] == [b.kind for b in right]:
            result.extend((prev_k + 1 + n, prev_e + 1 + n, "block order",
                           f"position {n + 1} of {len(left)} matching block kinds") for n in range(len(left)))
        if k < len(translation):
            cue = min(votes[k, e])
            basis = "identical block text" if cue.startswith("text:") else cue
            result.append((k, e, "shared anchor", basis))
        prev_k, prev_e = k, e
    return result


def checked_alignment(translation, source, concepts):
    """Keep positional edges, with the result of comparing all partners in each gap."""
    def features(block):
        text = block.alignment_text
        return (concepts(text), set(re.findall(r"\d+(?:\.\d+)*", text)),
                {m[2] for m in re.finditer(r"(`+)(?!`)(.+?)\1", text)},
                set(re.findall(r"""(?:\]\(<?|^\s*\[[^\]]+\]:\s*<?|href=["'])([^\s)>"']+)""", text, re.M)))

    for method, links in groupby(align(translation, source), key=lambda link: link[2]):
        gap = list(links)
        if method == "shared anchor" or len(gap) == 1:
            check = "Shared anchor." if method == "shared anchor" else "Only one possible partner in the gap."
            for link in gap:
                yield (*link, True, check)
            continue
        sources = [features(source[j]) for _, j, _, _ in gap]
        translations = [features(translation[i]) for i, _, _, _ in gap]
        common = [set.intersection(*group) for group in zip(*translations)]
        ratios = []
        for i, j, _, _ in gap:
            left, right = translation[i].alignment_text, source[j].alignment_text
            ratios.append(log(len(left) / len(right)) if left.strip() and right.strip() else None)
        measured = [r for r in ratios if r is not None]
        typical = median(measured) if measured else None
        for n, link in enumerate(gap):
            local = [group - shared for group, shared in zip(translations[n], common)]
            matches = [tuple(len(a & b) for a, b in zip(local, candidate)) for candidate in sources]
            scores = [sum(counts) for counts in matches]
            best = max(scores)
            comparison_ratio = ratios[1 - n] if len(gap) == 2 else typical
            if best > scores[n]:
                alternate = scores.index(best)
                partner = source[gap[alternate][1]]
                features_matched = ", ".join(label for label, a, b in zip(
                    ("concepts", "numbers", "inline code", "link targets"), matches[alternate], matches[n]
                ) if a > b)
                yield (*link, False, f"More matches for {features_matched} in the source block at line {partner.line}.")
            elif ratios[n] is None:
                yield (*link, False, "An empty block prevents a length comparison.")
            elif len(measured) == 1:
                yield (*link, True, "No other pair in the gap has two nonempty blocks to compare.")
            elif abs(ratios[n] - comparison_ratio) > log(4):
                yield (*link, False, "The relative lengths are unusual for this gap.")
            else:
                yield (*link, True, "Content and relative length are consistent with block order.")
