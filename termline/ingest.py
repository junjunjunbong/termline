"""Build a fresh store from immutable Git blobs, then publish it atomically."""
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import relate

from .graph import CHANGE, GUIDE, Graph, policy, public, uid
from .markdown import align, blocks
from .resolve import NEW, OLD, RULES, classify

MEDIA = set(".gif .png .jpeg .jpg .xcf .mp4 .webp .pdf .ico .woff .woff2 .tiff .mov .zip .psd .gz .tgz .pptx".split())


def read_tree(repo, rev, langs):
    if not re.fullmatch(r"[0-9a-f]{40}", rev):
        raise ValueError("--rev must be a full Git commit SHA")
    git = ["git", "-C", str(repo)]
    if subprocess.check_output([*git, "cat-file", "-t", rev]).strip() != b"commit":
        raise ValueError("--rev must name a commit")
    roots = ["content/" + lang for lang in langs]
    tree = subprocess.check_output([*git, "ls-tree", "-rz", rev, "--", *roots, GUIDE])
    files = {}
    objects = {}
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        header, path = entry.decode().split("\t", 1)
        mode, kind, oid = header.split()
        name = Path(path).name
        if (kind != "blob" or mode == "120000" or Path(path).suffix.lower() in MEDIA
                or name == ".env" or name.startswith(".env.")):
            continue
        files[path] = oid
        objects[oid] = None
    # A single batch reads pinned objects even when the working tree has edits.
    raw = subprocess.check_output([*git, "cat-file", "--batch"], input="".join(oid + "\n" for oid in objects).encode())
    pos = 0
    for oid in objects:
        end = raw.index(b"\n", pos)
        found, kind, size = raw[pos:end].split()
        if found.decode() != oid or kind != b"blob":
            raise ValueError("Unexpected response from git cat-file")
        pos = end + 1 + int(size)
        body = raw[end + 1:pos]
        if b"\0" not in body:
            try:
                objects[oid] = body.decode()
            except UnicodeDecodeError:
                pass
        pos += 1
    return {p: objects[o] for p, o in files.items() if objects[o] is not None}


def add_mentions(graph, terms, doc, passage, path, lang, block, other, legacy):
    offset = 0
    for j, line in enumerate(block.text.split("\n")):
        for match in OLD.finditer(line):
            rule = classify(path, block, line, match, other, legacy, line_index=j)
            mention = uid("m", doc, block.line + j, match.start())
            graph.node("Mention", mention, surface=match[0], start=offset + match.start(),
                       end=offset + match.end(), line=block.line + j, col=match.start() + 1)
            graph.edge("Mention", "IN", "Passage", mention, passage)
            graph.edge("Mention", "REFERS_TO", "Concept", mention, RULES[rule].concept)
            graph.edge("Mention", "DECIDED_BY", "Rule", mention, rule)
            graph.edge("Mention", "FOR_CHANGE", "Change", mention, CHANGE)
            form_lang = "ko" if match[0] == "마스터" else "en"
            graph.edge("Mention", "HAS_FORM", "Term", mention, terms[form_lang]["former"])
            if RULES[rule].action == "rename":
                graph.edge("Mention", "SUGGESTS", "Term", mention, terms[lang]["current"])
        offset += len(line) + 1


def corpus(repo, rev, langs):
    files = read_tree(repo, rev, langs)
    graph = Graph()
    if GUIDE not in files:
        raise ValueError("Missing Korean glossary at the requested revision")
    terms = policy(graph, rev, files[GUIDE])
    selected = {path.split("/", 2)[2] for path, body in files.items()
                if path.split("/")[1] in langs and (OLD.search(body) or NEW.search(body))}
    for suffix in sorted(selected):
        docs = {}
        for lang in langs:
            path = f"content/{lang}/{suffix}"
            if path in files:
                docs[lang] = blocks(path, files[path])
        pairs = align(docs["ko"], docs["en"]) if set(docs) == {"ko", "en"} else []
        english_peer = {k: e for k, e, _, _ in pairs}
        selected_blocks = {lang: {i for i, b in enumerate(seq) if OLD.search(b.text) or NEW.search(b.text)}
                           for lang, seq in docs.items()}
        for k, e, _, _ in pairs:
            if k in selected_blocks["ko"] or e in selected_blocks["en"]:
                selected_blocks["ko"].add(k)
                selected_blocks["en"].add(e)
        passage_ids = {}
        for lang, seq in docs.items():
            path = f"content/{lang}/{suffix}"
            doc = uid("d", rev, path)
            graph.node("Document", doc, path=public(path), lang=lang, rev=rev, blocks=len(seq),
                       aligned=len(pairs), paired=len(docs) == 2)
            graph.edge("Document", "FROM", "Source", doc, "website")
            legacy = path.endswith("/glossary/master.md") and "Legacy term" in files[path]
            for i in sorted(selected_blocks[lang]):
                b = seq[i]
                passage = uid("p", doc, b.line)
                passage_ids[lang, i] = passage
                graph.node("Passage", passage, line=b.line, kind=b.kind, text=public(b.text), lang=lang)
                graph.edge("Passage", "IN", "Document", passage, doc)
                other = docs["en"][english_peer[i]] if lang == "ko" and i in english_peer else None
                add_mentions(graph, terms, doc, passage, path, lang, b, other, legacy)
        for k, e, method, basis in pairs:
            if ("ko", k) in passage_ids:
                graph.edge("Passage", "TRANSLATION_OF", "Passage", passage_ids["ko", k],
                           passage_ids["en", e], method=method, basis=public(basis))
    return graph


def ingest(repo, rev, langs, store):
    if not langs or len(set(langs)) != len(langs) or set(langs) - {"en", "ko"}:
        raise ValueError("--langs accepts en, ko, or en,ko")
    if store.suffix != ".rl":
        raise ValueError("--store must have the .rl extension")
    graph = corpus(repo, rev, langs)
    store.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=store.parent) as scratch:
        target = Path(scratch) / "graph.rl"
        db = relate.connect(str(target))
        try:
            graph.write(db)
        finally:
            db.close()
        os.replace(target, store)
