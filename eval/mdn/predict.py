"""Predict whole pages from a manifest containing only revision and path coordinates."""

import argparse
import csv
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from time import perf_counter

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "eval.mdn"

from eval.predict import ABLATION, FULL, ROOT, product_vocab, write_raw
from termline import api
from termline.pairing import moved_source, parse_redirects, redirect_files
from termline.project import Project, build

from . import CHANGE
from .baselines import baseline_plans, spelling_checks

HERE = ROOT / "eval/mdn"
PACK = ROOT / "packs/mdn"
REPOS = ROOT / "data/raw/mdn"
CACHE = ROOT / ".cache/mdn"
SHA = re.compile("[0-9a-f]{40}")
FIELDS = ("kind", "lang", "rev", "en_rev", "path")


@dataclass(frozen=True, order=True)
class Page:
    kind: str
    lang: str
    rev: str
    en_rev: str
    path: str

    @property
    def english_path(self):
        return "files/en-us/" + self.path.split("/", 2)[2]


def read_manifest(path, *, fixture=False):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        if sorted(rows.fieldnames or []) != sorted(FIELDS):
            raise ValueError("Expected only kind, lang, rev, en_rev and path in the manifest")
        pages = set()
        for row in rows:
            if None in row or None in row.values():
                raise ValueError("Incomplete or extra manifest fields")
            kind, lang, rev, en_rev, path = (row[k] for k in FIELDS)
            lang = lang.lower()
            if kind == "english" and lang in ("en", "en-us") and en_rev in ("", rev):
                lang, en_rev, locale = "en", rev, "en-us"
            elif kind == "translation" and lang not in ("en", "en-us"):
                locale = lang
            else:
                raise ValueError("Inconsistent page kind, language or English revision")
            parts = PurePosixPath(path).parts
            if (len(parts) < 4 or parts[:2] != ("files", locale) or parts[-1] != "index.md"
                    or not re.fullmatch("[a-z]+(?:-[a-z0-9]+)*", locale)
                    or path != "/".join(parts) or any(p.startswith(".") for p in parts)
                    or any(ord(c) < 32 or c == "\\" for c in path)):
                raise ValueError(f"Invalid MDN page path {path!r}")
            for value in (rev, en_rev):
                if not SHA.fullmatch(value) and not (fixture and value in {"before", "source"}):
                    raise ValueError("Expected a full Git revision")
            pages.add(Page(kind, lang, rev, en_rev, path))
    if not pages:
        raise ValueError("Empty revision manifest")
    return sorted(pages)


def local_git(repo):
    return ["git", "--no-lazy-fetch", "--literal-pathspecs", "-C", repo]


def blob_id(repo, rev, path):
    entry = subprocess.check_output([*local_git(repo), "ls-tree", "-z", rev, "--", path])
    if not entry:
        return None
    header, name = entry.removesuffix(b"\0").split(b"\t", 1)
    mode, kind, oid = header.split()
    if name.decode() != path or kind != b"blob" or mode not in (b"100644", b"100755"):
        raise ValueError(f"Expected a regular file at {path}")
    return oid


def page_bytes(repo, rev, path, *, fixture=False):
    if fixture:
        file = repo / rev / path
        return file.read_bytes() if file.is_file() else None
    oid = blob_id(repo, rev, path)
    return subprocess.check_output([*local_git(repo), "cat-file", "blob", oid]) if oid else None


def corpus_for(page, config):
    config.update(root="documents", include=["files/*/**/index.md"], langs={"files/en-us/": "en"})
    if page.kind == "translation":
        config["langs"][f"files/{page.lang}/"] = page.lang
    return config


def source_for(page, config, exists, read_redirect):
    """Resolve with revision-scoped callbacks, shared by staging and object listing."""
    tables = {}
    if page.kind == "translation" and not exists(page.english_path):
        texts = []
        for path, locale in redirect_files(config).items():
            repo, rev = ("content", page.en_rev) if locale == "en-us" else ("translated-content", page.rev)
            data = read_redirect(repo, rev, path)
            if data is not None:
                tables[path] = data
                texts.append((locale, data.decode("utf8")))
        suffix = moved_source(page.path.split("/", 2)[2], page.lang, "en-us", parse_redirects(texts),
                              lambda suffix: exists("files/en-us/" + suffix))
        if suffix:
            return "files/en-us/" + suffix, tables
    return page.english_path, tables


def list_objects(pages, repos, *, fixture=False):
    """List page/tree probes even when the commit trees or redirect blobs still need fetching."""
    requested = set()
    incomplete = set()
    pack = Project(PACK)

    def probe(repo, rev, path):
        coordinate = (repo, rev, path)
        try:
            if fixture:
                found = (repos / repo / rev / path).is_file()
            else:
                found = blob_id(repos / repo, rev, path) is not None
        except subprocess.CalledProcessError:
            incomplete.add((repo, rev))
            requested.add(coordinate)
            return False
        if found:
            requested.add(coordinate)
        return found

    def read_redirect(repo, rev, path):
        if probe(repo, rev, path):
            try:
                return page_bytes(repos / repo, rev, path, fixture=fixture)
            except subprocess.CalledProcessError:
                incomplete.add((repo, rev))
        return None

    for page in pages:
        probe("translated-content", page.rev, page.path)
        config = corpus_for(page, pack.config["corpus"][0])
        source_for(page, config, lambda path: probe("content", page.en_rev, path), read_redirect)
    return sorted(requested), sorted(incomplete)


def print_objects(manifest, repos, *, fixture=False):
    pages = [p for p in read_manifest(manifest, fixture=fixture) if p.kind == "translation"]
    objects, missing = list_objects(pages, repos, fixture=fixture)
    for repo, rev, path in objects:
        print(f"{repo}\t{rev}:{path}")
    if missing:
        raise SystemExit("Fetch the listed commit trees and redirect blobs, then repeat the listing.")


def put(root, path, data):
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(data)
    return file


def predict(pages, repos, vocab, cache, *, fixture=False, timings=None, audit=None, analysis=None,
            follow_moves=False, discover=False, prepare_vocab=None):
    """Emit one Kubernetes-format batch per target. Source pages supply evidence only."""
    if analysis is None:
        analysis = "fixture" if fixture else "development" if vocab == HERE / "fixtures/vocab" else "registered"
    cache.mkdir(parents=True, exist_ok=True)
    for index, page in enumerate(pages):
        started = perf_counter()
        with TemporaryDirectory(dir=cache) as tmp:
            stage = Path(tmp)
            project = Project(PACK, store=stage / "termline.rl")
            project.root = stage
            project.vocab = product_vocab(vocab, stage)
            if prepare_vocab:
                prepare_vocab(project, page, stage)
            corpus = corpus_for(page, project.config["corpus"][0])
            documents = stage / "documents"
            documents.mkdir()
            english = page.english_path
            if follow_moves:
                # An absent path is normal. An unavailable promised object is an error.
                def exists(path):
                    if fixture:
                        return (repos / "content" / page.en_rev / path).is_file()
                    return blob_id(repos / "content", page.en_rev, path) is not None
                def read_redirect(repo, rev, path):
                    return page_bytes(repos / repo, rev, path, fixture=fixture)

                english, tables = source_for(page, corpus, exists, read_redirect)
                for path, data in tables.items():
                    put(documents, path, data)
            sources = [(english, "content", page.en_rev)]
            if page.kind == "translation":
                sources.append((page.path, "translated-content", page.rev))
            present = []
            missing = []
            target = None
            for path, repo, rev in sources:
                data = page_bytes(repos / repo, rev, path, fixture=fixture)
                if data is not None:
                    put(documents, path, data)
                    present.append(path)
                    if path == page.path:
                        target = data.decode("utf-8")
                else:
                    missing.append(path)
            read = perf_counter()
            build(project, scan_corpus=True)
            built = perf_counter()
            def target_plan(links):
                plan = api.plan(project.store, CHANGE, translation_links=links)
                return [m for m in plan["mentions"] if m["path"] == page.path]

            mentions = target_plan(True)
            ablated = target_plan(False)
            planned = perf_counter()
            methods = {FULL: {"mentions": mentions, "patches": [], "spelling": []},
                       ABLATION: {"mentions": ablated}}
            applied = {}
            if page.kind == "english" and target is not None:
                readback = stage / "applied"
                dest = put(readback, page.path, target.encode())
                methods[FULL]["patches"] = api.apply(project.store, CHANGE, readback,
                                                     lang="en", write=True)["patches"]
                applied[FULL] = dest.read_bytes().decode()
                methods[FULL]["spelling"] = spelling_checks(page.path, target, applied[FULL], mentions, vocab)
            baselines, baseline_texts = baseline_plans(page, target, vocab)
            methods.update(baselines)
            applied.update(baseline_texts)
            if audit is not None and target is not None:
                # Independent readbacks for the scorer to verify *any* retained substring.
                # There are no key coordinates in this process.
                directory = audit / str(index)
                put(directory, "original", target.encode())
                for method, body in applied.items():
                    put(directory, method, body.encode())
            evidence = {}
            if follow_moves:
                evidence.update(path=page.path, en_rev=page.en_rev, english_path=english)
            finder_time = {}
            if discover:
                start = perf_counter()
                evidence["finder"] = api.gaps(project.store, CHANGE, page.lang, suggest=True)
                finder_time["finder_seconds"] = perf_counter() - start
            if timings is not None:
                timings.append(dict(kind=page.kind, rev=page.rev, en_rev=page.en_rev, path=page.path,
                                    read_seconds=read-started, build_seconds=built-read,
                                    plan_seconds=planned-built, seconds=perf_counter()-started, **finder_time))
            yield dict(analysis=analysis, **evidence,
                       label="MDN Web Docs", vocabulary=str(vocab.relative_to(ROOT)), rev=page.rev,
                       present=sorted(present), missing=sorted(missing), methods=methods)


def main():
    parser = argparse.ArgumentParser(description="Run a development manifest at the current MDN revisions.")
    parser.add_argument("manifest", type=Path, nargs="?")
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--list-objects", action="store_true", help="List the inputs to MDN Amendment 4.")
    parser.add_argument("--vocab", type=Path, default=HERE / "fixtures/vocab")
    args = parser.parse_args()
    if args.list_objects:
        if args.manifest or args.output:
            parser.error("--list-objects uses the registered translation manifest")
        print_objects(HERE / "revisions.csv", REPOS)
        return
    if not args.manifest or not args.output:
        parser.error("Development predictions require a manifest and output path.")
    vocab = args.vocab.resolve()
    if (not args.manifest.resolve().is_relative_to(HERE / "fixtures")
            or vocab != HERE / "fixtures/vocab"):
        parser.error("Development uses a manifest and vocabulary from eval/mdn/fixtures")
    if not args.output.resolve().is_relative_to(ROOT / ".cache"):
        parser.error("Write development predictions under .cache")
    pages = read_manifest(args.manifest)
    heads = {name: subprocess.check_output(["git", "-C", REPOS / name, "rev-parse", "HEAD"],
                                           text=True).strip() for name in ("content", "translated-content")}
    for page in pages:
        expected = heads["content" if page.kind == "english" else "translated-content"]
        if page.rev != expected or page.en_rev != heads["content"]:
            parser.error("Development reads the current revision of each repository")
    timings = []
    write_raw(args.output, predict(pages, REPOS, vocab, CACHE, timings=timings, follow_moves=True))
    print(json.dumps(timings, indent=2))


if __name__ == "__main__":
    main()
