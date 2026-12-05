"""Check the shipped Kubernetes plan and a fresh copy of the example handbook."""

import shutil
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from termline import query
from termline.graph import connect
from termline.project import Project, build


ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"en": "English", "ja": "Japanese", "ko": "Korean"}
ACTIONS = ("rename", "keep", "review", "unrelated")
KUBERNETES = {"en": (57, 2010, 125, 37), "ko": (10, 322, 7, 4)}
HANDBOOK = {"en": (1, 2, 1, 0), "ja": (1, 2, 0, 0), "ko": (1, 1, 1, 0)}


@contextmanager
def step(name):
    start = perf_counter()
    print(name)
    try:
        yield
    finally:
        print(f"  Time: {perf_counter() - start:.3f} s")


def check_counts(db, change, expected, *, linked=True):
    counts = query.plan(db, change, translation_links=linked)["counts"]
    actual = {lang: tuple(row[a] for a in ACTIONS) for lang, row in counts.items()}
    print("  Language | Rename | Keep | Review | Different meaning")
    for lang, values in actual.items():
        print("  " + " | ".join([LANGUAGES.get(lang, lang), *map(str, values)]))
    print("  Total | " + " | ".join(str(sum(column)) for column in zip(*actual.values())))
    if actual != expected:
        raise ValueError(f"Expected {expected}, got {actual}.")


def show_path(db, mention_id, change_id, expected_term):
    graph = query.evidence(db, mention_id)
    nodes = {(n["label"], n["id"]): n for n in graph["nodes"]}

    def links(node, rel):
        return [e for e in graph["edges"] if e["from"] == [node["label"], node["id"]] and e["rel"] == rel]

    def target(edge):
        return nodes[tuple(edge["to"])]

    mention = nodes["Mention", mention_id]
    passage = target(links(mention, "IN")[0])
    decision = links(mention, "DECIDED_BY")[0]
    source = nodes["Passage", decision["source_passage"]]
    adopted = {tuple(e["to"]) for e in links(nodes["Change", change_id], "ADOPTS")}
    used = {tuple(e["to"]) for e in links(source, "USES")}
    if (passage["lang"] != "ko" or source["lang"] != "en"
            or not any(target(e) == source for e in links(passage, "TRANSLATION_OF"))
            or expected_term not in {nodes[key]["text"] for key in adopted & used}
            or target(decision)["action"] != "rename" or decision["local_action"] != "review"):
        raise ValueError("The recorded source no longer supports the expected rename.")
    for title, p in (("Korean passage", passage), ("English source", source)):
        doc = target(links(p, "IN")[0])
        print(f"  {title} → {doc['path']}:{p['line']}")
    replacement = target(links(mention, "SUGGESTS")[0])["text"]
    print(f"  Source uses “{expected_term}” → rename “{mention['surface']}” to “{replacement}”.")
    print("  Without this translation link → needs a person.")


def check():
    change = "master=control plane"
    with connect(ROOT / "stores/k8s-current.rl", read_only=True) as db:
        with step("Kubernetes with translation links"):
            check_counts(db, change, KUBERNETES)
        with step("Kubernetes with translation links withheld"):
            check_counts(db, change, {**KUBERNETES, "ko": (9, 322, 8, 4)}, linked=False)
        with step("Kubernetes evidence"):
            show_path(db, "m-6d2369ba901337a3118c", change, "control plane")
    cache = ROOT / ".cache"
    cache.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=cache) as temp:
        project_root = Path(temp)
        with step("Build a temporary Quickstart handbook"):
            source = ROOT / "examples/quickstart"
            shutil.copy(source / "termline.toml", project_root)
            for folder in ("docs", "vocab"):
                shutil.copytree(source / folder, project_root / folder, ignore=shutil.ignore_patterns(".env", ".env.*"))
            project = Project(project_root)
            build(project, scan_corpus=True)
        with connect(project.store) as db:
            change = "name-the-batch"
            with step("Quickstart with translation links"):
                check_counts(db, change, HANDBOOK)
            with step("Quickstart with translation links withheld"):
                check_counts(db, change, {**HANDBOOK, "ja": (0, 2, 1, 0), "ko": (0, 1, 2, 0)}, linked=False)
            with step("Quickstart evidence"):
                show_path(db, "m-df3a3c59c732cb4acbc1", change, "evaluation batch")


if __name__ == "__main__":
    start = perf_counter()
    try:
        check()
    except Exception as exc:
        print(f"FAIL ({perf_counter() - start:.3f} s): {exc}")
        raise SystemExit(1)
    print(f"Total time: {perf_counter() - start:.3f} s")
    print("PASS")
