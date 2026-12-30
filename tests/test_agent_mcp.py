import asyncio
import json
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

from termline import mcp_server


GUIDE = Path(__file__).resolve().parents[1] / "skills/termline/SKILL.md"
MATCH = {"concept_id": "cp", "concept": "control plane", "definition": "Manages the cluster",
         "query_status": "unknown", "use": {"en": "control plane"}, "keep_forms": ["--master"], "score": 1.0}


def fake_api(expected_store):
    api = ModuleType("termline.api")

    def lookup(store, text, lang=None, include_forms=False, *, scope="term", limit=None, max_chars=None,
               detail=None):
        assert Path(store) == expected_store and lang in (None, "en")
        if scope == "text":
            return {"matches": [MATCH], "truncated": False}
        return {"query": text, "matches": [MATCH]}

    def propose(store, text, definition="", lang=None, proposed_by=None, **spelling):
        if spelling.get("kind") == "old-spelling":
            assert spelling == dict(concept_id="role", kind="old-spelling", evidence_ids=["passage-a", "passage-b"])
            assert lang == "ja" and text == "マスター" and proposed_by == "docs-agent"
            return {"proposal_id": "p-master", "status": "pending", "similar": [], "message": "Queued for spelling review."}
        assert Path(store) == expected_store and lang == "en"
        if text == "cluster manager":
            similar = {"concept_id": "cp", "concept": "control plane", "preferred": "control plane", "score": 1.0}
            return {"proposal_id": "p-cluster", "status": "existing", "similar": [similar], "message": "Use control plane"}
        assert text == "snapshot window"
        assert "snapshot" in definition and proposed_by == "docs-agent"
        return {"proposal_id": "p-snapshot", "status": "pending", "similar": [], "message": "Awaiting approval"}

    def check(store, text, lang, path=None):
        assert Path(store) == expected_store and text.startswith("The control plane")
        assert lang == "en" and path == "docs/overview.md"
        return {"findings": [], "counts": {}}

    def check_document(store, path, lang=None, before=None):
        assert Path(store) == expected_store and path == "docs/overview.md" and lang is None and before is None
        return {"path": path, "lang": "en", "digest": "0" * 64, "findings": [], "counts": {}}

    api.lookup, api.propose, api.check = lookup, propose, check
    api.check_document = check_document
    api.agent_lookup = lookup
    return api


def test_stdio_with_guide_examples(tmp_path):
    pytest.importorskip("mcp", reason="install the agent extra for the SDK round trip")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    store = tmp_path / "team graph.db"
    store.touch()
    (tmp_path / "termline.toml").write_text('store = "team graph.db"\n', encoding="utf-8")
    # Install the fake only in the child process, then enter the real stdio CLI.
    bootstrap = """
import runpy, sys
from pathlib import Path
from termline.mcp_server import main
sys.modules["termline.api"] = runpy.run_path(sys.argv[1])["fake_api"](Path(sys.argv[2]))
sys.modules["termline.agent_lookup"] = sys.modules["termline.api"]
raise SystemExit(main(sys.argv[3:]))
"""
    params = StdioServerParameters(command=sys.executable, args=[
        "-c", bootstrap, str(Path(__file__).resolve()), str(store), "--project", str(tmp_path)
    ])
    examples = re.findall(r"`(termline_\w+)\((\{.*?\})\)`", GUIDE.read_text(encoding="utf-8"))

    async def exercise():
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
            await session.initialize()
            tools = {t.name: t for t in (await session.list_tools()).tools}
            expected_names = {"termline_" + name for name in ("lookup", "propose", "check")}
            assert set(tools) == expected_names
            assert {name for name, _ in examples} == expected_names
            assert tools["termline_lookup"].annotations.readOnlyHint
            model = fake_api(store)
            for name, example in examples:
                tool = tools[name]
                assert tool.description and tool.annotations.readOnlyHint == (name != "termline_propose")
                assert "store" not in tool.inputSchema["properties"]
                arguments = json.loads(example)
                result = await session.call_tool(name, arguments)
                assert not result.isError, result.content
                # Without text, termline_check reads the saved document.
                operation = "check_document" if name == "termline_check" and "text" not in arguments else name[9:]
                assert result.structuredContent == getattr(model, operation)(store, **arguments)
                # A client that reads only the text gets the same JSON, without indentation.
                block, = result.content
                assert json.loads(block.text) == result.structuredContent
                assert block.text == json.dumps(result.structuredContent, ensure_ascii=False, separators=(",", ":"))
                assert tool.outputSchema["type"] == "object"
            lookup = await session.call_tool("termline_lookup", {"text": "control plane"})
            assert lookup.structuredContent["matches"][0] == MATCH
            existing = await session.call_tool("termline_propose", {
                "text": "cluster manager", "definition": "Manages the cluster", "lang": "en", "proposed_by": "docs-agent"
            })
            assert existing.structuredContent["status"] == "existing"
            assert existing.structuredContent["similar"][0]["preferred"] == "control plane"
            invalid = await session.call_tool("termline_propose", {"text": "incomplete"})
            assert invalid.isError

    asyncio.run(exercise())


def test_lookup_term_and_text_scopes_over_stdio(project):
    pytest.importorskip("mcp", reason="install the agent extra for the SDK round trip")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from termline import api
    from termline.cli import lookup_forms
    from termline.task_context import MAX_INPUT_CHARS

    params = StdioServerParameters(command=sys.executable, args=[
        "-m", "termline", "mcp", "--project", str(project.root),
    ])

    async def exercise():
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
            await session.initialize()
            exported = {t.name: t for t in (await session.list_tools()).tools}
            assert set(exported) == {"termline_lookup", "termline_check", "termline_propose"}
            assert exported["termline_lookup"].inputSchema["properties"]["scope"]["enum"] == ["term", "text"]

            async def lookup(**arguments):
                result = await session.call_tool("termline_lookup", arguments)
                assert not result.isError, result.content
                return result.structuredContent

            # Exact IDs, names and definition queries keep the existing default contract.
            definition = next(c["definition"] for c in project.read("concepts") if c["id"] == "guide")
            for text in ("batch", "score guide", definition):
                assert await lookup(text=text, lang="en") == api.lookup(project.store, text, "en")
            assert await lookup(text="batch", include_forms=True) == lookup_forms(project.store, "batch")

            passage = "Use the test batch and score guide."
            result = await lookup(text=passage, lang="en", scope="text", detail="full")
            assert set(result) == {"matches", "truncated"}
            assert not result["truncated"]
            assert [m["concept_id"] for m in result["matches"]] == ["batch", "guide"]
            batch, guide = result["matches"]
            assert batch["use"] == {"en": "evaluation batch"}
            assert {"test batch archive", "--test-batch"} <= set(batch["keep_forms"])
            assert guide["definition"] == definition
            assert guide["matched_forms"] == [{"lang": "en", "text": "score guide", "status": "allowed"}]
            assert guide["relevance"]["kind"] == "registered"

            expanded = await lookup(text="score guide", scope="text", detail="full", include_forms=True)
            assert {"lang": "en", "text": "scoring guide", "status": "preferred"} in expanded["matches"][0]["forms"]
            missing = await lookup(text="score guide", lang="fr", scope="text", detail="full")
            assert missing["matches"][0]["use"] == {}
            assert missing["matches"][0]["missing_translation"] == "fr"
            fuzzy = await lookup(text="Scoring Guidebook", scope="text", detail="full")
            assert fuzzy["matches"][0]["relevance"]["kind"] == "candidate"
            assert await lookup(text="", scope="text", detail="full") == {"matches": [], "truncated": False}

            limited = await lookup(text=passage, scope="text", detail="full", limit=1)
            assert len(limited["matches"]) == 1 and limited["truncated"]
            for scope in ("term", "text"):
                tiny = await lookup(text="score guide", scope=scope, max_chars=1, **({"detail": "full"} if scope == "text" else {}))
                assert not tiny["matches"] and tiny["truncated"]
            long = await lookup(text=" " * MAX_INPUT_CHARS + "score guide", scope="text", detail="full")
            assert not long["matches"] and long["truncated"]
            # Text scope defaults to the compact detail: one line per term, with coverage.
            compact = await lookup(text="Update the test batches and the score guide.", lang="en", scope="text")
            assert set(compact) == {"context", "terms", "truncated", "coverage"}
            assert compact["terms"] == 2 and not compact["truncated"]
            assert "evaluation batch" in compact["context"] and "scoring guide" in compact["context"]
            assert compact["coverage"]["read_chars"] == compact["coverage"]["total_chars"]
            whole = await lookup(text="x " * 30_000 + "score guide", lang="en", scope="text")
            assert whole["terms"] == 1 and whole["coverage"]["read_chars"] == 60_011
            # Term scope ignores detail rather than failing an agent that asks for the compact detail.
            term = await lookup(text="score guide", lang="en")
            assert await lookup(text="score guide", lang="en", detail="compact") == term
            assert await lookup(text="score guide", lang="en", detail="compact", include_forms=True) == \
                await lookup(text="score guide", lang="en", include_forms=True)
            for invalid in ({"scope": "all"}, {"limit": -1}, {"max_chars": -1}, {"detail": "short"},
                            {"scope": "text", "include_forms": True}):
                reply = await session.call_tool("termline_lookup", {"text": passage, **invalid})
                assert reply.isError

    asyncio.run(asyncio.wait_for(exercise(), timeout=60))


def test_text_lookup_keeps_ambiguous_definitions_and_bounds_enriched_records(project):
    from termline.agent_lookup import agent_lookup
    from termline.project import build

    terms = project.read("terms")
    terms.append(dict(concept_id="gate", lang="en", text="score guide", status="allowed", note="", source_id=""))
    project.save("terms", terms)
    build(project)
    result = agent_lookup(project.store, "Update the score guide.", "en", scope="text", detail="full", include_forms=True)
    by_id = {m["concept_id"]: m for m in result["matches"]}
    assert set(by_id) == {"guide", "gate"}
    assert by_id["guide"]["definition"] != by_id["gate"]["definition"]
    assert all(m["ambiguous"] for m in by_id.values())
    assert all(m["forms"] for m in by_id.values())
    budget = len(json.dumps(result["matches"], ensure_ascii=False, separators=(",", ":"))) - 1
    bounded = agent_lookup(project.store, "score guide", "en", scope="text", detail="full", include_forms=True,
                           max_chars=budget)
    assert bounded["truncated"]
    assert len(json.dumps(bounded["matches"], ensure_ascii=False, separators=(",", ":"))) <= budget
    assert all(m == by_id[m["concept_id"]] for m in bounded["matches"])

    concepts = project.read("concepts")
    next(c for c in concepts if c["id"] == "guide")["definition"] = "A complete definition. " * 2000
    project.save("concepts", concepts)
    build(project)
    bounded = agent_lookup(project.store, "score guide", "en", scope="text", detail="full", max_chars=1000)
    assert bounded["truncated"]
    assert all(m["concept_id"] != "guide" for m in bounded["matches"])


def test_store_option_and_missing_store(tmp_path, monkeypatch):
    store = tmp_path / "terms.db"
    store.touch()
    calls = []

    class Server:
        def run(self, transport):
            calls.append(transport)

    def create(path):
        assert path == store
        return Server()

    monkeypatch.setattr(mcp_server, "create_server", create)
    assert mcp_server.main(["--store", str(store)]) == 0
    assert calls == ["stdio"]
    with pytest.raises(SystemExit) as error:
        mcp_server.main(["--store", str(tmp_path / "absent.db")])
    assert error.value.code == 2


def ungrouped(result):
    """The findings of a grouped check in their original order, from the documented sort."""
    places = []
    for number, group in enumerate(result["groups"]):
        shared = {k: v for k, v in group.items() if k not in ("spans", "lines")}
        lines = [{"line": line} for line in group["lines"]] if "lines" in group else [{}] * len(group["spans"])
        for (start, end), line in zip(group["spans"], lines, strict=True):
            places.append(((start, -end, group["kind"], number), {"start": start, "end": end, **shared, **line}))
    findings = [finding for _, finding in sorted(places, key=lambda place: place[0])]
    return {**{k: v for k, v in result.items() if k != "groups"}, "findings": findings}


def test_grouped_findings_keep_every_difference_and_the_order():
    from termline.check import group_findings

    def finding(start, end, **fields):
        return {"start": start, "end": end, "surface": "x", "kind": "deprecated", "concept_id": "a", "suggest": "y",
                "rule": "term-status", "message": "Use y.", **fields}

    alone = finding(0, 1)
    variants = [alone, *({**alone, key: value} for key, value in {
        "surface": "X", "kind": "forbidden", "concept_id": None, "suggest": None, "rule": "one-term",
        "message": "Use Y.", "action": "review", "line": 1}.items())]
    result = {"findings": sorted(variants, key=lambda f: f["kind"]), "counts": {"deprecated": 8, "forbidden": 1}}
    assert len(group_findings(result)["groups"]) == len(variants)  # One place, nine different findings.
    assert json.dumps(ungrouped(group_findings(result))["findings"]) == json.dumps(result["findings"])
    # Two concepts share a span twice, in opposite order. The list still comes back as it was.
    a, b = {"concept_id": "a"}, {"concept_id": "b"}
    findings = [finding(0, 1, **a), finding(0, 1, **b), finding(5, 6, **b), finding(5, 6, **a), finding(9, 10, **a)]
    groups = group_findings({"findings": findings, "counts": {}})["groups"]
    assert ungrouped({"groups": groups})["findings"] == findings
    assert [(g["concept_id"], g["spans"]) for g in groups] == [
        ("a", [[0, 1]]), ("b", [[0, 1], [5, 6]]), ("a", [[5, 6], [9, 10]])]
    assert group_findings({"findings": [alone], "counts": {"deprecated": 1}}) == {"counts": {"deprecated": 1}, "groups": [
        {**{k: v for k, v in alone.items() if k not in ("start", "end")}, "spans": [[0, 1]]}]}
    # A place without a line is never listed among places that have one.
    mixed = [finding(0, 1), finding(5, 6, line=2), finding(9, 10)]
    groups = group_findings({"findings": mixed, "counts": {}})["groups"]
    assert [(g["spans"], g.get("lines")) for g in groups] == [([[0, 1], [9, 10]], None), ([[5, 6]], [2])]
    assert ungrouped({"groups": groups})["findings"] == mixed
    assert group_findings({"findings": [], "counts": {}}) == {"counts": {}, "groups": []}


def test_grouped_check_is_optional_and_lossless_over_stdio(project, tmp_path):
    pytest.importorskip("mcp", reason="install the agent extra for the SDK round trip")
    from jsonschema import Draft202012Validator
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    from termline import api

    text = ("Test batch first. The test batch follows the score guide, and a test batch\nuses the QZX.\n\n"
            "Another score guide for a test batch.\n") * 5
    saved = project.root / "docs/en/long.md"
    saved.write_text(text, encoding="utf-8")
    release = project.root / "docs/en/release.md"
    original = release.read_text(encoding="utf-8")
    release.write_text(original.replace("--test-batch", "--evaluation-batch") + "\nA test batch and a test batch.\n",
                       encoding="utf-8")
    params = StdioServerParameters(command=sys.executable, args=["-m", "termline.mcp_server", "--project",
                                                                 str(project.root)], cwd=tmp_path)

    async def exercise():
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
            await session.initialize()
            tool = next(t for t in (await session.list_tools()).tools if t.name == "termline_check")
            assert tool.inputSchema["properties"]["grouped"]["default"] is False
            assert "grouped" not in tool.inputSchema.get("required", [])
            Draft202012Validator.check_schema(tool.outputSchema)

            async def check(**arguments):
                result = await session.call_tool("termline_check", arguments)
                assert not result.isError, result.content
                Draft202012Validator(tool.outputSchema).validate(result.structuredContent)
                assert json.loads(result.content[0].text) == result.structuredContent
                return result.structuredContent

            async def both(**arguments):
                flat, grouped = await check(**arguments), await check(**arguments, grouped=True)
                assert flat == await check(**arguments, grouped=False)
                assert "groups" not in flat and "findings" not in grouped
                assert ungrouped(grouped) == flat
                return flat, grouped

            flat, grouped = await both(text=text, lang="en")
            assert flat == api.check(project.store, text, "en")
            assert len(flat["findings"]) == sum(len(g["spans"]) for g in grouped["groups"]) > 4 * len(grouped["groups"])
            assert len(json.dumps(grouped)) < len(json.dumps(flat)) / 2
            assert {"Test batch", "test batch"} <= {g["surface"] for g in grouped["groups"]}
            assert [text[slice(*span)] for g in grouped["groups"] for span in g["spans"]] == [
                g["surface"] for g in grouped["groups"] for _ in g["spans"]]
            # A saved document keeps its path, language, digest and the line of every place.
            flat, grouped = await both(path="docs/en/long.md")
            assert flat == api.check_document(project.store, "docs/en/long.md")
            assert {f["line"] for f in flat["findings"]} == {line for g in grouped["groups"] for line in g["lines"]}
            # An edit's findings stand beside ordinary ones and never merge with them.
            flat, grouped = await both(path="docs/en/release.md", before=original)
            kinds = {g["kind"] for g in grouped["groups"]}
            assert "kept_spelling" in kinds and len(kinds) > 1
            assert (await both(text="", lang="en"))[1] == {"counts": {}, "groups": []}
            missing = await session.call_tool("termline_check", {"grouped": True})
            assert missing.isError and "Supply the draft as text" in missing.content[0].text

    asyncio.run(asyncio.wait_for(exercise(), timeout=120))


def test_grouped_check_without_a_project_reports_the_same_error(tmp_path):
    pytest.importorskip("mcp", reason="install the agent extra for the SDK")
    server = mcp_server.create_server(project_root=tmp_path)
    flat, grouped = (asyncio.run(server.call_tool("termline_check", {"text": "Text.", "lang": "en", "grouped": value}))
                     for value in (False, True))
    assert flat == grouped and grouped.isError and "No termline project here." in grouped.content[0].text


def test_check_reads_a_saved_document_only_without_text(project, tmp_path):
    pytest.importorskip("mcp", reason="install the agent extra for the SDK round trip")
    import hashlib
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    saved = project.root / "docs/en/saved.md"
    saved.write_text("Notes.\nRead the score guide.\n", encoding="utf-8")
    clean = project.root / "docs/en/clean.md"
    clean.write_text("Read the scoring guide.\n", encoding="utf-8")
    (project.root / "docs/en/linked.md").symlink_to(saved)
    (project.root / "docs/en/notes.txt").write_text("Read the score guide.\n", encoding="utf-8")
    (tmp_path / "outside.md").write_text("Read the score guide.\n", encoding="utf-8")
    release = project.root / "docs/en/release.md"
    original = release.read_text(encoding="utf-8")
    release.write_text(original.replace("--test-batch", "--evaluation-batch"), encoding="utf-8")
    params = StdioServerParameters(command=sys.executable, args=["-m", "termline.mcp_server", "--project",
                                                                 str(project.root)], cwd=tmp_path)

    async def exercise():
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
            await session.initialize()

            async def check(**arguments):
                return await session.call_tool("termline_check", arguments)

            def kinds(result):
                assert not result.isError, result.content
                return [(f["kind"], f["surface"]) for f in result.structuredContent["findings"]]

            # Without text, the saved document is read; its configured language is used.
            for path in ("docs/en/saved.md", str(saved)):
                result = await check(path=path)
                assert kinds(result) == [("synonym_drift", "score guide")]
                assert result.structuredContent["findings"][0]["line"] == 2
                assert result.structuredContent["path"] == "docs/en/saved.md"
                assert result.structuredContent["lang"] == "en"
                assert result.structuredContent["digest"] == hashlib.sha256(saved.read_bytes()).hexdigest()
            assert kinds(await check(path="drafts/drift.md"))  # A configured draft outside the corpus.
            # With text, the text is checked; path only says where it belongs.
            assert kinds(await check(text="Read the scoring guide.\n", lang="en", path="docs/en/saved.md")) == []
            assert kinds(await check(text="Read the score guide.\n", lang="en", path="docs/en/clean.md")) == [
                ("synonym_drift", "score guide")]
            assert kinds(await check(text="", lang="en", path="docs/en/saved.md")) == []
            assert kinds(await check(text="Read the score guide.\n", lang="en", path="docs/absent.md"))
            # A saved edit compared with the confirmed original.
            kept = await check(path="docs/en/release.md", before=original)
            assert ("kept_spelling", "evaluation-batch") in kinds(kept)
            failures = {
                "lang is required": dict(text="Read the guide.", path="docs/en/saved.md"),
                "Supply the draft as text": dict(lang="en"),
                "no saved document": dict(path="docs/en/absent.md"),
                "not a document that termline.toml manages": dict(path="README.md"),
                "Markdown documents": dict(path="docs/en/notes.txt"),
                "symbolic links": dict(path="docs/en/linked.md"),
            }
            failures["manages"] = dict(path=str(tmp_path / "outside.md"))
            for reason, arguments in failures.items():
                result = await check(**arguments)
                assert result.isError and reason in result.content[0].text, (arguments, result.content)

    asyncio.run(asyncio.wait_for(exercise(), timeout=120))
    assert release.read_text(encoding="utf-8") == original.replace("--test-batch", "--evaluation-batch")
