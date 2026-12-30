"""Check a draft using registered forms and bounded local naming heuristics."""

import json
import os
import re
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path

from .graph import nodes
from .ingest import configured_languages, document_language, eligible
from .markdown import blocks, markdown_options, occurrence_contexts
from .resolve import FLAG, KEY, URL, FormMatcher, Policy, first_word, spelling, stored_history_names
from .similarity import COINED_THRESHOLD, Catalog, normalize

CAPS = re.compile(r"(?<![A-Za-z0-9_])[A-Z]{2,6}(?![A-Za-z0-9_])")
CANDIDATES = (
    re.compile(r"\x60([^\x60\n]{2,80})\x60"),
    re.compile(r"""["“]([^"”\n]{2,80})["”]|(?<!\w)['‘]([^'’\n]{2,80})['’](?!\w)"""),
    re.compile(r"\b[A-Z][a-z]+(?:[ \t]+[A-Z][a-z]+){1,5}\b"),
    re.compile(r"(?<!\w)[^\W_]+(?:-[^\W_]+)+(?!\w)"),
)


IGNORED_DIRS = {".git", ".venv", ".hf", ".uv-cache", ".cache", "__pycache__", "node_modules"}
MARKDOWN_SUFFIXES = (".md", ".markdown")


def corpus_language(project, file):
    corpora = project.config.get("corpus", [])
    for corpus in corpora:
        root = (project.root / corpus["root"]).resolve()
        if not file.is_relative_to(root):
            continue
        relative = file.relative_to(root)
        if IGNORED_DIRS.intersection(relative.parts):
            continue
        path = relative.as_posix()
        if not eligible(path, corpus.get("include", ["**/*.md"])):
            continue
        prefixes = corpus.get("langs", {})
        lang = corpus.get("lang", "en")
        if prefixes:
            for prefix in sorted(prefixes, key=len, reverse=True):
                if path.startswith(prefix.rstrip("/") + "/"):
                    lang = prefixes[prefix]
                    break
            else:
                continue
        if lang == "auto":
            return document_language(lang, path, file.read_text(encoding="utf-8"), configured_languages(corpora))
        return lang
    return None


def managed_document(project, path):
    """(file, language) of a saved Markdown document that this project's termline.toml manages.

    `path` is relative to the project folder or absolute. Managed documents are the
    configured drafts ([[checks]]) and the corpus Markdown. Symbolic links are not
    followed. Raises ValueError with the reason for any other path.
    """
    root = project.root.resolve()
    given = Path(path)
    file = Path(os.path.abspath(given if given.is_absolute() else root / given))
    opened = Path(os.path.abspath(project.root))
    if opened != root and file.is_relative_to(opened):
        file = root / file.relative_to(opened)  # A project opened through a linked folder.
    if file.suffix.lower() not in MARKDOWN_SUFFIXES:
        raise ValueError(f"{path}: termline checks saved Markdown documents (.md or .markdown) only.")
    if not file.is_file():
        raise ValueError(f"{path}: no saved document at this path.")
    if file.resolve() != file:
        raise ValueError(f"{path}: symbolic links are not followed; pass the document's own path.")
    drafts = {(project.root / check["path"]).resolve(): check["lang"] for check in project.config.get("checks", [])}
    try:
        lang = drafts.get(file) or corpus_language(project, file)
    except UnicodeDecodeError:
        raise ValueError(f"{path}: not UTF-8 text.") from None
    if not lang:
        raise ValueError(f"{path} is not a document that termline.toml manages; only its corpus Markdown and "
                         "configured drafts are read. Pass the draft as text instead.")
    return file, lang


def defined(text, acronym):
    def initials(words):
        return "".join(w[0].upper() for w in words)

    word = r"[A-Za-z][A-Za-z-]*"
    for marker in re.finditer(r"\(" + acronym + r"\)", text):
        # An expansion can end with whitespace, including a line break. Its
        # preceding words use only letters, hyphens and horizontal whitespace.
        end = marker.start()
        while end and text[end-1].isspace():
            end -= 1
        start = text.rfind("\n", 0, end) + 1
        for m in re.finditer(r"((?:" + word + r"[ \t]+){1,8}" + word + r")$", text[start:end]):
            if initials(m[1].split()).endswith(acronym):
                return True
    for m in re.finditer(r"\b" + acronym + r"\s*\(([^()\n]{3,100})\)", text):
        if initials(re.findall(word, m[1])) == acronym:
            return True
    return False


class DraftPolicy:
    """Recognize registered forms and ask the resolver about their original context."""

    def __init__(self, db, catalog):
        self.db = db
        self.rules = list(nodes(db, "Rule"))
        self.markup = markdown_options(self.rules)
        self.history_names = stored_history_names(db)
        self.policies = {}
        patterns = defaultdict(list)
        for cid, terms in catalog.terms.items():
            for t in terms:
                patterns[spelling(t["text"], t["lang"])].append((cid, t))
        ordered = sorted(patterns, key=lambda p: (-len(p), p))
        self.choices = [patterns[p] for p in ordered]
        self.matcher = FormMatcher((p, first_word(patterns[p][0][1]["text"])) for p in ordered)

    def occurrences(self, block, lang, *, affected=None):
        matches = self.matcher.matches(block.scan_text)
        if affected:
            matches = ((m, i) for m, i in matches if affected(m.start(), m.end()))
        for (m, group), index, line, span in occurrence_contexts(block, matches):
            choices = self.choices[group]
            local = [(c, t) for c, t in choices if t["lang"] == lang]
            relevant = local or choices
            yield m, relevant, (block, line, span, index)

    def decide(self, cid, path, context, term, lang):
        if cid not in self.policies:
            self.policies[cid] = Policy(self.rules, cid)
        return self.policies[cid].decide(path, *context, lang=lang, successor=self.history_names.get(term["id"]))


class Vocabulary:
    """What check_draft reads from the store alone, to share between documents checked against one open store."""

    def __init__(self, db):
        self.catalog = Catalog(db)
        self.policy = DraftPolicy(db, self.catalog)
        self.similar = {}


def check_draft(db, text, lang, path=None, *, include_kept=False, before=None, annotate=False, nonstandard=False,
                vocabulary=None):
    vocabulary = vocabulary or Vocabulary(db)
    catalog, policy, similar = vocabulary.catalog, vocabulary.policy, vocabulary.similar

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
    candidates = defaultdict(list)
    registered = []
    # Source positions count Unicode code points, including both characters of CRLF.
    lines = text.splitlines(keepends=True)
    starts, cursor = [], 0
    for line in lines:
        starts.append(cursor)
        cursor += len(line)
    known_path = path is not None
    path = str(path or "draft.md")
    for block in blocks(path, text, policy.markup):
        if block.opener_end:
            start = starts[block.line - 1]
            registered.append((start, start + block.opener_end))
        for m, forms, context in policy.occurrences(block, lang):
            lo = starts[block.line - 1] + m.start()
            hi = starts[block.line - 1] + m.end()
            registered.append((lo, hi))
            cid, term = forms[0]
            if len({c for c, _ in forms}) == 1 and lang in catalog.preferred[cid]:
                candidates[cid].append((lo, hi, term, context))

    for cid, found in candidates.items():
        preferred = catalog.preferred[cid][lang]
        standard = normalize(preferred)
        # A concept seen only in its preferred spelling cannot report draft drift.
        # Keep its spans above for abbreviation and unregistered-name checks.
        if all(t["status"] == "preferred" and normalize(t["text"]) == standard for _, _, t, _ in found):
            continue
        decided = [(lo, hi, t, policy.decide(cid, path, context, t, lang)["action"]) for lo, hi, t, context in found]
        uses = [(lo, hi, t, action) for lo, hi, t, action in decided if action not in {"keep", "unrelated"}]
        seen = {normalize(t["text"]) for _, _, t, _ in uses}
        for lo, hi, term, action in uses:
            status = term["status"]
            if status in {"deprecated", "forbidden"}:
                kind, rule = status, "term-status"
            elif status == "allowed" or ((nonstandard or len(seen) > 1) and normalize(term["text"]) != standard):
                kind, rule = "synonym_drift", "one-term"
            else:
                continue
            findings.append(finding(lo, hi, kind, rule, f"Use {preferred}.", cid, preferred))
            if annotate:
                # Agents may correct a "rename"; a "review" mention is a person's decision.
                findings[-1]["action"] = action

    def registered_span(lo, hi):
        i = bisect_right(registered, (lo, len(text))) - 1
        return i >= 0 and hi <= registered[i][1]

    definitions = {}
    for m in CAPS.finditer(text):
        if registered_span(*m.span()):
            continue
        if m[0] not in definitions:
            definitions[m[0]] = normalize(m[0]) in catalog.exact or defined(text, m[0])
        if not definitions[m[0]]:
            findings.append(
                finding(
                    *m.span(),
                    "undefined_abbreviation",
                    "expand-abbreviation",
                    f"Define {m[0]} at first use or register it.",
                )
            )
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
                or registered_span(lo, hi)
            ):
                continue
            used.add((lo, hi))
            if normalize(phrase) not in similar:
                similar[normalize(phrase)] = catalog.rank(phrase, limit=1)
            ranked = similar[normalize(phrase)]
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
    if known_path and not include_kept:
        from .guard import canonical_path
        keep_path = canonical_path(db, path, lang)
        keeps = {r["scope"] for r in db.execute("SELECT scope FROM passage_decisions "
                                               "WHERE path = ? AND lang = ? AND action = 'keep'", (keep_path, lang))}
    else:
        keep_path, keeps = path, set()
    if keeps:
        from .passages import Sentences
        sentences = Sentences(text)
        findings = [f for f in findings if sentences.location(keep_path, lang, f["start"], f["surface"])["scope"] not in keeps]
    if before is not None:
        from .guard import edit_findings
        findings.extend(edit_findings(before, text, lang, policy, path if known_path else None))
    findings.sort(key=lambda f: (f["start"], -f["end"], f["kind"]))
    return {"findings": findings, "counts": dict(Counter(f["kind"] for f in findings))}


def group_findings(result):
    """State each repeated finding of a check once, with the span (and line) of every place it occurs.

    Only findings that agree in everything but their place share a group. Sorting the groups' places as
    check_draft sorts findings, then by group, gives back the original list.
    """
    groups, current = [], {}
    previous, last = None, 0
    for finding in result["findings"]:
        shared = {k: v for k, v in finding.items() if k not in ("start", "end", "line")}
        key = json.dumps([shared, "line" in finding])
        place = finding["start"], finding["end"], finding["kind"]
        # Findings at one place keep their order: a group listed before the previous finding's is not reopened.
        if key not in current or (place == previous and current[key] < last):
            current[key] = len(groups)
            groups.append({**shared, "spans": [], **({"lines": []} if "line" in finding else {})})
        previous, last = place, current[key]
        groups[last]["spans"].append([finding["start"], finding["end"]])
        if "line" in finding:
            groups[last]["lines"].append(finding["line"])
    return {**{k: v for k, v in result.items() if k != "findings"}, "groups": groups}
