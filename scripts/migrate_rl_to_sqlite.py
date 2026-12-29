"""Move Relate stores into SQLite from lossless JSON dumps, and check the result.

    python scripts/migrate_rl_to_sqlite.py --from-json team.rl.json --out team.db
    python scripts/migrate_rl_to_sqlite.py --all-from-dir dumps/ --repo-root .
    python scripts/migrate_rl_to_sqlite.py --verify team.rl.json --store team.db

A dump records every node and edge of one store:

    {"source": "stores/k8s-current.rl",
     "nodes": {"Term": [{"id": "...", ...}]},
     "edges": {"NAMES": [{"src_label": "Term", "src": "...", "dst_label": "Concept", "dst": "...", "props": {}}]}}

Each migration reads its store back and compares it with the dump. Any difference exits with status 1.
"""

import argparse
import json
import math
import sys
from numbers import Real
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from termline.graph import EDGES, LABELS, Graph, connect, writer

# A store may keep vectors as 32-bit floats. Every other value has to match exactly.
VECTOR_TOLERANCE = 1e-6
SHOWN = 20


def load(path):
    """Return a dump's source path and graph. Reject anything a Graph would silently merge or drop."""
    dump = json.loads(Path(path).read_text(encoding="utf-8"))
    graph = Graph()
    for label, rows in dump["nodes"].items():
        if label not in LABELS:
            raise ValueError(f"{path}: unknown node label {label}")
        for row in rows:
            if row["id"] in graph.nodes[label]:
                raise ValueError(f"{path}: duplicate {label} {row['id']}")
            graph.node(label, **row)
    for rel, rows in dump["edges"].items():
        for row in rows:
            kind = row["src_label"], rel, row["dst_label"]
            ends = row["src"], row["dst"]
            if kind not in EDGES:
                raise ValueError(f"{path}: unknown edge {describe(kind)}")
            if ends in graph.edges[kind]:
                raise ValueError(f"{path}: duplicate edge {describe(kind, ends)}")
            if ends[0] not in graph.nodes[kind[0]] or ends[1] not in graph.nodes[kind[2]]:
                raise ValueError(f"{path}: edge without its node {describe(kind, ends)}")
            graph.edge(*kind, *ends, **row["props"])
    return dump["source"], graph


def describe(kind, ends=("", "")):
    source, rel, target = kind
    return f"({source} {ends[0]})-[{rel}]->({target} {ends[1]})".replace(" )", ")")


def same(expected, actual, *, vector=False):
    if vector:
        return (isinstance(expected, list) and not isinstance(actual, (str, bytes)) and hasattr(actual, "__len__")
                and len(expected) == len(actual)
                and all(isinstance(b, Real) and math.isclose(a, b, rel_tol=0, abs_tol=VECTOR_TOLERANCE)
                        for a, b in zip(expected, actual)))
    # Python treats True as 1, but the exported JSON does not.
    return isinstance(expected, bool) == isinstance(actual, bool) and expected == actual


def compare_props(where, expected, actual):
    # A SQL column returns NULL where the dump has no such property.
    for key in sorted(expected.keys() | actual.keys()):
        a, b = expected.get(key), actual.get(key)
        if not same(a, b, vector=key == "vector" and a is not None):
            yield f"{where} {key}: expected {brief(a)}, got {brief(b)}"


def brief(value):
    text = repr(value)
    return text if len(text) <= 120 else text[:117] + "..."


def compare_records(kind, name, expected, actual):
    if len(expected) != len(actual):
        yield f"{kind}: expected {len(expected)}, got {len(actual)}"
    for key in sorted(expected.keys() - actual.keys()):
        yield f"{name(key)}: missing from the store"
    for key in sorted(actual.keys() - expected.keys()):
        yield f"{name(key)}: not in the dump"
    for key in sorted(expected.keys() & actual.keys()):
        yield from compare_props(name(key), expected[key], actual[key])


def differences(expected, actual):
    for label in LABELS:
        yield from compare_records(f"{label} nodes", lambda id: f"{label} {id}",
                                   expected.nodes[label], actual.nodes[label])
    for kind in EDGES:
        yield from compare_records(f"{describe(kind)} edges", lambda ends: describe(kind, ends),
                                   expected.edges[kind], actual.edges[kind])


def size(graph):
    return (f"{sum(map(len, graph.nodes.values())):,} nodes, "
            f"{sum(map(len, graph.edges.values())):,} edges")


def verify(graph, store):
    with connect(store, read_only=True) as db:
        found = list(differences(graph, Graph.read(db, LABELS)))
    if not found:
        print(f"{store}: matches the dump ({size(graph)})")
        return True
    print(f"{store}: {len(found):,} differences from the dump", file=sys.stderr)
    for line in found[:SHOWN]:
        print(f"  {line}", file=sys.stderr)
    if len(found) > SHOWN:
        print(f"  ... and {len(found) - SHOWN:,} more", file=sys.stderr)
    return False


def target_for(source, root):
    root = Path(root).resolve()
    target = (root / source).resolve()
    if target.suffix != ".rl" or not target.is_relative_to(root):
        raise ValueError(f"Expected a .rl path inside the repository, got {source}")
    return target.with_suffix(".db")


def migrate(jobs, *, force=False, dry_run=False):
    """Load every dump and check every target before writing the first store."""
    if dry_run:
        for graph, store in jobs:
            print(f"{store or 'dump'}: would write {size(graph)}")
        return True
    if not force and (existing := [str(store) for _, store in jobs if store.exists()]):
        raise ValueError(f"Already exists: {', '.join(existing)}. Use --force to replace it.")
    results = []
    for graph, store in jobs:
        store.parent.mkdir(parents=True, exist_ok=True)
        with writer(store, timeout=1):
            graph.publish(store)
        results.append(verify(graph, store))
    return all(results)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--from-json", type=Path, metavar="DUMP", help="migrate one dump to --out")
    mode.add_argument("--all-from-dir", type=Path, metavar="DIR",
                      help="migrate every *.json dump to its source path under --repo-root, with .rl changed to .db")
    mode.add_argument("--verify", type=Path, metavar="DUMP", help="compare --store with a dump")
    parser.add_argument("--out", type=Path, metavar="DB", help="store to write with --from-json")
    parser.add_argument("--repo-root", type=Path, metavar="DIR", help="repository to write into with --all-from-dir")
    parser.add_argument("--store", type=Path, metavar="DB", help="store to read with --verify")
    parser.add_argument("--dry-run", action="store_true", help="check the dumps without writing a store")
    parser.add_argument("--force", action="store_true", help="replace a store that already exists")
    args = parser.parse_args(argv)

    if args.verify:
        if not args.store:
            parser.error("--verify needs --store")
        if args.out or args.repo_root or args.dry_run or args.force:
            parser.error("--verify only takes --store")
        _, graph = load(args.verify)
        return verify(graph, args.store)
    if args.store:
        parser.error("--store only applies to --verify")
    if args.from_json:
        if args.repo_root:
            parser.error("--repo-root only applies to --all-from-dir")
        if not args.out and not args.dry_run:
            parser.error("--from-json needs --out")
        _, graph = load(args.from_json)
        return migrate([(graph, args.out)], force=args.force, dry_run=args.dry_run)
    if args.out:
        parser.error("--out only applies to --from-json")
    if not args.repo_root:
        parser.error("--all-from-dir needs --repo-root")
    dumps = sorted(args.all_from_dir.glob("*.json"))
    if not dumps:
        raise ValueError(f"No JSON dumps in {args.all_from_dir}")
    jobs = []
    for path in dumps:
        source, graph = load(path)
        jobs.append((graph, target_for(source, args.repo_root)))
    if len({store for _, store in jobs}) != len(jobs):
        raise ValueError("Two dumps name the same source store")
    return migrate(jobs, force=args.force, dry_run=args.dry_run)


if __name__ == "__main__":
    try:
        sys.exit(0 if main() else 1)
    except (ValueError, KeyError, OSError) as error:
        sys.exit(f"{type(error).__name__}: {error}" if isinstance(error, KeyError) else str(error))
