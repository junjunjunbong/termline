"""Identify one highlighted span in one occurrence of a sentence in a project file."""

import re
from bisect import bisect_right
from collections import Counter
from datetime import date

from .decisions import edit
from .graph import save_nodes, uid


class Sentences:
    def __init__(self, text):
        self.text = text
        self.starts = []
        self.sentences = []
        self.ordinals = []
        self.counts = Counter()
        start = 0
        for boundary in re.finditer(r"(?<=[.!?。！？])\s+|\r?\n\s*\r?\n|\Z", text):
            sentence = text[start:boundary.start()]
            if sentence:
                self.starts.append(start)
                self.sentences.append(sentence)
                self.ordinals.append(self.counts[sentence])
                self.counts[sentence] += 1
            start = boundary.end()
        self.lines = [0]
        for line in text.splitlines(keepends=True):
            self.lines.append(self.lines[-1] + len(line))

    def location(self, path, lang, offset, surface):
        index = bisect_right(self.starts, offset) - 1
        if index < 0:
            raise ValueError("No sentence at the recorded span.")
        sentence = self.sentences[index]
        start = offset - self.starts[index]
        # A registered spelling such as "U.S. team" can cross a candidate boundary.
        if sentence[start:start + len(surface)] != surface:
            if self.text[offset:offset + len(surface)] != surface:
                raise ValueError("Term is outside the recorded span.")
            last = bisect_right(self.starts, offset + len(surface) - 1) - 1
            end = max(offset + len(surface), self.starts[last] + len(self.sentences[last]))
            sentence = self.text[self.starts[index]:end]
            hits = [pos for pos in self.starts if self.text.startswith(sentence, pos)]
            number, count = hits.index(self.starts[index]), len(hits)
        else:
            number, count = self.ordinals[index], self.counts[sentence]
        scope = uid("span", path, lang, sentence, number, count, start, surface)
        return dict(scope=scope, path=path, lang=lang, sentence=sentence, occurrence=number + 1,
                    occurrences=count, start=start, surface=surface)


def save_choice(project, change, mention, location, action, replacement, *, expected="review", decided_by):
    from .batch import review_plan
    if action not in ("keep", "rename") or (action == "rename" and not replacement.strip()):
        raise ValueError("Expected keep or a nonempty replacement.")
    with edit(project.store) as (_, db, save):
        current = next((m for m in review_plan(project, db, change)["mentions"] if m["id"] == mention), None)
        row = db.execute("SELECT scope FROM mentions WHERE id = ?", (mention,)).fetchone()
        if (not current or not row or row["scope"] != location["scope"] or current["action"] != expected
                or current["rule"].startswith("human/") or (expected == "rename" and action != "keep")):
            raise ValueError("This passage changed or was already decided. Prepare a new review.")
        decision = {**location, "id": uid("review", change, location["scope"]), "change_id": change,
                    "action": action, "replacement": replacement if action == "rename" else "",
                    "date": date.today().isoformat(), "decided_by": decided_by}
        # Deleting the earlier choice also removes its links to mentions.
        db.execute("DELETE FROM passage_decisions WHERE id = ?", (decision["id"],))
        save_nodes(db, "PassageDecision", [decision])
        db.execute("INSERT INTO mention_reviews (mention_id, decision_id) VALUES (?, ?)", (mention, decision["id"]))
        existing = [r for r in project.read("passages") if r["id"] != decision["id"]]
        save("passages", [*existing, decision])
    return decision


def move_kept_spans(rows, path, before, after, edits):
    """Carry a keep through known edits to its sentence or an identical sentence elsewhere."""
    kept = [row for row in rows if row["path"] == path and row.get("action") in (None, "keep")]
    if not kept:
        return False
    old, new = Sentences(before), Sentences(after)
    ids = {row["id"] for row in rows if "id" in row}
    changed = False
    for row in kept:
        for match in re.finditer(re.escape(row["surface"]), before):
            start = match.start()
            if old.location(path, row["lang"], start, row["surface"])["scope"] != row["scope"]:
                continue
            if any(lo < match.end() and start < hi for lo, hi, _ in edits):
                break
            offset = start + sum(delta for _, hi, delta in edits if hi <= start)
            where = new.location(path, row["lang"], offset, row["surface"])
            if where["scope"] != row["scope"]:
                old_scope = row["scope"]
                new_id = uid("review", row["change_id"], where["scope"])
                if "id" in row and new_id != row["id"] and new_id in ids:
                    break
                if "id" in row:
                    ids.discard(row["id"])
                    ids.add(new_id)
                prev = list(dict.fromkeys([*(row.get("previous_scopes") or "").split(), old_scope]))
                row.update(where, id=new_id)
                if row.get("action") == "keep":
                    row["previous_scopes"] = " ".join(prev)
                changed = True
            break
    return changed


def protect_chosen_wording(rows, path, before, after, edits, flagged=None):
    """A person's replacement is final in the span where they chose it.

    It can deliberately contain the very spelling under review, or a name that the
    check would flag there, such as an English gloss in a Korean sentence. Each
    becomes a keep at its new place. flagged(text, lang) gives the check findings.
    """
    from .agreement import capitalize
    from .resolve import FLAGS, spelling
    decisions = [r for r in rows if r["path"] == path and r["action"] == "rename" and not r.get("applied")]
    if not decisions:
        return False
    old, new = Sentences(before), Sentences(after)
    existing = {r["id"] for r in rows}
    accepted = []
    changed = False
    findings = None
    for start, end, delta in edits:
        offset = start + sum(shift for _, stop, shift in edits if stop <= start)
        stop = offset + end - start + delta
        for row in decisions:
            surface, replacement = row["surface"], row["replacement"]
            # The applied wording can open a sentence with a capital.
            if (not before.startswith(surface, start, end)
                    or not after.startswith((replacement, capitalize(replacement)), offset)
                    or old.location(path, row["lang"], start, surface)["scope"] != row["scope"]):
                continue
            applied_where = new.location(path, row["lang"], offset, after[offset:stop])
            row["applied"] = f"{applied_where['occurrences']}:{uid('sent', applied_where['sentence'])}"
            changed = True
            spans = [(m.start(), m[0]) for m in re.compile(spelling(surface, row["lang"]), FLAGS).finditer(
                after, offset, stop)]
            if flagged:
                if findings is None:
                    findings = flagged(after, row["lang"])
                spans += [(f["start"], f["surface"]) for f in findings if offset <= f["start"] and f["end"] <= stop]
            for begin, spelled in spans:
                where = new.location(path, row["lang"], begin, spelled)
                key = uid("review", row["change_id"], where["scope"])
                if key not in existing:
                    accepted.append(dict(where, id=key, change_id=row["change_id"], action="keep",
                                         replacement="", date=row["date"], decided_by=row.get("decided_by", "")))
                    existing.add(key)
    rows.extend(accepted)
    return changed or bool(accepted)
