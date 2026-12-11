"""The browser review page (web/review.html) answers from a recording of the real review server."""

import gzip
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("export_review_demo", ROOT / "web" / "tools" / "export_review_demo.py")
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)


def recorded(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def test_browser_page_is_the_shipped_review_page_plus_its_recording():
    assert (ROOT / "web" / "review.html").read_text(encoding="utf-8") == export.page()


def test_recording_matches_the_review_server():
    # The Quickstart documents, vocabulary or review code changed: rerun web/tools/export_review_demo.py.
    assert json.loads(json.dumps(export.export())) == recorded(export.OUT)


# The first wording has none of the registered Korean forms, so the server reports a gap; the second has one.
@pytest.mark.parametrize("wording", ["검증 세트", "새 평가 묶음"])
def test_written_wording_matches_the_review_server(tmp_path, wording):
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require.resolve('jsdom')"], capture_output=True, check=False).returncode:
        pytest.skip("Expose jsdom through NODE_PATH to drive the browser review page.")
    name = "Dana Kim"
    shown = json.loads(subprocess.run([node, str(ROOT / "web" / "tools" / "check_review_demo.cjs"), name, wording],
                                      check=True, capture_output=True, text=True, timeout=120).stdout)

    # The same decisions on the real server: change the English passage, write the Korean wording,
    # and keep the Japanese sentence that would be renamed automatically.
    pristine, session = export.prepared(tmp_path)
    root, review = export.opened(pristine, session, tmp_path, "server")
    state = review.state()
    english, korean = state["items"]
    japanese = next(r for r in state["automatic_rows"] if r["action"] == "rename" and r["lang"] == "ja")
    review.decide(english["id"], "B")
    review.decide(korean["id"], "Edit", text=wording)
    review.decide(japanese["id"], "A")
    after = review.state()
    evidence = {row["id"]: review.evidence_text(row["id"]) for row in [*after["items"], *after["automatic_rows"]]}
    finish = review.summary()
    applied = review.summary(apply_token=finish["token"])

    assert shown["reviewer"] == name and shown["counter"] == "3 / 3 decided"
    assert shown["notice"] == (f"{finish['decided']} decided, {finish['left_for_later']} left for later. "
                               "Approve the diff below to write the documents.")
    assert shown["preview"] == [[c["sentence"], c["after"]] for c in finish["changes"]]
    assert shown["kept"] == f"{len(finish['kept'])} kept unchanged"
    assert shown["diff"] == export.diff_text(root)
    assert shown["gap"] == ("termline also reports: " + applied["gap_notice"] if "gap_notice" in applied else "")
    # The server records its own reviewer; the page records the name entered on it.
    person = json.dumps(export.PLACEHOLDER)
    assert shown["evidence"] == {k: v.replace('"decided_by":' + person, '"decided_by":' + json.dumps(name))
                                 for k, v in evidence.items()}
    assert {k: {**v, "decided_by": export.PLACEHOLDER} for k, v in shown["saved"].items()} == after["saved"]
