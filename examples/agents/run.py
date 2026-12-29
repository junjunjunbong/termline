"""Record or replay the field photo vocabulary comparison. Run from the repository root."""

import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from importlib.metadata import version

from scene import (
    BASE,
    BRIEFS,
    CONDITIONS,
    HERE,
    PROJECT_FILES,
    TOOLS,
    WORKFLOW,
    build_store,
    draft_text,
    execute,
    read_json,
    vocabulary_prompt,
    write_json,
)
from score import markdown, measure_run

SONNET = "claude-sonnet-5-5"
HAIKU = "claude-haiku-4-5-20251001"
# Standard global USD per million tokens and conservative context ceilings.
MODELS = {SONNET: (2, 10, 2**20), HAIKU: (1, 5, 200 * 1024)}
MAX_TURNS = 8
MAX_TOKENS = 1024
LIMIT = Decimal(3)
MILLION = 1_000_000
RUNS = HERE / "runs"


@dataclass(frozen=True)
class Settings:
    model: str = SONNET
    temperature: float = 0
    max_tokens: int = MAX_TOKENS
    max_usd: Decimal = LIMIT

    def __post_init__(self):
        if not self.max_usd.is_finite() or not 0 < self.max_usd <= LIMIT:
            raise ValueError("Choose a finite --max-usd greater than zero and at most 3")
        if not 1 <= self.max_tokens <= 4096 or not 0 <= self.temperature <= 1:
            raise ValueError("Choose 1-4096 output tokens and temperature between 0 and 1")
        if self.model == SONNET and self.temperature != 0:
            raise ValueError("Sonnet 5.5 uses provider-controlled sampling")

    def request_settings(self):
        params = {"model": self.model, "max_tokens": self.max_tokens, "service_tier": "standard_only"}
        if self.model == SONNET:
            return {
                **params,
                "inference_geo": "global",
                "thinking": {"type": "between_tools"},
                "output_config": {"effort": "low"},
            }
        # Sampling is supported on this dated model with the earlier API version.
        return {
            **params,
            "extra_headers": {"anthropic-version": "2023-06-01"},
            "extra_body": {"temperature": self.temperature},
        }


class Budget:
    def __init__(self, settings):
        self.settings = settings
        self.input_rate, self.output_rate, self.context = MODELS[settings.model]
        self.usage = Counter(input_tokens=0, output_tokens=0)

    def dollars(self, input_tokens, output_tokens):
        return Decimal(input_tokens * self.input_rate + output_tokens * self.output_rate) / MILLION

    @property
    def spent(self):
        return self.dollars(**self.usage)

    def reserve(self):
        # Even token-count endpoints are estimates. Reserve a whole context for one
        # standard, uncached request, then release the unused portion on receipt.
        maximum = self.dollars(self.context, self.settings.max_tokens)
        if self.spent + maximum > self.settings.max_usd:
            raise ValueError(f"Budget stopped before request: spent ${self.spent}, reserve ${maximum}")

    def accept(self, usage):
        if usage.get("cache_creation_input_tokens") or usage.get("cache_read_input_tokens"):
            raise ValueError("Unexpected prompt caching on an uncached request")
        self.usage.update({k: usage[k] for k in self.usage})


def deliver(client, budget, store, condition, role, system, user, path):
    messages = [{"role": "user", "content": user}]
    turns = []
    checked = None
    for _ in range(MAX_TURNS if condition == "termline" else 1):
        budget.reserve()
        request = {**budget.settings.request_settings(), "system": system, "messages": list(messages)}
        if condition == "termline":
            request["tools"] = TOOLS
        turn = {"request": request, "tools": []}
        turns.append(turn)
        write_json(path, turns)
        try:
            raw = client.messages.create(**request)
        except Exception as exc:  # noqa: BLE001 - retain the receipt at the SDK boundary
            # The SDK exception string can contain credentials or local paths.
            error = {
                "type": type(exc).__name__,
                "status": getattr(exc, "status_code", None),
                "request_id": getattr(exc, "request_id", None),
            }
            body = getattr(exc, "body", None)
            if body is not None:
                # An authentication error may echo its credential. Never log headers.
                serialized = json.dumps(body, ensure_ascii=False)
                key = getattr(client, "api_key", None)
                if key:
                    serialized = serialized.replace(key, "[redacted]")
                error["body"] = json.loads(serialized)
            turn["error"] = error
            write_json(path, turns)
            raise RuntimeError(
                f"Messages request failed in {condition}/{role}: {type(exc).__name__}"
            ) from None
        response = raw.model_dump(mode="json", exclude_unset=True)
        turn["response"] = response
        write_json(path, turns)
        budget.accept(response["usage"])
        if response["model"] != budget.settings.model:
            raise ValueError(f"Unexpected response model: {response['model']}")
        messages.append({"role": "assistant", "content": response["content"]})
        reason = response["stop_reason"]
        if reason == "end_turn":
            draft = draft_text(response)
            if not draft.strip():
                raise ValueError(f"Empty {condition}/{role} draft")
            if condition != "termline" or draft.strip() == (checked or "").strip():
                return
            messages.append(
                {
                    "role": "user",
                    "content": "Call termline_check on the full final paragraph, "
                    "then return exactly the last checked paragraph and nothing else.",
                }
            )
            continue
        calls = [b for b in response["content"] if b["type"] == "tool_use"]
        if reason != "tool_use" or condition != "termline" or not calls:
            raise ValueError(f"Unfinished {condition}/{role} draft: stop_reason={reason}")
        replies = []
        for call in calls:
            receipt = {"id": call["id"], "name": call["name"], "input": call["input"]}
            try:
                result = execute(store, role, call["name"], call["input"])
                if call["name"] == "termline_check":
                    checked = call["input"]["text"]
            except ValueError as exc:
                result = {"error": str(exc)}
                receipt["is_error"] = True
            turn["tools"].append({**receipt, "result": result})
            write_json(path, turns)
            replies.append(
                {
                    "type": "tool_result",
                    "tool_use_id": call["id"],
                    "is_error": receipt.get("is_error", False),
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )
        messages.append({"role": "user", "content": replies})
    raise ValueError(f"{condition}/{role} reached its turn limit without a checked final draft")


def record(folder, client, settings, source):
    folder.mkdir(parents=True, exist_ok=False)
    project = folder / "project"
    for name in PROJECT_FILES:
        target = project / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(HERE / "project" / name, target)
    notes = "\n\n".join(
        (HERE / "notes" / name).read_text(encoding="utf-8").strip()
        for name in ("field-book.md", "desk-book.md")
    )
    budget = Budget(settings)
    scripts = ["scene.py", "score.py", "run.py"]
    if source == "scripted":
        scripts.append("scripted.py")
    manifest = {
        "format": 1,
        "source": source,
        "state": "incomplete",
        "revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=HERE, text=True).strip(),
        "source_sha256": {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in scripts},
        "sqlite_version": sqlite3.sqlite_version,
        "anthropic_sdk": version("anthropic") if source == "live" else None,
        "settings": settings.request_settings(),
        "temperature_requested": settings.temperature,
        "temperature_effective": None if settings.model == SONNET else settings.temperature,
        "seed": None,
        "max_turns_per_tool_role": MAX_TURNS,
        "max_usd": str(settings.max_usd),
        "price_usd_per_million": {"input": budget.input_rate, "output": budget.output_rate},
    }
    write_json(folder / "manifest.json", manifest)
    try:
        store = folder / "team.db"
        build_store(project, store)
        for condition in CONDITIONS:
            dest = folder / condition
            dest.mkdir()
            system = BASE
            if condition == "prompt":
                system += "\n\nTeam vocabulary\n" + vocabulary_prompt(project)
            elif condition == "termline":
                system += "\n\n" + WORKFLOW
            for role, brief in BRIEFS.items():
                user = brief + "\n\nShared field notes\n\n" + notes
                deliver(client, budget, store, condition, role, system, user, dest / f"{role}.json")
        manifest["state"] = "complete"
    finally:
        manifest.update(usage=dict(budget.usage), estimated_usd=str(budget.spent))
        write_json(folder / "manifest.json", manifest)
        print(
            f"{source} · {folder.name} · {manifest['state']} · known usage: {budget.usage['input_tokens']} input + "
            f"{budget.usage['output_tokens']} output tokens · estimated USD {budget.spent:.5f}"
            + (" (simulated usage; billed USD 0)" if source == "scripted" else ""),
            flush=True,
        )


def report(folder):
    metrics = measure_run(folder)
    page = markdown(metrics)
    metrics_path = folder / "metrics.json"
    if metrics_path.exists() and read_json(metrics_path) != metrics:
        raise ValueError(
            "Recomputed metrics differ from the recording. Preserve the original and inspect the revision."
        )
    if not metrics_path.exists():
        write_json(metrics_path, metrics)
    page_path = folder / "report.md"
    if not page_path.exists():
        page_path.write_text(page, encoding="utf-8")
    print(page, end="")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="record with the Anthropic Messages API")
    mode.add_argument("--scripted", action="store_true", help="record with the offline scripted client")
    mode.add_argument("--replay", metavar="RUN_ID", help="rescore a recording without a key")
    parser.add_argument("--run-id", help="new directory name under examples/agents/runs")
    parser.add_argument("--model", choices=MODELS, default=SONNET, help="fixed model across all roles")
    parser.add_argument("--temperature", type=float, default=0, help="requested sampling temperature")
    parser.add_argument("--max-tokens", type=int, default=MAX_TOKENS, help="output limit on every request")
    parser.add_argument(
        "--max-usd", type=Decimal, default=LIMIT, help="hard ceiling at the registered rates"
    )
    args = parser.parse_args(argv)
    source = "scripted" if args.scripted else "live"
    prefix = "rehearsal" if args.scripted else "live"
    run_id = args.replay or args.run_id or f"{prefix}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}"
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}", run_id):
        parser.error("Use a run ID consisting of letters, digits, dots, underscores and hyphens")
    folder = RUNS / run_id
    if args.replay is not None:
        if args.run_id or not (folder / "manifest.json").is_file():
            parser.error("Choose an existing recording with --replay RUN_ID")
    else:
        settings = Settings(args.model, args.temperature, args.max_tokens, args.max_usd)
        if folder.exists():
            parser.error("This run ID already exists. Use --replay to inspect it.")
        if args.scripted:
            from scripted import ScriptedClient

            client = ScriptedClient()
        else:
            key = os.environ.get("ANTHROPIC_API_KEY")
            if not key:
                parser.error("Export ANTHROPIC_API_KEY in the environment for a live run")
            if os.environ.get("ANTHROPIC_CUSTOM_HEADERS"):
                parser.error("Unset ANTHROPIC_CUSTOM_HEADERS to use the registered standard API settings")
            from anthropic import Anthropic

            client = Anthropic(api_key=key, base_url="https://api.anthropic.com", max_retries=0)
        record(folder, client, settings, source)
    report(folder)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError) as error:
        sys.exit(str(error))
