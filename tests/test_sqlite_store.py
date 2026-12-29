"""The SQLite file behind a store: what it keeps, who can open it, and what survives a crash."""

import multiprocessing
import shutil
import sqlite3
import subprocess
import sys
import threading
from contextlib import closing

import pytest

from termline import api, query
from termline.gaps import patterns
from termline.graph import EDGES, LABELS, Graph, connect, create_schema, settle, transaction, writer
from termline.ingest import eligible
from termline.project import Project, build, init


def full_graph():
    """One graph with every label, every edge and every kind of value."""
    g = Graph()
    g.node("Source", "s1", url="https://example.org", rev="", license="CC BY 4.0")
    vector = [0.0] * 256
    vector[3], vector[200] = 0.6, -0.8
    g.node("Concept", "c1", name="batch", definition="", status="active", vector=vector)
    g.node("Concept", "c2", name="window", definition="A pause.", status="active", proposal_id="p1")
    for tid, cid, lang, text, status in (
            ("t1", "c1", "en", "evaluation batch", "preferred"), ("t2", "c1", "en", "test batch", "deprecated"),
            ("t3", "c1", "ko", "평가 묶음", "preferred"), ("t4", "c2", "en", "window", "preferred")):
        g.node("Term", tid, concept_id=cid, lang=lang, text=text, status=status, note="", source_id="s1" if tid == "t1" else "")
        g.edge("Term", "NAMES", "Concept", tid, cid)
    g.edge("Term", "FROM", "Source", "t1", "s1")
    g.edge("Term", "TRANSLATES", "Term", "t3", "t1")
    g.edge("Term", "REPLACED_BY", "Term", "t2", "t1")
    g.node("Rule", "r1", action="keep", kind="context", pattern="archive", concept_id="c1", referent_id="", rationale="Why.",
           source_id="s1", order=0)
    g.node("Rule", "builtin/fallback", action="rename", kind="fallback", pattern="", concept_id="", rationale="",
           source_id="", order=-1, options='{"en": ["formerly"]}')
    g.edge("Rule", "FROM", "Source", "r1", "s1")
    g.edge("Rule", "APPLIES_TO", "Concept", "r1", "c1")
    g.node("Change", "ch1", from_concept="c1", from_term="test batch", lang="en", to_term="evaluation batch", decided_by="Lee",
           date="2026-01-02", note="", rev="abc", translation_links=True)
    g.node("Change", "ch2", from_concept="c1", to_term="evaluation batch", translation_links=False)
    g.edge("Change", "FROM", "Source", "ch1", "s1")
    g.edge("Change", "RETIRES", "Term", "ch1", "t2", replacement="evaluation batch")
    g.edge("Change", "RETIRES", "Term", "ch2", "t2")
    g.edge("Change", "ADOPTS", "Term", "ch1", "t1")
    g.node("Document", "d1", path="en/a.md", project_path="docs/en/a.md", lang="en", rev="abc", blocks=1, english_plurals=True,
           aligned=0, paired=True, digest="00")
    g.node("Document", "d2", path="ko/a.md", lang="ko", english_plurals=False, paired=False)
    g.edge("Document", "FROM", "Source", "d1", "s1")
    g.node("Passage", "p1", line=1, kind="paragraph", text="The evaluation batch.\r\n🙂", lang="en", digest="01",
           content="", literal_spans="[[0, 3]]")
    g.node("Passage", "p2", line=1, kind="paragraph", text="시험 묶음", lang="ko")
    g.edge("Passage", "IN", "Document", "p1", "d1")
    g.edge("Passage", "IN", "Document", "p2", "d2")
    g.edge("Passage", "TRANSLATION_OF", "Passage", "p2", "p1", method="block order", basis="block 1", consistent=False,
           check="The relative lengths are unusual for this gap.")
    g.edge("Passage", "TRANSLATION_OF", "Passage", "p1", "p2", method="shared anchor", consistent=True)
    g.edge("Passage", "TRANSLATION_OF", "Passage", "p1", "p1", method="legacy")
    g.edge("Passage", "USES", "Term", "p1", "t1")
    g.edge("Passage", "USES", "Term", "p1", "t2", history_rule="r1")
    g.node("PassageDecision", "pd1", change_id="ch1", scope="span-1", path="docs/ko/a.md", lang="ko", sentence="시험 묶음",
           occurrence=1, occurrences=1, start=0, surface="시험 묶음", action="keep", replacement="", date="2026-01-03",
           decided_by="Lee", applied="", previous_scopes="span-0")
    g.node("Mention", "m1", scope="span-1", surface="시험 묶음", start=0, end=5, line=1, col=1, target_term="t3",
           translation_rule="builtin/fallback", history_candidates=["r1", "builtin/fallback"])
    g.node("Mention", "m2", surface="test batch", start=0, end=10, line=2, col=0, history_candidates=[])
    for mid, rid in (("m1", "builtin/fallback"), ("m2", "r1")):
        g.edge("Mention", "IN", "Passage", mid, "p2")
        g.edge("Mention", "REFERS_TO", "Concept", mid, "c1")
        g.edge("Mention", "HAS_FORM", "Term", mid, "t2")
        g.edge("Mention", "DECIDED_BY", "Rule", mid, rid, **(dict(
            source_passage="p1", translated_passage="p2", local_rule="r1", local_action="keep", local_concept="batch")
            if mid == "m1" else {}))
    g.edge("Mention", "SUGGESTS", "Term", "m1", "t3")
    g.edge("Mention", "REVIEWED_BY", "PassageDecision", "m1", "pd1")
    g.edge("Mention", "FOR_CHANGE", "Change", "m1", "ch1", replacement="평가 묶음")
    g.edge("Mention", "FOR_CHANGE", "Change", "m2", "ch1")
    g.node("Proposal", "p1", key="k", text="window", lang="en", definition="A pause.", proposed_by="a; b", status="approved",
           decision="add", decided_on="", evidence_ids="[]", concept_id="c2", term_id="t4")
    g.edge("Proposal", "SIMILAR_TO", "Concept", "p1", "c1", score=0.12345, method="vector")
    g.edge("Proposal", "BECAME", "Term", "p1", "t4")
    g.node("Finding", "f1", kind="variants", text="window", lang="en", definition="", forms="[]", meanings="[]", status="pending",
           decision="", date="")
    return g


def typed(graph):
    """Properties with their types: True and 1 are equal in Python but differ in exported JSON."""
    def values(props):
        return {k: (type(v).__name__, [round(x, 6) for x in v] if k == "vector" else v) for k, v in props.items()}
    return ({label: {id: values(p) for id, p in rows.items()} for label, rows in graph.nodes.items()},
            {edge: {ends: values(p) for ends, p in pairs.items()} for edge, pairs in graph.edges.items()})


def test_every_node_and_edge_survives_publication(tmp_path):
    graph = full_graph()
    assert all(graph.nodes[label] for label in LABELS) and all(graph.edges[edge] for edge in EDGES)
    first, second = tmp_path / "first.db", tmp_path / "second.db"
    graph.publish(first)
    with connect(first) as db:
        stored = Graph.read(db, LABELS)
        assert typed(stored) == typed(graph)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        # The empty string and an absent property stay distinct in the file too.
        rows = {r["id"]: r["referent_id"] for r in db.execute("SELECT id, referent_id FROM rules")}
        assert rows == {"r1": "", "builtin/fallback": None}
        counts = query.stats(db)
    assert counts["labels"] == {label: len(graph.nodes[label]) for label in sorted(LABELS)}
    assert sum(counts["relationships"].values()) == sum(map(len, graph.edges.values()))
    stored.publish(second)
    with connect(second) as db:
        assert typed(Graph.read(db, LABELS)) == typed(graph)


def test_evidence_follows_every_outgoing_edge(tmp_path):
    store = tmp_path / "store.db"
    full_graph().publish(store)
    why = api.why(store, "m1")
    decided, = [e for e in why["edges"] if e["rel"] == "DECIDED_BY"]
    assert decided == {"from": ["Mention", "m1"], "rel": "DECIDED_BY", "to": ["Rule", "builtin/fallback"], "local_action": "keep",
                       "local_concept": "batch", "local_rule": "r1", "source_passage": "p1", "translated_passage": "p2"}
    link, = [e for e in why["edges"] if e["from"] == ["Passage", "p2"] and e["rel"] == "TRANSLATION_OF"]
    assert link["consistent"] is False and link["check"].startswith("The relative lengths")
    assert next(n for n in why["nodes"] if n["id"] == "builtin/fallback")["order"] == -1
    # Columns that hold edges are not repeated as properties, and vectors stay out of the evidence.
    assert not {"passage_id", "rule_id", "decision_local_rule"} & set(why["nodes"][0])
    assert all("vector" not in n for n in why["nodes"])


def test_graph_rejects_a_second_value_for_a_single_edge(tmp_path):
    graph = full_graph()
    graph.edge("Mention", "DECIDED_BY", "Rule", "m1", "r1")
    with pytest.raises(ValueError, match="m1 has more than one DECIDED_BY"):
        graph.publish(tmp_path / "store.db")
    assert not list(tmp_path.iterdir())


def test_extra_csv_columns_stay_in_their_file(project):
    project.save("concepts", [{**row, "owner": "Docs"} for row in project.read("concepts")])
    build(project)
    assert {c["owner"] for c in project.read("concepts")} == {"Docs"}
    assert api.lookup(project.store, "test batch")["matches"][0]["concept_id"] == "batch"


def test_core_runs_on_the_standard_library_alone(project):
    # -S leaves out site-packages, so nothing installed can be imported.
    result = subprocess.run([sys.executable, "-S", "-c", "import sys; from termline.cli import main; sys.exit(main())",
                             "plan", "--store", str(project.store), "--change", "name-the-batch"],
                            capture_output=True, text=True)
    assert result.returncode == 0 and "evaluation batch" in result.stdout, result.stderr


def test_reader_keeps_its_snapshot_and_blocks_only_the_commit(project, monkeypatch):
    monkeypatch.setattr("termline.graph.WAIT", 0.2)
    count = "SELECT count(*) FROM sources"
    with connect(project.store) as reader:
        before = reader.execute(count).fetchone()[0]
        with pytest.raises(ValueError, match="Store is busy"):
            with transaction(project.store) as db:
                db.execute("INSERT INTO sources (id) VALUES ('late')")
        # Publishing replaces the file, so the open reader keeps the version that it started with.
        build(project)
        with transaction(project.store) as db:
            db.execute("INSERT INTO sources (id) VALUES ('late')")
        assert reader.execute(count).fetchone()[0] == before
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            reader.execute("DELETE FROM sources")
    with connect(project.store) as db:
        assert db.execute(count).fetchone()[0] == before + 1


def test_failed_transaction_leaves_nothing(project):
    before = project.store.read_bytes()
    with pytest.raises(RuntimeError):
        with transaction(project.store) as db:
            db.execute("DELETE FROM terms WHERE status = 'allowed'")
            raise RuntimeError()
    assert project.store.read_bytes() == before


def _stop_during_commit(store, ready):
    db = sqlite3.connect(store, isolation_level=None)
    db.execute("PRAGMA cache_size = 1")  # Changed pages reach the file before the commit.
    db.execute("BEGIN IMMEDIATE")
    db.execute("UPDATE passages SET text = text || hex(randomblob(4000))")
    ready.set()
    threading.Event().wait()


@pytest.fixture
def interrupted(project):
    """A store whose writer was killed halfway through writing a transaction, and its plan from before."""
    plan = api.plan(project.store, "name-the-batch")
    context = multiprocessing.get_context("spawn")
    ready = context.Event()
    process = context.Process(target=_stop_during_commit, args=(str(project.store), ready))
    process.start()
    try:
        assert ready.wait(30)
    finally:
        process.kill()
        process.join()
    assert project.store.with_name(project.store.name + "-journal").stat().st_size
    return project, plan


def test_reader_restores_the_store_after_a_killed_writer(interrupted):
    project, plan = interrupted
    assert api.plan(project.store, "name-the-batch") == plan
    assert not list(project.store.parent.glob(project.store.name + "-*"))
    with connect(project.store) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("SELECT max(length(text)) FROM passages").fetchone()[0] < 4000


def test_reader_restores_the_store_through_a_link(interrupted, tmp_path):
    project, plan = interrupted
    link = tmp_path / "linked.db"
    link.symlink_to(project.store)
    assert api.plan(link, "name-the-batch") == plan


def test_old_journal_cannot_reach_a_new_store(interrupted):
    project, _ = interrupted
    build(project)
    assert not list(project.store.parent.glob(project.store.name + "-*"))
    with connect(project.store) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA journal_mode").fetchone()[0] == "delete"


def test_settle_waits_for_a_live_writer(project, monkeypatch):
    monkeypatch.setattr("termline.graph.WAIT", 0.2)
    with connect(project.store, False) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO sources (id) VALUES ('late')")
        journal = project.store.with_name(project.store.name + "-journal")
        assert journal.exists()
        with pytest.raises(ValueError, match="Store is busy"):
            settle(project.store)
        assert journal.exists()
        db.commit()
    with connect(project.store) as db:
        assert db.execute("SELECT 1 FROM sources WHERE id = 'late'").fetchone()


@pytest.mark.parametrize("contents", [b"RELATE\0" + b"\1" * 5000, b"", None], ids=["another-format", "empty", "newer-schema"])
def test_unreadable_store_asks_for_a_build_and_build_replaces_it(project, tmp_path, contents):
    if contents is None:
        with connect(project.store, False) as db:
            db.execute("PRAGMA user_version = 99")
    else:
        project.store.write_bytes(contents)
    before = project.store.read_bytes()
    for read_only in (True, False):
        with pytest.raises(ValueError, match="Run termline build to rebuild it"):
            connect(project.store, read_only)
    # Without proposals.csv, or in a detached copy, that store may hold the only record of a decision.
    (project.vocab / "proposals.csv").unlink(missing_ok=True)
    detached = Project(project.root, shutil.copy(project.store, tmp_path / "copy.db"))
    for unsafe in (lambda: build(project), lambda: init(project.root), lambda: build(detached)):
        with pytest.raises(ValueError, match="move it away to build without them"):
            unsafe()
    assert project.store.read_bytes() == detached.store.read_bytes() == before
    project.save("proposals", [])
    build(project)
    assert api.plan(project.store, "name-the-batch")["mentions"]


def test_store_paths_are_not_parsed_as_a_uri(project, tmp_path):
    folder = tmp_path / "한글 100% #1?mode=rw"
    folder.mkdir()
    store = shutil.copy(project.store, folder / "a&b.db")
    assert api.plan(store, "name-the-batch") == api.plan(project.store, "name-the-batch")
    with transaction(store) as db:
        db.execute("INSERT INTO sources (id) VALUES ('here')")
    assert sorted(p.name for p in folder.iterdir()) == ["a&b.db"]


def test_open_connection_is_shared_without_its_own_lock(project):
    with writer(project.store), connect(project.store, False) as db:
        with writer(db), connect(db) as same:
            assert same is db
        proposal = api.propose(db, "cool-down window", "Time a node waits before reuse.", "en", "agent")
        assert not db.in_transaction
        assert proposal["proposal_id"] in {r["id"] for r in db.execute("SELECT id FROM proposals")}


def test_stores_are_never_documents():
    names = ("termline.db", "termline.db-journal", "termline.db-wal", "termline.db-shm", "termline.rl")
    assert not any(eligible("docs/" + name, ["**/*"]) for name in names)
    assert eligible("docs/databases.md", ["**/*"])


def test_schema_needs_an_empty_database():
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        create_schema(db)
        assert db.execute("PRAGMA user_version").fetchone()[0] == 1 and not db.in_transaction
        tables = {name for name, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert len(tables) == 21
        with pytest.raises(sqlite3.OperationalError, match="already exists"):
            create_schema(db)


@pytest.mark.parametrize(("text", "lang", "passage", "loose", "exact"), [
    ("test batch", "en", "Use the test batch.", True, True),
    ("test batch", "en", "Use the Test\nBatch.", True, False),
    ("test batch", "en", "Use the latest batch.", False, False),
    ("시험 묶음", "ko", "시험 묶음은 정오에 시작한다.", True, True),
    ("시험 묶음", "ko", "시험묶음은 정오에 시작한다.", True, False),
    ("C++", "en", "Written in C++.", True, True),
    ("Éclair", "fr", "un éclair", True, False),
])
def test_passage_patterns(text, lang, passage, loose, exact):
    assert bool(patterns(text, lang)[1].search(passage)) is loose
    assert bool(patterns(text, lang, verbatim=True)[1].search(passage)) is exact
