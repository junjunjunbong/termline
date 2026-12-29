import gzip
import json
import shutil
import sys
from types import SimpleNamespace

import pytest

from termline import api
from termline.cli import main
from termline.ingest import scan


def test_quickstart_commands(tmp_path, capsys, monkeypatch):
    root = tmp_path / "manual"
    shutil.copytree("examples/quickstart", root, ignore=shutil.ignore_patterns("*.db", "*.rl"))

    def run(cmd, *args):
        assert main([cmd, "--project", str(root), "--format", "json", *args]) == 0
        return json.loads(capsys.readouterr().out)

    run("init")
    assert run("build")["concepts"] == 4
    assert run("scan")["documents"] == 6
    assert run("lookup", "score guide", "--lang", "en")["matches"][0]["use"]["ko"] == "채점 지침"
    proposal = run(
        "propose",
        "pause interval",
        "--lang",
        "en",
        "--proposed-by",
        "writer",
        "--definition",
        "Pause between runs.",
    )
    assert proposal["status"] == "pending"
    assert run("approve", proposal["proposal_id"])["term_id"]
    assert run("check", str(root / "drafts/clean.md"), "--lang", "en")["findings"] == []
    assert len(run("check", str(root / "drafts/drift.md"), "--lang", "en")["findings"]) == 4
    from io import StringIO

    monkeypatch.setattr(sys, "stdin", StringIO("시험 묶음"))
    assert run("check", "-", "--lang", "ko")["counts"] == {"deprecated": 1}
    result = run("plan", "--change", "name-the-batch", "--lang", "ko")
    assert result["counts"]["ko"] == {"rename": 1, "keep": 1, "review": 1, "unrelated": 0}
    first = result["mentions"][0]
    evidence = run("why", first["id"])
    assert "TRANSLATION_OF" in {e["rel"] for e in evidence["edges"]}
    preview = run("apply", "--change", "name-the-batch")
    assert len(preview["patches"]) == 3 and len(preview["review"]) == 2
    dest = tmp_path / "quickstart.json.gz"
    assert run("export", "--out", str(dest))["bytes"] == dest.stat().st_size
    data = json.loads(gzip.decompress(dest.read_bytes()))
    assert set(data) == {
        "meta",
        "concepts",
        "terms",
        "rules",
        "sources",
        "changes",
        "plans",
        "evidence",
        "proposals",
        "checks",
        "documents",
        "stats",
    }
    assert data["evidence"][first["id"]] == evidence
    assert all(set(d) == {"id", "lang", "path"} for d in data["documents"])
    assert set(data["meta"]) == {"name", "rev", "built_at", "store"}
    assert data["meta"]["name"] == "quickstart"
    assert {p["definition"]: p["status"] for p in data["proposals"]} == {
        "Time between evaluation runs.": "existing", "Pause between runs.": "approved"}
    for item in data["checks"]:
        assert item["findings"] == run("check", str(root / item["path"]), "--lang", item["lang"])["findings"]
    assert [len(item["findings"]) for item in data["checks"]] == [0, 4]


def test_plan_and_why_explain_decisions_in_plain_text(project, capsys):
    args = ["--project", str(project.root)]
    main(["plan", *args, "--change", "name-the-batch"])
    plan = capsys.readouterr().out
    assert "External fixture names are stable." in plan and "The pilot owner must confirm the scope." in plan
    assert "owner-review" not in plan and "builtin/" not in plan

    args = ["why", *args, "m-df3a3c59c732cb4acbc1"]
    main(args)
    explanation = capsys.readouterr().out
    assert all(word in explanation for word in ("시험 묶음", "평가 묶음", "evaluation batch", "Paired by block order"))
    assert "builtin/" not in explanation and "DECIDED_BY" not in explanation
    main([*args, "--format", "graph"])
    graph = capsys.readouterr().out
    assert explanation in graph and "DECIDED_BY" in graph and "TRANSLATION_OF" in graph


def test_apply_preserves_literals_reviews_crlf_and_final_line(project):
    path = project.root / "docs/en/evaluation.md"
    path.write_bytes(b"Keep 25%.\r\n\r\nUse the test\r\nbatch with a test batch. \x60--test-batch\x60")
    scan(project)
    root = project.root / "docs"
    before = path.read_bytes()
    result = api.apply(project.store, "name-the-batch", root, "en")
    assert path.read_bytes() == before
    assert len(result["review"]) == 1 and len(result["patches"]) == 1
    assert "\\ No newline at end of file" in result["patches"][0]["diff"]
    assert result == api.apply(project.store, "name-the-batch", root, "en", True)
    assert (
        path.read_bytes()
        == b"Keep 25%.\r\n\r\nUse the evaluation batch with a evaluation batch. \x60--test-batch\x60"
    )
    assert "시험 묶음" in (root / "ko/evaluation.md").read_text()


def test_stale_file_prevents_writes_in_other_languages(project):
    root = project.root / "docs"
    first = root / "en/evaluation.md"
    before = first.read_bytes()
    second = root / "ko/evaluation.md"
    second.write_text(second.read_text() + "\nA later edit.\n")
    with pytest.raises(ValueError, match="changed since scan"):
        api.apply(project.store, "name-the-batch", root, write=True)
    assert first.read_bytes() == before


def test_export_evidence_limit(project, tmp_path):
    path = project.root / "docs/en/many.md"
    path.write_text("\n\n".join(["Use \x60test batch\x60."] * 60 + ["Use the test batch."] * 3))
    scan(project)
    out = tmp_path / "test.json.gz"
    api.export(project.store, out)
    with gzip.open(out, "rt") as f:
        data = json.load(f)
    rows = data["plans"]["name-the-batch"]["mentions"]
    evidence = data["evidence"]
    assert all(r["id"] in evidence for r in rows if r["action"] in {"review", "rename"})
    assert sum(r["id"] in evidence for r in rows if r["rule"] == "builtin/code") == 50


@pytest.mark.parametrize(("cmd", "name"), [("mcp", "mcp_server"), ("install-agent", "install")])
def test_lazy_agent_dispatch(cmd, name, monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "termline." + name, None)
    assert main([cmd, "--store", "vocab.db"]) == 2
    assert "missing" in capsys.readouterr().err
    calls = []
    monkeypatch.setitem(sys.modules, "termline." + name, SimpleNamespace(main=calls.append))
    assert main([cmd, "--store", "vocab.db"]) is None
    assert calls == [["--store", "vocab.db"]]


def test_apply_rolls_back_publish_failure(project, monkeypatch):
    root = project.root / "docs"
    before = {p: p.read_bytes() for p in root.rglob("*.md")}
    replace = api.os.replace

    def fail_second(src, dst):
        if dst == root / "ko/evaluation.md":
            raise OSError("simulated publication failure")
        replace(src, dst)

    monkeypatch.setattr(api.os, "replace", fail_second)
    with pytest.raises(OSError, match="simulated"):
        api.apply(project.store, "name-the-batch", root, write=True)
    assert before == {p: p.read_bytes() for p in root.rglob("*.md")}


def test_passage_hashes_and_all_stale_mentions(project, capsys):
    import hashlib
    from termline.graph import connect

    root = project.root / "docs"
    rows = api.plan(project.store, "name-the-batch")["mentions"]
    with connect(project.store) as db:
        hashes = {r["id"]: hashlib.sha256(r["body"].encode()).hexdigest() for r in db.execute(
            "SELECT m.id, p.text AS body FROM mentions m JOIN passages p ON p.id = m.passage_id"
        )}
    assert all(m["passage_hash"] == hashes[m["id"]] for m in rows)
    stale = {}
    for m in rows:
        if m["action"] == "rename":
            stale.setdefault(m["path"], []).append(m["id"])
    for path in stale:
        file = root / path
        file.write_bytes(file.read_bytes().replace(b"\n", b"\r\n"))
    before = {p: p.read_bytes() for p in root.rglob("*.md")}
    with pytest.raises(SystemExit) as error:
        main(["apply", "--project", str(project.root), "--change", "name-the-batch", "--write", "--format", "json"])
    assert error.value.code == 2
    assert json.loads(capsys.readouterr().err)["stale"] == stale
    assert before == {p: p.read_bytes() for p in before}


def test_without_links_equals_scan_without_graph_step(project, monkeypatch):
    from termline import ingest

    change = "name-the-batch"
    enabled = api.plan(project.store, change)
    local = api.plan(project.store, change, translation_links=False)
    assert enabled != local
    assert enabled == api.plan(project.store, change)
    post_scan = ingest.resolve_translation_links

    def remove_alignment(db):
        db.execute("DELETE FROM translation_links")
        post_scan(db)

    monkeypatch.setattr(ingest, "resolve_translation_links", remove_alignment)
    scan(project)
    assert api.plan(project.store, change) == local


def test_apply_checks_passage_hash_even_when_file_digest_matches(project):
    from termline.graph import connect

    mention = "m-df3a3c59c732cb4acbc1"
    with connect(project.store, False) as db:
        db.execute("UPDATE passages SET digest = 'stale' WHERE id = (SELECT passage_id FROM mentions WHERE id = ?)",
                   (mention,))
    root = project.root / "docs"
    before = {p: p.read_bytes() for p in root.rglob("*.md")}
    with pytest.raises(api.StalePlan) as error:
        api.apply(project.store, "name-the-batch", root, write=True)
    assert error.value.stale == {"ko/evaluation.md": [mention]}
    assert before == {p: p.read_bytes() for p in before}


def test_read_only_query_cli(project, capsys):
    args = ["query", "--store", str(project.store)]
    sql = "SELECT count(*) AS concepts FROM concepts"
    main([*args, "--format", "table", sql])
    assert capsys.readouterr().out.splitlines() == ["| concepts |", "| --- |", "| 4 |"]
    main([*args, "--format", "json", sql])
    assert json.loads(capsys.readouterr().out) == [{"concepts": 4}]
    main([*args, "--format", "json", "SELECT t.text, c.name, c.vector FROM terms t JOIN concepts c ON c.id = t.concept_id "
                                     "WHERE t.text = 'test batch'"])
    row, = json.loads(capsys.readouterr().out)
    assert row["name"] == "evaluation batch" and len(bytes.fromhex(row["vector"])) == 1024
    main([*args, "WITH RECURSIVE n(i) AS (VALUES (1) UNION ALL SELECT i + 1 FROM n WHERE i < 3) SELECT max(i) AS a, NULL AS a FROM n"])
    assert capsys.readouterr().out.splitlines() == ["| a | a |", "| --- | --- |", "| 3 | null |"]


@pytest.mark.parametrize("sql", [
    "DELETE FROM concepts", "INSERT INTO sources (id) VALUES ('x')", "UPDATE concepts SET name = 'changed'",
    "DROP TABLE concepts", "CREATE TABLE extra (id)", "CREATE TEMP TABLE extra (id)", "ATTACH DATABASE '{other}' AS other",
    "DETACH DATABASE main", "PRAGMA journal_mode = WAL", "PRAGMA query_only = OFF", "PRAGMA user_version",
    "SELECT * FROM pragma_table_info('terms')", "BEGIN IMMEDIATE", "COMMIT", "VACUUM INTO '{other}'", "REINDEX", "ANALYZE",
    "WITH old AS (SELECT id FROM concepts) DELETE FROM concepts WHERE id IN (SELECT id FROM old)",
    "SELECT 1; DELETE FROM concepts",
])
def test_query_refuses_everything_but_select(project, tmp_path, capsys, sql):
    other = tmp_path / "other.db"
    before = project.store.read_bytes()
    with pytest.raises(SystemExit) as error:
        main(["query", "--store", str(project.store), sql.format(other=other)])
    message = capsys.readouterr().err
    assert error.value.code == 2 and message.startswith("termline: ") and message.count("\n") == 1
    assert any(reason in message for reason in ("read-only", "one statement", "cannot VACUUM"))
    assert project.store.read_bytes() == before and not other.exists()
    assert not list(project.store.parent.glob(project.store.name + "-*"))


def test_query_explains_a_mistake(project, capsys):
    with pytest.raises(SystemExit):
        main(["query", "--store", str(project.store), "SELECT nme FROM concepts"])
    assert "no such column: nme" in capsys.readouterr().err


def test_apply_detects_edit_while_another_file_is_published(project, monkeypatch):
    root = project.root / "docs"
    first, second = root / "en/evaluation.md", root / "ko/evaluation.md"
    original = first.read_bytes()
    external = second.read_bytes() + b"\nAn edit made during apply.\n"
    publish = api.os.replace

    def concurrent_edit(src, dst):
        publish(src, dst)
        if dst == first:
            second.write_bytes(external)

    monkeypatch.setattr(api.os, "replace", concurrent_edit)
    with pytest.raises(api.StalePlan) as error:
        api.apply(project.store, "name-the-batch", root, write=True)
    assert error.value.stale == {"ko/evaluation.md": ["m-df3a3c59c732cb4acbc1"]}
    assert first.read_bytes() == original and second.read_bytes() == external


def test_japanese_rename_uses_english_passage(project):
    linked = api.plan(project.store, "name-the-batch", "ja")
    row, = [r for r in linked["mentions"] if r["action"] == "rename"]
    assert (row["path"], row["surface"], row["replacement"]) == ("ja/evaluation.md", "テストバッチ", "評価バッチ")
    evidence = api.why(project.store, row["id"])
    link = next(e for e in evidence["edges"] if e["rel"] == "TRANSLATION_OF")
    source = next(n for n in evidence["nodes"] if n["id"] == link["to"][1])
    assert link["consistent"] and source["lang"] == "en" and "evaluation batch" in source["text"]
    local = api.plan(project.store, "name-the-batch", "ja", translation_links=False)
    assert next(r for r in local["mentions"] if r["id"] == row["id"])["action"] == "review"


def test_unregistered_japanese_needs_supplied_finding(project):
    from termline import findings
    from termline.project import build

    project.save("terms", [r for r in project.read("terms") if r["text"] != "テストバッチ"])
    build(project)
    assert findings.submit(project, []) == []
    assert "テストバッチ" not in {m["surface"] for m in api.plan(project.store, "name-the-batch", "ja")["mentions"]}
    assert findings.submit(project, [{
        "kind": "variants", "definition": "A group scored together.",
        "forms": [{"lang": "ja", "text": text} for text in ("テストバッチ", "評価バッチ")],
    }])
    card, = findings.cards(project)
    assert any(f["text"] == "テストバッチ" and f["counts"] == {"ja": 1} for f in card["forms"])
