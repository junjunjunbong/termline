"""Advisory findings for edits to registered spellings in surviving passages."""

import re
from bisect import bisect_left
from difflib import SequenceMatcher
from itertools import accumulate

from .check import DraftPolicy
from .graph import connect
from .markdown import blocks
from .resolve import FLAG
from .similarity import Catalog


def replacement_span(matches, lo, hi):
    """Locate a respelling between surviving neighbors in a character alignment."""
    left = right = None
    for old, new, size in matches:
        if old <= lo and hi <= old + size:
            return None
        if old < lo <= old + size:
            left = new + lo - old
        if old <= hi < old + size:
            right = new + hi - old
            break
    if lo == 0:
        left = 0
    if hi == matches[-1].a:
        right = matches[-1].b
    if left is not None and right is not None and left < right:
        return left, right
    return None


def decisions(policy, path, block, lang, affected):
    """Prefer a recorded decision when this exact original passage is in the graph."""
    recorded = set()
    if path:
        rows = policy.db.execute(
            "MATCH (d:Document {lang:$lang})<-[:IN]-(p:Passage {line:$line}) "
            "WHERE (d.project_path=$path OR d.path=$path) AND p.text=$text "
            "MATCH (p)<-[:IN]-(m:Mention)-[:DECIDED_BY]->(r:Rule) "
            "MATCH (m)-[:HAS_FORM]->(t:Term) "
            "OPTIONAL MATCH (m)-[:REVIEWED_BY]->(choice:PassageDecision) "
            "RETURN m.start AS lo, m.end AS hi, t.concept_id AS cid, properties(r) AS rule, "
            "choice.action AS choice, choice.replacement AS replacement",
            dict(lang=lang, path=path, line=block.line, text=block.text))
        for row in rows:
            lo, hi = row["lo"], row["hi"]
            if not affected(lo, hi):
                continue
            rule = row["rule"]
            if row["choice"]:
                from .review import human_reason
                action = row["choice"]
                rule = dict(id="human/" + action, action=action, kind="passage",
                            rationale=human_reason(action, row["replacement"]))
            recorded.add((lo, hi))
            # The scanner also inventories ordinary preferred names as registered.
            if rule["id"] != "builtin/registered":
                yield lo, hi, row["cid"], rule
    for match, forms, context in policy.occurrences(block, lang, affected=affected):
        if match.span() in recorded:
            continue
        for cid, term in dict(forms).items():
            rule = policy.decide(cid, path or "draft.md", context, term, lang)
            yield match.start(), match.end(), cid, rule


def edit_findings(before, after, lang, policy, path=None):
    """Compare only changed runs of lines, with policy context from the whole original."""
    if before == after:
        return []
    old, new = before.splitlines(keepends=True), after.splitlines(keepends=True)
    old_starts = list(accumulate(map(len, old), initial=0))
    new_starts = list(accumulate(map(len, new), initial=0))
    changes = []
    for tag, i, j, x, y in SequenceMatcher(None, old, new).get_opcodes():
        if tag == "replace":
            if j - i == y - x:
                # Independent line rewrites use the same old-first alignment
                # as the archived model answers, even on consecutive lines.
                changes.extend((old_starts[k], old_starts[k+1], new_starts[h], new_starts[h+1])
                               for k, h in zip(range(i, j), range(x, y)))
            else:
                changes.append((old_starts[i], old_starts[j], new_starts[x], new_starts[y]))
    if not changes:
        return []

    starts = [start for start, _, _, _ in changes]
    ends = [end for _, end, _, _ in changes]
    revised_code = None
    alignments = {}
    findings = []
    for block in blocks(path or "draft.md", before, policy.markup):
        start = old_starts[block.line - 1]
        first = bisect_left(ends, start + 1)
        if first == len(changes) or changes[first][0] >= start + len(block.text):
            continue

        def affected(lo, hi):
            i = bisect_left(ends, start + lo + 1, lo=first)
            return i < len(changes) and changes[i][0] < start + hi

        for lo, hi, cid, rule in decisions(policy, path, block, lang, affected):
            if rule["action"] not in {"keep", "review"}:
                continue
            lo, hi = start + lo, start + hi
            i = bisect_left(ends, lo + 1, lo=first)
            last = bisect_left(starts, hi, lo=i) - 1
            a, _, c, _ = changes[i]
            _, b, _, d = changes[last]
            # Hard-wrapped terms can extend across an unchanged neighboring line.
            left, right = min(a, lo), max(b, hi)
            key = (i, left, right)
            offset = c - (a - left)
            if key not in alignments:
                alignments[key] = SequenceMatcher(None, before[left:right], after[offset:d + right - b],
                                                  autojunk=False).get_matching_blocks()
            span = replacement_span(alignments[key], lo - left, hi - left)
            if span is None:
                continue
            x, y = offset + span[0], offset + span[1]
            if block.kind == "code":
                if revised_code is None:
                    revised_code = [(new_starts[b.line-1], new_starts[b.line-1] + len(b.text))
                                    for b in blocks(path or "draft.md", after, policy.markup) if b.kind == "code"]
                if not any(begin <= x and y <= end for begin, end in revised_code):
                    continue  # The old listing was removed.
            original = before[lo:hi]
            if not after[x:y].strip():
                continue
            line_start = before.rfind("\n", 0, lo) + 1
            line_end = before.find("\n", hi)
            policy_line = before[line_start:line_end if line_end >= 0 else len(before)]
            line_col = lo - line_start
            reason = rule["rationale"]
            if rule["action"] == "keep":
                kind = "kept_spelling"
                display = original
                if rule["kind"] == "flag":
                    flag = next((m[0] for m in FLAG.finditer(policy_line)
                                 if m.start() <= line_col and line_col + len(original) <= m.end()), None)
                    if flag:
                        display = flag
                message = (f"This edit changes `{display}`, a spelling the team keeps. {reason} "
                           "Restore it unless the team has approved a new spelling here.")
            else:
                kind = "needs_review"
                # Name the link text in the advice. The rule above decides the verdict.
                link = next((m[1] for m in re.finditer(r"\[([^\[\]\n]+)\]\(", policy_line)
                             if m.start(1) <= line_col and line_col + len(original) <= m.end(1)), None)
                where = f" in the link text “{link}”" if link else ""
                message = f"This edit changes `{original}`{where}. The plan leaves this to a person. {reason}"
            findings.append(dict(start=x, end=y, surface=after[x:y], kind=kind, concept_id=cid,
                                 suggest=original if kind == "kept_spelling" else None,
                                 rule=rule["id"], message=message))
    return findings


def guard(store, before, after, lang, path=None):
    """Check an edit using a store path or an open read connection."""
    if before == after:
        return []
    with connect(store) as db:
        return edit_findings(before, after, lang, DraftPolicy(db, Catalog(db)), str(path) if path else None)
