"""Run the synthetic MDN fixture, or the reviewer's registered backtest."""

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "eval.mdn"

from eval.predict import ROOT, write_raw
from eval.run import projected_rows, read_raw, require_release, write_json

from .predict import CACHE, HERE, REPOS, predict, read_manifest
from .score import markdown, score

KEYS = {
    "english": ("english_renames.csv", "sha parent parent_path before_line use old_form"),
    "retained": ("english_retained.csv", "sha parent_path parent_line parent_col form eligible reason"),
    "local": ("local_fixes.csv", "eval_rev eval_path eval_line lang use en_rev fix_commit old_form new_form"),
}
KEY_DIR = Path("data/checks/mdn")
METHOD_PATHS = ("termline", "packs/mdn/termline.toml", ":(glob)eval/*.py", ":(glob)eval/mdn/*.py",
                "eval/mdn/METHOD.md", "pyproject.toml", "uv.lock")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def freeze_map(path):
    if not path.is_file():
        raise ValueError("Missing registration file eval/mdn/freeze.json")
    def unique(pairs):
        result = {}
        for name, value in pairs:
            if name in result:
                raise ValueError("Duplicate frozen key")
            result[name] = value
        return result
    entries = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)
    if not isinstance(entries, dict):
        raise ValueError("Expected a map of key files to SHA-256 digests")
    names = {name for name, _ in KEYS.values()}
    receipts = {}
    for key, value in entries.items():
        name = Path(key).name
        if (name not in names or key not in (name, (KEY_DIR / name).as_posix())
                or name in receipts or not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value)):
            raise ValueError(f"Invalid registration entry for {key}")
        receipts[name] = value
    if receipts.keys() != names:
        raise ValueError("Registration must include all three key files")
    return receipts


def load_tables(directory, receipts=None):
    raw = {name: (directory / name).read_bytes() for name, _ in KEYS.values()}
    hashes = {name: digest(data) for name, data in raw.items()}
    if receipts is not None and hashes != receipts:
        raise ValueError("Frozen SHA-256 mismatch: " + ", ".join(k for k in hashes if hashes[k] != receipts[k]))
    return {key: projected_rows(raw[name], Path(name), columns, hashes[name])
            for key, (name, columns) in KEYS.items()}, hashes


def git(*args):
    return subprocess.check_output(["git", "-C", ROOT, *args], text=True).strip()


def run(fixture=False, out=None):
    if fixture:
        base = HERE / "fixtures"
        repos, manifest, vocab = base, base / "revisions.csv", base / "vocab"
        tables, hashes = load_tables(base / "key")
        out = out or CACHE / "fixture"
        out.mkdir(parents=True, exist_ok=True)
    else:
        require_release()
        out = HERE / "results"
        if out.exists():
            raise SystemExit("MDN results already exist. Preserve the registered run.")
        receipts = freeze_map(HERE / "freeze.json")
        if git("status", "--porcelain", "--", *METHOD_PATHS, "eval/mdn/vocab", "eval/mdn/revisions.csv",
               "eval/mdn/freeze.json"):
            raise SystemExit("Commit the registered method, manifest, vocabulary and freeze before scoring.")
        repos, manifest, vocab = REPOS, HERE / "revisions.csv", HERE / "vocab"
        tables, hashes = load_tables(ROOT / KEY_DIR, receipts)
    pages = read_manifest(manifest, fixture=fixture)
    if not fixture:
        out.mkdir()  # Exclusive reservation. Preserve evidence of an interrupted attempt.
    CACHE.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc)
    clock = perf_counter()
    timings = []
    meta = dict(mode="fixture" if fixture else "registered", code_revision=git("rev-parse", "HEAD"),
                uncommitted_method=bool(git("status", "--porcelain", "--", *METHOD_PATHS)) if fixture else False,
                started=started.isoformat(), versions={"python": platform.python_version(),
                "termline": version("termline"), "relate-db": version("relate-db"), "git": git("--version")},
                keys_sha256=hashes, manifest_sha256=digest(manifest.read_bytes()),
                vocabulary_sha256={p.name: digest(p.read_bytes()) for p in sorted(vocab.glob("*.csv"))})
    write_json(out / "run.json", meta)
    with TemporaryDirectory(dir=CACHE) as tmp:
        audit = Path(tmp)
        raw = out / "predictions.jsonl.gz"
        write_raw(raw, predict(pages, repos, vocab, CACHE, fixture=fixture, timings=timings, audit=audit))
        report = score(tables, pages, read_raw(raw), audit)
    write_json(out / "scores.json", report)
    (out / "scores.md").write_text(markdown(report), encoding="utf8")
    meta.update(finished=datetime.now(timezone.utc).isoformat(), seconds=perf_counter()-clock,
                pages=timings, predictions_sha256=digest(raw.read_bytes()))
    write_json(out / "run.json", meta)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", action="store_true", help="Use only synthetic pages, keys and vocabulary")
    args = parser.parse_args()
    out = run(args.fixture)
    print(f"Wrote {(out / 'scores.md').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
