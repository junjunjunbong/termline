"""SQLite schema, bulk I/O and single-file publication."""

import hashlib
import json
import os
import sqlite3
import stat
import struct
import time
from contextlib import closing, contextmanager, nullcontext
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

SCHEMA_VERSION = 1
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

TABLES = {
    "Change": "changes", "Source": "sources", "Rule": "rules", "Concept": "concepts", "Term": "terms",
    "Document": "documents", "Passage": "passages", "Mention": "mentions", "Proposal": "proposals",
    "PassageDecision": "passage_decisions", "Finding": "findings",
}
# An edge that each node has at most once is a column of its own table.
REFERENCES = {
    ("Rule", "FROM", "Source"): "source_id",
    ("Rule", "APPLIES_TO", "Concept"): "concept_id",
    ("Term", "FROM", "Source"): "source_id",
    ("Term", "NAMES", "Concept"): "concept_id",
    ("Document", "FROM", "Source"): "source_id",
    ("Passage", "IN", "Document"): "document_id",
    ("Mention", "IN", "Passage"): "passage_id",
    ("Mention", "REFERS_TO", "Concept"): "concept_id",
    ("Mention", "DECIDED_BY", "Rule"): "rule_id",
    ("Mention", "SUGGESTS", "Term"): "suggested_term_id",
    ("Mention", "HAS_FORM", "Term"): "form_term_id",
    ("Proposal", "BECAME", "Term"): "became_term_id",
}
# The others have their own table, with these columns for the two ends.
LINKS = {
    ("Change", "FROM", "Source"): ("change_sources", "change_id", "source_id"),
    ("Change", "RETIRES", "Term"): ("change_retires", "change_id", "term_id"),
    ("Change", "ADOPTS", "Term"): ("change_adopts", "change_id", "term_id"),
    ("Term", "TRANSLATES", "Term"): ("term_translates", "src_term_id", "dst_term_id"),
    ("Term", "REPLACED_BY", "Term"): ("term_replaced_by", "old_term_id", "new_term_id"),
    ("Passage", "TRANSLATION_OF", "Passage"): ("translation_links", "passage_id", "source_passage_id"),
    ("Passage", "USES", "Term"): ("passage_uses", "passage_id", "term_id"),
    ("Mention", "FOR_CHANGE", "Change"): ("mention_changes", "mention_id", "change_id"),
    ("Mention", "REVIEWED_BY", "PassageDecision"): ("mention_reviews", "mention_id", "decision_id"),
    ("Proposal", "SIMILAR_TO", "Concept"): ("proposal_similar", "proposal_id", "concept_id"),
}
# Edge properties and the columns that hold them.
EDGE_PROPERTIES = {
    "RETIRES": {"replacement": "replacement"},
    "FOR_CHANGE": {"replacement": "replacement"},
    "USES": {"history_rule": "history_rule"},
    "SIMILAR_TO": {"method": "method", "score": "score"},
    "TRANSLATION_OF": {"basis": "basis", "check": "check_detail", "consistent": "consistent", "method": "method"},
    "DECIDED_BY": {name: "decision_" + name for name in (
        "local_action", "local_concept", "local_replacement", "local_rule", "source_passage", "translated_passage")},
}
# Terms and rules also carry their references as properties, because the CSV files do.
HIDDEN = {
    label: {column for (source, *_), column in REFERENCES.items() if source == label}
    | (set(EDGE_PROPERTIES["DECIDED_BY"].values()) if label == "Mention" else set())
    for label in ("Document", "Passage", "Mention", "Proposal")
}
RENAMED = {"order": "sort_order"}
VECTOR = struct.Struct("<256f")


def pack_vector(vector):
    return VECTOR.pack(*vector) if vector else None


def unpack_vector(blob):
    return list(VECTOR.unpack(blob)) if blob else None


ENCODE = {"vector": pack_vector, "history_candidates": lambda ids: json.dumps(ids, ensure_ascii=False)}
DECODE = {"vector": unpack_vector, "history_candidates": json.loads,
          **dict.fromkeys(("translation_links", "english_plurals", "paired", "consistent"), bool)}


def encoded(name, value):
    return ENCODE[name](value) if value is not None and name in ENCODE else value


def decoded_properties(columns, row):
    """Present values keep their type, including "". An absent property is NULL in its column."""
    return {name: DECODE[name](row[column]) if name in DECODE else row[column]
            for name, column in columns if row[column] is not None}


def properties(label, row):
    """The properties of a node from a row holding all columns of its table."""
    names = {column: name for name, column in RENAMED.items()}
    return decoded_properties(sorted((names.get(column, column), column) for column in row.keys()
                                     if column not in HIDDEN.get(label, ())), row)


def nodes(db, label, where="", params=()):
    """Read nodes as property dictionaries. `where` holds the rest of the SQL statement."""
    for row in db.execute(f"SELECT * FROM {TABLES[label]} {where}", params):
        yield properties(label, row)


def edge_tables(edge):
    """The two end columns of an edge, and the FROM clause that holds it."""
    source, rel, target = edge
    if edge in REFERENCES:
        # An empty reference, or one to a missing node, is no edge.
        return "n.id", "t.id", f"{TABLES[source]} n JOIN {TABLES[target]} t ON t.id = n.{REFERENCES[edge]}"
    table, a, b = LINKS[edge]
    return "n." + a, "n." + b, f"{table} n"


def edges(db, edge, source_id=None):
    """Yield (source id, target id, properties) for one kind of edge, or for one of its source nodes."""
    a, b, tables = edge_tables(edge)
    columns = EDGE_PROPERTIES.get(edge[1], {})
    selected = "".join(f", n.{column}" for column in columns.values())
    where, params = (f" WHERE {a} = ?", (source_id,)) if source_id is not None else ("", ())
    for row in db.execute(f"SELECT {a} AS a, {b} AS b{selected} FROM {tables}{where}", params):
        yield row["a"], row["b"], decoded_properties(columns.items(), row)


def save_nodes(db, label, records):
    """Insert complete nodes. For an id that exists, update the given properties.

    The table's columns are the whole record: other properties, such as extra CSV columns, stay in their CSV file."""
    table = TABLES[label]
    names = {column: name for name, column in RENAMED.items()}
    known = [column[0] for column in db.execute(f"SELECT * FROM {table} LIMIT 0").description]
    groups = {}
    for record in records:
        fields = tuple(column for column in known if names.get(column, column) in record)
        groups.setdefault(fields, []).append(
            [encoded(name, record[name]) for name in (names.get(column, column) for column in fields)])
    for fields, rows in groups.items():
        columns = [f'"{column}"' for column in fields]
        updates = ", ".join(f"{column} = excluded.{column}" for column in columns)
        db.executemany(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))}) "
                       f"ON CONFLICT(id) DO UPDATE SET {updates}", rows)


def create_schema(db):
    """Create the tables in an empty database. Call this outside a transaction."""
    db.executescript("BEGIN;\n" + files("termline").joinpath("schema.sql").read_text(encoding="utf-8") + "\nCOMMIT;")


def uid(prefix, *parts):
    digest = hashlib.sha256("\0".join(map(str, parts)).encode()).hexdigest()[:20]
    return prefix + "-" + digest


@contextmanager
def writer(store, *, timeout=None):
    # A directory lock also survives atomic replacement of the store itself.
    import fcntl

    if isinstance(store, sqlite3.Connection):
        # The caller already owns the publication lock and connection.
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
                    if time.monotonic() >= deadline:
                        raise busy(store) from None
                    time.sleep(0.05)
        yield
    finally:
        os.close(fd)


# A store has one committed version at a time. A commit waits for the readers of the previous one, and SQLite
# holds new readers back meanwhile, so readers that open the store back to back cannot starve a writer.
WAIT = 5


class UnreadableStore(ValueError):
    """The file is no SQLite store, or its schema belongs to another version."""


def busy(store):
    return ValueError(f"Store is busy: {store}. Close the writer or connect to its termline MCP HTTP server.")


@contextmanager
def explain_busy(store):
    try:
        yield
    except sqlite3.OperationalError as exc:
        if "locked" not in str(exc):
            raise
        raise busy(store) from exc


def _open(store, mode):
    db = sqlite3.connect(f"file:{quote(str(Path(store).absolute()))}?mode={mode}", uri=True, timeout=WAIT,
                         isolation_level=None)
    db.row_factory = sqlite3.Row
    return db


def _read_version(store, read_only):
    """Open the store, starting a snapshot for a reader. An unreadable file has no version."""
    db = _open(store, "ro" if read_only else "rw")
    try:
        if read_only:
            db.execute("PRAGMA query_only = ON")
            # Every statement on this connection sees the version that the first read finds.
            db.execute("BEGIN")
        else:
            db.execute("PRAGMA foreign_keys = ON")
        try:
            return db, db.execute("PRAGMA user_version").fetchone()[0]
        except sqlite3.OperationalError:
            raise
        except sqlite3.DatabaseError:
            return db, None
    except BaseException:
        db.close()
        raise


def connect(store, read_only=True):
    """Open an existing store. A reader keeps one snapshot. A writer commits each statement unless it uses transact.

    A writer has to hold writer(store) as well, because publishing replaces the file."""
    if isinstance(store, sqlite3.Connection):
        return nullcontext(store)
    if not Path(store).is_file():
        raise ValueError(f"Store does not exist: {store}. Run termline build first.")
    with explain_busy(store):
        try:
            db, version = _read_version(store, read_only)
        except sqlite3.OperationalError as exc:
            if "readonly" not in str(exc):
                raise
            # A writer stopped during its commit. Only a writable connection can restore the previous version.
            settle(store)
            db, version = _read_version(store, read_only)
    if version != SCHEMA_VERSION:
        db.close()
        raise UnreadableStore(f"This version of termline cannot read the store {store}. "
                              "Run termline build to rebuild it.")
    return closing(db)


def settle(store):
    """Finish what an interrupted writer left beside the store, so that no journal outlives its database."""
    # SQLite names these files after the database itself, not after a link to it.
    leftovers = [Path(str(Path(store).resolve()) + suffix) for suffix in ("-journal", "-wal", "-shm")]
    if not any(path.exists() for path in leftovers):
        return
    if Path(store).is_file():
        with explain_busy(store), closing(_open(store, "rw")) as db:
            try:
                db.execute("BEGIN IMMEDIATE")
                db.rollback()
            except sqlite3.OperationalError:
                raise
            except sqlite3.DatabaseError:
                pass  # Not a SQLite file, so nothing there can use the journal.
    for path in leftovers:
        path.unlink(missing_ok=True)


@contextmanager
def transact(db, store=None):
    """Commit every change in the block, or none of them."""
    with explain_busy(store or "the open connection"):
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise


@contextmanager
def transaction(store):
    with writer(store, timeout=1), connect(store, False) as db, transact(db, store):
        yield db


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
            for props in nodes(db, label, "ORDER BY rowid"):
                graph.node(label, **props)
        for edge in EDGES:
            if edge[0] in labels and edge[2] in labels:
                for a, b, props in edges(db, edge):
                    graph.edge(*edge, a, b, **props)
        return graph

    def write(self, db):
        """Insert the graph into an empty schema. An edge needs both of its nodes."""
        references = {label: {} for label in LABELS}
        links = {}
        for edge, pairs in self.edges.items():
            source, rel, target = edge
            columns = EDGE_PROPERTIES.get(rel, {})
            present = {(a, b): props for (a, b), props in sorted(pairs.items())
                       if a in self.nodes[source] and b in self.nodes[target]}
            if edge in LINKS:
                links[edge] = [(a, b, *(props.get(name) for name in columns)) for (a, b), props in present.items()]
                continue
            column = REFERENCES[edge]
            for (a, b), props in present.items():
                values = references[source].setdefault(a, {})
                stated = self.nodes[source][a].get(column) if column not in HIDDEN.get(source, ()) else None
                if values.get(column, b) != b or (stated or b) != b:
                    raise ValueError(f"{source} {a} has more than one {rel} {target}.")
                values[column] = b
                values.update({columns[name]: value for name, value in props.items() if name in columns})
        # Parents precede the rows that refer to them.
        for label in ("Source", "Concept", "Term", "Rule", "Change", "Document", "Passage", "PassageDecision",
                      "Mention", "Proposal", "Finding"):
            fields = {"Term": ("lang", "text"), "Document": ("lang", "path")}.get(label, ("id",))
            hidden = HIDDEN.get(label, set())
            save_nodes(db, label, (
                {**{k: v for k, v in row.items() if k not in hidden}, **references[label].get(row["id"], {})}
                for row in sorted(self.nodes[label].values(), key=lambda r: tuple(r[f] for f in fields))))
        for edge, rows in links.items():
            table, a, b = LINKS[edge]
            columns = [a, b, *EDGE_PROPERTIES.get(edge[1], {}).values()]
            db.executemany(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})", rows)

    def publish(self, store, after_write=None):
        store = Path(store)
        with TemporaryDirectory(dir=store.parent) as scratch:
            target = Path(scratch) / "graph.db"
            target.touch(mode=0o666)
            with closing(_open(target, "rw")) as db:
                # A rollback journal ends with its transaction. No sidecar file can outlive the replaced store.
                db.execute("PRAGMA journal_mode = DELETE")
                db.execute("PRAGMA foreign_keys = ON")
                create_schema(db)
                with transact(db, store):
                    self.write(db)
                    if after_write:
                        after_write(db)
            if store.exists():
                target.chmod(stat.S_IMODE(store.stat().st_mode))
            settle(store)
            os.replace(target, store)
