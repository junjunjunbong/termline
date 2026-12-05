"""Check a draft using registered forms and bounded local naming heuristics."""

import re
from collections import Counter, defaultdict

from .markdown import blocks, occurrences
from .resolve import FLAG, FLAGS, KEY, URL, Policy, spelling
from .similarity import COINED_THRESHOLD, Catalog, normalize

CAPS = re.compile(r"(?<![A-Za-z0-9_])[A-Z]{2,6}(?![A-Za-z0-9_])")
CANDIDATES = (
    re.compile(r"\x60([^\x60\n]{2,80})\x60"),
    re.compile(r"""["“]([^"”\n]{2,80})["”]|(?<!\w)['‘]([^'’\n]{2,80})['’](?!\w)"""),
    re.compile(r"\b[A-Z][a-z]+(?:[ \t]+[A-Z][a-z]+){1,5}\b"),
    re.compile(r"(?<!\w)[^\W_]+(?:-[^\W_]+)+(?!\w)"),
)


def defined(text, acronym):
    def initials(words):
        return "".join(w[0].upper() for w in words)

    word = r"[A-Za-z][A-Za-z-]*"
    for m in re.finditer(r"((?:" + word + r"[ \t]+){1,8}" + word + r")\s*\(" + acronym + r"\)", text):
        if initials(m[1].split()).endswith(acronym):
            return True
    for m in re.finditer(r"\b" + acronym + r"\s*\(([^()\n]{3,100})\)", text):
        if initials(re.findall(word, m[1])) == acronym:
            return True
    return False


def check_draft(db, text, lang, path=None, *, include_kept=False):
    catalog = Catalog(db)
    rules = [r["p"] for r in db.execute("MATCH (r:Rule) RETURN properties(r) AS p")]
    policies = {}
    patterns = defaultdict(list)
    for cid, terms in catalog.terms.items():
        for t in terms:
            patterns[spelling(t["text"], t["lang"])].append((cid, t))
    ordered = sorted(patterns, key=lambda p: (-len(p), p))
    matcher = re.compile("|".join(f"(?P<f{i}>{p})" for i, p in enumerate(ordered)) or "(?!)", FLAGS)

    def finding(start, end, kind, rule, message, cid=None, suggest=None):
        return dict(
            start=start,
            end=end,
            surface=text[start:end],
            kind=kind,
            concept_id=cid,
            suggest=suggest,
            rule=rule,
            message=message,
        )

    findings = []
    seen = defaultdict(set)
    uses = []
    registered = []
    # Source positions count Unicode code points, including both characters of CRLF.
    lines = text.splitlines(keepends=True)
    starts, cursor = [], 0
    for line in lines:
        starts.append(cursor)
        cursor += len(line)
    known_path = path is not None
    path = str(path or "draft.md")
    for block in blocks(path, text):
        for m, index, line, span in occurrences(block, matcher):
            choices = patterns[ordered[int(m.lastgroup[1:])]]
            local = [(c, t) for c, t in choices if t["lang"] == lang]
            relevant = local or choices
            lo = starts[block.line - 1] + m.start()
            hi = starts[block.line - 1] + m.end()
            registered.append((lo, hi))
            if len({cid for cid, _ in relevant}) != 1:
                continue
            cid, t = relevant[0]
            if cid not in policies:
                policies[cid] = Policy(rules, cid)
            rule = policies[cid].decide(path, block, line, span, index)
            if rule["action"] not in {"keep", "unrelated"} and lang in catalog.preferred[cid]:
                seen[cid].add(normalize(t["text"]))
                uses.append((cid, t, lo, hi))
    for cid, t, lo, hi in uses:
        preferred = catalog.preferred[cid][lang]
        status = t["status"]
        if status in {"deprecated", "forbidden"}:
            kind, rule = status, "term-status"
        elif status == "allowed" or (len(seen[cid]) > 1 and normalize(t["text"]) != normalize(preferred)):
            kind, rule = "synonym_drift", "one-term"
        else:
            continue
        findings.append(finding(lo, hi, kind, rule, f"Use {preferred}.", cid, preferred))
    for m in CAPS.finditer(text):
        if any(lo <= m.start() and m.end() <= hi for lo, hi in registered):
            continue
        if normalize(m[0]) not in catalog.exact and not defined(text, m[0]):
            findings.append(
                finding(
                    *m.span(),
                    "undefined_abbreviation",
                    "expand-abbreviation",
                    f"Define {m[0]} at first use or register it.",
                )
            )
    cache = {}
    used = set()
    for regex in CANDIDATES:
        for m in regex.finditer(text):
            lo, hi = m.span(m.lastindex or 0)
            phrase = text[lo:hi]
            if any(p.fullmatch(phrase) for p in (FLAG, URL, KEY)):
                continue
            if (
                (lo, hi) in used
                or normalize(phrase) in catalog.exact
                or any(a <= lo and hi <= b for a, b in registered)
            ):
                continue
            used.add((lo, hi))
            if normalize(phrase) not in cache:
                cache[normalize(phrase)] = catalog.rank(phrase, limit=1)
            ranked = cache[normalize(phrase)]
            if ranked and ranked[0][1] >= COINED_THRESHOLD:
                cid = ranked[0][0]
                preferred = catalog.preferred[cid].get(lang, catalog.concepts[cid]["name"])
                findings.append(
                    finding(
                        lo,
                        hi,
                        "unregistered",
                        "similar-unregistered",
                        f"{phrase} may mean {preferred}.",
                        cid,
                        preferred,
                    )
                )
    keeps = {r["scope"] for r in db.execute("MATCH (d:PassageDecision {path:$path, lang:$lang, action:'keep'}) "
                                           "RETURN d.scope AS scope", {"path": path, "lang": lang})} if known_path and not include_kept else set()
    if keeps:
        from .passages import Sentences
        sentences = Sentences(text)
        findings = [f for f in findings if sentences.location(path, lang, f["start"], f["surface"])["scope"] not in keeps]
    findings.sort(key=lambda f: (f["start"], -f["end"], f["kind"]))
    return {"findings": findings, "counts": dict(Counter(f["kind"] for f in findings))}
