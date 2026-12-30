"""Reverse one card's CSV changes without reverting decisions on other cards."""

import csv
import io
import json
import stat
from contextlib import contextmanager
from hashlib import sha256

from .atomic import atomic_open, restore_file
from .decisions import record_edit
from .graph import connect, writer
from .project import apply_generation, build_locked, csv_text


def dump(path, data):
    with atomic_open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def read(path):
    return json.loads(path.read_bytes())


def compatible_row(table, row):
    if row is not None and table in ("proposals", "findings", "passages"):
        row.setdefault("decided_by", "")
    return row


def rows(table, text):
    reader = csv.DictReader(io.StringIO((text or "").removeprefix("\ufeff"), newline=""))
    return [compatible_row(table, row) for row in reader]


def key(table, row):
    if table == "terms":
        return row["concept_id"], row["lang"], row["text"]
    if table == "changes":
        return row["id"], row.get("lang", ""), row.get("from_term", "")
    return row["id"]


class Undo:
    def __init__(self, session_dir, change, item_id):
        self.directory = session_dir.parent / "undo"
        identity = json.dumps([change, item_id]).encode()
        self.path = self.directory / (sha256(identity).hexdigest() + ".json")

    def record(self, previous, saved=None):
        """Remember the rows that one decision changed, from each file's bytes before it and after it.

        The files hold the bytes after it, unless `saved` gives them."""
        self.directory.mkdir(mode=0o700, exist_ok=True)
        changes = {}
        for path, raw in previous.items():
            table = path.stem
            original = None if raw is None else raw.decode()
            baseline = self.directory / ("original-" + table + ".json")
            if not baseline.exists():
                dump(baseline, original)
            after = saved[path] if saved else path.read_bytes()
            old = {key(table, r): r for r in rows(table, original)}
            new = {key(table, r): r for r in rows(table, after.decode())}
            entry = {"after_digest": sha256(after).hexdigest(),
                     "rows": [[old.get(k), new.get(k)] for k in dict.fromkeys([*old, *new])
                              if old.get(k) != new.get(k)]}
            # Ordinary CSVs can be reconstructed from the row edits alone.
            if original is None or original != csv_text(table, old.values()):
                entry["original"] = original
            changes[table] = entry
        dump(self.path, changes)

    @contextmanager
    def capturing(self, project, change, generation):
        def capture(previous):
            if generation != apply_generation(project.root, change):
                raise ValueError("This review has already been applied.")
            self.record(previous)
        token = record_edit.set(capture)
        try:
            yield
        finally:
            record_edit.reset(token)

    def restore(self, project, change, generation):
        if not self.path.is_file():
            raise ValueError("No saved decision from this session to change.")
        with writer(project.store, timeout=1):
            if generation != apply_generation(project.root, change):
                raise ValueError("This review has already been applied.")
            with connect(project.store, False):
                pass
            originals = {}
            try:
                for table, entry in read(self.path).items():
                    if table not in {"proposals", "concepts", "terms", "passages", "findings", "changes"}:
                        raise ValueError("Unknown vocabulary table in undo record.")
                    path = project.vocab / (table + ".csv")
                    current = {key(table, r): r for r in project.read(table)}
                    originals[path] = (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
                    for before, after in entry["rows"]:
                        compatible_row(table, before)
                        compatible_row(table, after)
                        k = key(table, after or before)
                        if current.get(k) != after:
                            raise ValueError("A later decision affects this entry. Use Edit decision on that card first.")
                        if before is None:
                            del current[k]
                        else:
                            current[k] = before
                    baseline = read(self.directory / ("original-" + table + ".json"))
                    matches_baseline = list(current.values()) == rows(table, baseline)
                    if sha256(originals[path][0]).hexdigest() == entry["after_digest"]:
                        original = entry.get("original", baseline if matches_baseline else csv_text(table, current.values()))
                        restore_file(path, None if original is None else original.encode())
                    elif matches_baseline:
                        restore_file(path, None if baseline is None else baseline.encode())
                    else:
                        project.save(table, current.values())
                build_locked(project)
            except BaseException:
                for path, (contents, mode) in originals.items():
                    restore_file(path, contents)
                    path.chmod(mode)
                raise
            self.path.unlink()
