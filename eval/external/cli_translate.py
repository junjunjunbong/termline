"""Translate benchmark segments through subscription coding CLIs under four glossary conditions.

Conditions (same model, effort, prompt and batches; only the terminology access differs):
- none: no glossary;
- glossary: the benchmark's whole glossary for the language pair in the prompt;
- oracle: each segment's own reference terms in the prompt (upper bound, official WMT "proper" mode);
- termline: no glossary in the prompt; termline MCP tools over a store built from the same glossary.

CLIs run without the user's instructions, memory, web search or other MCP servers where the CLI allows it
(see ISOLATION). Every call's raw output is kept, so `--replay` re-parses a run without calling any model.

Run: uv run --frozen python eval/external/cli_translate.py --cli claude --condition none \
       --pair data/raw/external/wmt25_track1/en-ru --ids smoke --out data/raw/external/runs/...
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
PYTHON = ROOT / ".venv/bin/python"
GROK = Path.home() / ".grok/downloads/grok-1.0.92-macos-aarch64"  # native build on grok.com (x.ai) usage
LANGS = {"en": "English", "de": "German", "es": "Spanish", "ru": "Russian", "ko": "Korean",
         "zh": "Traditional Chinese"}
CONDITIONS = ("none", "glossary", "oracle", "termline")
SYSTEM = "You are a professional translator. Follow the user's instructions exactly."
TOOLS = ("termline_lookup", "termline_context")
GROK_BUILTINS = ("x_search,run_terminal_command,read_file,search_replace,list_dir,grep,kill_command_or_subagent,todo_write,"
                 "get_command_or_subagent_output,scheduler_create,scheduler_delete,scheduler_list,monitor,workflow,"
                 "enter_plan_mode,exit_plan_mode,ask_user_question,send_feedback,image_gen,image_edit,"
                 "image_to_video,reference_to_video,write")
GROK_OTHER_MCP = ("exa", "exa-2", "exa-3", "exa-4", "excalidraw")
GROK_SERVER = "termline_bench"  # user-scope Grok MCP entry running eval/external/termline_mcp.sh
ISOLATION = {
    "codex": "user config ignored (only model routing kept); read-only sandbox without network; web search off; "
             "the user's global AGENTS.md may still load",
    "claude": "no setting sources, no built-in tools, only the MCP servers given, no slash commands, own system prompt",
    "grok": "native grok.com build; own system prompt; built-in tools and X search removed; web search off; no "
            "memory or subagents; the user's other MCP servers denied by rule",
}


def prompt(cond, batch, glossary, src, tgt):
    lines = [f"Translate each {LANGS[src]} segment below into {LANGS[tgt]}."]
    if cond == "glossary":
        lines.append(f"Use this terminology glossary. When a glossary term occurs in a segment, use its {LANGS[tgt]} "
                     "equivalent, inflected as the sentence requires.")
        for e in glossary:
            also = f" (also: {'; '.join(e['allowed'])})" if e["allowed"] else ""
            lines.append(f"- {e['source']} → {e['preferred']}{also}")
    elif cond == "oracle":
        lines.append(f"Each segment lists required terms. Use the given {LANGS[tgt]} equivalent, inflected as the "
                     "sentence requires.")
    elif cond == "termline":
        lines.append(f"A terminology database is connected through the termline tools. Before translating, look up "
                     f"the segments' domain terms with termline_context (pass the {LANGS[src]} text and "
                     f'lang "{tgt}") or termline_lookup, and use the {LANGS[tgt]} terms it returns, inflected as the '
                     "sentence requires. termline_context reads at most 20,000 characters and returns at most 32 terms "
                     "per call, so pass a long text one paragraph at a time.")
    lines.append('Return only a JSON object {"translations": [{"id": "...", "text": "..."}]} with one entry for every '
                 "id, in the same order. Do not add notes or other text. Do not inspect files or the workspace: "
                 "everything you need is in this message" + (" and the termline tools" if cond == "termline" else "")
                 + ". Give the JSON in this reply.")
    items = []
    for s in batch:
        item = {"id": s["id"], src: s["src"]}
        if cond == "oracle":
            item["terms"] = {k: v for k, v in s["terms"]}
        items.append(item)
    lines += ["", "Segments:", json.dumps(items, ensure_ascii=False, indent=1)]
    return "\n".join(lines)


def mcp_server(store):
    return {"command": str(PYTHON), "args": ["-m", "termline.mcp_server", "--store", str(store)]}


def command(cli, model, effort, cond, store, text, work):
    if cli == "codex":
        cmd = ["codex", "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check", "-s", "read-only",
               "-C", str(work), "-c", 'openai_base_url="http://127.0.0.1:10100/backend-api/codex"',
               "-c", f'model_catalog_json="{Path.home() / ".codex/opencodex-catalog.json"}"',
               "-m", model, "-c", f"model_reasoning_effort={effort}", "-c", "web_search=disabled",
               "-c", "features.apps=false", "-c", 'approval_policy="never"', "--json"]
        if cond == "termline":
            server = mcp_server(store)
            cmd += ["-c", f"mcp_servers.termline.command={json.dumps(server['command'])}",
                    "-c", f"mcp_servers.termline.args={json.dumps(server['args'])}",
                    "-c", f"mcp_servers.termline.enabled_tools={json.dumps(list(TOOLS))}"]
        return cmd + [text]
    if cli == "claude":
        cmd = ["claude", "-p", "--model", model, "--effort", effort, "--tools", "", "--setting-sources", "",
               "--disable-slash-commands", "--no-session-persistence", "--strict-mcp-config",
               "--system-prompt", SYSTEM, "--output-format", "stream-json", "--verbose"]
        if cond == "termline":
            cmd += ["--mcp-config", json.dumps({"mcpServers": {"termline": {"type": "stdio", **mcp_server(store)}}}),
                    "--allowedTools", ",".join(f"mcp__termline__{t}" for t in TOOLS)]
        return cmd + ["--", text]
    if cli == "grok":
        # MCP tools are reached through search_tool/use_tool; the user's other servers are denied by rule.
        removed = GROK_BUILTINS if cond == "termline" else GROK_BUILTINS + ",search_tool,use_tool"
        cmd = [str(GROK), "-p", text, "-m", model, "--reasoning-effort", effort, "--disable-web-search",
               "--no-memory", "--no-subagents", "--disallowed-tools", removed, "--system-prompt-override", SYSTEM,
               "--permission-mode", "bypassPermissions", "--cwd", str(work), "--output-format", "streaming-json"]
        for server in GROK_OTHER_MCP:
            cmd += ["--deny", f"MCPTool({server}__*)"]
        return cmd
    raise ValueError(cli)


def prepare_work(cli, cond, store, work):
    work.mkdir(parents=True, exist_ok=True)


def events(raw):
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                continue


def parse(cli, raw):
    """Final text, usage and tool calls from one call's raw stdout."""
    out = {"text": "", "usage": {}, "tools": [], "turns": None}
    if cli == "codex":
        for e in events(raw):
            item = e.get("item", {})
            if e.get("type") == "item.completed" and item.get("type") == "agent_message":
                out["text"] = item.get("text", "")
            elif e.get("type") == "item.completed" and item.get("type") not in ("agent_message", "reasoning", "error"):
                out["tools"].append(item.get("tool") or item.get("type"))
            elif e.get("type") == "turn.completed":
                out["usage"] = e.get("usage", {})
    elif cli == "claude":
        for e in events(raw):
            if e.get("type") == "assistant":
                for block in e.get("message", {}).get("content", []):
                    if block.get("type") == "tool_use":
                        out["tools"].append(block.get("name"))
            elif e.get("type") == "result":
                out.update(text=e.get("result") or "", usage=e.get("usage", {}), turns=e.get("num_turns"),
                           denied=e.get("permission_denials") or [], error=e.get("is_error"))
    elif cli == "grok":
        for e in events(raw):
            kind = e.get("type")
            if kind == "text":
                out["text"] += e.get("data", "")
            elif kind == "tool_call":
                raw_input = e.get("rawInput") or {}
                inner = raw_input.get("tool_name") or raw_input.get("name") if isinstance(raw_input, dict) else None
                out["tools"].append(f"{e.get('toolName')}:{inner}" if inner else e.get("toolName"))
            elif kind == "end":
                out.update(usage=e.get("usage", {}), turns=e.get("num_turns"), model_usage=e.get("modelUsage"))
    return out


LIMIT_WORDS = ("usage limit", "usage_limit", "rate limit", "rate_limit", "quota")


def limit_reached(cli, raw, err):
    """True when the subscription refused the call (a usage or rate limit), not when the model answered badly."""
    for e in events(raw):
        if cli == "claude" and e.get("type") == "result" and (
                e.get("api_error") == "usage_limit_reached" or e.get("api_error_status") == 429):
            return True
        if cli == "codex" and e.get("type") in ("error", "turn.failed"):
            if any(w in json.dumps(e).lower() for w in LIMIT_WORDS):
                return True
    return cli == "grok" and any(w in (err or "").lower() for w in LIMIT_WORDS)


def translations(text, ids):
    starts = [m.start() for m in re.finditer(r'\{\s*"translations"', text)]
    if not starts:
        return None
    try:
        data, _ = json.JSONDecoder().raw_decode(text[starts[-1]:])
    except json.JSONDecodeError:
        return None
    got = {str(t.get("id")): t.get("text", "") for t in data.get("translations", []) if isinstance(t, dict)}
    return got if set(ids) <= set(got) else None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cli", choices=("codex", "claude", "grok"), required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--effort", required=True)
    p.add_argument("--condition", choices=CONDITIONS, required=True)
    p.add_argument("--pair", type=Path, required=True, help="folder with segments.jsonl, glossary.json, termline/")
    p.add_argument("--ids", default="all", help="'all', 'smoke', or a JSON file with an ids list")
    p.add_argument("--batch", type=int, default=20)
    p.add_argument("--limit", type=int)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--timeout", type=int, default=1200)
    p.add_argument("--replay", action="store_true", help="re-parse kept raw outputs; call no model")
    args = p.parse_args(argv)

    segments = [json.loads(l) for l in (args.pair / "segments.jsonl").read_text(encoding="utf-8").splitlines()]
    glossary = json.loads((args.pair / "glossary.json").read_text(encoding="utf-8"))
    if args.ids != "all":
        source = args.pair / "smoke.json" if args.ids == "smoke" else Path(args.ids)
        wanted = json.loads(source.read_text())["ids"]
        by_id = {s["id"]: s for s in segments}
        segments = [by_id[i] for i in wanted]
    segments = segments[:args.limit] if args.limit else segments
    store = (args.pair / "termline/termline.rl").resolve()
    out = args.out
    (out / "raw").mkdir(parents=True, exist_ok=True)
    work = (out / "work").resolve()
    prepare_work(args.cli, args.condition, store, work)
    def version(cmd):
        try:
            return subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                                  env=dict(os.environ, GROK_DISABLE_AUTOUPDATER="1")).stdout.strip().splitlines()[0]
        except (OSError, subprocess.SubprocessError, IndexError):
            return None
    binary = {"codex": ["codex"], "claude": ["claude"], "grok": [str(GROK)]}[args.cli]
    git = ["git", "-C", str(ROOT)]
    manifest = dict(commit=version(git + ["rev-parse", "HEAD"]),
                    dirty=bool(version(git + ["status", "--porcelain", "--", "eval/external"])),
                    cli_version=version(binary + ["--version"]),
                    cli=args.cli, model=args.model, effort=args.effort, condition=args.condition,
                    pair=str(args.pair), ids=args.ids, segments=len(segments), batch=args.batch,
                    isolation=ISOLATION[args.cli], system=SYSTEM if args.cli != "codex" else None)
    if not args.replay:
        (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")

    results, calls = {}, []
    for b in range(0, len(segments), args.batch):
        batch = segments[b:b + args.batch]
        ids = [s["id"] for s in batch]
        text = prompt(args.condition, batch, glossary["entries"], glossary["src"], glossary["tgt"])
        for attempt in (1, 2, 3):
            stem = out / "raw" / f"b{b // args.batch:03d}-a{attempt}"
            if args.replay:
                if not stem.with_suffix(".stdout").exists():
                    break
                raw, meta = stem.with_suffix(".stdout").read_text(), json.loads(stem.with_suffix(".json").read_text())
            else:
                stem.with_suffix(".prompt").write_text(text, encoding="utf-8")
                cmd = command(args.cli, args.model, args.effort, args.condition, store, text, work)
                env = dict(os.environ, GROK_DISABLE_AUTOUPDATER="1")
                env.pop("TERMLINE_BENCH_STORE", None)
                if args.condition == "termline":
                    # Without the variable termline_mcp.sh exits, so Grok lists no termline tools at all.
                    env["TERMLINE_BENCH_STORE"] = str(store)
                started = time.time()
                try:
                    proc = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=args.timeout,
                                          stdin=subprocess.DEVNULL, env=env)
                    raw, err, code = proc.stdout, proc.stderr, proc.returncode
                except subprocess.TimeoutExpired as exc:
                    raw, err, code = (exc.stdout or b"").decode() if isinstance(exc.stdout, bytes) else (exc.stdout or ""), "timeout", None
                meta = dict(seconds=round(time.time() - started, 1), exit=code)
                stem.with_suffix(".stdout").write_text(raw, encoding="utf-8")
                stem.with_suffix(".stderr").write_text(err, encoding="utf-8")
                stem.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
            parsed = parse(args.cli, raw)
            got = translations(parsed["text"], ids)
            calls.append(dict(batch=b // args.batch, attempt=attempt, ok=got is not None, **meta,
                              usage=parsed["usage"], tools=parsed["tools"], turns=parsed.get("turns"),
                              denied=parsed.get("denied"), model_usage=parsed.get("model_usage")))
            print(f"[{args.cli} {args.condition}] batch {b // args.batch} attempt {attempt}: "
                  f"{'ok' if got else 'unparsed'} {meta.get('seconds')}s tools={len(parsed['tools'])}", flush=True)
            if got:
                results.update({i: got[i] for i in ids})
                break
            if not args.replay and limit_reached(args.cli, raw, err):
                # A refused call is a harness failure, not a model answer: stop without translations.jsonl, so
                # run_scored.sh keeps this attempt as stopped and reruns the whole condition (Amendment 6, Runs).
                (out / "calls.json").write_text(json.dumps(calls, indent=1, ensure_ascii=False), encoding="utf-8")
                print(f"stopped: {args.cli} usage limit reached at batch {b // args.batch}", flush=True)
                return 3
    with (out / "translations.jsonl").open("w", encoding="utf-8") as f:
        for s in segments:
            f.write(json.dumps(dict(id=s["id"], hyp=results.get(s["id"])), ensure_ascii=False) + "\n")
    (out / "calls.json").write_text(json.dumps(calls, indent=1, ensure_ascii=False), encoding="utf-8")
    missing = sum(1 for s in segments if s["id"] not in results)
    print(f"done: {len(segments) - missing}/{len(segments)} translated, {len(calls)} calls", flush=True)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
