"""Time the actual prepare command and the data served on first paint."""

import json
import shutil
import subprocess
import sys
from time import perf_counter

from termline import batch
from termline.project import Project
from termline.review import Review, prepare
from termline.review_server import ReviewPage


def test_large_review(tmp_path, capsys):
    root = tmp_path / "handbook"
    shutil.copytree("examples/quickstart/vocab", root / "vocab")
    (root / "termline.toml").write_text('[[corpus]]\nroot="docs"\nlang="en"\n')
    docs = root / "docs"
    docs.mkdir()
    for index in range(300):
        (docs / f"chapter-{index:03}.md").write_text("Review the test batch. Recall the hit rate.\n")
    (root / "elsewhere.md").touch()
    (docs / "diagram.png").touch()
    forms = [dict(text=t, lang="en") for t in ("recall", "hit rate")]
    entries = [dict(kind="variants", forms=forms, definition="Fraction of positives found.")]
    start = perf_counter()
    result = subprocess.run([sys.executable, "-m", "termline", "review", "--project", str(root),
                             "prepare", "--findings", "-"], input=json.dumps(entries),
                            text=True, capture_output=True, check=True)
    elapsed = perf_counter() - start
    project = Project(root)
    session = json.loads(result.stdout)["session"]
    start = perf_counter()
    page = ReviewPage(Review(project, session), "localhost", "token")
    code, data = page.dispatch("GET", "/token/state", page.address, None)
    payload = json.dumps(data, ensure_ascii=False).encode()
    first_data = perf_counter() - start
    assert code == 200 and data["scope"]["documents"] == 300
    assert data["scope"]["skipped"] == {"not Markdown": 1, "outside the configured folders": 1}
    assert data["items"][0]["places"] == 600
    assert all(len(f["examples"]) == 3 for f in data["items"][0]["forms"])
    with capsys.disabled():
        print(f"\n{data['scope']['documents']} Markdown documents: prepare --findings {elapsed:.3f}s; "
              f"load session, serve and encode first page data {first_data:.3f}s ({len(payload)} bytes).")
    apply = prepare(project, batch.ALL)
    assert apply["automatic"]["rename"] == 300
    if shutil.which("node") and subprocess.run(["node", "-e", "require.resolve('jsdom')"], capture_output=True).returncode == 0:
        subprocess.run(["node", "tests/review_forms.cjs", sys.executable, str(root), apply["session"], "scale"], check=True)
