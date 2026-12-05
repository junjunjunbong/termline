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
    shutil.copytree("examples/quickstart", root, ignore=shutil.ignore_patterns("*.rl"))

    def run(cmd, *args):
        assert main([cmd, "--project", str(root), "--format", "json", *args]) == 0
        return json.loads(capsys.readouterr().out)

    run("init")
    assert run("build")["concepts"] == 4
    assert run("scan")["documents"] == 4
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
    assert result["counts"]["ko"] == {"rename": 2, "keep": 1, "review": 0, "unrelated": 0}
    first = result["mentions"][0]
    evidence = run("why", first["id"])
    assert "TRANSLATION_OF" in {e["rel"] for e in evidence["edges"]}
    preview = run("apply", "--change", "name-the-batch")
    assert len(preview["patches"]) == 2 and len(preview["review"]) == 1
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
        "documents",
        "stats",
    }
    assert data["evidence"][first["id"]] == evidence
    assert all(set(d) == {"id", "lang", "path"} for d in data["documents"])
    assert set(data["meta"]) == {"name", "rev", "built_at", "store"}
    assert data["meta"]["name"] == "quickstart" and data["proposals"][0]["status"] == "approved"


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
    assert main([cmd, "--store", "vocab.rl"]) == 2
    assert "missing" in capsys.readouterr().err
    calls = []
    monkeypatch.setitem(sys.modules, "termline." + name, SimpleNamespace(main=calls.append))
    assert main([cmd, "--store", "vocab.rl"]) is None
    assert calls == [["--store", "vocab.rl"]]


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
