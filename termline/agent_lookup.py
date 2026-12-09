"""One agent lookup surface for a concept query or vocabulary in task text.

The public API and hook context format stay independent of the MCP response.
Agents receive each definition once, and each call opens the current store.
"""

import json

from .graph import connect
from .task_context import MAX_CONCEPTS, MAX_CONTEXT_CHARS, _bound, task_context


def _bounded(result, limit, max_chars):
    """Bound complete match records, excluding the response envelope and query."""
    count = _bound(limit, "limit", MAX_CONCEPTS) if limit is not None else None
    budget = _bound(max_chars, "max_chars", MAX_CONTEXT_CHARS) if max_chars is not None else None
    matches = result["matches"]
    limited = result.get("truncated", False)
    if count is not None:
        limited |= len(matches) > count or limit > MAX_CONCEPTS
        matches = matches[:count]
    if budget is not None:
        limited |= max_chars > MAX_CONTEXT_CHARS
        included = []
        for match in matches:
            encoded = json.dumps([*included, match], ensure_ascii=False, separators=(",", ":"))
            if len(encoded) > budget:
                limited = True
                continue
            included.append(match)
        matches = included
    return {**result, "matches": matches, "truncated": bool(limited)}


def agent_lookup(store, text, lang=None, include_forms=False, *, scope="term", limit=None, max_chars=None,
                 detail=None):
    """Look up a concept, or find approved vocabulary in text without duplicating it.

    The default term scope preserves the lookup API's query/matches contract.
    Explicit bounds limit whole match records; max_chars excludes the envelope
    and echoed term query. Text scope returns task_context's compact detail by
    default: one line per term in `context`, with how much text it read, from up
    to 200,000 characters. detail="full" returns matches/truncated instead, with
    task_context's 12-concept/6000-character defaults and 20,000-character input cap.
    Neither echoes the passage or counts the unrelated pending queue. Term scope
    ignores detail: its records are already short, and an agent asking for the
    compact detail of one term should get them rather than an error.
    """
    if scope not in {"term", "text"}:
        raise ValueError("scope must be term or text")
    detail = detail or ("compact" if scope == "text" else "full")
    if detail not in {"compact", "full"}:
        raise ValueError("detail must be compact or full")
    if scope == "text" and detail == "compact" and include_forms:
        raise ValueError("include_forms needs detail='full'; the compact detail already lists allowed and avoided forms")
    # Validate optional bounds before doing any work. task_context also reports
    # requests above its maximum as truncated, so keep the original values.
    if limit is not None:
        _bound(limit, "limit", MAX_CONCEPTS)
    if max_chars is not None:
        _bound(max_chars, "max_chars", MAX_CONTEXT_CHARS)

    if scope == "term":
        if include_forms:
            from .cli import lookup_forms
            result = lookup_forms(store, text, lang)
        else:
            from .api import lookup
            result = lookup(store, text, lang)
        return result if limit is None and max_chars is None else _bounded(result, limit, max_chars)

    if detail == "compact":
        context = task_context(store, text, lang, limit, max_chars, detail="compact")
        return {key: context[key] for key in ("context", "terms", "truncated", "coverage")}

    limit = 12 if limit is None else limit
    max_chars = 6000 if max_chars is None else max_chars
    # Keep enrichment in the same read snapshot as retrieval. Human review may
    # replace the store between requests, but never between these two steps.
    with connect(store) as db:
        context = task_context(db, text, lang, limit, max_chars)
        matches = context["concepts"]
        if include_forms:
            matches = [{**match, "forms": list(db.execute(
                "MATCH (t:Term)-[:NAMES]->(:Concept {id:$cid}) "
                "RETURN t.lang AS lang, t.text AS text, t.status AS status ORDER BY lang, status, text",
                {"cid": match["concept_id"]},
            ))} for match in matches]
    return _bounded({"matches": matches, "truncated": context["truncated"]}, limit, max_chars)
