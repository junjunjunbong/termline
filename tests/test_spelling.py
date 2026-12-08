import json
import shutil
import subprocess
import sys
from datetime import date

import pytest

from termline import api
from termline.cli import main, record_rename
from termline.project import build
from termline.review import Review, prepare


@pytest.fixture
def spelling(project):
    pairs = {"adopted": ("Prepare the evaluation batch.", "試験組を準備する。"),
             "literal": ("Document the evaluation batch.", "保存名は `試験組` です。"),
             "old": ("Prepare the test batch.", "試験組を用意し、試験組を確認する。"),
             "different": ("Open the evaluation batch.", "記録を開く。")}
    for name, (source, target) in pairs.items():
        for lang, body in (("en", source), ("ja", target)):
            (project.root / f"docs/{lang}/{name}.md").write_text(body)
    build(project)
    group, = api.gaps(project.store, "name-the-batch", "ja")["groups"]
    ids = [p["id"] for p in group["passages"] if "試験組" in p["text"]]
    return dict(text="試験組", kind="old-spelling", lang="ja", concept_id="batch",
                proposed_by="test agent", evidence_ids=ids)


def test_spelling_decision_and_plan(project, spelling):
    before = project.read("terms")
    pid = api.propose(project.store, **spelling)["proposal_id"]
    assert project.read("terms") == before
    assert api.propose(project.store, **(spelling | {"evidence_ids": list(reversed(spelling["evidence_ids"]))})
                       )["proposal_id"] == pid
    build(project)
    snapshot = prepare(project)
    item, = snapshot["items"]
    assert item["kind"] == "spelling" and item["places"] == 3 and len(item["evidence"]) == 3
    assert item["concept"] == "evaluation batch" and all("[" in p["marked_source"] for p in item["evidence"])
    review = Review(project, snapshot["session"])
    review.suggestions([dict(id=pid, choice="A", reason="The pairs use the same name.")])
    assert project.read("terms") == before
    with pytest.raises(ValueError, match="every cited gap"):
        review.decide(pid, "Edit", text="準備")
    review.decide(pid, "A")
    term, = [t for t in project.read("terms") if t not in before]
    assert term["status"] == "deprecated" and term["concept_id"] == "batch"
    assert date.today().isoformat() in term["note"] and "Test Reviewer" in term["note"]
    assert api.propose(project.store, **spelling)["status"] == "existing"
    assert prepare(project)["items"] == []
    plan = api.plan(project.store, "name-the-batch", "ja")
    actual = {r["path"]: r for r in plan["mentions"] if r["surface"] == "試験組"}
    assert {path: r["action"] for path, r in actual.items()} == {
        "ja/adopted.md": "rename", "ja/literal.md": "keep", "ja/old.md": "review"}
    renamed = actual["ja/adopted.md"]
    assert renamed["replacement"] == "評価バッチ"
    why = api.why(project.store, renamed["id"])
    assert {"USES", "TRANSLATION_OF", "DECIDED_BY"} <= {e["rel"] for e in why["edges"]}
    assert (project.root / "docs/ja/adopted.md").read_text() == "試験組を準備する。"
    remaining = {p["path"] for g in api.gaps(project.store, "name-the-batch", "ja")["groups"]
                 for p in g["passages"] if p["id"] in spelling["evidence_ids"]}
    assert remaining == {"ja/literal.md"}
    review.undo(pid)
    assert project.read("terms") == before
    review.decide(pid, "Reject")
    build(project)
    assert api.propose(project.store, **spelling)["status"] == "rejected"
    assert prepare(project)["items"] == [] and project.read("terms") == before


@pytest.mark.parametrize("invalid", [{"text": "準備"}, {"concept_id": "missing"}, {"lang": "xx"},
                                     {"evidence_ids": []}, {"evidence_ids": ["missing"]},
                                     {"text": "評価バッチ"}, {"kind": "preferred"}, {"concept_id": "gate"}])
def test_spelling_validation(project, spelling, invalid):
    with pytest.raises(ValueError):
        api.propose(project.store, **(spelling | invalid))
    assert not project.read("proposals")


def test_edit_variant_with_cli_and_human_review(project, spelling, capsys):
    assert main(["propose", "組", "--project", str(project.root), "--lang", "ja", "--kind", "allowed-variant",
                 "--concept-id", "batch", "--proposed-by", "agent", "--evidence", *spelling["evidence_ids"],
                 "--format", "json"]) == 0
    pid = json.loads(capsys.readouterr().out)["proposal_id"]
    review = Review(project, prepare(project)["session"])
    review.chat('1 edit {"text":"試験組"}')
    row, = project.read("proposals")
    assert row["status"] == "approved" and row["id"] == pid and row["edited_text"] == "試験組" and row["text"] == "組"
    assert next(t["status"] for t in project.read("terms") if t["text"] == "試験組") == "allowed"
    assert all(m["surface"] != "試験組" for m in api.plan(project.store, "name-the-batch")["mentions"])


def test_scoped_rename(project, spelling):
    change = record_rename(project, "evaluation batch", "evaluation group", "en", "Editor")
    (project.root / "docs/en/adopted.md").write_text("Prepare the evaluation group.")
    build(project)
    pid = api.propose(project.store, **spelling)["proposal_id"]
    api.approve(project.store, pid, decided_by="Editor")
    row, = [r for r in api.plan(project.store, change["id"])["mentions"] if r["path"] == "ja/adopted.md"]
    assert (row["action"], row["replacement"]) == ("rename", "評価バッチ")
    assert not any(m["surface"] == "試験組" for m in api.plan(project.store, "name-the-batch")["mentions"]
                   if m["action"] == "rename")


def test_spelling_page(project, spelling):
    pid = api.propose(project.store, **spelling)["proposal_id"]
    snapshot = prepare(project)
    if not shutil.which("node") or subprocess.run(["node", "-e", "require.resolve('jsdom')"], capture_output=True).returncode:
        pytest.skip("Expose jsdom through NODE_PATH to exercise the review page.")
    subprocess.run(["node", "tests/review_forms.cjs", sys.executable, str(project.root),
                    snapshot["session"], "spelling"], check=True)
    assert next(r for r in project.read("proposals") if r["id"] == pid)["status"] == "rejected"


def test_scripted_demo(tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    result = subprocess.run([sys.executable, "examples/quickstart/spelling_demo.py"], check=True,
                            capture_output=True, text=True)
    for line in ("Missing Japanese spelling", "[evaluation batch]", "Scripted agent proposed",
                 "Scripted person approved", "Automatic rename: 試験組 → 評価バッチ",
                 "Without the translation link this passage needs review.", "Temporary handbook removed."):
        assert line in result.stdout
    assert list(tmp_path.iterdir()) == []


def test_changed_evidence_and_failed_rebuild_leave_decision_pending(project, spelling, monkeypatch):
    pid = api.propose(project.store, **spelling)["proposal_id"]
    terms = project.read("terms")
    docs = project.root / "docs/en/adopted.md"
    original = docs.read_bytes()
    docs.write_text("The writer corrected this sentence.")
    with pytest.raises(ValueError, match="cited document changed"):
        api.approve(project.store, pid, decided_by="Editor")
    docs.write_bytes(original)

    def fail(*args, **kwargs):
        raise ValueError("simulated rebuild failure")
    monkeypatch.setattr("termline.project.build_locked", fail)
    with pytest.raises(ValueError, match="rebuild failure"):
        api.approve(project.store, pid, decided_by="Editor")
    assert project.read("terms") == terms and project.read("proposals")[0]["status"] == "pending"
    assert api.propose(project.store, **spelling)["status"] == "pending"


def test_missing_preferred_translation_waits_for_reviewer(project):
    project.save("terms", [t for t in project.read("terms") if (t["lang"], t["concept_id"]) != ("ja", "batch")])
    build(project)
    g, = api.gaps(project.store, "name-the-batch", "ja")["groups"]
    row = next(p for p in g["passages"] if "テストバッチ" in p["text"])
    pid = api.propose(project.store, "テストバッチ", lang="ja", proposed_by="agent", kind="old-spelling",
                      concept_id="batch", evidence_ids=[row["id"]])["proposal_id"]
    api.approve(project.store, pid, decided_by="Editor")
    mentions = [m for m in api.plan(project.store, "name-the-batch", "ja")["mentions"] if m["surface"] == "テストバッチ"]
    assert mentions and all(m["action"] == "review" and not m["replacement"] for m in mentions)


def test_contradicted_link_after_approval_still_needs_review(project):
    (project.root / "docs/en/length.md").write_text("Use the evaluation batch.\n\nArchive the results.")
    (project.root / "docs/ja/length.md").write_text("試験組。\n\n" + "記録" * 250 + "。")
    build(project)
    group, = api.gaps(project.store, "name-the-batch", "ja")["groups"]
    p, = [p for p in group["passages"] if p["path"] == "ja/length.md"]
    assert p["consistent"] is False
    pid = api.propose(project.store, "試験組", lang="ja", concept_id="batch", kind="old-spelling",
                      proposed_by="agent", evidence_ids=[p["id"]])["proposal_id"]
    api.approve(project.store, pid, decided_by="Reviewer")
    m, = [m for m in api.plan(project.store, "name-the-batch", "ja")["mentions"] if m["path"] == p["path"]]
    assert m["action"] == "review" and m["rule"] == "builtin/reordered"


def test_apply_reports_gaps_within_requested_path(project, spelling):
    from termline import batch
    review = Review(project, prepare(project, batch.ALL, limit="docs/ja/adopted.md")["session"])
    assert review.summary()["gap_notice"] == (
        "1 translated passage has no registered local spelling. Run review to propose and decide spellings.")


def test_review_gap_evidence_to_mcp_proposal(project, spelling):
    import asyncio
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    # Review obtains translation coverage through the workflow/CLI. Agents only
    # need the shared proposal tool to submit the attested spelling for a person.
    response = subprocess.run([sys.executable, "-m", "termline", "--project", str(project.root),
                               "gaps", "--change", "name-the-batch", "--lang", "ja", "--json"],
                              capture_output=True, text=True, check=True, timeout=30)
    group, = json.loads(response.stdout)["groups"]
    ids = [p["id"] for p in group["passages"] if spelling["text"] in p["text"]]
    assert set(ids) == set(spelling["evidence_ids"])

    async def run():
        params = StdioServerParameters(command=sys.executable,
                                       args=["-m", "termline.mcp_server", "--project", str(project.root)])
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as client:
            await client.initialize()
            tools = {t.name: t for t in (await client.list_tools()).tools}
            assert set(tools) == {"termline_lookup", "termline_check", "termline_propose"}
            assert not tools["termline_propose"].annotations.readOnlyHint
            reply = await client.call_tool("termline_propose", spelling | {"evidence_ids": ids})
            assert not reply.isError and reply.structuredContent["status"] == "pending"

    asyncio.run(run())
    assert not any(t["text"] == spelling["text"] for t in project.read("terms"))


def test_review_before_first_rename(project, spelling):
    project.save("changes", [])
    build(project)
    pid = api.propose(project.store, **spelling)["proposal_id"]
    api.approve(project.store, pid, decided_by="Editor")
    assert json.loads(project.read("proposals")[0]["change_targets"]) == {}
    change = record_rename(project, "evaluation batch", "scoring batch", "en", "Editor")
    (project.root / "docs/en/adopted.md").write_text("Prepare the scoring batch.")
    build(project)
    m, = [r for r in api.plan(project.store, change["id"])["mentions"] if r["path"] == "ja/adopted.md"]
    assert (m["surface"], m["action"], m["replacement"]) == ("試験組", "rename", "評価バッチ")


def test_start_decision_finds_gaps_for_its_concept(project, spelling):
    from termline import findings
    pid = api.propose(project.store, **spelling)["proposal_id"]
    api.approve(project.store, pid, decided_by="Editor")
    (project.root / "docs/en/standard.md").write_text("Use the scoring batch.")
    (project.root / "docs/ja/standard.md").write_text("別の名を使う。")
    build(project)
    submitted = findings.submit(project, [dict(kind="variants", definition="Examples scored together.",
        forms=[dict(lang="en", text="scoring batch"), dict(lang="en", text="evaluation batch")])])
    review = Review(project, prepare(project, submitted=submitted)["session"])
    item, = review.items
    review.decide(item, "Standards", values={"en": "scoring batch"})
    groups = review.summary()["gaps"]["groups"]
    assert {g["concept_id"] for g in groups} == {"batch"}
    assert any(p["path"] == "ja/standard.md" for g in groups for p in g["passages"])
    change, = {c["id"] for c in project.read("changes") if c["note"] == item}
    assert json.loads(project.read("proposals")[0]["change_targets"])[change] == "評価バッチ"
