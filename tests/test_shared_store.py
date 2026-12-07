import asyncio
import socket
import subprocess
import sys
import time
from contextlib import ExitStack

import pytest

from termline import api
from termline.graph import connect


@pytest.mark.parametrize("same_definition", [True, False], ids=["same-meaning", "different-meanings"])
def test_two_clients_share_http_writer(project, tmp_path, same_definition):
    pytest.importorskip("mcp")
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", 0))
        except PermissionError:
            pytest.skip("Loopback bind unavailable for the live shared MCP writer.")
        port = sock.getsockname()[1]
    address = f"127.0.0.1:{port}"
    url = f"http://{address}/mcp"

    async def exercise():
        ready = asyncio.Event()
        clients = 0

        async def agent(text, author, definition):
            nonlocal clients
            async with streamable_http_client(url) as (reader, writer, _):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    clients += 1
                    if clients == 2:
                        ready.set()
                    await ready.wait()
                    reply = await session.call_tool("termline_propose", dict(
                        text=text, definition=definition, lang="EN", proposed_by=author
                    ))
                    assert not reply.isError, reply.content
                    return reply.structuredContent

        first = "Time between review sessions."
        second = first if same_definition else "A scheduled break during recording."
        a, b = await asyncio.gather(agent("Pause  interval", "alice", first),
                                    agent("ＰＡＵＳＥ interval", "bob", second))
        assert a["status"] == b["status"] == "pending"
        if same_definition:
            assert a == b
        else:
            assert a["proposal_id"] != b["proposal_id"]
        return {a["proposal_id"]: first, b["proposal_id"]: second}

    import json
    import os
    from termline.mcp_server import live_endpoint, announcement_file

    target = project.root / "docs/en/evaluation.md"
    event = dict(hook_event_name="PostToolUse", tool_name="Edit", tool_input=dict(file_path=str(target)))
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(project.root))
    def hook():
        return subprocess.run([sys.executable, "-EsB", "plugin/post_edit.py"], input=json.dumps(event), env=env,
                              text=True, capture_output=True, timeout=2, check=True).stdout
    local = hook()
    assert "Use evaluation batch" in local
    def notice():
        return subprocess.run([sys.executable, "-EsB", "plugin/notice.py"], env=env, text=True,
                              capture_output=True, timeout=2, check=True).stdout
    local_notice = notice()
    assert "/termline:apply" in json.loads(local_notice)["systemMessage"]
    log = tmp_path / "http.log"
    with ExitStack() as cleanup:
        output = cleanup.enter_context(log.open("w"))
        process = subprocess.Popen([sys.executable, "-m", "termline", "mcp", "--store",
                                    str(project.store), "--http", address], stdout=output, stderr=output)
        cleanup.callback(process.wait, timeout=10)
        cleanup.callback(process.terminate)
        deadline = time.monotonic() + 15
        while True:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                    break
            except OSError:
                assert time.monotonic() < deadline and process.poll() is None, log.read_text()
                time.sleep(0.05)
        # A live service no longer monopolizes the store between requests.
        # External human review can publish while both MCP sessions stay open.
        with connect(project.store, False) as db:
            assert db.execute("MATCH (c:Concept) RETURN count(c) AS n").fetchone()["n"] == 4
        assert live_endpoint(project.store) == url
        assert hook() == local
        assert notice() == local_notice
        submitted = asyncio.run(asyncio.wait_for(exercise(), timeout=20))
        assert api.lookup(project.store, "batch")["matches"][0]["use"]["en"] == "evaluation batch"
        assert hook() == local
        assert live_endpoint(project.store) == url
    assert not announcement_file(project.store).exists()
    with connect(project.store) as db:
        rows = db.execute("MATCH (p:Proposal) RETURN p.id AS id, p.definition AS definition")
        assert sorted((r["id"], r["definition"]) for r in rows) == sorted(submitted.items())


def test_stdio_retries_a_busy_store_and_releases_between_calls(project):
    pytest.importorskip("mcp")
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def exercise():
        params = StdioServerParameters(command=sys.executable, args=[
            "-m", "termline", "mcp", "--store", str(project.store)
        ])
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
            await session.initialize()
            with connect(project.store, False):
                busy = await session.call_tool("termline_lookup", {"text": "batch"})
                assert busy.isError and "Store is busy" in busy.content[0].text
                assert "HTTP" in busy.content[0].text
                retry = asyncio.create_task(session.call_tool("termline_lookup", {"text": "batch"}))
                await asyncio.sleep(0.15)
            result = await retry
            assert not result.isError and result.structuredContent["matches"][0]["concept_id"] == "batch"
            # A different writer can open the store while the stdio server is still alive.
            with connect(project.store, False) as db:
                assert db.execute("MATCH (c:Concept) RETURN count(c) AS n").fetchone()["n"] == 4

    asyncio.run(asyncio.wait_for(exercise(), timeout=20))


def test_writer_announcement_lifetime_and_stale_record(project, monkeypatch):
    from termline import mcp_server

    def refused(*args):
        raise ConnectionRefusedError()

    monkeypatch.setattr(mcp_server.HTTPConnection, "connect", refused)
    marker = mcp_server.announcement_file(project.store)
    with mcp_server.announce(project.store, "http://127.0.0.1:1/mcp", "this-run"):
        assert marker.is_file()
        assert mcp_server.live_endpoint(project.store) is None
    assert not marker.exists()


def test_busy_hook_uses_mcp_check_and_shared_notice(project, monkeypatch, capsys):
    import io
    import json
    from pathlib import Path

    monkeypatch.syspath_prepend(str(Path("plugin").resolve()))
    import post_edit
    import notice
    import workflows

    path = project.root / "docs/en/evaluation.md"
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(project.root))
    event = {"hook_event_name":"PostToolUse", "tool_name":"Edit", "tool_input":{"file_path":str(path)}}
    def edit():
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
        post_edit.main()
        return capsys.readouterr().out
    local_result = edit()
    calls = []
    def call(project, url, name, *, local_endpoint, **args):
        calls.append((url, name, local_endpoint, args))
        return api.check(writer_db, **args)
    monkeypatch.setattr(post_edit, "live_endpoint", lambda _: "http://127.0.0.1:1234/mcp")
    monkeypatch.setattr(notice, "live_endpoint", post_edit.live_endpoint)
    monkeypatch.setattr(workflows, "tool", call)
    with connect(project.store, False) as writer_db:
        assert edit() == local_result and "Use evaluation batch" in local_result
        assert calls == [("http://127.0.0.1:1234/mcp", "check", True,
                          {"text": path.read_text(), "lang":"en", "path":"docs/en/evaluation.md"})]
        assert notice.notice(project.root) == "A shared termline server is running; ask it for the glossary"


def test_stopping_server_preserves_newer_announcement(project):
    import json
    from termline import mcp_server

    marker = mcp_server.announcement_file(project.store)
    replacement = {"url": "http://127.0.0.1:2/mcp", "instance": "newer-run"}
    with mcp_server.announce(project.store, "http://127.0.0.1:1/mcp", "older-run"):
        marker.write_text(json.dumps(replacement), encoding="utf-8")
    assert json.loads(marker.read_text()) == replacement


READER_LOOP = """
import sys, time
from pathlib import Path
from termline import api
from termline.decisions import using_project
from termline.project import Project
project = Project(Path(sys.argv[1]))
text = Path(sys.argv[1], "docs/en/evaluation.md").read_text()
stop = time.monotonic() + float(sys.argv[2])
with using_project(project):
    while time.monotonic() < stop:
        api.check(project.store, text, "en", "docs/en/evaluation.md")
"""


def test_writers_are_not_starved_by_back_to_back_readers(project):
    from termline.decisions import using_project
    # Three hook-like processes keep opening the store for checks, back to back.
    readers = [subprocess.Popen([sys.executable, "-c", READER_LOOP, str(project.root), "6"])
               for _ in range(3)]
    try:
        time.sleep(1.5)
        with using_project(project):
            for attempt in range(4):
                began = time.monotonic()
                api.propose(project.store, f"cool-down window {attempt}", "Time a node waits before reuse.",
                            "en", "agent-2")
                proposal = next(row["id"] for row in project.read("proposals")
                                if row["text"] == f"cool-down window {attempt}")
                api.approve(project.store, proposal, decided_by="Reviewer")
                assert time.monotonic() - began < 3
    finally:
        for reader in readers:
            reader.wait(timeout=20)
    assert all(reader.returncode == 0 for reader in readers)
    assert not list(project.store.parent.glob("." + project.store.name + ".writer-*"))
