"""Revision-local inference. Inputs contain coordinates only."""

import csv
import fcntl
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "eval"

from termline import api

ROOT = Path(__file__).resolve().parents[1]
VOCAB = ROOT / "eval/k8s_history/vocab"
OBSERVED = VOCAB.with_name("vocab_observed")
REGISTERED_NOTE = ("Guide and naming sources only. Spanish has no team-guide successor. "
                   "Its rows receive the plan's action and stay in recall.")
OBSERVED_NOTE = ("observed forms: includes spellings found in contributor history, which overlaps the key source; "
                 "added after registration and before the scored run; not the registered result")
ANALYSES = {"registered": (VOCAB, REGISTERED_NOTE), "sensitivity": (OBSERVED, OBSERVED_NOTE)}
CACHE = ROOT / "eval/.cache"
HISTORY = ROOT / "data/raw/kubernetes-D/website"
CURRENT = ROOT / "data/raw/website"
PIN = "d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f"
CHANGE = "master=control plane"
FULL = "termline"
ABLATION = "without translation-links"


@dataclass(frozen=True)
class Input:
    eval_rev: str
    eval_path: str
    eval_line: int
    lang: str

    def __post_init__(self):
        parts = PurePosixPath(self.eval_path).parts
        if (len(parts) < 3 or parts[:2] != ("content", self.lang)
                or not re.fullmatch(r"[a-z]+(?:-[a-z]+)?", self.lang)
                or self.eval_path != "/".join(parts) or ".." in parts
                or any(s == ".git" or s == ".env" or s.startswith(".env.") for s in parts)):
            raise ValueError(f"Invalid corpus coordinate: {self.eval_path!r}")
        if self.eval_rev != "fixture" and not re.fullmatch("[a-f0-9]{40}", self.eval_rev):
            raise ValueError("Expected a full input revision")
        if self.eval_line < 0:
            raise ValueError("Negative line number")


def cli(*args):
    proc = subprocess.run([sys.executable, "-m", "termline", *map(str, args)],
                          capture_output=True, text=True)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip())
    return proc.stdout


@lru_cache(maxsize=1)
def has_ablation():
    help_text = cli("plan", "--help")
    return "--without" in help_text and ("translation-links" in help_text or
                                         not re.search(r"--without\s+\{", help_text))


def grouped(inputs):
    revisions = defaultdict(set)
    for item in inputs:
        revisions[item.eval_rev].add(item.eval_path)
    return dict(sorted(revisions.items()))


def corpus_paths(targets):
    return sorted(set(targets) | {"content/en/" + p.split("/", 2)[2] for p in targets})


def blobs(repo, rev, paths):
    """An empty ls-tree entry means an absent path. Git/object errors must propagate."""
    if rev == "fixture":
        return {p: (repo / p).read_bytes() for p in paths if (repo / p).is_file()}
    git = ["git", "-C", str(repo), "--literal-pathspecs"]
    tree = subprocess.check_output([*git, "ls-tree", "-z", rev, "--", *paths])
    files = {}
    for item in tree.split(b"\0"):
        if item:
            header, path = item.decode().split("\t", 1)
            mode, kind, oid = header.split()
            if kind != "blob" or not mode.startswith("100"):
                raise ValueError(f"Expected a regular document at {path}")
            files[path] = oid
    if not files:
        return {}
    raw = subprocess.check_output([*git, "cat-file", "--batch"],
                                  input="".join(v + "\n" for v in files.values()).encode())
    stream = io.BytesIO(raw)
    contents = {}
    for path, oid in files.items():
        header = stream.readline().split()
        if header[:2] != [oid.encode(), b"blob"]:
            raise ValueError(f"Missing Git blob for {path}")
        contents[path] = stream.read(int(header[2]))
        if stream.read(1) != b"\n":
            raise ValueError("Incomplete Git blob")
    return contents


def config(project, repo, rev, paths, vocab, *, observed):
    # TOML basic strings accept these JSON escapes. Escape glob metacharacters.
    relative = lambda path: json.dumps(os.path.relpath(path, project))
    includes = [re.sub(r"[?*\[]", lambda m: "[" + m[0] + "]", p) for p in paths]
    languages = sorted({p.split("/")[1] for p in paths})
    sources = ["naming", "issue", "kep"] if observed else ["naming", "kep"]
    lines = ['store = "termline.db"', 'vocab = ' + relative(vocab),
             '[change_sources]', '"master=control plane" = ' + json.dumps(sources),
             '[[corpus]]', 'root = ' + relative(repo), 'include = ' + json.dumps(includes),
             'mentions = "changes"', 'english_plurals = true', 'source_id = "website"']
    if rev != "fixture":
        lines.append('rev = ' + json.dumps(rev))
    lines += ['[corpus.langs]', *(f'"content/{lang}/" = "{lang}"' for lang in languages),
              '[corpus.pairing]', 'source_lang = "en"', 'rule = "same-path-after-lang-prefix"']
    return "\n".join(lines) + "\n"


def method_digest(*vocabs):
    digest = hashlib.sha256(sqlite3.sqlite_version.encode())
    paths = [*sorted((ROOT / "eval").glob("*.py")),
             *(p for folder in vocabs or (VOCAB, OBSERVED) for p in sorted(folder.glob("*.csv"))),
             *sorted(p for p in (ROOT / "termline").rglob("*") if p.suffix in {".py", ".sql"})]
    for path in paths:
        digest.update(str(path.relative_to(ROOT)).encode() + b"\0" + path.read_bytes() + b"\0")
    return digest.hexdigest()


def product_vocab(vocab, project):
    """The compiler requires a preferred term for every populated concept/language pair."""
    with (vocab / "terms.csv").open(encoding="utf8", newline="") as stream:
        terms = list(csv.DictReader(stream))
    populated = {(t["concept_id"], t["lang"]) for t in terms if t["status"] == "preferred"}
    shared = {(t["concept_id"], t["text"], t["source_id"]) for t in terms
              if t["lang"] == "en" and t["status"] == "deprecated"}
    compilable = []
    for t in terms:
        if (t["concept_id"], t["lang"]) in populated:
            compilable.append(t)
        elif t["status"] != "deprecated" or (t["concept_id"], t["text"], t["source_id"]) not in shared:
            raise ValueError("Cannot represent a local form without a successor or a shared English form")
    if len(compilable) == len(terms):
        return vocab
    # The scanner already finds the shared English spelling in every document language.
    dest = project / "engine-vocab"
    dest.mkdir(exist_ok=True)
    for path in vocab.glob("*.csv"):
        if path.name != "terms.csv":
            shutil.copyfile(path, dest / path.name)
    with (dest / "terms.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, terms[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(compilable)
    return dest


@contextmanager
def snapshot(repo, rev, paths, cache, vocab=VOCAB, *, fresh=False):
    vocab = vocab.resolve()
    project = cache / vocab.name / rev
    project.mkdir(parents=True, exist_ok=True)
    store = project / "termline.db"
    observed = vocab == OBSERVED
    settings = config(project, repo, rev, paths, vocab, observed=observed)
    key = hashlib.sha256((settings + method_digest(vocab)).encode())
    if rev == "fixture":
        for path, data in blobs(repo, rev, paths).items():
            key.update(path.encode() + b"\0" + data)
    signature = project / "digest"
    with (project / "build.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not fresh and store.exists() and signature.exists() and signature.read_text() == key.hexdigest():
            yield project
            return
        compiled = product_vocab(vocab, project)
        with TemporaryDirectory(dir=project.parent) as tmp:
            stage = Path(tmp)
            settings_file = stage / "termline.toml"
            settings_file.write_text(config(stage, repo, rev, paths, compiled, observed=observed), encoding="utf8")
            cli("build", "--project", stage)
            cli("scan", "--project", stage)
            signature.unlink(missing_ok=True)
            # SQLite would replay a leftover log from the old store into the new one.
            for suffix in ("-wal", "-shm"):
                store.with_name(store.name + suffix).unlink(missing_ok=True)
            os.replace(stage / store.name, store)
            settings_file.write_text(config(project, repo, rev, paths, compiled, observed=observed), encoding="utf8")
            os.replace(settings_file, project / "termline.toml")
            signature.write_text(key.hexdigest())
        yield project


def applied_english(store, texts):
    """Read back the actual product edits, made on disposable parent-file copies."""
    with TemporaryDirectory(dir=store.parent) as tmp:
        root = Path(tmp)
        for path, body in texts.items():
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(body.encode())
        patches = api.apply(store, CHANGE, root, lang="en", write=True)["patches"]
        return patches, {path: (root / path).read_bytes().decode() for path in texts}


def predict(inputs, repo, cache, vocab=VOCAB):
    """Yield every full plan, optional ablation and blind baseline for each revision."""
    from .baselines import baseline_plans, spelling_checks

    vocab = vocab.resolve()
    name, label = next((name, label) for name, (path, label) in ANALYSES.items() if path == vocab)
    for rev, targets in grouped(inputs).items():
        paths = corpus_paths(targets)
        texts = {p: b.decode() for p, b in blobs(repo, rev, paths).items()}
        with snapshot(repo, rev, paths, cache, vocab) as project:
            store = project / "termline.db"
            plan = api.plan(store, CHANGE)
            expected_rev = "working-tree" if rev == "fixture" else rev
            if plan["rev"] != expected_rev:
                raise ValueError("Plan revision disagrees with requested snapshot")
            mentions = plan["mentions"]
            english = {p: s for p, s in texts.items() if p.startswith("content/en/")}
            patches, applied = applied_english(store, english)
            methods = {FULL: {"mentions": mentions, "patches": patches,
                              "spelling": spelling_checks(english, applied, mentions)}}
            if vocab == VOCAB and has_ablation():
                plan = json.loads(cli("plan", "--project", project, "--change", CHANGE, "--format",
                                      "json", "--without", "translation-links"))
                methods[ABLATION] = {"mentions": plan["mentions"]}
        methods.update(baseline_plans(texts, vocab))
        yield {"analysis": name, "label": label, "vocabulary": str(vocab.relative_to(ROOT)),
               "rev": rev, "present": sorted(texts), "missing": sorted(set(paths) - texts.keys()),
               "methods": methods}


def write_raw(path, batches):
    if path.suffix != ".gz":
        raise ValueError("Raw plans need a gzip output")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as out:
        for batch in batches:
            out.write((json.dumps(batch, ensure_ascii=False, sort_keys=True) + "\n").encode())


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Predict from a coordinate-only CSV manifest.")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path, help="Compressed JSON lines (.gz)")
    parser.add_argument("--vocab", type=Path, default=VOCAB, help="Declared vocabulary directory")
    args = parser.parse_args()
    if args.vocab.resolve() not in (VOCAB, OBSERVED):
        parser.error("Choose eval/k8s_history/vocab or eval/k8s_history/vocab_observed")
    if args.manifest.resolve().is_relative_to(ROOT / "data/checks"):
        parser.error("Use a projected manifest, or the guarded evaluation runner")
    if any(args.output.resolve().is_relative_to(p) for p in (ROOT / "data/checks", ROOT / "eval/results")):
        parser.error("Choose an output outside registered data and results")
    with args.manifest.open(encoding="utf8", newline="") as f:
        rows = csv.DictReader(f)
        if set(rows.fieldnames or []) != {"eval_rev", "eval_path", "eval_line", "lang"}:
            parser.error("Expected exactly eval_rev, eval_path, eval_line and lang")
        inputs = [Input(r["eval_rev"], r["eval_path"], int(r["eval_line"]), r["lang"]) for r in rows]
    if any(r.eval_rev != PIN for r in inputs):
        parser.error("Standalone predictions use the pinned current revision")
    write_raw(args.output, predict(inputs, CURRENT, CACHE / "current", args.vocab))


if __name__ == "__main__":
    main()
