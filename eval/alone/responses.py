"""Translate whole-line answers into the positions consumed by the registered scorer."""

import json
from difflib import SequenceMatcher

from eval.baselines import SPELLING_TOKEN, old_words


def unique_keys(pairs):
    values = {}
    for key, value in pairs:
        if key in values:
            raise ValueError("The answer repeats a JSON field.")
        values[key] = value
    return values


def parse_answer(raw, count):
    answer = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
    if (not isinstance(answer, dict) or set(answer) != {"rename", "uncertain"}
            or not all(isinstance(v, list) for v in answer.values())):
        raise ValueError("Expected rename and uncertain arrays.")

    def number(n):
        if type(n) is not int or not 1 <= n <= count:
            raise ValueError("The answer names a line outside the document or uses an invalid number.")
        return n

    edits = {}
    for edit in answer["rename"]:
        if not isinstance(edit, dict) or set(edit) != {"line", "new"}:
            raise ValueError("Each rewrite needs a line number and new text.")
        n = number(edit["line"])
        new = edit["new"]
        if n in edits or not isinstance(new, str) or len((new + ".").splitlines()) != 1:
            raise ValueError("Each rewrite must give one complete line exactly once.")
        new.encode("utf-8")
        edits[n] = new
    return edits, {number(n) for n in answer["uncertain"]}


def aligned_span(blocks, token):
    for start, after, length in blocks:
        if start <= token.start() and token.end() <= start + length:
            return after + token.start() - start, after + token.end() - start
    return None


def predictions(doc, lines, raw, failure=None):
    edits, uncertain = {}, set()
    if failure is None:
        try:
            edits, uncertain = parse_answer(raw, len(lines))
        except (ValueError, RecursionError) as exc:
            failure = str(exc)
    lang, path = doc["language"], doc["path"]
    mentions, spelling = [], []
    extra = 0
    for n, old in enumerate(lines, 1):
        new = edits.get(n, old)
        blocks = ([(0, 0, len(old))] if old == new else
                  SequenceMatcher(None, old, new, autojunk=False).get_matching_blocks())
        tokens = list(old_words(lang).finditer(old))
        if old != new and not tokens:
            extra += 1
        for token in tokens:
            if n in uncertain and n not in edits:
                action = "review"
            else:
                action = "keep" if aligned_span(blocks, token) is not None else "rename"
            mentions.append(dict(lang=lang, path=path, line=n, col=token.start()+1,
                                 surface=token[0], action=action))
        if lang == "en":
            # Identifiers can contain a retained spelling outside the baseline word boundary.
            for token in SPELLING_TOKEN.finditer(old):
                span = aligned_span(blocks, token)
                after = SPELLING_TOKEN.match(new, span[0]) if span else None
                spelling.append(dict(path=path, line=n, col=token.start()+1, original=token[0],
                                     applied=new[slice(*span)] if span else None,
                                     preserved=bool(after and after.span() == span)))
    return {"mentions": mentions, "spelling": spelling}, extra, failure
