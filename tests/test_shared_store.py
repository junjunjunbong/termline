import asyncio
import socket
import subprocess
import sys
import time
from contextlib import ExitStack

import pytest
import relate

from termline import api
from termline.graph import connect


def test_two_clients_share_http_writer(project, tmp_path):
    pytest.importorskip("mcp")
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    address = f"127.0.0.1:{port}"
    url = f"http://{address}/mcp"

    async def exercise():
        ready = asyncio.Event()
        clients = 0

        async def agent(text, author):
            nonlocal clients
            async with streamable_http_client(url) as (reader, writer, _):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    clients += 1
                    if clients == 2:
                        ready.set()
                    await ready.wait()
                    reply = await session.call_tool("termline_propose", dict(
                        text=text, definition=f"Submitted by {author}", lang="EN", proposed_by=author
                    ))
                    assert not reply.isError, reply.content
                    return reply.structuredContent

        a, b = await asyncio.gather(agent("Pause  interval", "alice"), agent("ＰＡＵＳＥ interval", "bob"))
        assert a == b and a["status"] == "pending"
        return a["proposal_id"]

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
        with pytest.raises(relate.OperationalError, match="locked"):
            relate.connect(str(project.store), read_only=True)
        pid = asyncio.run(asyncio.wait_for(exercise(), timeout=20))
        with pytest.raises(ValueError, match="Store is busy.*HTTP"):
            api.lookup(project.store, "batch")
    with connect(project.store) as db:
        assert list(db.execute("MATCH (p:Proposal) RETURN p.id AS id")) == [{"id": pid}]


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
