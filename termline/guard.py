"""Advisory findings for edits to registered spellings in surviving passages."""

import posixpath
import re
from bisect import bisect_left
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from itertools import accumulate

from .check import DraftPolicy
from .graph import connect, uid
from .korean import PARTICLES, base_language, particle_forms
from .markdown import blocks
from .passages import Sentences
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


def canonical_path(db, path, lang):
    """Normalize a caller's path and map a corpus-relative path to its stored project_path."""
    if not path:
        return None
    norm = posixpath.normpath(str(path).replace("\\", "/"))
    doc = db.execute(
        "MATCH (d:Document {lang:$lang}) WHERE d.project_path=$path OR d.path=$path "
        "RETURN d.project_path AS project_path LIMIT 1",
        dict(lang=lang, path=norm),
    ).fetchone()
    return doc["project_path"] if doc and doc["project_path"] else norm


def _applied_eligible(row, sentence_counts):
    """An already-applied rename only applies to pre-apply text where the applied sentence is not yet present."""
    marker = row.get("applied") or ""
    if not marker:
        return True
    count_text, sep, sent_hash = marker.partition(":")
    if not sep:
        return False
    try:
        expected = int(count_text)
    except ValueError:
        return False
    return sentence_counts.get(sent_hash, 0) < expected


def chosen_spans(db, path, lang, text):
    """Passage decisions for spans of an original text, found by the span's scope.

    A store rebuilt after an apply no longer holds the original passages, but it
    keeps every decision people recorded in vocab/passages.csv.
    """
    resolved = canonical_path(db, path, lang)
    if not resolved:
        return (lambda lo, hi, *, live=False: []), []
    rows = list(db.execute(
        "MATCH (d:PassageDecision {path:$path, lang:$lang}) "
        "RETURN d.scope AS scope, d.action AS action, d.replacement AS replacement, "
        "d.applied AS applied, d.previous_scopes AS previous_scopes, "
        "d.sentence AS sentence, d.occurrence AS occurrence, d.occurrences AS occurrences, "
        "d.start AS start, d.surface AS surface "
        "ORDER BY coalesce(d.date, '') DESC, d.id",
        dict(path=resolved, lang=lang),
    ))
    if not rows:
        return (lambda lo, hi, *, live=False: []), []
    sentences = Sentences(text)
    sent_counts = Counter(uid("sent", s) for s in sentences.sentences)
    active = defaultdict(list)
    historical = defaultdict(list)
    for row in rows:
        if row["action"] == "keep":
            active[row["scope"]].append(row)
            for prev in (row["previous_scopes"] or "").split():
                historical[prev].append(row)
        elif not row["applied"]:
            active[row["scope"]].append(row)
        elif _applied_eligible(row, sent_counts):
            historical[row["scope"]].append(row)

    # Locate kept spans directly in `text` so keeps on unregistered phrases are guarded too.
    by_sentence = defaultdict(list)
    for idx, sent in enumerate(sentences.sentences):
        by_sentence[sent].append(idx)
    keep_spans, seen_keep = [], set()
    for row in rows:
        if row["action"] != "keep":
            continue
        idxs = by_sentence.get(row["sentence"], ())
        occ = row["occurrence"] - 1
        if len(idxs) == row["occurrences"] and 0 <= occ < len(idxs):
            abs_lo = sentences.starts[idxs[occ]] + row["start"]
            abs_hi = abs_lo + len(row["surface"])
            if text[abs_lo:abs_hi] == row["surface"] and (abs_lo, abs_hi) not in seen_keep:
                seen_keep.add((abs_lo, abs_hi))
                keep_spans.append((abs_lo, abs_hi, True, row))
        prev_scopes = set((row["previous_scopes"] or "").split())
        if prev_scopes:
            for m in re.finditer(re.escape(row["surface"]), text):
                if (m.start(), m.end()) in seen_keep:
                    continue
                try:
                    sc = sentences.location(resolved, lang, m.start(), m[0])["scope"]
                except ValueError:
                    continue
                if sc in prev_scopes:
                    seen_keep.add((m.start(), m.end()))
                    keep_spans.append((m.start(), m.end(), False, row))

    def chosen(lo, hi, *, live=False):
        try:
            scope = sentences.location(resolved, lang, lo, text[lo:hi])["scope"]
        except ValueError:
            return []
        found = active.get(scope, [])
        if found or live:
            return found
        return historical.get(scope, [])

    return chosen, keep_spans


def human_rule(choices):
    """The rule for a span that people decided: keep it, or the wording they chose."""
    from .review import human_reason
    if any(c["action"] == "keep" for c in choices):
        return dict(id="human/keep", action="keep", kind="passage", wording=[],
                    rationale=human_reason("keep", None))
    wording = list(dict.fromkeys(c["replacement"] for c in choices if c["action"] == "rename" and c["replacement"]))
    if not wording:
        return dict(id="human/keep", action="keep", kind="passage", wording=[],
                    rationale=human_reason("keep", None))
    return dict(id="human/rename", action="rename", kind="passage", wording=wording,
                rationale=human_reason("rename", wording[0]))


def decisions(policy, path, block, lang, affected, chosen=lambda lo, hi, *, live=False: [], kept_spans=()):
    """A person's decision for the span comes first, then the graph's recorded rule, then the policy."""
    recorded = set()
    live_block = False
    if path:
        rows = list(policy.db.execute(
            "MATCH (d:Document {lang:$lang})<-[:IN]-(p:Passage {line:$line}) "
            "WHERE (d.project_path=$path OR d.path=$path) AND p.text=$text "
            "MATCH (p)<-[:IN]-(m:Mention)-[:DECIDED_BY]->(r:Rule) "
            "MATCH (m)-[:HAS_FORM]->(t:Term) "
            "OPTIONAL MATCH (m)-[:REVIEWED_BY]->(choice:PassageDecision) "
            "RETURN m.start AS lo, m.end AS hi, t.concept_id AS cid, properties(r) AS rule, "
            "choice.action AS action, choice.replacement AS replacement",
            dict(lang=lang, path=path, line=block.line, text=block.text)))
        if rows:
            live_block = True
        for row in rows:
            lo, hi = row["lo"], row["hi"]
            if not affected(lo, hi):
                continue
            rule = row["rule"]
            choices = chosen(lo, hi, live=True) or ([row] if row["action"] else [])
            if choices:
                rule = human_rule(choices)
            recorded.add((lo, hi))
            # The scanner also inventories ordinary preferred names as registered.
            if rule["id"] != "builtin/registered":
                yield lo, hi, row["cid"], rule
    for match, forms, context in policy.occurrences(block, lang, affected=affected):
        if match.span() in recorded:
            continue
        choices = chosen(*match.span(), live=live_block)
        recorded.add(match.span())
        for cid, term in dict(forms).items():
            rule = human_rule(choices) if choices else policy.decide(cid, path or "draft.md", context, term, lang)
            yield match.start(), match.end(), cid, rule
    for lo, hi, is_active, row in kept_spans:
        if (lo, hi) in recorded or not affected(lo, hi):
            continue
        if not is_active and live_block:
            continue
        recorded.add((lo, hi))
        yield lo, hi, None, human_rule([row])


def follows(text, wording, lang=""):
    """Whether an edited span uses the wording a person chose, in any case and with a Korean particle."""
    actual = " ".join(text.split())
    expected = " ".join(wording.split())
    if not expected:
        return False
    if actual.casefold() == expected.casefold():
        return True
    if base_language(lang) == "ko" and actual[:len(expected)].casefold() == expected.casefold():
        return bool(re.fullmatch(PARTICLES, actual[len(expected):]))
    return False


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
    resolved = canonical_path(policy.db, path, lang)
    chosen, keep_spans = chosen_spans(policy.db, resolved, lang, before)
    for block in blocks(resolved or "draft.md", before, policy.markup):
        start = old_starts[block.line - 1]
        block_end = start + len(block.text)
        first = bisect_left(ends, start + 1)
        if first == len(changes) or changes[first][0] >= block_end:
            continue

        def affected(lo, hi):
            i = bisect_left(ends, start + lo + 1, lo=first)
            return i < len(changes) and changes[i][0] < start + hi

        def chosen_here(lo, hi, *, live=False, start=start):
            return chosen(start + lo, start + hi, live=live)

        block_keeps = [(lo - start, hi - start, is_active, row)
                       for lo, hi, is_active, row in keep_spans
                       if start <= lo and hi <= block_end]

        for lo, hi, cid, rule in decisions(policy, resolved, block, lang, affected, chosen_here, block_keeps):
            wording = rule.get("wording", ())
            if rule["action"] not in {"keep", "review"} and not wording:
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
            if span is None and base_language(lang) == "ko":
                forms = particle_forms(lang, before[hi:hi + 3])
                if forms and hi + len(forms["original"]) <= right:
                    span = replacement_span(alignments[key], lo - left, hi + len(forms["original"]) - left)
            if span is None:
                continue
            x, y = offset + span[0], offset + span[1]
            if block.kind == "code":
                if revised_code is None:
                    revised_code = [(new_starts[b.line-1], new_starts[b.line-1] + len(b.text))
                                    for b in blocks(resolved or "draft.md", after, policy.markup) if b.kind == "code"]
                if not any(begin <= x and y <= end for begin, end in revised_code):
                    continue  # The old listing was removed.
            original = before[lo:hi]
            if not after[x:y].strip() or (rule["action"] != "keep" and any(follows(after[x:y], w, lang) for w in wording)):
                continue  # Removed, or the wording a person chose for this span.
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
                if wording:
                    message = (f"This edit changes `{original}`{where}. {reason} "
                               "Use that wording unless the team has approved another one here.")
                else:
                    message = f"This edit changes `{original}`{where}. The plan leaves this to a person. {reason}"
            findings.append(dict(start=x, end=y, surface=after[x:y], kind=kind, concept_id=cid,
                                 suggest=original if kind == "kept_spelling" else wording[0] if wording else None,
                                 rule=rule["id"], message=message))
    return findings


def guard(store, before, after, lang, path=None):
    """Check an edit using a store path or an open read connection."""
    if before == after:
        return []
    with connect(store) as db:
        return edit_findings(before, after, lang, DraftPolicy(db, Catalog(db)), str(path) if path else None)
