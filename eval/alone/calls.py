"""Archive a prompt set and run the Codex CLI once per document."""

import argparse
import fcntl
import json
import os
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from eval.alone.inputs import check_output, digest, prompt_bytes, read_manifest
from eval.run import write_json

MODEL = "gpt-6.2-sol"
EFFORT = "xhigh"
SCHEMA = Path(__file__).with_name("answer_schema.json")
# The model answers from the prompt alone: no web search, shell, code mode,
# tools, plugins, MCP servers, subagents or memories, and no saved session.
OFF_FEATURES = ("memories", "shell_tool", "unified_exec", "apps", "plugins", "hooks",
                "browser_use", "in_app_browser", "computer_use", "code_mode_host", "goals",
                "image_generation", "view_image", "default_mode_request_user_input")
OFF_SERVERS = ("hermes-tools", "openaiDeveloperDocs", "node_repl", "computer-use")


def codex_command(scratch, answer):
    command = ["codex", "exec", "--json", "--ephemeral", "--ignore-rules", "-s", "read-only",
               "--skip-git-repo-check", "-C", str(scratch), "-m", MODEL,
               "-c", f'model_reasoning_effort="{EFFORT}"', "-c", 'web_search="disabled"',
               "-c", "agents.enabled=false", "-c", "suppress_unstable_features_warning=true"]
    for name in OFF_FEATURES:
        command += ["-c", f"features.{name}=false"]
    for name in OFF_SERVERS:
        command += ["-c", f"mcp_servers.{name}.enabled=false"]
    return command + ["--output-schema", str(SCHEMA), "-o", str(answer), "-"]


@contextmanager
def run_lock(folder, *, shared=False):
    fd = os.open(folder, os.O_RDONLY)
    try:
        mode = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
        try:
            fcntl.flock(fd, mode | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Another process is using this answer directory.") from None
        yield
    finally:
        os.close(fd)


def archive(folder, answers):
    manifest = read_manifest(folder)
    dest = answers / "prompts"
    if dest.exists():
        if read_manifest(dest) != manifest:
            raise ValueError("The answer directory belongs to a different prompt set.")
        for doc in manifest["documents"]:
            prompt_bytes(dest, doc)
    else:
        with TemporaryDirectory(dir=answers) as scratch:
            stage = Path(scratch) / "prompts"
            stage.mkdir()
            for doc in manifest["documents"]:
                (stage / (doc["id"] + ".txt")).write_bytes(prompt_bytes(folder, doc))
            write_json(stage / "manifest.json", manifest)
            stage.rename(dest)
    return manifest


def event_summary(path):
    usage = Counter()
    has_usage = False
    activities = set()
    unreadable = 0
    last_event = None
    with path.open("rb") as stream:
        for line in stream:
            last_event = None
            try:
                event = json.loads(line)
            except (ValueError, RecursionError):
                unreadable += 1
                continue
            if not isinstance(event, dict):
                unreadable += 1
                continue
            last_event = event.get("type")
            if last_event == "turn.completed" and isinstance(event.get("usage"), dict):
                counts = {k: v for k, v in event["usage"].items() if type(v) is int}
                usage.update(counts)
                has_usage |= bool(counts)
            item = event.get("item", {})
            if isinstance(item, dict) and item.get("type") not in (None, "agent_message", "reasoning"):
                activities.add(item["type"])
    return dict(usage=dict(usage) if has_usage else None, other_activity=sorted(activities),
                unreadable_events=unreadable, last_event=last_event)


def read_receipt(stem, *, finalize=False):
    record = stem.with_suffix(".call.json")
    if not record.exists():
        return {}
    receipt = json.loads(record.read_bytes())
    events = stem.with_suffix(".events.jsonl")
    if receipt.get("ended") or not events.is_file():
        return receipt
    # A stopped parent may have lost its exit status after Codex delivered the reply.
    receipt.update(event_summary(events))
    answer = stem.with_suffix(".answer.json")
    if receipt["last_event"] == "turn.completed" and answer.is_file():
        stamp = max(events.stat().st_mtime, answer.stat().st_mtime)
        receipt.update(ended=datetime.fromtimestamp(stamp, timezone.utc).isoformat(),
                       completed_from_log=True, answer_sha256=digest(answer.read_bytes()))
        if finalize:
            save_receipt(record, receipt)
    return receipt


def completed(receipt):
    return receipt.get("exit_code") == 0 or receipt.get("completed_from_log", False)


def save_receipt(path, receipt):
    temp = path.with_suffix(".tmp")
    write_json(temp, receipt)
    temp.replace(path)


def now():
    return datetime.now(timezone.utc).isoformat()


def call_one(answers, doc, version):
    stem = answers / doc["id"]
    answer = stem.with_suffix(".answer.json")
    events = stem.with_suffix(".events.jsonl")
    record = stem.with_suffix(".call.json")
    receipt = dict(document=doc["id"], prompt_sha256=doc["prompt_sha256"], model=MODEL,
                   reasoning_effort=EFFORT, cli_version=version, started=now(), ended=None)
    prompt = prompt_bytes(answers / "prompts", doc)
    with TemporaryDirectory() as scratch:
        command = codex_command(scratch, answer)
        save_receipt(record, receipt)  # Reserve the attempt before dispatch.
        with events.open("xb") as log, stem.with_suffix(".stderr").open("xb") as err:
            try:
                result = subprocess.run(command, cwd=scratch, input=prompt, stdout=log, stderr=err)
                receipt["exit_code"] = result.returncode
            except OSError as exc:
                receipt["launch_error"] = str(exc)
    receipt.update(ended=now(), **event_summary(events))
    if answer.is_file():
        receipt["answer_sha256"] = digest(answer.read_bytes())
    save_receipt(record, receipt)
    return receipt.get("exit_code") == 0 and answer.is_file()


def run(folder, answers, parallel):
    if parallel < 1:
        raise ValueError("Parallel calls must be a positive integer.")
    answers = answers.resolve()
    check_output(answers)
    answers.mkdir(parents=True, exist_ok=True)
    with run_lock(answers):
        manifest = archive(folder, answers)
        pending = []
        failed = 0
        for doc in manifest["documents"]:
            stem = answers / doc["id"]
            record = stem.with_suffix(".call.json")
            if record.exists():
                previous = read_receipt(stem, finalize=True)
                if not completed(previous) or not stem.with_suffix(".answer.json").is_file():
                    failed += 1
            elif not stem.with_suffix(".answer.json").exists():
                pending.append(doc)
        if pending:
            version = subprocess.check_output(["codex", "--version"], text=True).strip()
            pool = ThreadPoolExecutor(max_workers=parallel)
            try:
                jobs = [pool.submit(call_one, answers, doc, version) for doc in pending]
                for job in as_completed(jobs):
                    failed += not job.result()
            finally:
                pool.shutdown(wait=True, cancel_futures=True)
        print(f"New calls: {len(pending)}. Failed or interrupted calls: {failed}.")
        return int(bool(failed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompts", type=Path)
    parser.add_argument("answers", type=Path)
    parser.add_argument("parallel", type=int, nargs="?", default=4)
    args = parser.parse_args()
    try:
        return run(args.prompts, args.answers, args.parallel)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    sys.exit(main())
