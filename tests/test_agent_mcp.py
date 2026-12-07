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
MENTION = {"id": "m-6d2369ba901337a3118c", "lang": "ko", "path": "docs/storage.md", "line": 3,
           "col": 1, "surface": "마스터", "action": "rename", "concept": "cp",
           "rule": "prose", "replacement": "컨트롤 플레인"}


def fake_api(expected_store):
    api = ModuleType("termline.api")

    def lookup(store, text, lang=None):
        assert Path(store) == expected_store and lang in (None, "en")
        return {"query": text, "matches": [MATCH]}

    def gaps(store, change_id=None, lang=None, limit=50):
        assert Path(store) == expected_store and change_id == "master=control plane" and lang == "ja"
        return {"groups": []}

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

    def plan(store, change_id, lang=None):
        assert Path(store) == expected_store and change_id == "master=control plane" and lang == "ko"
        return {"change": change_id, "rev": "fixture", "counts": {"ko": {"rename": 1}}, "mentions": [MENTION]}

    def why(store, mention_id):
        assert Path(store) == expected_store and mention_id == MENTION["id"]
        return {"nodes": [{"label": "Mention", "id": mention_id}, {"label": "Rule", "id": "prose"}],
                "edges": [{"from": ["Mention", mention_id], "rel": "DECIDED_BY", "to": ["Rule", "prose"]}]}

    api.lookup, api.propose, api.check, api.plan, api.why = lookup, propose, check, plan, why
    api.gaps = gaps
    return api


def test_stdio_with_guide_examples(tmp_path):
    pytest.importorskip("mcp", reason="install the agent extra for the SDK round trip")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    store = tmp_path / "team graph.rl"
    store.touch()
    (tmp_path / "termline.toml").write_text('store = "team graph.rl"\n', encoding="utf-8")
    # Install the fake only in the child process, then enter the real stdio CLI.
    bootstrap = """
import runpy, sys
from pathlib import Path
from termline.mcp_server import main
sys.modules["termline.api"] = runpy.run_path(sys.argv[1])["fake_api"](Path(sys.argv[2]))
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
            expected_names = {"termline_" + name for name in ("lookup", "gaps", "propose", "check", "plan", "why")}
            assert set(tools) == expected_names | {"termline_context"}
            assert {name for name, _ in examples} == expected_names
            assert tools["termline_context"].annotations.readOnlyHint
            model = fake_api(store)
            for name, example in examples:
                tool = tools[name]
                assert tool.description and tool.annotations.readOnlyHint == (name != "termline_propose")
                assert "store" not in tool.inputSchema["properties"]
                arguments = json.loads(example)
                result = await session.call_tool(name, arguments)
                assert not result.isError, result.content
                assert result.structuredContent == getattr(model, name.removeprefix("termline_"))(store, **arguments)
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


def test_store_option_and_missing_store(tmp_path, monkeypatch):
    store = tmp_path / "terms.rl"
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
        mcp_server.main(["--store", str(tmp_path / "absent.rl")])
    assert error.value.code == 2
