"""Relate schema, bulk I/O and single-file publication."""

import hashlib
import os
import stat
import time
from contextlib import closing, contextmanager, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

import relate

LABELS = ("Change", "Source", "Rule", "Concept", "Term", "Document", "Passage", "Mention", "Proposal", "PassageDecision", "Finding")
EDGES = (
    ("Change", "FROM", "Source"),
    ("Change", "RETIRES", "Term"),
    ("Change", "ADOPTS", "Term"),
    ("Rule", "FROM", "Source"),
    ("Rule", "APPLIES_TO", "Concept"),
    ("Term", "FROM", "Source"),
    ("Term", "TRANSLATES", "Term"),
    ("Term", "REPLACED_BY", "Term"),
    ("Term", "NAMES", "Concept"),
    ("Document", "FROM", "Source"),
    ("Passage", "IN", "Document"),
    ("Passage", "TRANSLATION_OF", "Passage"),
    ("Passage", "USES", "Term"),
    ("Mention", "IN", "Passage"),
    ("Mention", "REFERS_TO", "Concept"),
    ("Mention", "DECIDED_BY", "Rule"),
    ("Mention", "REVIEWED_BY", "PassageDecision"),
    ("Mention", "FOR_CHANGE", "Change"),
    ("Mention", "SUGGESTS", "Term"),
    ("Mention", "HAS_FORM", "Term"),
    ("Proposal", "SIMILAR_TO", "Concept"),
    ("Proposal", "BECAME", "Term"),
)
CORPUS = {"Document", "Passage", "Mention"}


def uid(prefix, *parts):
    digest = hashlib.sha256("\0".join(map(str, parts)).encode()).hexdigest()[:20]
    return prefix + "-" + digest


@contextmanager
def writer(store, *, timeout=None):
    # A directory lock also survives atomic replacement of the store itself.
    import fcntl

    if isinstance(store, relate.Connection):
        # The HTTP service already owns the publication lock and connection.
        yield
        return
    parent = Path(store).resolve().parent
    parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(parent, os.O_RDONLY)
    try:
        if timeout is None:
            fcntl.flock(fd, fcntl.LOCK_EX)
        else:
            deadline = time.monotonic() + timeout
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    wait_for_store(store, deadline)
        yield
    finally:
        os.close(fd)


def wait_for_store(store, deadline):
    if time.monotonic() >= deadline:
        raise ValueError(
            f"Store is busy: {store}. Close the writer or connect to its termline MCP HTTP server."
        )
    time.sleep(0.05)


# A store admits many readers or one writer. Readers that open and close the
# store in quick succession (agent hooks, MCP calls) could otherwise keep a
# person's approval waiting until it gives up, so a waiting writer leaves a
# marker and readers step aside until it has opened the store.
WRITE_WAIT = 5
INTENT_SECONDS = 10


def _intent_prefix(store):
    return "." + Path(store).name + ".writer-"


@contextmanager
def write_intent(store):
    marker = Path(store).with_name(_intent_prefix(store) + os.urandom(8).hex())
    marker.touch()
    try:
        yield
    finally:
        marker.unlink(missing_ok=True)


def writer_waiting(store):
    prefix, now = _intent_prefix(store), time.time()
    try:
        with os.scandir(Path(store).parent) as entries:
            # A marker older than any writer's wait was left by a stopped process.
            return any(e.name.startswith(prefix) and now - e.stat().st_mtime < INTENT_SECONDS for e in entries)
    except OSError:
        return False


def connect(store, read_only=True):
    if isinstance(store, relate.Connection):
        return nullcontext(store)
    if not Path(store).is_file():
        raise ValueError(f"Store does not exist: {store}. Run termline build first.")
    if not read_only:
        with write_intent(store):
            return _open(store, False, time.monotonic() + WRITE_WAIT)
    deadline = time.monotonic() + 1
    while writer_waiting(store) and time.monotonic() < deadline:
        time.sleep(0.02)
    return _open(store, True, deadline)


def _open(store, read_only, deadline):
    while True:
        try:
            return closing(relate.connect(str(store), read_only=read_only))
        except relate.OperationalError as exc:
            if "storage locked" not in str(exc).lower():
                raise
            wait_for_store(store, deadline)


@contextmanager
def transaction(store):
    with writer(store, timeout=1), connect(store, False) as db:
        db.autocommit = False
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.autocommit = True


class Graph:
    def __init__(self):
        self.nodes = {label: {} for label in LABELS}
        self.edges = {edge: {} for edge in EDGES}

    def node(self, label, id, **props):
        self.nodes[label][id] = {"id": id, **props}
        return id

    def edge(self, source, rel, target, a, b, **props):
        self.edges[source, rel, target][a, b] = props

    @classmethod
    def read(cls, db, labels):
        graph = cls()
        for label in labels:
            for row in db.execute(f"MATCH (n:{label}) RETURN properties(n) AS p"):
                graph.node(label, **row["p"])
        for a, rel, b in EDGES:
            if a in labels and b in labels:
                for row in db.execute(
                    f"MATCH (a:{a})-[e:{rel}]->(b:{b}) RETURN a.id AS a, b.id AS b, properties(e) AS p"
                ):
                    graph.edge(a, rel, b, row["a"], row["b"], **row["p"])
        return graph

    def write(self, db):
        def batches(query, rows):
            for start in range(0, len(rows), 500):
                db.execute(query, {"rows": rows[start : start + 500]})

        for label, records in self.nodes.items():
            db.execute(
                f"CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE"
            )
            fields = {
                "Passage": ("kind", "text"),
                "Term": ("lang", "text"),
                "Document": ("lang", "path"),
            }.get(label, ("id",))
            rows = sorted(records.values(), key=lambda r: tuple(r[f] for f in fields))
            batches(f"UNWIND $rows AS r CREATE (n:{label}) SET n += r", rows)
        for (source, rel, target), links in self.edges.items():
            rows = [{"a": a, "b": b, "p": links[a, b]} for a, b in sorted(links)]
            batches(
                f"UNWIND $rows AS r MATCH (a:{source} {{id:r.a}}), "
                f"(b:{target} {{id:r.b}}) CREATE (a)-[e:{rel}]->(b) SET e += r.p",
                rows,
            )
        db.execute("CREATE VECTOR INDEX concept_vector FOR (c:Concept) ON (c.vector)")

    def publish(self, store, after_write=None):
        store = Path(store)
        with TemporaryDirectory(dir=store.parent) as scratch:
            target = Path(scratch) / "graph.rl"
            target.touch(mode=0o666)
            with closing(relate.connect(str(target))) as db:
                self.write(db)
                if after_write:
                    after_write(db)
            if store.exists():
                target.chmod(stat.S_IMODE(store.stat().st_mode))
            os.replace(target, store)
