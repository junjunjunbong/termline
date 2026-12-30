import asyncio
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from zipfile import ZipFile

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from termline.graph import connect


ROOT = Path(__file__).resolve().parents[1]
MARKET = ROOT / ".claude-plugin/marketplace.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def installed(tmp_path_factory):
    source = ROOT / read_json(MARKET)["plugins"][0]["source"]
    scratch = tmp_path_factory.mktemp("plugin install")
    # Opt in to testing a published GitHub marketplace/ref; ordinary CI uses this checkout.
    marketplace = os.environ.get("TERMLINE_TEST_MARKETPLACE_SOURCE")
    if not shutil.which("claude"):
        if marketplace:
            pytest.fail("TERMLINE_TEST_MARKETPLACE_SOURCE requires the Claude Code CLI.")
        # Exercise the same detached layout on development hosts without Claude Code.
        return shutil.copytree(source, scratch / "cache", ignore=shutil.ignore_patterns("__pycache__"))
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR") if k in os.environ}
    env.update(CLAUDE_CONFIG_DIR=str(scratch / "claude"), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")

    def cli(*args):
        return subprocess.run(["claude", "plugin", *args], env=env, cwd=scratch, check=True,
                              capture_output=True, text=True, timeout=120 if marketplace else 30).stdout

    cli("marketplace", "add", marketplace or str(ROOT))
    cli("install", "termline@termline")
    record = next(entry for entry in json.loads(cli("list", "--json")) if entry["id"] == "termline@termline")
    assert record["enabled"]
    return Path(record["installPath"])


def plugin_command(installed, entry):
    return [entry["command"], *(arg.replace("${CLAUDE_PLUGIN_ROOT}", str(installed)) for arg in entry["args"])]


def hook_entry(installed, event):
    return read_json(installed / "hooks/hooks.json")["hooks"][event][0]["hooks"][0]


def server_entry(installed):
    return read_json(installed / ".claude-plugin/plugin.json")["mcpServers"]["termline"]


def environment(installed, project_dir, data):
    env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR",
                                      "XDG_CACHE_HOME", "HF_HOME") if k in os.environ}
    return {**env, "CLAUDE_PROJECT_DIR": str(project_dir), "CLAUDE_PLUGIN_DATA": str(data),
            "CLAUDE_PLUGIN_ROOT": str(installed)}


@pytest.fixture(scope="module")
def dependencies(installed, tmp_path_factory):
    root = tmp_path_factory.mktemp("session")
    (root / "termline.toml").touch()
    data = root / "plugin data"
    subprocess.run(plugin_command(installed, hook_entry(installed, "SessionStart")), cwd=root,
                   env=environment(installed, root, data), check=True, timeout=120)
    return data


def test_package(installed):
    market = read_json(MARKET)
    entry, = market["plugins"]
    source = ROOT / entry["source"]
    manifest = read_json(source / ".claude-plugin/plugin.json")
    assert entry["name"] == market["name"] == manifest["name"] == "termline"
    assert (source / "skills/termline/SKILL.md").samefile(ROOT / "skills/termline/SKILL.md")
    assert (installed / "skills/termline/SKILL.md").read_bytes() == (ROOT / "skills/termline/SKILL.md").read_bytes()
    assert {p.stem for p in (installed / "commands").glob("*.md")} == {"start", "review", "rename"}
    assert not {"data", "stores", "eval", "web", ".venv"} & {p.name for p in installed.iterdir()}
    hooks = read_json(installed / "hooks/hooks.json")["hooks"]
    # The same lifecycle events and tools as a project installation for Claude Code.
    from termline.install import hook_configuration
    project_hooks = hook_configuration("claude-code", ROOT)
    assert set(hooks) == set(project_hooks)
    for event in ("PreToolUse", "PostToolUse"):
        assert hooks[event][0]["matcher"] == project_hooks[event][0]["matcher"]
    matcher = hooks["PostToolUse"][0]["matcher"]
    assert all(re.fullmatch(matcher, name) for name in ("Write", "Edit", "MultiEdit", "Bash"))
    assert not re.fullmatch(matcher, "Read")
    for command in (hook_entry(installed, "PostToolUse"), hook_entry(installed, "SessionStart"), server_entry(installed)):
        assert Path(plugin_command(installed, command)[1]).is_file()


def test_wheel_from_source_distribution(tmp_path):
    # A second link to the core inside the marketplace must not move it in the wheel.
    subprocess.run(["uv", "build", "--out-dir", str(tmp_path)], cwd=ROOT, check=True, timeout=120)
    wheel, = tmp_path.glob("*.whl")
    with ZipFile(wheel) as package:
        assert package.read("termline/api.py") == (ROOT / "termline/api.py").read_bytes()
        assert package.read("termline/_agent_skill.md") == (ROOT / "skills/termline/SKILL.md").read_bytes()


def lifecycle(installed, data, root, event, *, session="plugin-session", cwd=None, **fields):
    """Send one lifecycle event to the plugin's hook, as Claude Code does."""
    payload = {"hook_event_name": event, "session_id": session, "cwd": str(cwd or root), **fields}
    command = plugin_command(installed, hook_entry(installed, "Stop"))
    started = time.monotonic()
    result = subprocess.run(command, cwd=installed, env=environment(installed, root, data),
                            input=json.dumps(payload), capture_output=True, text=True, timeout=12)
    assert time.monotonic() - started < 8
    assert result.returncode == 0 and result.stderr == ""
    return json.loads(result.stdout) if result.stdout.strip() else {}


def said(result):
    return "\n".join(filter(None, [result.get("reason"), result.get("systemMessage"),
                                   result.get("hookSpecificOutput", {}).get("additionalContext")]))


def documents(root):
    return {p: p.read_bytes() for p in root.rglob("*") if p.is_file() and ".cache" not in p.relative_to(root).parts}


def bytecode(folder):
    return {p.relative_to(folder) for p in folder.rglob("*.pyc")}


def edit(installed, data, root, path, content, cwd=None, session="plugin-session"):
    """One agent turn that writes `content` to `path`; returns what the hook tells the agent."""
    lifecycle(installed, data, root, "UserPromptSubmit", prompt=f"Update {path.name}.", session=session)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    before = documents(root)
    feedback = lifecycle(installed, data, root, "PostToolUse", tool_name="Write", session=session, cwd=cwd,
                         tool_input={"file_path": str(path), "content": content})
    assert documents(root) == before  # Hooks advise; they never edit documents.
    return said(feedback)


def inject(root, mode):
    with (root / "termline.toml").open("a", encoding="utf-8") as config:
        config.write(f'\n[agent]\ncontext_injection = "{mode}"\n')


def test_turn_context_and_edit_feedback(installed, dependencies, project):
    from termline import api
    from termline.agent_hooks import ACTIVE

    root = project.root
    request = "Update docs/en/evaluation.md with the score guide."
    # By default the vocabulary is looked up on demand: nothing is added to a request.
    assert said(lifecycle(installed, dependencies, root, "SessionStart", session="on demand")) == ACTIVE
    assert lifecycle(installed, dependencies, root, "UserPromptSubmit", prompt=request, session="on demand") == {}
    inject(root, "auto")
    api.propose(project.store, "ink pulse", "A brief flash of ink.", "en", "writer")
    started = said(lifecycle(installed, dependencies, root, "SessionStart"))
    assert started.startswith(ACTIVE) and "No relevant approved terms" in started
    reply = lifecycle(installed, dependencies, root, "UserPromptSubmit", prompt=request)
    prompt = said(reply)
    assert "scoring guide" in prompt and "termline is connected" not in prompt and "before finishing" not in prompt
    assert "systemMessage" not in reply  # Pending proposals wait for review without a notice.
    target = root / "docs/en/new draft.md"
    feedback = edit(installed, dependencies, root, target, (root / "drafts/drift.md").read_text(), cwd=target.parent)
    for phrase in ("docs/en/new draft.md", "Use scoring guide", "Use evaluation batch"):
        assert phrase in feedback
    korean = root / "docs/ko/evaluation.md"
    assert "평가 묶음" in edit(installed, dependencies, root, korean, korean.read_text() + "\n시험 묶음을 확인한다.\n",
                             session="korean")
    clean = edit(installed, dependencies, root, root / "docs/en/clean.md", (root / "drafts/clean.md").read_text(),
                 session="clean")
    assert clean == ""  # A passing check is silent.
    assert lifecycle(installed, dependencies, root, "Stop", session="clean") == {}
    stopped = said(lifecycle(installed, dependencies, root, "Stop"))
    assert "Use scoring guide" in stopped


def test_filtered_edits(installed, dependencies, project):
    root = project.root
    draft = (root / "drafts/drift.md").read_text()
    (root / "docs/en/link.md").symlink_to(root / "drafts/drift.md")
    for n, relative in enumerate(("docs/en/notes.txt", "docs/unmapped.md", "drafts/drift.md")):
        assert edit(installed, dependencies, root, root / relative, draft, session=f"filtered-{n}") == ""


def test_hook_is_silent_outside_a_termline_project(installed, tmp_path):
    data = tmp_path / "plugin data"
    assert lifecycle(installed, data, tmp_path, "SessionStart") == {}
    assert lifecycle(installed, data, tmp_path, "Stop") == {}
    assert not data.exists()


def test_bytecode_stays_in_the_plugin_data_folder(installed, dependencies, project, tmp_path):
    root = project.root
    # Installed plugins can be read-only, and an environment provisioned earlier has no cache yet.
    data = tmp_path / "plugin data"
    data.mkdir()
    (data / "venv").symlink_to(dependencies / "venv")
    before = bytecode(installed), bytecode(root)

    def checked(session):
        feedback = edit(installed, data, root, root / "docs/en/draft.md", "Start the test batch.\n", session=session)
        (root / "docs/en/draft.md").unlink()
        return feedback

    first = checked("cold")
    assert "Use evaluation batch" in first and checked("warm") == first
    assert flow(installed, data, root, "lookup", "score guide")["matches"][0]["use"]["en"] == "scoring guide"
    assert (bytecode(installed), bytecode(root)) == before
    cached = data / "pycache" / installed.resolve().relative_to("/") / "termline"
    assert {"agent_hooks", "workflow"} <= {p.name.split(".")[0] for p in cached.glob("*.pyc")}
    # An older or damaged cache never decides what runs.
    for file in cached.glob("*.pyc"):
        file.write_bytes(b"damaged")
    assert checked("damaged") == first


def test_hook_without_a_plugin_data_folder(installed, project):
    env = environment(installed, project.root, "")
    command = plugin_command(installed, hook_entry(installed, "Stop"))
    for env in (env, {k: v for k, v in env.items() if k != "CLAUDE_PLUGIN_DATA"}):
        before = bytecode(installed), bytecode(project.root)
        result = subprocess.run(command, cwd=installed, env=env, input="{}", capture_output=True, text=True, timeout=12)
        # No environment was provisioned there, so no Python starts.
        assert result.stdout == "" and (bytecode(installed), bytecode(project.root)) == before
        assert (result.returncode == 0) == ("CLAUDE_PLUGIN_DATA" in env)


def test_project_in_a_folder_of_the_open_project(installed, dependencies, project):
    open_folder = project.root.parent / "workspace"
    open_folder.mkdir()
    nested = open_folder / "handbook"
    project.root.rename(nested)
    marker = open_folder / ".cache/termline-review/active-project"
    marker.parent.mkdir(parents=True)
    marker.write_text("handbook")
    inject(nested, "auto")
    prompt = said(lifecycle(installed, dependencies, open_folder, "UserPromptSubmit", prompt="Use the score guide."))
    assert "scoring guide" in prompt and "Checks did not run" not in prompt
    target = nested / "docs/en/draft.md"
    assert "Use evaluation batch" in edit(installed, dependencies, open_folder, target, "Start the test batch.\n",
                                          session="nested")
    assert (nested / ".cache/termline-agent/sessions").is_dir()


def test_installed_server(installed, project, tmp_path):
    command, *args = plugin_command(installed, server_entry(installed))
    params = StdioServerParameters(command=command, args=args, cwd=tmp_path,
                                   env=environment(installed, project.root, tmp_path / "cold start"))

    async def exercise():
        async with stdio_client(params) as (reader, writer), ClientSession(reader, writer) as session:
            await session.initialize()
            names = {tool.name for tool in (await session.list_tools()).tools}
            assert names == {"termline_lookup", "termline_propose", "termline_check"}
            result = await session.call_tool("termline_lookup", {"text": "score guide", "lang": "en"})
            assert not result.isError
            assert result.structuredContent["matches"][0]["use"]["en"] == "scoring guide"
            saved = await session.call_tool("termline_check", {"path": "docs/en/evaluation.md"})
            assert not saved.isError, saved.content
            assert saved.structuredContent["path"] == "docs/en/evaluation.md"
            assert saved.structuredContent["lang"] == "en" and saved.structuredContent["findings"]
            outside = await session.call_tool("termline_check", {"path": "README.md"})
            assert outside.isError and "not a document that termline.toml manages" in outside.content[0].text

    before = bytecode(installed)
    asyncio.run(asyncio.wait_for(exercise(), timeout=120))
    assert bytecode(installed) == before
    assert bytecode(tmp_path / "cold start/pycache")


def flow(installed, data, root, *args, success=True):
    command = ["sh", str(installed / "run.sh"), "workflow", str(root), str(data), *args]
    env = environment(installed, root, data)
    for key in ("CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_DATA", "CLAUDE_PLUGIN_ROOT"):
        del env[key]  # The Bash tool gets paths via Markdown substitutions.
    env["GIT_CONFIG_GLOBAL"] = os.environ.get("GIT_CONFIG_GLOBAL", os.devnull)
    p = subprocess.run(command, env=env, text=True, capture_output=True, timeout=45)
    if not success:
        assert p.returncode != 0
        return p.stderr
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_workflow_commands(installed):
    commands = {p.stem: p.read_text() for p in (installed / "commands").glob("*.md")}
    assert set(commands) == {"start", "review", "rename"}
    for name, content in commands.items():
        frontmatter, body = content.split("---\n")[1:]
        assert "disable-model-invocation: true" in frontmatter
        assert 'sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}"' in body
    assert "user-invocable: false" in (installed / "skills/termline/SKILL.md").read_text().split("---")[1]


def test_workflow_start_lookup_review(installed, dependencies, project, tmp_path):
    from termline.project import build

    def run(*args, success=True):
        return flow(installed, dependencies, project.root, *args, success=success)

    # The start command supplies Claude with the original documents, including a new project's root-level Markdown.
    nested = project.root / "new handbook"
    nested.mkdir()
    (nested / "README.md").write_text("A pause interval is the time between evaluation runs.\n")
    data = tmp_path / "fresh dependencies"
    inventory = flow(installed, data, project.root, "--folder", "new handbook", "start")
    assert inventory["markdown"] == ["README.md"] and (nested / "termline.toml").is_file()
    assert (nested / "vocab/terms.csv").is_file()
    assert "docs/ko/evaluation.md" in run("start")["markdown"]
    lookup = run("lookup", "test batch", "--lang", "en")["matches"][0]
    assert lookup["definition"] == "A set of examples scored together in one evaluation run."
    assert lookup["use"] == {"en": "evaluation batch", "ja": "評価バッチ", "ko": "평가 묶음"}
    assert {"lang": "en", "text": "eval batch", "status": "allowed"} in lookup["forms"]
    assert {"lang": "en", "text": "test batch", "status": "deprecated"} in lookup["forms"]
    assert "test batch archive" in lookup["keep_forms"]
    assert run("lookup", "ღღღ")["matches"] == []
    for text, definition in (("pause interval", "Time between evaluation runs."),
                             ("writing panel", "People who edit the handbook."),
                             ("ink pulse", "A brief flash of ink.")):
        assert run("propose", text, "--definition", definition, "--lang", "en",
                   "--proposed-by", "docs-agent")["status"] == "pending"
    page = run("review", "prepare")
    assert page["mode"] == "terms"
    number = {item["text"]: n for n, item in enumerate(page["items"], start=1)}
    assert set(number) == {"pause interval", "writing panel", "ink pulse"}
    ids = {item["text"]: item["id"] for item in page["items"]}
    assert "No such concept" in run("review", "decide", page["session"], "--line",
                                    f"{number['pause interval']} approve, {number['writing panel']} merge into absent",
                                    success=False)
    assert run("review", "status", page["session"])["decided"] == 0  # A rejected line saves nothing.
    assert run("propose", "night editor", "--definition", "A reviewer on duty overnight.", "--lang", "en",
               "--proposed-by", "writer")["status"] == "pending"
    result = run("review", "decide", page["session"], "--line",
                 f"{number['pause interval']} approve, {number['writing panel']} merge into guide, "
                 f"{number['ink pulse']} reject")
    assert result["decided"] == 3 and "Nothing in the documents changed." in result["message"]
    build(project)
    with connect(project.store) as db:
        statuses = {r["id"]: r["status"] for r in db.execute("SELECT id, status FROM proposals")}
    assert [statuses[ids[t]] for t in ("pause interval", "writing panel", "ink pulse")] == ["approved", "approved", "rejected"]
    assert [i["text"] for i in run("review", "prepare")["items"]] == ["night editor"]
    assert run("propose", "ink pulse", "--definition", "A brief flash of ink.", "--lang", "en",
               "--proposed-by", "writer")["status"] == "rejected"


def test_workflow_changed_markdown_report(installed, dependencies, project):
    root = project.root
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    # Use an uncommitted Git index; all three working-tree states have independent coverage.
    staged = root / "docs/en/staged.md"
    raw = (root / "drafts/drift.md").read_bytes().rstrip() + b"\r\n"
    staged.write_bytes(raw)
    subprocess.run(["git", "-C", str(root), "add", "docs"], check=True)
    tracked = root / "docs/ko/evaluation.md"
    tracked.write_text(tracked.read_text() + "\n시험 묶음\n")
    (root / "docs/en/untracked.md").write_bytes(raw)
    (root / "outside.md").write_bytes(raw)
    def check(*args, **kw):
        return flow(installed, dependencies, root, "check", *args, **kw)
    files = {d["path"]: d for d in check()["files"]}
    assert {"docs/en/staged.md", "docs/en/untracked.md", "docs/ko/evaluation.md"} <= files.keys()
    assert "outside.md" not in files and files["docs/ko/evaluation.md"]["lang"] == "ko"
    first = check("docs/en/staged.md")
    findings = first["files"][0]["findings"]
    assert [(f["kind"], f["surface"], f["line"], f["suggest"], f["rule"]) for f in findings][:2] == [
        ("synonym_drift", "score guide", 1, "scoring guide", "one-term"),
        ("deprecated", "test batch", 1, "evaluation batch", "term-status"),
    ]
    assert staged.read_bytes() == raw
    assert (root / "docs/en/untracked.md").read_bytes() == raw


def test_workflow_rename(installed, dependencies, project):
    from termline.project import build
    from termline.ingest import scan

    def rename(*args, **kw):
        return flow(installed, dependencies, project.root, "rename", *args, **kw)
    existing = rename("test batch", "evaluation batch", "--decided-by", "Editor")
    assert existing["change"] == "name-the-batch"
    assert existing["keep_examples"] and all(k["reason"] for k in existing["keep_examples"])
    assert all(r["line"] > 0 and (project.root / r["file"]).is_file() for r in existing["review"])
    assert sum(counts["review"] for counts in existing["counts"].values()) == len(existing["review"])
    before = (project.root / "docs/en/evaluation.md").read_bytes()
    result = rename("scoring guide", "scoring manual", "--lang", "en", "--decided-by", "Handbook team",
                    "--date", "2026-12-05")
    cid = result["change"]
    assert result["decision"]["id"] == cid and result["decision"]["decided_by"] == "Handbook team"
    assert result["decision"]["date"] == "2026-12-05"
    assert (project.root / "docs/en/evaluation.md").read_bytes() == before
    assert all(set(counts) == {"rename", "keep", "review", "unrelated"} for counts in result["counts"].values())
    build(project)
    scan(project)
    assert any(c["id"] == cid for c in project.read("changes"))
    assert [(t["text"], t["status"]) for t in project.read("terms") if t["text"] in {"scoring guide","scoring manual"}] == [
        ("scoring guide","deprecated"), ("scoring manual","preferred")]
    assert result["affected"]["en"] > 0 and "confirm the document diff" in result["next"]
    assert (project.root / "docs/en/evaluation.md").read_bytes() == before


def test_workflow_decision_cli(project, capsys):
    from termline import api
    from termline.cli import main

    def cli(name, *args):
        assert main([name, "--project", str(project.root), "--format", "json", *args]) == 0
        return json.loads(capsys.readouterr().out)

    proposal = api.propose(project.store, "night editor", "A reviewer on duty overnight.", "en", "writer")
    assert cli("reject", proposal["proposal_id"]) == {"proposal_id": proposal["proposal_id"], "status": "rejected"}
    args = ("release gate", "release criterion", "--lang", "en", "--decided-by", "Handbook team")
    recorded = cli("record-rename", *args)
    assert recorded == cli("record-rename", *args)
    cli("build")
    assert api.lookup(project.store, "release gate", "en")["matches"][0]["use"]["en"] == "release criterion"
    before = {f.name: f.read_bytes() for f in project.vocab.glob("*.csv")}
    with pytest.raises(SystemExit):
        cli("record-rename", "release criterion", "reference answer", "--decided-by", "Editor")
    assert before == {f.name: f.read_bytes() for f in project.vocab.glob("*.csv")}


def test_workflow_successive_rename(installed, dependencies, project):
    from termline import api
    from termline.project import build

    before = api.plan(project.store, "name-the-batch")
    result = flow(installed, dependencies, project.root, "rename", "evaluation batch", "evaluation group",
                  "--decided-by", "Handbook team")
    assert {c["id"] for c in project.read("changes")} == {"name-the-batch", result["change"]}
    mentions = api.plan(project.store, result["change"])["mentions"]
    assert mentions and {m["surface"] for m in mentions} == {"evaluation batch"}
    old = api.plan(project.store, "name-the-batch")["mentions"]
    assert api.plan(project.store, "name-the-batch") == before
    assert "evaluation batch" not in {m["surface"] for m in old}
    build(project)
    assert api.lookup(project.store, "evaluation batch", "en")["matches"][0]["use"]["en"] == "evaluation group"


def test_same_server_before_and_after_init(installed, tmp_path):
    from termline.project import init
    root = tmp_path / "new project"
    root.mkdir()
    command, *args = plugin_command(installed, server_entry(installed))
    params = StdioServerParameters(command=command, args=args, cwd=tmp_path,
                                   env=environment(installed, root, tmp_path / "plugin data"))

    async def exercise():
        async with stdio_client(params) as (r,w), ClientSession(r,w) as client:
            await client.initialize()
            calls = {"lookup":{"text":"draft"}, "propose":{"text":"draft","lang":"en","definition":"A draft.","proposed_by":"writer"},
                     "check":{"text":"draft","lang":"en"}}
            for name, arguments in calls.items():
                result = await client.call_tool("termline_" + name, arguments)
                assert len(result.content) == 1
                assert "No termline project here." in result.content[0].text
                assert "$termline-start" in result.content[0].text
                assert "/termline:start" in result.content[0].text
            init(root)
            reply = await client.call_tool("termline_lookup", {"text":"draft"})
            assert not reply.isError and reply.structuredContent == {"query":"draft","matches":[]}
            p = await client.call_tool("termline_propose", calls["propose"])
            assert not p.isError and p.structuredContent["status"] == "pending"
            assert "draft" in (root / "vocab/proposals.csv").read_text()
            flow(installed, tmp_path/"plugin data", root, "--folder", "handbook", "start")
            nested = await client.call_tool("termline_propose", calls["propose"])
            assert not nested.isError and "draft" in (root/"handbook/vocab/proposals.csv").read_text()
    asyncio.run(asyncio.wait_for(exercise(), timeout=90))


def test_session_start_announces_only_active_hooks(installed, dependencies, project, tmp_path):
    from termline import api, batch
    from termline.agent_hooks import ACTIVE
    from termline.project import Project, build, init
    def prepare(root):
        proc = subprocess.run(plugin_command(installed, hook_entry(installed, "SessionStart")),
                              env=environment(installed, root, dependencies), text=True,
                              capture_output=True, check=True, timeout=30)
        assert proc.stderr == ""
        return proc.stdout
    # Document places and a proposal wait for review; session start announces neither.
    with connect(project.store) as db:
        waiting = sum(m["action"] in ("rename", "review") for m in batch.plan(project, db)["mentions"])
    assert waiting == 5
    api.propose(project.store, "ink pulse", "A cycle marker.", "en", "writer")
    assert prepare(project.root) == ""
    started = lifecycle(installed, dependencies, project.root, "SessionStart", session="start")
    assert "systemMessage" not in started and said(started) == ACTIVE
    with connect(project.store, False):
        assert prepare(project.root) == ""
    assert prepare(tmp_path) == ""
    init(tmp_path)
    build(Project(tmp_path))
    assert prepare(tmp_path) == ""


def test_start_auto_language_keeps_hook_and_translation_links(installed, dependencies, tmp_path):
    root = tmp_path / "team"
    shutil.copytree(ROOT/"examples/quickstart/docs", root/"notes")
    result = flow(installed, dependencies, root, "start")
    assert "notes/ko/release.md" in result["markdown"]
    from termline.project import Project
    with connect(Project(root).store) as db:
        assert db.execute("SELECT count(*) AS n FROM translation_links").fetchone()["n"] > 0
    target = root/"notes/ko/extra.markdown"
    feedback = edit(installed, dependencies, root, target, "XYZ 결과를 확인한다.")
    assert "notes/ko/extra.markdown" in feedback and "XYZ" in feedback


@pytest.mark.parametrize("language_config", ['lang = "auto"', '[corpus.langs]\n"drafts/" = "auto"'])
def test_auto_hook_uses_scanned_language(installed, dependencies, project, language_config):
    from termline.ingest import scan
    from termline.project import Project

    root = project.root
    target = root / "notes/drafts/fr/guide.md"
    target.parent.mkdir(parents=True)
    target.write_text("Explain XYZ before publication.")
    (root / "glossary").mkdir()
    with (root / "termline.toml").open("a") as config:
        config.write(f'\n[[corpus]]\nroot = "notes"\n{language_config}\n'
                     '\n[[corpus]]\nroot = "glossary"\nlang = "fr"\n')
    scan(Project(root))
    with connect(project.store) as db:
        document = db.execute("SELECT lang FROM documents WHERE project_path = ?",
                              (target.relative_to(root).as_posix(),)).fetchone()
    assert document["lang"] == "fr"
    feedback = edit(installed, dependencies, root, target, target.read_text() + "\nXYZ again.\n")
    assert "notes/drafts/fr/guide.md" in feedback and "XYZ" in feedback


def test_start_adds_git_settings_once(installed, dependencies, tmp_path):
    root = tmp_path / "working"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    attributes = root / ".gitattributes"
    attributes.write_text("*.txt text")
    ignore = root / ".gitignore"
    ignore.write_text("scratch/")
    for _ in range(2):
        flow(installed, dependencies, root, "start")
    assert attributes.read_text() == "*.txt text\nvocab/*.csv merge=union\n"
    assert ignore.read_text() == "scratch/\n*.termline-server.json\n"
    match = subprocess.check_output(["git", "check-attr", "merge", "--", "vocab/terms.csv"], cwd=root, text=True)
    assert match.strip().endswith("merge: union")
    subprocess.run(["git", "check-ignore", "termline.db.termline-server.json"], cwd=root, check=True)


def test_plugin_start_review_rename_end_to_end(installed, dependencies, tmp_path):
    """/termline:start, /termline:review and /termline:rename run the same steps as the project skills."""
    root = tmp_path / "team"
    shutil.copytree(ROOT / "examples/quickstart/docs", root / "notes")

    def run(*args, stdin=None, raw=False):
        command = ["sh", str(installed / "run.sh"), "workflow", str(root), str(dependencies), *args]
        env = {**environment(installed, root, dependencies), "GIT_CONFIG_GLOBAL": os.devnull,
               "GIT_CONFIG_NOSYSTEM": "1"}
        for key in ("CLAUDE_PROJECT_DIR", "CLAUDE_PLUGIN_DATA", "CLAUDE_PLUGIN_ROOT"):
            del env[key]
        p = subprocess.run(command, env=env, input=stdin, text=True, capture_output=True, timeout=60)
        assert p.returncode == 0, p.stderr
        return p.stdout if raw else json.loads(p.stdout)

    def answer(items):
        return ", ".join(f"{n} change" if item.get("replacement") and not item.get("names") else f"{n} keep"
                         for n, item in enumerate(items, start=1))

    assert "notes/ko/evaluation.md" in run("start")["markdown"]
    variants = {"kind": "variants", "definition": "A set of examples scored together.",
                "forms": [{"lang": "en", "text": "evaluation batch"}, {"lang": "en", "text": "test batch"}]}
    page = run("review", "prepare", "--findings", "-", stdin=json.dumps([variants]))
    assert page["mode"] == "start"
    run("review", "decide", page["session"], "--decided-by", "Editor",
        "--line", '1 standards {"en":"evaluation batch"}')
    assert "review" in run("review", "status", page["session"])["next"]

    assert run("review", "scan")["document_places"]["en"]["rename"] > 0
    documents = run("review", "continue", page["session"])
    assert documents["previous"] == page["session"] and documents["reviewer"] == "Editor"
    assert run("review", "continue", page["session"])["session"] == documents["session"]
    if documents["items"]:
        run("review", "decide", documents["session"], "--decided-by", "Editor", "--line", answer(documents["items"]))
    preview = run("review", "status", documents["session"])
    assert "test batch" in (root / "notes/en/release.md").read_text()
    run("review", "apply", documents["session"], "--token", preview["token"])
    assert "pilot evaluation batch" in (root / "notes/en/release.md").read_text()

    change = run("rename", "evaluation batch", "evaluation set", "--decided-by", "Editor")["change"]
    rename = run("review", "prepare", "--change", change)
    assert rename["mode"] == "rename"
    if rename["items"]:
        run("review", "decide", rename["session"], "--decided-by", "Editor", "--line", answer(rename["items"]))
    preview = run("review", "status", rename["session"])
    run("review", "apply", rename["session"], "--token", preview["token"])
    assert "pilot evaluation set" in (root / "notes/en/release.md").read_text()


def session_record(root, session):
    from termline.agent_hooks import digest
    return root / ".cache/termline-agent/sessions" / (digest("claude-code:" + session) + ".json")


# Run by the plugin's own Python: every check outlasts a hook with a short budget.
SLOW_CHECKS = """
import runpy, time
from termline import agent_hooks
agent_hooks.HOOK_SECONDS = 1.5
agent_hooks.api.check = lambda *args, **kwargs: time.sleep(10)
runpy.run_path("hook.py", run_name="__main__")
"""


def test_plugin_hook_is_silent_on_passing_checks_and_records_failures(installed, dependencies, project):
    root = project.root
    file = root / "docs/en/task.md"
    record = session_record(root, "plugin-session")
    write = dict(tool_name="Write", tool_input={"file_path": str(file)})
    assert lifecycle(installed, dependencies, root, "UserPromptSubmit", prompt="Write docs/en/task.md.") == {}
    file.write_text("Publishing happens on Fridays.\n", encoding="utf-8")
    assert lifecycle(installed, dependencies, root, "PostToolUse", **write) == {}
    assert lifecycle(installed, dependencies, root, "Stop") == {}
    # A store that cannot be read: the check fails, is recorded and reported.
    file.write_text("Publishing happens on Fridays.\nRead the score guide.\n", encoding="utf-8")
    project.store.chmod(0)
    try:
        failed = said(lifecycle(installed, dependencies, root, "PostToolUse", **write))
    finally:
        project.store.chmod(0o644)
    assert "Validation unavailable for 1 file(s)" in failed
    assert json.loads(record.read_text())["checks"][str(file)]["error"]
    # A check that outlasts the hook's time budget is recorded and reported.
    file.write_text("Publishing happens on Fridays.\nRead the score guide again.\n", encoding="utf-8")
    payload = {"hook_event_name": "PostToolUse", "session_id": "plugin-session", "cwd": str(root), **write}
    python = dependencies / "venv/bin/python"
    slow = subprocess.run([str(python), "-EsB", "-c", SLOW_CHECKS], cwd=installed, input=json.dumps(payload),
                          env=environment(installed, root, dependencies), capture_output=True, text=True, timeout=12)
    assert slow.returncode == 0 and slow.stderr == "", slow.stderr
    assert "exceeded the hook's time limit" in said(json.loads(slow.stdout))
    assert json.loads(record.read_text())["checks"][str(file)]["timeout"] is True
    stopped = said(lifecycle(installed, dependencies, root, "Stop"))
    assert "exceeded the hook's time limit" in stopped and "Unresolved items remain" in stopped
    # Told when found and when the work ended; not again for the same text and glossary.
    assert lifecycle(installed, dependencies, root, "Stop") == {}
    assert json.loads(record.read_text())["checks"][str(file)]["timeout"] is True
