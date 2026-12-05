import hashlib
import subprocess
import sys
from pathlib import Path


def test_judge_check_runs_against_read_only_snapshot():
    store = Path("stores/k8s-current.rl")
    before = hashlib.sha256(store.read_bytes()).digest()
    result = subprocess.run([sys.executable, "examples/judge_check.py"], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.rstrip().endswith("PASS")
    assert "content/en/docs/concepts/storage/persistent-volumes.md:" in result.stdout
    assert "Source uses “evaluation batch”" in result.stdout
    assert hashlib.sha256(store.read_bytes()).digest() == before
