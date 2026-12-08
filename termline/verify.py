"""Check translations against approved vocabulary, without a model call or a write.

For each source text, find the registered terms it uses (with regular English plurals, as for
task context), then look in its translation for the target language's preferred or allowed forms.
The check is lenient about inflection, so it can decide which translations need a repair without
flagging forms that only changed their ending:
- Chinese, Japanese, Korean and Thai: substring match, so a Korean particle may follow the term.
- Other languages: each word of the form must start a word of the translation, in order, allowing a
  changed ending of up to three letters and a longer word for compounds (Lieferant → Lieferantengruppe).
"""

import re
from collections import defaultdict

from .graph import connect
from .resolve import base_language
from .similarity import Catalog
from .task_context import _registered

MAX_ITEMS = 200
MAX_ITEM_CHARS = 20_000
_UNSPACED = {"zh", "ja", "ko", "th"}
_WORD = re.compile(r"\w+", re.UNICODE)


def _stem(word):
    return word if len(word) <= 4 else word[:max(4, len(word) - 3)]


def form_present(form, translation, lang):
    """True if a target form, or an inflection or compound of it, occurs in the translation."""
    form, text = form.casefold().strip(), translation.casefold()
    if not form:
        return False
    if base_language(lang) in _UNSPACED or not _WORD.search(form):
        return form in text
    want = [_stem(w) for w in _WORD.findall(form)]
    have = _WORD.findall(text)
    return any(all(have[i + k].startswith(w) for k, w in enumerate(want))
               for i in range(len(have) - len(want) + 1))


def verify_translations(store, items, lang):
    """Return, for each item, the registered terms its source uses and the ones its translation lacks.

    items: dicts with id, source and translation. A term counts as present when any preferred or allowed
    target form is present. When several concepts share a matched spelling, any of their forms counts.
    """
    if not isinstance(lang, str) or not re.fullmatch(r"[A-Za-z]{2,8}(?:[-_][A-Za-z0-9]{1,8})*", lang.strip()):
        raise ValueError("lang must be a language code")
    lang = lang.strip().lower()
    if not isinstance(items, list) or len(items) > MAX_ITEMS:
        raise ValueError(f"items must be a list of at most {MAX_ITEMS} objects")
    results = []
    with connect(store) as db:
        catalog = Catalog(db)
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("each item must be an object with id, source and translation")
            source, translation = str(item.get("source", "")), str(item.get("translation", ""))
            if len(source) > MAX_ITEM_CHARS or len(translation) > 2 * MAX_ITEM_CHARS:
                raise ValueError(f"source is limited to {MAX_ITEM_CHARS:,} characters")
            spans, names = defaultdict(set), {}
            for cid, match in _registered(db, catalog, source).items():
                spans[match["at"]].add(cid)
                texts = [f["text"] for f in match["forms"].values() if f["lang"].lower() != lang]
                names.setdefault(match["at"], (texts or [f["text"] for f in match["forms"].values()])[0])
            found, missing = [], []
            for at in sorted(spans):
                cids = sorted(spans[at])
                forms = {cid: [t["text"] for t in catalog.terms[cid] if t["lang"].lower() == lang
                               and t["status"] in ("preferred", "allowed")] for cid in cids}
                if not any(forms.values()):
                    continue  # no target form registered: nothing to check
                term = {"source": names[at], "concept_ids": cids,
                        "use": [catalog.preferred[cid].get(lang) for cid in cids if catalog.preferred[cid].get(lang)],
                        "also": sorted({f for cid in cids for f in forms[cid]} -
                                       {catalog.preferred[cid].get(lang) for cid in cids})}
                if any(form_present(f, translation, lang) for fs in forms.values() for f in fs):
                    found.append(term)
                else:
                    missing.append(term)
            results.append({"id": str(item.get("id", len(results))), "checked": len(found) + len(missing),
                            "missing": missing, "found": found})
    return {"items": results, "missing_total": sum(len(r["missing"]) for r in results)}
