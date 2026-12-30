"""Scan working files or pinned Git blobs, pair translations, and resolve mentions."""

import hashlib
import json
import os
import re
import subprocess
import unicodedata
from collections import defaultdict
from pathlib import Path, PurePosixPath

from .graph import CORPUS, LABELS, Graph, connect, uid, writer
from .korean import base_language, joined_to_word
from .pairing import moved_source, parse_redirects, redirect_files
from .passages import Sentences
from .paths import matches_glob
from .markdown import QUOTE_MARKER, blocks, checked_alignment, markdown_options, occurrence_contexts
from .resolve import (FLAGS, FormMatcher, Policy, compiled_patterns, first_word, history_names, prose_successor,
                      resolve_translation_links, spelling)

MEDIA = set(
    ".gif .png .jpeg .jpg .xcf .mp4 .webp .pdf .ico .woff .woff2 .tiff .mov .zip .psd .gz .tgz .pptx "
    ".db .db-journal .db-wal .db-shm .rl".split()
)


# Agent settings and skills, including the ones termline installs, are not documentation.
AGENT_SETTINGS = {".agents", ".claude", ".codex"}
SKIPPED_DIRECTORIES = {"node_modules", ".git", ".venv", ".cache", ".hf", ".uv-cache", "__pycache__", *AGENT_SETTINGS}


def eligible(path, includes):
    p = PurePosixPath(path)
    if p.suffix.lower() in MEDIA or any(
        s == ".env" or s.startswith(".env.") or s == ".git" or s in AGENT_SETTINGS for s in p.parts
    ):
        return False
    return any(matches_glob(p.parts, PurePosixPath(pat).parts) for pat in includes)


def decoded(data):
    if b"\0" not in data:
        try:
            return data.decode()
        except UnicodeDecodeError:
            pass
    return None


def files_at(root, config):
    if not root.is_dir():
        raise ValueError(f"Corpus root is missing: {root}")
    include = config.get("include", ["**/*.md"])
    prefixes = config.get("langs", {})
    redirects = redirect_files(config)

    def wanted(path):
        return path in redirects or eligible(path, include) and (
            not prefixes or any(path.startswith(p.rstrip("/") + "/") for p in prefixes)
        )

    rev = config.get("rev")
    if not rev:
        files = {}
        for base, dirs, names in os.walk(root):
            dirs[:] = sorted(
                d
                for d in dirs
                if d not in SKIPPED_DIRECTORIES
                and not (Path(base) / d).is_symlink()
            )
            for name in names:
                path = Path(base) / name
                key = path.relative_to(root).as_posix()
                if wanted(key) and path.is_file() and not path.is_symlink():
                    body = decoded(path.read_bytes())
                    if body is not None:
                        files[key] = body
        return "working-tree", files
    git = ["git", "-C", str(root)]
    rev = subprocess.check_output(
        [*git, "rev-parse", "--verify", "--end-of-options", rev + "^{commit}"], text=True
    ).strip()
    tree = subprocess.check_output([*git, "ls-tree", "-rz", rev, "--", *prefixes])
    blobs = {}
    for entry in tree.split(b"\0"):
        if entry:
            header, path = entry.decode().split("\t", 1)
            mode, kind, oid = header.split()
            if mode.startswith("100") and kind == "blob" and wanted(path):
                blobs[path] = oid
    objects = dict.fromkeys(blobs.values())
    raw = subprocess.check_output(
        [*git, "cat-file", "--batch"], input="".join(k + "\n" for k in objects).encode()
    )
    pos = 0
    for oid in objects:
        end = raw.index(b"\n", pos)
        found, kind, size = raw[pos:end].split()
        if found.decode() != oid or kind != b"blob":
            raise ValueError("Unexpected response from git cat-file")
        pos = end + 1 + int(size)
        objects[oid] = decoded(raw[end + 1 : pos])
        pos += 1
    return rev, {p: objects[o] for p, o in blobs.items() if objects[o] is not None}


def configured_languages(configs):
    return {lang for cfg in configs for lang in (
        cfg.get("lang"), cfg.get("pairing", {}).get("source_lang"), *cfg.get("langs", {}).values()
    ) if lang}


def document_language(language, path, body, languages=()):
    if language != "auto":
        return language
    codes = {code.lower(): code for code in ("en", "ko", "ja", "zh", *languages) if code != "auto"}
    for part in Path(path).parts[:-1]:
        if part.lower() in codes:
            return codes[part.lower()]
    latin = kana = hangul = han = 0
    for c in body:
        if not c.isalpha():
            continue
        name = unicodedata.name(c, "")
        if name.startswith("LATIN"):
            latin += 1
        elif "KATAKANA" in name or "HIRAGANA" in name:
            kana += 1
        elif "HANGUL" in name:
            hangul += 1
        elif name.startswith("CJK"):
            han += 1
    if latin >= hangul + kana + han:
        return "en"
    if kana and kana + han > hangul:
        return "ja"
    return "ko" if hangul >= han else "zh"


class Scanner:
    def __init__(self, graph, config, languages=()):
        self.graph = graph
        self.config = config
        self.markup = markdown_options(graph.nodes["Rule"].values())
        self.languages = languages
        self.changes = defaultdict(list)
        self.retirements = defaultdict(list)
        for (change, tid), props in graph.edges["Change", "RETIRES", "Term"].items():
            self.retirements[tid].append((change, props.get("replacement")))
        self.terms = defaultdict(list)
        self.preferred = {}
        self.patterns = {}
        for change in graph.nodes["Change"].values():
            self.changes[change["from_concept"]].append(change["id"])
        for term in graph.nodes["Term"].values():
            cid, lang = term["concept_id"], term["lang"]
            if config.get("mentions") == "changes" and cid not in self.changes:
                continue
            self.terms[cid].append(term)
            if term["status"] == "preferred":
                self.preferred[cid, lang] = term
            pattern = spelling(
                term["text"], lang, plural=config.get("english_plurals", False) and base_language(lang) == "en"
            )
            self.patterns[term["id"]] = pattern
        self.policies = {cid: Policy(graph.nodes["Rule"].values(), cid) for cid in self.terms}

        def combined(terms):
            patterns = sorted({self.patterns[t["id"]] for t in terms}, key=lambda s: (-len(s), s))
            return re.compile("|".join(patterns) or "(?!)", FLAGS)

        self.old = {
            c: combined(t for t in ts if t["status"] == "deprecated") for c, ts in self.terms.items()
        }
        retired = defaultdict(set)
        for (change, tid) in graph.edges["Change", "RETIRES", "Term"]:
            retired[change].add(tid)
        self.adopted = []
        successors = []
        local_names = defaultdict(list)
        for (cid, _), term in self.preferred.items():
            local_names[cid].append(term)
        for change, tid in graph.edges["Change", "ADOPTS", "Term"]:
            term = graph.nodes["Term"][tid]
            former = combined(graph.nodes["Term"][t] for t in sorted(retired[change]))
            self.adopted.append((term, re.compile(self.patterns[tid], FLAGS), former))
            for old_id in retired[change]:
                old = graph.nodes["Term"][old_id]
                edge = graph.edges["Change", "RETIRES", "Term"][change, old_id]
                successors.append((old, edge.get("replacement"), term, local_names[old["concept_id"]]))
        self.history_names = history_names(successors)
        # With several changes on a concept the linked source may discuss a
        # different pair of names. Only its shared retirements can vote.
        self.scoped_history = {tid: set.union(*(retired[c] for c, _ in changes))
                               for tid, changes in self.retirements.items()
                               if len(self.changes[graph.nodes["Term"][tid]["concept_id"]]) > 1}
        flat = [t for ts in self.terms.values() for t in ts]
        scan_patterns = {t["id"]: spelling(t["text"], "ko", compounds=True)
                         if base_language(t["lang"]) == "ko" else self.patterns[t["id"]] for t in flat}
        self.selection = re.compile("|".join(sorted(set(scan_patterns.values()))) or "(?!)", FLAGS)
        self.forms = defaultdict(list)
        for t in flat:
            if config.get("mentions") != "changes" or t["status"] == "deprecated":
                self.forms[scan_patterns[t["id"]]].append(t)
        patterns = sorted(self.forms, key=lambda s: (-max(len(t["text"]) for t in self.forms[s]), s))
        self.choices = [self.forms[p] for p in patterns]
        self.matcher = FormMatcher((p, first_word(self.forms[p][0]["text"])) for p in patterns)

        # Alignment also uses vocabulary outside the change being scanned.
        concept_forms = defaultdict(set)
        for term in graph.nodes["Term"].values():
            pattern = spelling(term["text"], term["lang"])
            # A literal word must be present even if the spaces were reflowed.
            # Leave Unicode case folding to the regex for Unicode word patterns.
            literal = "" if pattern.startswith("(?u:") else max(term["text"].split(), key=len).lower()
            concept_forms[literal, pattern].add(term["concept_id"])
        self.concept_patterns = [(literal, pattern, ids) for (literal, pattern), ids in concept_forms.items()]
        self.compiled = compiled_patterns()

    def concepts_in(self, text):
        lower = text.lower()
        return {cid for literal, pattern, ids in self.concept_patterns
                if literal in lower and self.compiled[pattern].search(text) for cid in ids}

    def selects_document(self, text):
        if self.selection.search(text):
            return True
        # A changed name may occur only across two quoted lines. The block
        # scan below decides which of those lines actually belong to a callout.
        return self.markup.get("callouts") and self.selection.search(QUOTE_MARKER.sub(r"\1 ", text))

    def occurrences(self, block, lang):
        matches = self.matcher.matches(block.scan_text)
        for (match, form), i, line, span in occurrence_contexts(block, matches):
            terms = self.choices[form]
            yield match, [t for t in terms if t["lang"] == lang] or terms, i, line, span

    def source_facts(self, passage, block, lang="en", path=None):
        """Record what the source says, independently of any translated text."""
        for term, pattern, former in self.adopted:
            if prose_successor(block, former, pattern, frontmatter_prose="frontmatter_prose" in self.markup):
                self.graph.edge("Passage", "USES", "Term", passage, term["id"])
        for _, terms, i, line, span in self.occurrences(block, lang):
            for old in terms:
                tid = old["id"]
                if tid in self.history_names:
                    policy = self.policies[old["concept_id"]]
                    rule = policy.decide(path or self.project_path, block, line, span, i, lang=lang,
                                         successor=self.history_names[tid], source=True, project_path=self.project_path)
                    if rule["kind"] == "translated-history":
                        self.graph.edge("Passage", "USES", "Term", passage, tid, history_rule=rule["id"])

    def mentions(self, doc, passage, path, lang, block, translated, source=None):
        g = self.graph
        for match, candidates, i, line, span in self.occurrences(block, lang):
            if self.sentences is None:
                self.sentences = Sentences(self.body)
            used = set()
            for t in candidates:
                cid = t["concept_id"]
                if cid in used:
                    continue
                mid = uid("m", doc, block.line + i, span[0])
                if used:
                    mid = uid("m", doc, block.line + i, span[0], cid)
                used.add(cid)
                policy = self.policies[cid]
                rule = policy.decide(path, block, line, span, i, lang=lang, successor=self.history_names.get(t["id"]),
                                     project_path=self.project_path)
                if (rule["kind"] != "markup" and base_language(t["lang"]) == "ko"
                        and joined_to_word(block.text, match.start(), match.end())):
                    rule = g.nodes["Rule"]["builtin/joined"]
                target = self.preferred.get((cid, lang))
                ambiguous = not target or len({f["concept_id"] for f in candidates}) > 1
                link_rules = {}
                if (translated and t["status"] == "deprecated" and rule["kind"] in {"prose", "fallback"}
                        and rule["action"] in {"rename", "review"}):
                    if not ambiguous:
                        link_rules["history_candidates"] = [
                            r["id"] for r, _ in policy.translated["translated-history"]
                        ]
                        if source and t["id"] in self.scoped_history:
                            uses = g.edges["Passage", "USES", "Term"]
                            relevant = {uses.get((source, tid), {}).get("history_rule")
                                        for tid in self.scoped_history[t["id"]]}
                            link_rules["history_candidates"] = [r for r in link_rules["history_candidates"]
                                                                if r in relevant]
                        link_rules["target_term"] = target["id"]
                        if rule["kind"] == "fallback":
                            link_rules["translation_rule"] = policy.translated["translated"][0][0]["id"]
                    if rule["kind"] == "fallback" and rule["action"] == "rename":
                        rule = g.nodes["Rule"]["builtin/unconfirmed"]
                if rule["action"] == "rename" and ambiguous:
                    rule = g.nodes["Rule"]["builtin/ambiguous"]
                if rule["action"] == "rename" and t["status"] != "deprecated":
                    rule = g.nodes["Rule"]["builtin/registered"]
                surface = block.text[match.start():match.end()]
                g.node(
                    "Mention",
                    mid,
                    scope=self.sentences.location(self.project_path, lang, self.sentences.lines[block.line-1] + match.start(), surface)["scope"],
                    surface=surface,
                    start=match.start(),
                    end=match.end(),
                    line=block.line + i,
                    col=span[0] + 1,
                    **link_rules,
                )
                for rel, label, key in (
                    ("IN", "Passage", passage),
                    ("REFERS_TO", "Concept", rule.get("referent_id") or cid),
                    ("HAS_FORM", "Term", t["id"]),
                    ("DECIDED_BY", "Rule", rule["id"]),
                ):
                    g.edge("Mention", rel, label, mid, key)
                if t["status"] == "deprecated":
                    for change, replacement in self.retirements[t["id"]]:
                        localized = replacement if lang == t["lang"] else None
                        g.edge("Mention", "FOR_CHANGE", "Change", mid, change, replacement=localized)
                    if rule["action"] == "rename":
                        g.edge("Mention", "SUGGESTS", "Term", mid, target["id"])

    def scan(self, root, path_prefix, mount="."):
        cfg, g = self.config, self.graph
        rev, files = files_at(root, cfg)
        source = cfg.get("source_id", uid("source", cfg["root"], rev))
        if source not in g.nodes["Source"]:
            g.node("Source", source, url=cfg["root"], rev=rev, license="")
        pairing = cfg.get("pairing", {})
        if pairing and pairing.get("rule") != "same-path-after-lang-prefix":
            raise ValueError("Unsupported translation pairing rule")
        primary = pairing.get("source_lang")
        prefixes = sorted(cfg.get("langs", {}).items(), key=lambda item: -len(item[0]))
        tables = [(locale, files.pop(path)) for path, locale in redirect_files(cfg).items() if path in files]
        redirects = parse_redirects(tables)
        locales = {lang: PurePosixPath(prefix).name.lower() for prefix, lang in prefixes}
        by_suffix = defaultdict(dict)
        languages = {}
        for path in sorted(files):
            lang, suffix = cfg.get("lang", "en"), path
            for prefix, mapped in prefixes:
                if path.startswith(prefix.rstrip("/") + "/"):
                    lang, suffix = mapped, path[len(prefix.rstrip("/")) + 1 :]
                    break
            if lang == "auto":
                lang = document_language(lang, path, files[path], self.languages)
                parts = Path(path).parts
                if primary and lang in parts[:-1]:
                    i = parts.index(lang)
                    suffix = "/".join((*parts[:i], *parts[i+1:]))
                elif primary:
                    # Unpaired files keep their own full path.
                    suffix = "./" + path
            key = suffix if primary else path
            if lang in by_suffix[key]:
                raise ValueError(f"Duplicate translation for {lang}/{key}")
            by_suffix[key][lang] = path
            languages[path] = lang

        source_paths = {key: group[primary] for key, group in by_suffix.items() if primary in group}
        groups = defaultdict(list)
        for suffix, group in by_suffix.items():
            for lang, path in group.items():
                key = suffix
                if redirects and suffix not in source_paths and primary in locales:
                    key = moved_source(suffix, locales.get(lang), locales[primary], redirects,
                                       source_paths.__contains__) or suffix
                groups[key].append(path)
        for key, paths in groups.items():
            sparse = cfg.get("mentions") == "changes"
            if sparse and not any(self.selects_document(files[p]) for p in paths):
                continue
            source_path = source_paths.get(key)
            docs = {p: blocks(p, files[p], self.markup) for p in paths}
            pairs = {
                p: list(checked_alignment(seq, docs[source_path], self.concepts_in))
                for p, seq in docs.items()
                if source_path and p != source_path
            }
            keep = {
                l: {i for i, b in enumerate(seq) if not sparse or self.selection.search(b.scan_text)}
                for l, seq in docs.items()
            }
            # Propagate via the source first, then to every available translation.
            for p, links in pairs.items():
                keep[source_path].update(j for i, j, *_ in links if i in keep[p])
            for p, links in pairs.items():
                keep[p].update(i for i, j, *_ in links if j in keep[source_path])
            passages = {}
            for p in sorted(docs, key=lambda p: p != source_path):
                lang = languages[p]
                seq = docs[p]
                path = path_prefix + p
                doc = uid("d", rev, path)
                if doc in g.nodes["Document"]:
                    raise ValueError(f"Corpus definitions overlap at {path}")
                self.project_path = (Path(mount) / p).as_posix()
                # Most documents of a scan limited to changes hold no mention to place in a sentence.
                self.body, self.sentences = files[p], None
                links = pairs.get(p, [])
                sources = {i: passages.get((source_path, j)) for i, j, *_ in links}
                g.node(
                    "Document",
                    doc,
                    path=path, project_path=self.project_path,
                    lang=lang,
                    rev=rev,
                    blocks=len(seq),
                    english_plurals=bool(cfg.get("english_plurals")),
                    aligned=len(links),
                    paired=bool(source_path and len(docs) > 1),
                    digest=hashlib.sha256(files[p].encode()).hexdigest(),
                )
                g.edge("Document", "FROM", "Source", doc, source)
                for i in sorted(keep[p]):
                    b = seq[i]
                    pid = uid("p", doc, b.line)
                    passages[p, i] = pid
                    g.node("Passage", pid, line=b.line, kind=b.kind, text=b.text, lang=lang,
                           **({"content": b.content} if b.content is not None else {}),
                           **({"literal_spans": json.dumps(b.literals)} if b.literals else {}),
                           digest=hashlib.sha256(b.text.encode()).hexdigest())
                    g.edge("Passage", "IN", "Document", pid, doc)
                    if lang == primary:
                        self.source_facts(pid, b, lang, path)
                    self.mentions(doc, pid, path, lang, b, bool(primary and lang != primary), sources.get(i))
            for p, links in pairs.items():
                for i, j, method, basis, consistent, check in links:
                    if (p, i) in passages:
                        g.edge(
                            "Passage",
                            "TRANSLATION_OF",
                            "Passage",
                            passages[p, i],
                            passages[source_path, j],
                            method=method,
                            basis=basis,
                            consistent=consistent,
                            check=check,
                        )
        return rev


def scan(project):
    with writer(project.store):
        with connect(project.store) as db:
            graph = Graph.read(db, set(LABELS) - CORPUS)
        populate(project, graph)
        graph.publish(project.store, after_write=resolve_translation_links)
    return {
        "documents": len(graph.nodes["Document"]),
        "passages": len(graph.nodes["Passage"]),
        "mentions": len(graph.nodes["Mention"]),
    }


def add_scan_rules(graph):
    graph.node("Rule", "builtin/reordered", kind="alignment", action="review", order=-2,
               pattern="", concept_id="", source_id="",
               rationale="paragraphs between the shared anchors may have been reordered")
    graph.node("Rule", "builtin/joined", kind="compound", action="review", order=-2,
               pattern="", concept_id="", source_id="", rationale="joined to another word")
    graph.node(
        "Rule", "builtin/unconfirmed", kind="fallback", action="review", order=-2,
        pattern="", concept_id="", source_id="",
        rationale="The translation needs source evidence for the adopted term.",
    )
    graph.node(
        "Rule",
        "builtin/ambiguous",
        kind="fallback",
        action="review",
        order=-2,
        pattern="",
        concept_id="",
        source_id="",
        rationale="Check the sense or missing translation.",
    )
    graph.node(
        "Rule",
        "builtin/registered",
        kind="fallback",
        action="keep",
        order=-2,
        pattern="",
        concept_id="",
        source_id="",
        rationale="Registered vocabulary occurrence.",
    )


def populate(project, graph):
    add_scan_rules(graph)
    configs = project.config.get("corpus", [])
    languages = configured_languages(configs)
    revisions = []
    for cfg in configs:
        root = project.root / cfg["root"]
        prefix = ""
        if len(configs) > 1:
            directory = root.resolve()
            base = project.root.resolve()
            mount = (
                directory.relative_to(base).as_posix()
                if directory.is_relative_to(base)
                else directory.name
            )
            prefix = mount + "/" if mount != "." else ""
        revisions.append(Scanner(graph, cfg, languages).scan(root, prefix, os.path.relpath(root, project.root)))
    for c in graph.nodes["Change"].values():
        c["rev"] = ", ".join(dict.fromkeys(revisions))
        c["translation_links"] = True
    choices = {(r["change_id"], r["scope"]): r["id"] for r in graph.nodes["PassageDecision"].values()
               if not (r["action"] == "rename" and r.get("applied"))}
    kept = {r["scope"]: r["id"] for r in graph.nodes["PassageDecision"].values() if r["action"] == "keep"}
    if choices or kept:
        for mention, change in graph.edges["Mention", "FOR_CHANGE", "Change"]:
            scope = graph.nodes["Mention"][mention]["scope"]
            choice = choices.get((change, scope)) or kept.get(scope)
            if choice:
                graph.edge("Mention", "REVIEWED_BY", "PassageDecision", mention, choice)
