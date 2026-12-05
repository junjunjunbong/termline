"""Align the two observed versions of an MDN page. All offsets refer to source text."""
from collections import Counter
from os.path import commonprefix
from dataclasses import dataclass
from difflib import SequenceMatcher
import re


OLD = r"(?ai:feature[ -]policy)|FeaturePolicy|featurePolicy"
NEW = r"(?ai:permissions policy|permissions policies|permissions-policy)|PermissionsPolicy|permissionsPolicy"
# Local names observed in the selected translation diffs, independent of vocabulary.
LOCAL = {
    "en": ((), ()),
    "ja": (("機能ポリシー",), ("権限ポリシー", "許可ポリシー")),
    "zh-cn": (("功能策略",), ("权限策略", "permission policy")),
}


@dataclass(frozen=True)
class Token:
    col: int
    form: str
    old: bool
    kind: str
    use: str


@dataclass
class Line:
    text: str
    normalized: str
    tokens: dict
    role: str


def pattern(lang):
    retired, adopted = LOCAL[lang]
    old = "|".join((OLD, *map(re.escape, retired)))
    new = "|".join((NEW, *map(re.escape, adopted)))
    return re.compile(r"(?<![A-Za-z0-9])(?:(?P<old>" + old + ")|" + new + r")(?![A-Za-z0-9])")


def lines(body, lang):
    """Mark syntax on the original document, including multiline macro and code spans."""
    rx = pattern(lang)
    literal = re.compile(
        r"\{\{.*?\}\}|<(?P<tag>code|pre)\b[^>]*>.*?</(?P=tag)>|"
        r"(?P<ticks>`+)[^\n]*?(?P=ticks)|\]\((?:[^()\n]|\([^()\n]*\))*\)|"
        r"(?:https?://|href=[\"'])[^\s<>]+|<[^>\n]+>|^\s*\[[^\]\n]+\]:\s*\S+",
        re.S | re.M | re.I,
    )
    protected = bytearray(len(body))
    for m in literal.finditer(body):
        protected[m.start():m.end()] = b"\x01" * len(m.group())
    result, offset = [], 0
    front = body.startswith("---\n")
    fence = ""
    for i, raw in enumerate(body.splitlines(keepends=True)):
        text = raw.rstrip("\r\n")
        delimiter = re.match(r"^\s*(?:>\s*)?(`{3,}|\x7e{3,})", text)
        if front and i and text == "---":
            front = False
        title = front and text.startswith("title:")
        role = "text"
        if front:
            role = "metadata:" + (text.split(":", 1)[0] if ":" in text and text[0:1] != " " else "item")
        elif fence or delimiter:
            role = "code"
        elif re.match(r"^\s*- (?!:)", text):
            role = "list"
        elif re.match(r"^#{1,6} ", text):
            role = "heading"
        normalized, tokens, end = "", {}, 0
        for m in rx.finditer(text):
            form = m.group()
            kind = "header" if "-" in form else "name"
            if form in {"featurePolicy", "FeaturePolicy", "permissionsPolicy", "PermissionsPolicy"}:
                kind = "api"
            if kind == "header" and form == "feature-policy" and not protected[offset + m.start()] and not front and role == "text":
                # A bare lowercase adjective or name can occur in running prose.
                # A following header noun or directive keeps the HTTP spelling literal.
                if not re.match(r"\s+(?:HTTP\s+)?(?:header|directive)\b", text[m.end():], re.I):
                    kind = "name"
            syntax = kind != "name" or (front and not title) or role == "code" or protected[offset + m.start()]
            normalized += text[end:m.start()]
            tokens[len(normalized)] = Token(m.start() + 1, form, m.lastgroup == "old", kind,
                                            "literal_change" if syntax else "published")
            normalized += {"name": "\ue000", "header": "\ue001", "api": "\ue002"}[kind]
            end = m.end()
        result.append(Line(text, normalized + text[end:], tokens, role))
        if delimiter:
            marker = delimiter[1]
            if not fence:
                fence = marker
            elif marker.startswith(fence) and not text[delimiter.end():].strip():
                fence = ""
        offset += len(raw)
    return result


def matcher(a, b):
    return SequenceMatcher(None, a, b, autojunk=False)


def content_words(text):
    stop = {"the", "and", "for", "that", "are", "this", "with", "http", "header", "you",
            "your", "can", "will", "must", "from", "its", "has", "was", "into", "our", "how"}
    words = set(re.findall(r"[a-zA-Z]{3,}", text.lower())) - stop
    return {re.sub(r"(?:ed|s)$", "", w) for w in words}


def words_near(text):
    """Remove markup for context comparison. Preserve the name inside a visible label."""
    text = re.sub(r"\]\([^()]*\)", " ", text.lower())
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[*`\[\]]", "", text)
    return re.sub(r"\s+", " ", text)


def signature(line, pos):
    # The same header can occur in dozens of unrelated directive rows.
    suffix = line.normalized[pos + 1:]
    route = re.match(r"/([a-zA-Z0-9-]+)", suffix)
    if route:
        return route[1].lower()
    directive = re.match(r":\s*([a-z][\w-]*)", suffix, re.I)
    if directive and line.role == "code":
        return directive[1].lower()
    return ""


def linked_page(line, token):
    for match in re.finditer(r"\[([^\]\n]+)\]\((/[^ ()]+)\)", line.text):
        if match.start(1) <= token.col - 1 < match.end(1):
            return match[2].lower().replace("feature_policy", "permissions_policy")
    return ""


def proximity(a, pos, b, other):
    left = words_near(a.normalized[:pos]).rstrip()
    right = words_near(a.normalized[pos + 1:]).lstrip()
    before = words_near(b.normalized[:other]).rstrip()
    after = words_near(b.normalized[other + 1:]).lstrip()
    l = commonprefix([left[::-1], before[::-1]])[::-1]
    r = commonprefix([right, after])
    return len(l) + len(r), max(len(l), len(r)), content_words(l + " " + r)


def rank_pair(a, pos, b, other, same_hunk, similarity, shared, overlap, unique):
    old, new = a.tokens[pos], b.tokens[other]
    if old.kind != new.kind or (not old.old and old.form != new.form):
        return None
    if old.old and new.old and old.form != new.form:
        return None
    if signature(a, pos) != signature(b, other):
        return None
    exact = old.form == new.form
    slug_a = a.normalized.casefold().replace("feature_policy", "permissions_policy")
    slug_b = b.normalized.casefold().replace("feature_policy", "permissions_policy")
    ordinal = tuple(a.tokens).index(pos) == tuple(b.tokens).index(other)
    if slug_a == slug_b and ordinal:
        return 8 + exact, 1
    if exact and a.role == "heading" and a.text.strip("# ") == old.form:
        return 8, 1
    total, longest, anchors = proximity(a, pos, b, other)
    # When the child explicitly retains a token, it needs the same textual
    # evidence as a replacement. A newly added historical note is not a survival.
    if longest >= 14 and (anchors or total >= 22):
        return 6, min(total, 150) + similarity
    if similarity >= (0.65 if same_hunk else 0.80) and (shared >= 9 or anchors):
        if total >= 2 or (len(a.tokens) == len(b.tokens) == 1):
            return 5, similarity + min(total, 150) / 150
    if signature(a, pos) and a.role == "code" and (overlap or shared >= 8):
        return 5, similarity
    if len(overlap) >= 5 and shared >= 35 and similarity >= 0.4:
        return 4, similarity
    if same_hunk and longest >= 5 and anchors and similarity >= 0.40:
        return 4, similarity
    # Major rewrites can preserve only a clause or a few distinctive words.
    # Never use this fallback for a retained spelling or an unrelated link.
    if not exact and old.kind == "name" and old.use == new.use == "published":
        if same_hunk and similarity >= 0.38 and len(overlap) >= 3 and (shared >= 12 or longest >= 4):
            return 3, similarity
        old_link, new_link = linked_page(a, old), linked_page(b, new)
        if old_link and new_link and (same_hunk or unique):
            if old_link == new_link:
                return 3, similarity
            if unique and same_hunk and a.role == "list" and old_link.startswith(new_link + "/"):
                return 2, similarity
        if unique and (len(overlap) >= 3 or (same_hunk and shared >= 12 and overlap)):
            return 2, similarity
    return None


def align(before, after):
    raw = SequenceMatcher(lambda text: not text.strip(), [line.text for line in before],
                          [line.text for line in after], autojunk=False)
    mapping, occupied = {}, set()
    left, right = {}, {}
    for group, (tag, a, b, c, d) in enumerate(raw.get_opcodes()):
        if tag == "equal":
            for i, j in zip(range(a, b), range(c, d)):
                for pos, t in before[i].tokens.items():
                    mapping[i, pos] = (j, after[j].tokens[pos])
        else:
            left.update(dict.fromkeys(range(a, b), group))
            right.update(dict.fromkeys(range(c, d), group))

    old_counts = Counter((t.kind, t.use) for i in left for t in before[i].tokens.values() if t.old)
    old_hunks = Counter((group, t.kind) for i, group in left.items() for t in before[i].tokens.values() if t.old)
    new_hunks = Counter((group, t.kind) for j, group in right.items() for t in after[j].tokens.values() if not t.old)
    new_counts = Counter((t.kind, t.use) for j in right for t in after[j].tokens.values() if not t.old)
    choices = []
    for i, group in left.items():
        a = before[i]
        if not a.tokens:
            continue
        for j, group2 in right.items():
            b = after[j]
            if not b.tokens or a.role != b.role:
                continue
            # A changed link to a different resource cannot establish a rename
            # just because both resource titles and URLs contain a policy name.
            if a.role == "list":
                urls = [re.findall(r"https?://[^)\s]+", line.normalized) for line in (a, b)]
                if all(urls) and urls[0] != urls[1]:
                    continue
            x, y = words_near(a.normalized), words_near(b.normalized)
            seq = matcher(x, y)
            similarity = seq.ratio()
            shared = max(m.size for m in seq.get_matching_blocks())
            overlap = content_words(x) & content_words(y)
            for pos, t in a.tokens.items():
                for other, dest in b.tokens.items():
                    unique = old_counts[t.kind, t.use] == new_counts[dest.kind, dest.use] == 1
                    if group == group2 and old_hunks[group, t.kind] == new_hunks[group, dest.kind] == 1:
                        unique = True
                    rank = rank_pair(a, pos, b, other, group == group2, similarity, shared, overlap, unique)
                    if rank:
                        choices.append((-rank[0], -rank[1], group != group2, abs(i - j),
                                        abs(pos - other), i, pos, j, other))
    for *_, i, pos, j, other in sorted(choices):
        if (i, pos) not in mapping and (j, other) not in occupied:
            mapping[i, pos] = j, after[j].tokens[other]
            occupied.add((j, other))
    results = []
    for i, line in enumerate(before):
        for pos, t in line.tokens.items():
            if t.old:
                j, dest = mapping.get((i, pos), (None, None))
                results.append((i + 1, t, j + 1 if j is not None else None, dest))
    return results
