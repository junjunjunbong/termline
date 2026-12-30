import json
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pytest

from termline import api, proposals
from termline.cli import record_rename
from termline.graph import connect
from termline.project import build, init
from termline.review import Review, pending, prepare
from termline.review_server import ReviewPage


def queue(project, word):
    return api.propose(project.store, word, "A named interval between editorial tasks.", "en", "editor")["proposal_id"]


def review_for(project, change=None):
    snapshot = prepare(project, change)
    review = Review(project, snapshot["session"])
    entries = [{"id": i["id"], "choice": "A", "reason": "Keep the recorded wording."} for i in snapshot["items"]]
    review.suggestions(entries)
    return review


def test_git_vocabulary_reconstructs_store(project):
    root = project.root
    init(root)
    git = ["git", "-C", str(root)]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "vocab"], check=True)
    approved = queue(project, "pause interval")
    api.approve(project.store, approved)
    rejected = queue(project, "tally interval")
    proposals.reject(project.store, rejected)
    queue(project, "night editor")
    decision = record_rename(project, "release gate", "release criterion", "en", "Handbook team")
    build(project)
    review = review_for(project, "name-the-batch")
    site = next(i for i in review.items.values() if i["lang"] == "en")
    review.decide(site["id"], "A")

    def snapshot():
        with connect(project.store) as db:
            pending_list = pending(db)
        return (api.lookup(project.store, "pause interval", "en"),
                api.check(project.store, (root / site["path"]).read_text(), "en", site["path"]),
                api.plan(project.store, "name-the-batch"), api.plan(project.store, decision["id"]), pending_list)
    before = snapshot()
    assert before[0]["matches"][0]["query_status"] == "preferred"
    assert not any(f["surface"] == "test batch" for f in before[1]["findings"])
    kept = next(m for m in before[2]["mentions"] if m["id"] == site["id"])
    assert kept["action"] == "keep" and kept["rule"] == "human/keep"
    project.store.unlink()
    build(project)
    assert snapshot() == before
    assert any(n["label"] == "PassageDecision" and n["action"] == "keep"
               for n in api.why(project.store, site["id"])["nodes"])
    assert queue(project, "tally interval") == rejected
    body = (root / site["path"]).read_text()
    for path, text in (("other.md", body), (site["path"], body.replace("its owner", "an owner"))):
        assert any(f["surface"] == "test batch" for f in api.check(project.store, text, "en", path)["findings"])
    assert not any(f["surface"] == "test batch" for f in api.check(project.store, body, "en", root/site["path"])["findings"])
    diff = subprocess.check_output([*git, "diff", "--", "vocab"], text=True)
    for row in ("pause interval", "approved", "tally interval", "rejected", "night editor", "pending",
                "release criterion", "Handbook team", site["sentence"], site["path"], "keep"):
        assert row in diff
    assert all(str(root) not in p.read_text() for p in project.vocab.glob("*.csv"))


def test_existing_start_proposal_with_multiple_authors(project):
    def submit(term, author):
        reply = api.propose(project.store, term, "", "en", author)
        assert reply["status"] == "existing"
        return reply["proposal_id"]

    pid = submit("evaluation batch", "termline:start")
    assert submit("evaluation batch", "editor") == pid
    submit("scoring guide", "termline:starter")
    card, = prepare(project)["items"]
    assert (card["id"], card["kind"], card["proposed_by"]) == (pid, "new", "termline:start; editor")
    session = review_for(project)
    session.decide(pid, "Reject")
    assert prepare(project)["items"] == []


def test_all_proposal_buttons_and_access(project):
    ids = [queue(project, text) for text in ("night relay", "review bell", "folio hour", "paper shift", "mark clock")]
    review = review_for(project)
    page = ReviewPage(review, "127.0.0.1:1234", "test-token")
    origin = page.origin
    def send(action, body, token="test-token", host=page.address, source=origin):
        return page.dispatch("POST", "/" + token + "/" + action, host, source, body)
    assert send("accept-all", {}, token="wrong")[0] == 403
    assert send("accept-all", {}, host="foreign.invalid")[0] == 403
    assert send("accept-all", {}, source="http://foreign.invalid")[0] == 403
    assert send("accept-all", {}, source=None)[0] == 403
    assert send("decision", {"id":"missing", "choice":"A"})[0] == 400
    assert not review.state()["saved"]
    with pytest.raises(ValueError):
        review.suggestions([{"id":"missing", "choice":"B", "reason":"Choose B."}])
    status, summary = send("finish", {})
    assert status == 200 and summary["left_for_later"] == len(ids)
    assert "Nothing in the documents changed" in summary["message"]
    assert send("decision", {"id":ids[0],"choice":"A"})[0] == 200
    assert send("decision", {"id":ids[1],"choice":"B"})[0] == 200
    assert send("decision", {"id":ids[2],"choice":"Reject"})[0] == 200
    assert send("decision", {"id":ids[3],"choice":"Edit","text":"mark period","definition":"Time to mark a draft.",
                             "concept":"guide"})[0] == 200
    result = review.accept_all()
    assert set(result["saved"]) == set(ids)
    assert result["saved"][ids[4]]["decision"] == "add"
    assert result["saved"][ids[3]]["edited_text"] == "mark period"
    assert result["saved"][ids[3]]["decision"] == "edit-merge"
    assert result["saved"][ids[1]]["concept_id"] == review.items[ids[1]]["nearest"]["id"]
    assert send("finish", {})[0] == 200 and page.finished
    project.store.unlink()
    build(project)
    assert api.lookup(project.store, "mark period", "en")["matches"][0]["concept_id"] == "guide"


def test_custom_new_and_empty_nearest(tmp_path, monkeypatch):
    from termline.project import Project
    # Like the project fixture: the reviewer comes from an isolated Git identity, not the machine's.
    config = tmp_path / "test.gitconfig"
    config.write_text("[user]\n\tname = Test Reviewer\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    root = tmp_path / "empty"
    init(root)
    p = Project(root)
    build(p)
    pid = queue(p, "term")
    review = review_for(p)
    assert review.items[pid]["nearest"] is None
    with pytest.raises(ValueError):
        review.decide(pid, "B")
    result = review.chat('1 edit {"text":"집계 시간","definition":"Time spent tallying.","concept":null}')
    assert result["saved"][pid]["decision"] == "edit-add"
    p.store.unlink()
    build(p)
    match = api.lookup(p.store, "집계 시간")["matches"][0]
    assert match["definition"] == "Time spent tallying."


def test_numbered_proposal_decisions(project):
    for word in ("night relay", "review bell", "folio hour"):
        queue(project, word)
    review = review_for(project)
    with pytest.raises(ValueError, match="No such concept"):
        review.chat("1 approve, 2 merge into missing")
    assert not review.state()["saved"]
    result = review.chat("1 approve, 2 merge into guide, 3 reject")
    rows = [result["saved"][key] for key in review.items]
    assert [r["decision"] for r in rows] == ["add", "merge", "reject"]
    assert rows[1]["concept_id"] == "guide"


def test_scoped_spelling_with_sentence_punctuation():
    from termline.passages import Sentences
    text = "The U.S. team signed. The U.S. team signed."
    sentences = Sentences(text)
    scopes = [sentences.location("report.md", "en", offset, "U.S. team")
              for offset in (text.index("U.S."), text.rindex("U.S."))]
    assert all(r["sentence"] == "The U.S. team signed." and r["occurrences"] == 2 for r in scopes)
    assert scopes[0]["scope"] != scopes[1]["scope"]


def test_busy_review_reports_one_line(project, monkeypatch):
    monkeypatch.setattr("termline.graph.WAIT", 0.2)
    review = review_for(project)
    page = ReviewPage(review, "127.0.0.1:1234", "local-token")
    with connect(project.store, False) as db:
        db.execute("BEGIN EXCLUSIVE")
        status, response = page.dispatch("GET", page.prefix+"state", page.address, None)
        assert status == 400 and "Store is busy" in response["error"]
        assert len(response["error"].splitlines()) == 1


def test_legacy_adoption_survives_next_rename(project):
    terms = project.read("terms")
    for t in terms:
        if t["text"] == "evaluation batch":
            t["status"] = "allowed"
        if t["text"] == "test batch":
            t["status"] = "preferred"
    project.save("terms", terms)
    build(project)
    original = api.plan(project.store, "name-the-batch")
    record_rename(project, "evaluation batch", "evaluation group", "en", "Handbook team")
    project.store.unlink()
    build(project)
    assert api.plan(project.store, "name-the-batch") == original


def test_rename_choices_before_chat_apply(project):
    review = review_for(project, "name-the-batch")
    before = {p: p.read_bytes() for p in (project.root/"docs").rglob("*.md")}
    en = next(i for i in review.items.values() if i["lang"] == "en")
    ko = next(i for i in review.items.values() if i["lang"] == "ko")
    assert ko["english"] and ko["why"]["edges"] and ko["reason"]
    review.decide(ko["id"], "B")
    assert prepare(project, "name-the-batch")["automatic"] == review.snapshot["automatic"]
    number = list(review.items).index(en["id"]) + 1
    result = review.chat(f"{number} change to pilot cohort")
    assert result["saved"][en["id"]]["replacement"] == "pilot cohort"
    assert before == {p:p.read_bytes() for p in before}
    preview = review.summary()
    assert not preview["remaining"] and preview["kept"]
    assert all(r["surface"] in r["sentence"] and r["replacement"] in r["after"] for r in preview["changes"])
    with pytest.raises(ValueError):
        review.summary("stale")
    assert before == {p:p.read_bytes() for p in before}
    project.store.unlink()
    build(project)
    result = review.summary(preview["token"])
    assert all(row["added"] and row["removed"] for row in result["diff_summary"])
    assert "pilot pilot cohort" in (project.root/en["path"]).read_text()
    assert ko["replacement"] in (project.root/ko["path"]).read_text()


def test_local_page_socket(project):
    pid = queue(project, "review window")
    review = review_for(project)
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", 0))
        except PermissionError:
            pytest.skip("Loopback bind unavailable on this host.")
    base = [sys.executable, "-m", "termline", "review", "--project", str(project.root)]
    opened = subprocess.run([*base, "open", str(review.directory), "--no-browser"], text=True,
                            capture_output=True, check=True, timeout=15)
    url = json.loads(opened.stdout)["url"]
    origin = url.rsplit("/", 2)[0]
    def post(path, data, source=origin):
        req = Request(url + path, json.dumps(data).encode(), {"Origin":source,"Content-Type":"application/json"})
        with urlopen(req, timeout=4) as response:
            return json.load(response)
    with urlopen(url, timeout=4) as response:
        assert "Accept all agent suggestions" in response.read().decode()
    with pytest.raises(HTTPError) as err:
        post("accept-all", {}, "http://foreign.invalid")
    assert err.value.code == 403
    try:
        result = post("decision", {"id":pid,"choice":"Reject"})
        assert result["saved"][pid]["status"] == "rejected"
    finally:
        post("finish", {})
    assert "rejected" in (project.vocab/"proposals.csv").read_text()
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        try:
            urlopen(url, timeout=.2).close()
        except (URLError, OSError):
            break
    else:
        pytest.fail("Finish did not close the socket")


@pytest.mark.parametrize("combined", [False, True])
def test_apply_evidence_and_undo_automatic_keep(project, combined):
    from termline import batch
    from termline.cli import evidence_text

    change = batch.ALL if combined else "name-the-batch"
    review = Review(project, prepare(project, change)["session"])
    page = ReviewPage(review, "localhost", "token")
    row = next(i for i in review.rows.values() if i.get("group") == "Translation of a source using the new name")
    source_step, uses_step = row["steps"]
    assert "docs/en/evaluation.md:" in source_step and "paired by" in source_step
    assert "evaluation batch" in uses_step
    assert any(i["group"] == "Protected spelling" for i in review.rows.values())
    code, graph = page.dispatch("POST", "/token/evidence", page.address, page.origin, {"id": row["id"]})
    assert code == 200 and graph["text"] == evidence_text(api.why(project.store, row.get("mention_id", row["id"])))
    before = review.summary()
    review.decide(row["id"], "A")
    assert review.state()["saved"][row["id"]]["action"] == "keep"
    assert "REVIEWED_BY" in review.evidence_text(row["id"])
    assert len(review.summary()["changes"]) == len(before["changes"]) - 1
    with pytest.raises(ValueError):
        review.decide(row["id"], "A")
    review.undo(row["id"])
    assert review.summary()["changes"] == before["changes"]


def test_finish_partial_apply_leaves_undecided_passages(project, monkeypatch):
    from termline import batch
    from pathlib import Path

    session = Review(project, prepare(project, batch.ALL)["session"])
    first, *later = session.items.values()
    session.decide(first["id"], "A")
    preview = session.summary()
    assert preview["left_for_later"] == len(later) and preview["decided"] == 1
    assert "Run review again" in preview["message"] and "confirm the preview" in preview["message"]
    assert preview["resume"] == "review"
    assert len(project.read("passages")) == 1
    session.summary(preview["token"])
    reopened = prepare(project, batch.ALL)
    # The places left for later wait for the next review; nothing announces them.
    assert {(i["path"], i["sentence"]) for i in later} == {(i["path"], i["sentence"]) for i in reopened["items"]}


def test_demo_uses_disposable_quickstart(monkeypatch):
    import runpy
    from pathlib import Path

    seen = []
    def inspect(review, browser):
        seen.append(review.project.root)
        assert not browser and review.project.root.resolve() != Path("examples/quickstart").resolve()
        assert review.project.store.is_file()
        assert review.items and review.rows
        raise KeyboardInterrupt

    monkeypatch.setattr("termline.review_server.serve", inspect)
    demo = runpy.run_path("examples/quickstart/review_demo.py")
    demo["main"](["--no-browser"])
    assert len(seen) == 1 and not seen[0].exists()


@pytest.mark.parametrize("combined", [False, True])
def test_review_decide_attributes_passage(project, combined, monkeypatch, capsys):
    from termline import batch
    from termline.review_server import main

    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(project.root / "empty.gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    review = Review(project, prepare(project, batch.ALL if combined else "name-the-batch")["session"])
    assert review.reviewer() == ""
    main(["--project", str(project.root), "decide", review.directory.name,
          "--line", "1 keep", "--decided-by", "Handbook editor"])
    capsys.readouterr()
    choice, = project.read("passages")
    assert choice["decided_by"] == "Handbook editor"
    assert (project.vocab / "passages.csv").read_text().splitlines()[0].endswith(",decided_by")
    review.undo(next(iter(review.items)))
    assert not project.read("passages")


@pytest.mark.parametrize("prefix", [None, "byte code"])
def test_page_server_keeps_the_bytecode_choice(project, tmp_path, monkeypatch, prefix):
    """The plugin's folder is left as installed, and its cache folder also serves the page's own process."""
    from termline.review_server import launch

    session = prepare(project)["session"]
    started = []
    monkeypatch.setattr(sys, "pycache_prefix", prefix and str(tmp_path / prefix))
    monkeypatch.setattr("termline.review_server.subprocess.Popen",
                        lambda args, **options: started.append(args) or (_ for _ in ()).throw(OSError("not started")))
    with pytest.raises(OSError, match="not started"):
        launch(project, session, False)
    flags = started[0][1:started[0].index("-m")]
    assert flags == (["-Es", "-X", f"pycache_prefix={tmp_path / prefix}"] if prefix else ["-Es", "-B"])


def test_no_browser_demo_stops_on_interrupt(tmp_path):
    import os
    import selectors
    import signal

    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", 0))
        except PermissionError:
            pytest.skip("Loopback bind unavailable for the no-browser review demo.")
    env = {**os.environ, "TMPDIR": str(tmp_path)}
    demo = subprocess.Popen([sys.executable, "examples/quickstart/review_demo.py", "--no-browser"],
                            stdout=subprocess.PIPE, text=True, env=env)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(demo.stdout, selectors.EVENT_READ)
            assert selector.select(timeout=8), "The demo did not print a URL."
            url = json.loads(demo.stdout.readline())["url"]
        with urlopen(url + "state", timeout=3) as page:
            assert json.load(page)["mode"] == "documents"
        assert list(tmp_path.glob("termline-review-*"))
        demo.send_signal(signal.SIGINT)
        assert demo.wait(timeout=5) == 0
        assert not list(tmp_path.glob("termline-review-*"))
    finally:
        if demo.poll() is None:
            demo.terminate()
            demo.wait(timeout=5)
        demo.stdout.close()
