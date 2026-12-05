"""Publish reviewed CSV rows under the store's writer lock alongside a graph transaction."""

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import relate

from .graph import connect, writer
from .atomic import restore_file

active_project = ContextVar("termline_project", default=None)
record_edit = ContextVar("termline_record_edit", default=None)


@contextmanager
def using_project(project):
    token = active_project.set(project)
    try:
        yield
    finally:
        active_project.reset(token)


def project_for(store):
    from .project import Project
    project = active_project.get()
    if project and project.owns_store and (isinstance(store, relate.Connection) or project.store.resolve() == Path(store).resolve()):
        return project
    if not isinstance(store, relate.Connection):
        path = Path(store).resolve()
        cwd = Path.cwd()
        for root in dict.fromkeys((*path.parents, cwd, *cwd.parents)):
            if (root / "termline.toml").is_file():
                project = Project(root)
                if project.store.resolve() == path:
                    return project
    return None


@contextmanager
def edit(store):
    project = project_for(store)
    # A connection handed in by the HTTP service or a batch already excludes other writers.
    with writer(store, timeout=1), connect(store, False) as db:
        previous = {}
        def save(name, rows):
            file = project.vocab / (name + ".csv")
            if file not in previous:
                previous[file] = file.read_bytes() if file.exists() else None
            project.save(name, rows)
        db.autocommit = False
        try:
            from .proposals import migrate_legacy
            if project is not None:
                migrate_legacy(project, db, save)
            yield project, db, save
            if record_edit.get() and previous:
                record_edit.get()(previous)
            db.commit()
        except BaseException:
            db.rollback()
            for file, original in previous.items():
                restore_file(file, original)
            raise
        finally:
            db.autocommit = True


@contextmanager
def vocabulary_edit(project, *, scan_corpus=False):
    """Publish related CSV edits and a rebuilt graph under a single writer lock."""
    from .project import build_locked, include_reviewed_spellings
    with writer(project.store, timeout=1):
        if project.store.exists():
            with connect(project.store, False):
                pass
        previous = {}
        new_changes = {}
        def save(name, rows):
            if name == "changes":
                known = {c["id"] for c in project.read("changes")}
                for c in rows:
                    if c["id"] not in known:
                        new_changes.setdefault(c["from_concept"], set()).add(c["id"])
            path = project.vocab / (name + ".csv")
            if path not in previous:
                previous[path] = path.read_bytes() if path.exists() else None
            project.save(name, rows)
        try:
            yield save
            include_reviewed_spellings(project, new_changes, save)
            if previous:
                if record_edit.get():
                    record_edit.get()(previous)
                build_locked(project, scan_corpus=scan_corpus)
        except BaseException:
            for path, contents in previous.items():
                restore_file(path, contents)
            raise
