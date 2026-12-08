"""Live HTTP sessions must see human decisions without reconnecting."""

import asyncio
import socket
import subprocess
import sys
import time

import pytest

from termline import api
from termline.decisions import vocabulary_edit
from termline.mcp_server import announcement_file, live_endpoint


@pytest.fixture
def http_project_server(project, tmp_path):
    pytest.importorskip("mcp")
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", 0))
        except PermissionError:
            pytest.skip("Loopback bind unavailable for the live MCP service.")
        port = sock.getsockname()[1]
    address = f"127.0.0.1:{port}"
    url = f"http://{address}/mcp"
    log = tmp_path / "agent-workflow-http.log"
    with log.open("w") as output:
        process = subprocess.Popen(
            [sys.executable, "-m", "termline", "mcp", "--project", str(project.root), "--http", address],
            stdout=output, stderr=output,
        )
        try:
            deadline = time.monotonic() + 15
            while True:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=.1):
                        break
                except OSError:
                    assert time.monotonic() < deadline and process.poll() is None, log.read_text()
                    time.sleep(.05)
            assert live_endpoint(project.store) == url
            yield url, process
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)
    assert not announcement_file(project.store).exists()


def test_live_clients_see_human_approval_and_rebuilt_vocabulary(project, http_project_server):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    url, process = http_project_server
    definition = "Measures the upper atmosphere."
    revised_definition = "An instrument carried aloft to measure pressure and temperature."

    async def call(session, name, **args):
        result = await session.call_tool(name, args)
        assert not result.isError, result.content
        return result.structuredContent

    async def exercise():
        async with streamable_http_client(url) as (a_reader, a_writer, _):
            async with ClientSession(a_reader, a_writer) as a:
                await a.initialize()
                async with streamable_http_client(url) as (b_reader, b_writer, _):
                    async with ClientSession(b_reader, b_writer) as b:
                        await b.initialize()
                        exported = {t.name: t for t in (await b.list_tools()).tools}
                        assert "termline_context" in exported
                        assert not {"termline_approve", "termline_apply", "termline_rename",
                                    "termline_review"} & exported.keys()
                        assert all(t.annotations.readOnlyHint for name, t in exported.items()
                                   if name != "termline_propose")
                        assert not exported["termline_propose"].annotations.readOnlyHint

                        # B already has an active session and has read the old graph.
                        baseline = await call(b, "termline_context", text="score guide", lang="en", detail="full")
                        assert baseline["concepts"][0]["use"] == {"en": "scoring guide"}
                        proposed = await call(
                            a, "termline_propose", text="weather balloon", definition=definition,
                            lang="en", proposed_by="writer-a",
                        )
                        assert proposed["status"] == "pending"
                        waiting = await call(b, "termline_context", text="weather balloon", lang="en", detail="full")
                        assert waiting["pending_count"] == 1
                        assert all(c["concept"] != "weather balloon" for c in waiting["concepts"])
                        assert definition not in waiting["context"]

                        # The human review API runs outside the HTTP service.
                        approved = api.approve(project.store, proposed["proposal_id"], decided_by="Human")
                        cid = approved["concept_id"]
                        lookup = await call(b, "termline_lookup", text="weather balloon", lang="en")
                        assert lookup["matches"][0]["concept_id"] == cid
                        assert lookup["matches"][0]["definition"] == definition
                        assert lookup["matches"][0]["use"]["en"] == "weather balloon"
                        context = await call(b, "termline_context", text="weather balloon", lang="en", detail="full")
                        assert context["pending_count"] == 0
                        assert context["concepts"][0]["concept_id"] == cid
                        assert context["concepts"][0]["definition"] == definition

                        # Review publishes an entirely new store file. B keeps
                        # its original ClientSession through the replacement.
                        old_inode = project.store.stat().st_ino
                        with vocabulary_edit(project, scan_corpus=True) as save:
                            concepts = project.read("concepts")
                            concept = next(c for c in concepts if c["id"] == cid)
                            concept["name"] = "atmospheric balloon"
                            concept["definition"] = revised_definition
                            save("concepts", concepts)
                            terms = project.read("terms")
                            old = next(t for t in terms if t["concept_id"] == cid and t["lang"] == "en")
                            old["status"] = "deprecated"
                            terms.append(dict(concept_id=cid, lang="en", text="atmospheric balloon",
                                              status="preferred", note="Human review", source_id=""))
                            save("terms", terms)
                        assert project.store.stat().st_ino != old_inode
                        updated = await call(b, "termline_context", text="weather balloon", lang="en", detail="full")
                        assert updated["pending_count"] == 0
                        term = next(c for c in updated["concepts"] if c["concept_id"] == cid)
                        assert term["definition"] == revised_definition
                        assert term["use"] == {"en": "atmospheric balloon"}
                        assert term["matched_forms"][0]["status"] == "deprecated"
                        lookup = await call(b, "termline_lookup", text="atmospheric balloon", lang="en")
                        assert lookup["matches"][0]["concept_id"] == cid
                        assert lookup["matches"][0]["definition"] == revised_definition
                        check = await call(a, "termline_check", text="Use a weather balloon.", lang="en")
                        assert any(f["kind"] == "deprecated" and f["suggest"] == "atmospheric balloon"
                                   for f in check["findings"])
                        assert live_endpoint(project.store) == url
                        assert process.poll() is None

    asyncio.run(asyncio.wait_for(exercise(), timeout=30))
    saved = next(p for p in project.read("proposals") if p["id"])
    assert saved["status"] == "approved" and saved["decided_by"] == "Human"
