"""Scan working files or pinned Git blobs, pair translations, and resolve mentions."""

import fnmatch
import hashlib
import os
import re
import subprocess
import unicodedata
from collections import defaultdict
from functools import lru_cache
from pathlib import Path, PurePosixPath

from .graph import CORPUS, LABELS, Graph, connect, uid, writer
from .korean import base_language, joined_to_word
from .passages import Sentences
from .markdown import blocks, checked_alignment, occurrences
from .resolve import FLAGS, HISTORY, Policy, prose_successor, spelling

MEDIA = set(
    ".gif .png .jpeg .jpg .xcf .mp4 .webp .pdf .ico .woff .woff2 .tiff .mov .zip .psd .gz .tgz .pptx .rl".split()
)


@lru_cache(maxsize=8192)
def matches_glob(path, pattern):
    if not pattern:
        return not path
    segment, *rest = pattern
    tail = tuple(rest)
    if segment == "**":
        return matches_glob(path, tail) or bool(path and matches_glob(path[1:], pattern))
    return bool(path and fnmatch.fnmatchcase(path[0], segment) and matches_glob(path[1:], tail))


def eligible(path, includes):
    p = PurePosixPath(path)
    if p.suffix.lower() in MEDIA or any(
        s == ".env" or s.startswith(".env.") or s == ".git" for s in p.parts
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

    def wanted(path):
        return eligible(path, include) and (
            not prefixes or any(path.startswith(p.rstrip("/") + "/") for p in prefixes)
        )

    rev = config.get("rev")
    if not rev:
        files = {}
        for base, dirs, names in os.walk(root):
            dirs[:] = sorted(
                d
                for d in dirs
                if d not in {"node_modules", ".git", ".venv", ".cache", ".hf", ".uv-cache", "__pycache__"}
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
        for change, tid in graph.edges["Change", "ADOPTS", "Term"]:
            term = graph.nodes["Term"][tid]
            former = combined(graph.nodes["Term"][t] for t in sorted(retired[change]))
            self.adopted.append((term, re.compile(self.patterns[tid], FLAGS), former))
        flat = [t for ts in self.terms.values() for t in ts]
        scan_patterns = {t["id"]: spelling(t["text"], "ko", compounds=True)
                         if base_language(t["lang"]) == "ko" else self.patterns[t["id"]] for t in flat}
        self.selection = re.compile("|".join(sorted(set(scan_patterns.values()))) or "(?!)", FLAGS)
        self.forms = defaultdict(list)
        for t in flat:
            if config.get("mentions") != "changes" or t["status"] == "deprecated":
                self.forms[scan_patterns[t["id"]]].append(t)
        patterns = sorted(self.forms, key=lambda s: (-max(len(t["text"]) for t in self.forms[s]), s))
        self.match = re.compile("|".join(f"(?P<f{i}>{p})" for i, p in enumerate(patterns)) or "(?!)", FLAGS)
        self.by_group = {f"f{i}": self.forms[p] for i, p in enumerate(patterns)}

        # Alignment also uses vocabulary outside the change being scanned.
        concept_forms = defaultdict(set)
        for term in graph.nodes["Term"].values():
            pattern = spelling(term["text"], term["lang"])
            # A literal word must be present even if the spaces were reflowed.
            # Leave Unicode case folding to the regex for Unicode word patterns.
            literal = "" if pattern.startswith("(?u:") else max(term["text"].split(), key=len).lower()
            concept_forms[literal, pattern].add(term["concept_id"])
        self.concept_patterns = [(literal, re.compile(pattern, FLAGS), ids)
                                 for (literal, pattern), ids in concept_forms.items()]

    def concepts_in(self, text):
        lower = text.lower()
        return {cid for literal, pattern, ids in self.concept_patterns
                if literal in lower and pattern.search(text) for cid in ids}

    def source_facts(self, passage, block):
        """Record what the source says, independently of any translated text."""
        for term, pattern, former in self.adopted:
            cid = term["concept_id"]
            if prose_successor(block, former, pattern):
                self.graph.edge("Passage", "USES", "Term", passage, term["id"])
            if self.old[cid].search(block.text):
                for rule, regex in self.policies[cid].translated["translated-history"]:
                    if (regex or HISTORY).search(block.text):
                        for old in self.terms[cid]:
                            if old["status"] == "deprecated" and re.search(
                                self.patterns[old["id"]], block.text, FLAGS
                            ):
                                self.graph.edge("Passage", "USES", "Term", passage, old["id"],
                                                history_rule=rule["id"])
                        break

    def mentions(self, doc, passage, path, lang, block, translated):
        g = self.graph
        for match, i, line, span in occurrences(block, self.match):
            forms = self.by_group[match.lastgroup]
            local = [t for t in forms if t["lang"] == lang]
            candidates = local or forms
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
                rule = policy.decide(path, block, line, span, i)
                if base_language(t["lang"]) == "ko" and joined_to_word(block.text, match.start(), match.end()):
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
                        link_rules["target_term"] = target["id"]
                        if rule["kind"] == "fallback":
                            link_rules["translation_rule"] = policy.translated["translated"][0][0]["id"]
                    if rule["kind"] == "fallback" and rule["action"] == "rename":
                        rule = g.nodes["Rule"]["builtin/unconfirmed"]
                if rule["action"] == "rename" and ambiguous:
                    rule = g.nodes["Rule"]["builtin/ambiguous"]
                if rule["action"] == "rename" and t["status"] != "deprecated":
                    rule = g.nodes["Rule"]["builtin/registered"]
                g.node(
                    "Mention",
                    mid,
                    scope=self.sentences.location(self.project_path, lang, self.sentences.lines[block.line-1] + match.start(), match[0])["scope"],
                    surface=match[0],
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
        groups = defaultdict(dict)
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
            if lang in groups[key]:
                raise ValueError(f"Duplicate translation for {lang}/{key}")
            groups[key][lang] = path
        for paths in groups.values():
            sparse = cfg.get("mentions") == "changes"
            if sparse and not any(self.selection.search(files[p]) for p in paths.values()):
                continue
            docs = {lang: blocks(p, files[p]) for lang, p in paths.items()}
            pairs = {
                lang: list(checked_alignment(seq, docs[primary], self.concepts_in))
                for lang, seq in docs.items()
                if primary in docs and lang != primary
            }
            keep = {
                l: {i for i, b in enumerate(seq) if not sparse or self.selection.search(b.text)}
                for l, seq in docs.items()
            }
            # Propagate via the source first, then to every available translation.
            for lang, links in pairs.items():
                keep[primary].update(j for i, j, *_ in links if i in keep[lang])
            for lang, links in pairs.items():
                keep[lang].update(i for i, j, *_ in links if j in keep[primary])
            passages = {}
            for lang, seq in docs.items():
                path = path_prefix + paths[lang]
                doc = uid("d", rev, path)
                if doc in g.nodes["Document"]:
                    raise ValueError(f"Corpus definitions overlap at {path}")
                self.project_path = (Path(mount) / paths[lang]).as_posix()
                self.sentences = Sentences(files[paths[lang]])
                links = pairs.get(lang, [])
                g.node(
                    "Document",
                    doc,
                    path=path, project_path=self.project_path,
                    lang=lang,
                    rev=rev,
                    blocks=len(seq),
                    aligned=len(links),
                    paired=bool(primary in docs and len(docs) > 1),
                    digest=hashlib.sha256(files[paths[lang]].encode()).hexdigest(),
                )
                g.edge("Document", "FROM", "Source", doc, source)
                for i in sorted(keep[lang]):
                    b = seq[i]
                    pid = uid("p", doc, b.line)
                    passages[lang, i] = pid
                    g.node("Passage", pid, line=b.line, kind=b.kind, text=b.text, lang=lang,
                           digest=hashlib.sha256(b.text.encode()).hexdigest())
                    g.edge("Passage", "IN", "Document", pid, doc)
                    if lang == primary:
                        self.source_facts(pid, b)
                    self.mentions(doc, pid, path, lang, b, bool(primary and lang != primary))
            for lang, links in pairs.items():
                for i, j, method, basis, consistent, check in links:
                    if (lang, i) in passages:
                        g.edge(
                            "Passage",
                            "TRANSLATION_OF",
                            "Passage",
                            passages[lang, i],
                            passages[primary, j],
                            method=method,
                            basis=basis,
                            consistent=consistent,
                            check=check,
                        )
        return rev


def resolve_translation_links(db):
    # Source history has precedence over prose. Each decision records both ends
    # of the exact alignment and the local decision used for the ablation.
    base = """
        MATCH (m:Mention)-[:IN]->(p:Passage)-[link:TRANSLATION_OF]->(s:Passage)
        MATCH (m)-[decision:DECIDED_BY]->(local:Rule)
        MATCH (m)-[ref:REFERS_TO]->(original:Concept)
        MATCH (m)-[:HAS_FORM]->(form:Term)
    """
    record = """
        MATCH (concept:Concept {id: CASE WHEN rule.referent_id IS NULL OR rule.referent_id=''
                                    THEN form.concept_id ELSE rule.referent_id END})
        OPTIONAL MATCH (m)-[suggestion:SUGGESTS]->(prev:Term)
        CREATE (m)-[:DECIDED_BY {translated_passage:p.id, source_passage:s.id,
                local_rule:local.id, local_action:local.action, local_concept:original.name,
                local_replacement:prev.text}]->(rule)
        CREATE (m)-[:REFERS_TO]->(concept)
        DELETE decision, ref, suggestion
    """
    db.execute(base + """
        MATCH (rule:Rule {id:'builtin/reordered'})
        WHERE link.consistent=false AND m.translation_rule IS NOT NULL
        WITH DISTINCT m, p, s, decision, local, ref, original, form, rule
    """ + record)
    db.execute(base + """
        MATCH (s)-[use:USES]->(:Term)-[:NAMES]->(:Concept {id:form.concept_id})
        MATCH (rule:Rule {id:use.history_rule}) WHERE rule.id IN m.history_candidates AND link.consistent=true
        WITH DISTINCT m, p, s, decision, local, ref, original, form, rule
    """ + record)
    db.execute(base + """
        MATCH (m)-[:FOR_CHANGE]->(:Change)-[:ADOPTS]->(term:Term)<-[:USES]-(s)
        MATCH (rule:Rule {id:m.translation_rule})
        WHERE decision.source_passage IS NULL AND link.consistent=true
        WITH DISTINCT m, p, s, decision, local, ref, original, form, rule
    """ + record)
    db.execute("""
        MATCH (m:Mention)-[decision:DECIDED_BY]->(rule:Rule {action:'rename'})
        WHERE decision.source_passage IS NOT NULL
        MATCH (t:Term {id:m.target_term})
        CREATE (m)-[:SUGGESTS]->(t)
    """)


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
    choices = {(r["change_id"], r["scope"]): r["id"] for r in graph.nodes["PassageDecision"].values()}
    if choices:
        for mention, change in graph.edges["Mention", "FOR_CHANGE", "Change"]:
            choice = choices.get((change, graph.nodes["Mention"][mention]["scope"]))
            if choice:
                graph.edge("Mention", "REVIEWED_BY", "PassageDecision", mention, choice)
