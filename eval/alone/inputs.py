"""Project the registered tasks to documents before constructing any prompts."""

import csv
import hashlib
import json
import subprocess
from collections import defaultdict
from pathlib import Path

from eval.predict import ROOT, VOCAB, Input, blobs, corpus_paths
from eval.run import EVAL, fixture_tables, frozen_tables, write_json
from eval.score import labels

TEMPLATE = Path(__file__).with_name("prompt.md")
TARGET_HEADING = "Target document (line number, tab, text):"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def document_id(revision, path):
    return digest(f"{revision}\0{path}".encode())


def tables_for(fixture):
    return fixture_tables() if fixture else frozen_tables()[0]


def targets(tables):
    documents = defaultdict(set)
    for label in labels(tables):
        if label.task != "not_attempted":
            point = label.point
            documents[point.eval_rev].add(point.eval_path)
    return documents


def check_output(path):
    if any(path.resolve().is_relative_to(folder) for folder in (EVAL / "results", ROOT / "data/checks")):
        raise ValueError("Choose a directory outside the frozen data and results.")


def render(template, path, body, reference):
    lang = path.split("/")[1]
    # Include allowed forms too. The replacement matcher uses only deprecated forms.
    with (VOCAB / "terms.csv").open(encoding="utf-8", newline="") as stream:
        terms = [f"{r['status']}: {r['text']}" for r in csv.DictReader(stream) if r["lang"] == lang]
    sections = [template.rstrip(), f"Target path: {path}\nLanguage: {lang}",
                "Registered vocabulary for this language:\n" + "\n".join(terms)]
    if lang != "en":
        sections.append("English reference at the same revision:\n" +
                        (reference if reference is not None else "(No page at this revision.)"))
    sections.append(TARGET_HEADING)
    lines = body.splitlines()
    numbered = "".join(f"{n}\t{line}\n" for n, line in enumerate(lines, 1))
    return ("\n\n".join(sections) + "\n" + numbered).encode(), len(lines)


def prepare(out, tables, repo, *, fixture=False):
    template = TEMPLATE.read_bytes()
    check_output(out)
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError("Choose an empty prompt directory.")
    commit = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip()
    manifest = {"fixture": fixture, "template_sha256": digest(template), "method_revision": commit,
                "documents": [], "absent": []}
    for rev, paths in sorted(targets(tables).items()):
        texts = blobs(repo, rev, corpus_paths(paths))
        for path in sorted(paths):
            lang = path.split("/")[1]
            doc = dict(id=document_id(rev, path), revision=rev, path=path, language=lang)
            if path not in texts:
                manifest["absent"].append(doc)
                continue
            reference = texts.get("content/en/" + path.split("/", 2)[2]) if lang != "en" else None
            prompt, count = render(template.decode(), path, texts[path].decode(),
                                   reference.decode() if reference is not None else None)
            (out / (doc["id"] + ".txt")).write_bytes(prompt)
            manifest["documents"].append(dict(doc, prompt_sha256=digest(prompt),
                                              prompt_bytes=len(prompt), target_lines=count))
    write_json(out / "manifest.json", manifest)
    return manifest


def read_manifest(folder):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    if manifest["template_sha256"] != digest(TEMPLATE.read_bytes()):
        raise ValueError("The archived template differs from this checkout.")
    seen = set()
    for doc in [*manifest["documents"], *manifest["absent"]]:
        Input(doc["revision"], doc["path"], 0, doc["language"])
        if doc["id"] != document_id(doc["revision"], doc["path"]) or doc["id"] in seen:
            raise ValueError("Invalid or duplicate document in the prompt manifest.")
        seen.add(doc["id"])
    return manifest


def prompt_bytes(folder, doc):
    data = (folder / (doc["id"] + ".txt")).read_bytes()
    if digest(data) != doc["prompt_sha256"] or len(data) != doc["prompt_bytes"]:
        raise ValueError(f"Prompt differs from the manifest for {doc['path']}.")
    return data


def target_lines(prompt, count):
    # The numbered document is the final section, even when the source quotes the template.
    lines = prompt.decode().splitlines()
    if (type(count) is not int or not 0 <= count < len(lines)
            or lines[len(lines) - count - 1] != TARGET_HEADING):
        raise ValueError("Invalid target length in the prompt manifest.")
    rows = lines[len(lines) - count:]
    result = []
    for n, row in enumerate(rows, 1):
        number, tab, text = row.partition("\t")
        if not tab or number != str(n):
            raise ValueError("Target line numbers disagree with the prompt manifest.")
        result.append(text)
    return result
