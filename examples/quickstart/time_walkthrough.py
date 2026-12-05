"""Time the README shell block through delivery of the exported viewer data."""
import gzip
import json
import os
import shlex
import signal
import socket
import subprocess
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen


def main():
    steps = Path("README.md").read_text().split("```sh\n", 1)[1].split("\n```", 1)[0]
    commands, server = steps.rsplit("\n", 1)
    # Verify the measured responses belong to the server this script launches.
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        probe.bind(("127.0.0.1", 8473))
    started = time.monotonic()
    subprocess.run(["sh", "-ec", commands], check=True)
    process = subprocess.Popen(shlex.split(server), start_new_session=True)
    try:
        url = "http://127.0.0.1:8473/"
        deadline = time.monotonic() + 10
        while True:
            if process.poll() is not None:
                raise RuntimeError("The README web server exited before serving the viewer")
            try:
                with urlopen(url, timeout=1) as response:
                    assert b"./app.js" in response.read()
                break
            except URLError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
        with urlopen(url + "data/quickstart.json.gz", timeout=5) as response:
            data = json.loads(gzip.decompress(response.read()))
        assert [len(d["findings"]) for d in data["checks"]] == [0, 4]
        assert data["proposals"] and data["plans"]["name-the-batch"]["mentions"]
        print(f"README through served export: {time.monotonic() - started:.2f} seconds")
    finally:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
        process.wait()


if __name__ == "__main__":
    main()
