"""Translate benchmark segments through subscription coding CLIs under several glossary conditions.

Conditions (same model, effort, prompt and batches; only the terminology access differs):
- none: no glossary;
- glossary: the benchmark's whole glossary for the language pair in the prompt;
- oracle: each segment's own reference terms in the prompt (upper bound, official WMT "proper" mode);
- termline: no glossary in the prompt; termline MCP tools over a store built from the same glossary.
Amendment 8 (exploratory, after the Amendment 6 and 7 results):
- inject: no tools; termline's compact context for each segment, computed by this runner, listed under it;
- inject-repair: the inject run's translations, then one repair call for the segments whose translation
  lacks a term termline found (termline.verify); a revision is kept only if it loses no found term;
- termline2: the termline condition with the changed tools (compact context, one call for the batch).
Amendment 9 (exploratory, Meta's muse-ember-1.1 only):
- termline3: the shipped MCP (lookup, check, propose), of which only termline_lookup is offered; the prompt asks
  for one text-scope call with the whole batch, which returns the compact context by default.
The `meta` client is not a CLI: the runner calls the Meta Model API's chat completions itself and, in termline3,
runs the tool loop, executing each call through the termline MCP server over stdio.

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
CONDITIONS = ("none", "glossary", "oracle", "termline", "inject", "inject-repair", "termline2", "termline3")
MCP_CONDITIONS = ("termline", "termline2", "termline3")
PROMPT_CONDITIONS = tuple(c for c in CONDITIONS if c != "inject-repair")  # inject-repair revises inject's output
SYSTEM = "You are a professional translator. Follow the user's instructions exactly."
# The MCP tools each condition offers. termline and termline2 ran on the MCP before the three-tool change, which
# removed termline_context; termline3 runs on the shipped MCP.
TOOLS = dict(termline=("termline_lookup", "termline_context"), termline2=("termline_lookup", "termline_context"),
             termline3=("termline_lookup",))
META_URL = "https://api.meta.ai/v1/chat/completions"
META_KEY = Path.home() / ".config/meta-model-api-key"  # read at call time, never logged
META_MAX_TURNS = 16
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
    "meta": "direct Meta Model API chat completions; own system prompt; no tools except, in termline3, "
            "termline_lookup from the termline MCP server, run by this runner's tool loop",
}


def term_lines(store, text, tgt):
    """termline's compact context for one segment: its term lines, without the header or notes."""
    from termline.task_context import task_context
    context = task_context(store, text, lang=tgt, detail="compact")["context"].splitlines()
    return [line for line in context[1:] if " → " in line]


def prompt(cond, batch, glossary, src, tgt, store=None):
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
    elif cond == "inject":
        lines.append(f"Each segment lists the terms that termline, the project's terminology database, found in it, as "
                     f'"term → {LANGS[tgt]} form to use". Use the given form, inflected as the sentence requires; forms '
                     'after "also" are allowed too and forms after "avoid" are not. Keep one choice per term throughout.')
    elif cond == "termline2":
        lines.append(f"A terminology database is connected through the termline tools. Before translating, call "
                     f'termline_context once with all the segments\' {LANGS[src]} text and lang "{tgt}"; it reads up '
                     f"to 200,000 characters and lists each term it finds with the {LANGS[tgt]} form to use. Use those "
                     'forms, inflected as the sentence requires; forms after "also" are allowed too and forms after '
                     '"avoid" are not. Use termline_lookup only for a term you are unsure of.')
    elif cond == "termline3":
        lines.append(f"A terminology database is connected through the termline tools. Before translating, call "
                     f'termline_lookup once with all the segments\' {LANGS[src]} text, lang "{tgt}" and scope "text"; '
                     f"it reads up to 200,000 characters and lists each term it finds with the {LANGS[tgt]} form to "
                     'use. Use those forms, inflected as the sentence requires; forms after "also" are allowed too and '
                     'forms after "avoid" are not. For a term you are unsure of, call termline_lookup with that term '
                     "alone.")
    lines.append('Return only a JSON object {"translations": [{"id": "...", "text": "..."}]} with one entry for every '
                 "id, in the same order. Do not add notes or other text. Do not inspect files or the workspace: "
                 "everything you need is in this message" + (" and the termline tools" if cond in MCP_CONDITIONS else "")
                 + ". Give the JSON in this reply.")
    items = []
    for s in batch:
        item = {"id": s["id"], src: s["src"]}
        if cond == "oracle":
            item["terms"] = {k: v for k, v in s["terms"]}
        elif cond == "inject" and (found := term_lines(store, s["src"], tgt)):
            item["terms"] = found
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
        if cond in MCP_CONDITIONS:
            server = mcp_server(store)
            cmd += ["-c", f"mcp_servers.termline.command={json.dumps(server['command'])}",
                    "-c", f"mcp_servers.termline.args={json.dumps(server['args'])}",
                    "-c", f"mcp_servers.termline.enabled_tools={json.dumps(list(TOOLS[cond]))}"]
        return cmd + [text]
    if cli == "claude":
        cmd = ["claude", "-p", "--model", model, "--effort", effort, "--tools", "", "--setting-sources", "",
               "--disable-slash-commands", "--no-session-persistence", "--strict-mcp-config",
               "--system-prompt", SYSTEM, "--output-format", "stream-json", "--verbose"]
        if cond in MCP_CONDITIONS:
            cmd += ["--mcp-config", json.dumps({"mcpServers": {"termline": {"type": "stdio", **mcp_server(store)}}}),
                    "--allowedTools", ",".join(f"mcp__termline__{t}" for t in TOOLS[cond])]
        return cmd + ["--", text]
    if cli == "grok":
        # MCP tools are reached through search_tool/use_tool; the user's other servers are denied by rule.
        removed = GROK_BUILTINS if cond in MCP_CONDITIONS else GROK_BUILTINS + ",search_tool,use_tool"
        cmd = [str(GROK), "-p", text, "-m", model, "--reasoning-effort", effort, "--disable-web-search",
               "--no-memory", "--no-subagents", "--disallowed-tools", removed, "--system-prompt-override", SYSTEM,
               "--permission-mode", "bypassPermissions", "--cwd", str(work), "--output-format", "streaming-json"]
        for server in GROK_OTHER_MCP:
            cmd += ["--deny", f"MCPTool({server}__*)"]
        return cmd
    raise ValueError(cli)


def prepare_work(cli, cond, store, work):
    work.mkdir(parents=True, exist_ok=True)


def meta_call(model, effort, cond, store, text, timeout):
    """One Meta Model API exchange: the prompt, then in an MCP condition the tool loop, each tool call run through
    the termline MCP server. Returns the raw event log (one JSON object per line), an error note and 0 when the
    model gave a final reply."""
    import asyncio
    log = []
    code = asyncio.run(_meta_exchange(model, effort, cond, store, text, timeout, log))
    failed = [e for e in map(json.loads, log) if e["type"] == "failed"]
    return "\n".join(log) + "\n", json.dumps(failed[-1]) if failed else "", code


async def _meta_exchange(model, effort, cond, store, text, timeout, log):
    import asyncio
    import httpx
    note = lambda **e: log.append(json.dumps(e, ensure_ascii=False))
    key = META_KEY.read_text(encoding="utf-8").strip()
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]

    async def post(client, body, turn):
        """The response, retrying rate limits, server errors and dropped connections; (None, status) otherwise."""
        status = None
        for attempt in range(1, 11):
            wait = min(60, 2 ** attempt)
            try:
                r = await client.post(META_URL, json=body, headers={"Authorization": f"Bearer {key}"})
            except httpx.HTTPError as exc:
                status = type(exc).__name__
                note(type="http_error", turn=turn, retry=attempt, error=status)
            else:
                if r.status_code == 200:
                    return r.json(), 200
                status = r.status_code
                note(type="http_error", turn=turn, retry=attempt, status=status, body=r.text[:2000])
                if status not in (408, 409, 429) and status < 500:
                    return None, status  # a request the API refuses will not pass on a retry
                if (after := r.headers.get("retry-after", "")).replace(".", "", 1).isdigit():
                    wait = min(120, float(after) + 1)
            await asyncio.sleep(wait)
        return None, status

    async def loop(client, session, tools):
        for turn in range(1, META_MAX_TURNS + 1):
            body = dict(model=model, messages=messages, reasoning_effort=effort, **({"tools": tools} if tools else {}))
            response, status = await post(client, body, turn)
            if response is None:
                note(type="failed", turn=turn, status=status)
                return 1
            note(type="response", turn=turn, body=response)
            message = response["choices"][0]["message"]
            calls = message.get("tool_calls") or []
            if not calls:
                return 0
            messages.append({k: message[k] for k in ("role", "content", "tool_calls") if k in message})
            for c in calls:
                name = c["function"]["name"]
                try:
                    arguments = json.loads(c["function"].get("arguments") or "{}")
                except json.JSONDecodeError:
                    arguments = None
                refused = session is None or name not in TOOLS.get(cond, ()) or not isinstance(arguments, dict)
                if refused:
                    content, error = (f"Tool {name} is not available." if isinstance(arguments, dict)
                                      else "The arguments are not a JSON object."), True
                else:
                    result = await session.call_tool(name, arguments)
                    content = "\n".join(b.text for b in result.content if getattr(b, "type", "") == "text")
                    error = bool(result.isError)
                note(type="tool_result", turn=turn, id=c["id"], name=name, arguments=arguments, refused=refused,
                     error=error, content=content)
                messages.append({"role": "tool", "tool_call_id": c["id"], "content": content})
        note(type="failed", turn=META_MAX_TURNS, status="turn limit")
        return 2

    async with httpx.AsyncClient(timeout=timeout) as client:
        if cond not in MCP_CONDITIONS:
            return await loop(client, None, None)
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        server = mcp_server(store)
        with open(os.devnull, "w") as quiet:
            async with stdio_client(StdioServerParameters(command=server["command"], args=server["args"]),
                                    errlog=quiet) as (reader, writer), ClientSession(reader, writer) as session:
                await session.initialize()
                listed = (await session.list_tools()).tools
                offered = [t for t in listed if t.name in TOOLS[cond]]
                note(type="tools", listed=[t.name for t in listed], offered=[t.name for t in offered])
                tools = [{"type": "function", "function": {"name": t.name, "description": t.description or "",
                                                           "parameters": t.inputSchema}} for t in offered]
                return await loop(client, session, tools)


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
    elif cli == "meta":  # usage in Codex's field names: input_tokens includes cached_input_tokens
        usage = dict(input_tokens=0, cached_input_tokens=0, output_tokens=0, reasoning_output_tokens=0)
        for e in events(raw):
            if e.get("type") == "response":
                u, choice = e["body"].get("usage") or {}, e["body"]["choices"][0]
                usage["input_tokens"] += u.get("prompt_tokens") or 0
                usage["cached_input_tokens"] += (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
                usage["output_tokens"] += u.get("completion_tokens") or 0
                usage["reasoning_output_tokens"] += (u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0
                out.update(text=choice["message"].get("content") or "", turns=e["turn"], finish=choice.get("finish_reason"))
                out["tools"] += [c["function"]["name"] for c in choice["message"].get("tool_calls") or []]
            elif e.get("type") == "tool_result" and e.get("refused"):
                out.setdefault("denied", []).append(e["name"])
        out["usage"] = usage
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
        if cli == "meta" and e.get("type") == "failed" and e.get("status") == 429:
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


def call(args, stem_base, text, ids, store, work, calls, info):
    """One model call with up to two retries. Returns (translations or None, usage limit reached)."""
    for attempt in (1, 2, 3):
        stem = stem_base.parent / f"{stem_base.name}-a{attempt}"
        if args.replay:
            if not stem.with_suffix(".stdout").exists():
                break
            raw, meta = stem.with_suffix(".stdout").read_text(), json.loads(stem.with_suffix(".json").read_text())
            err = ""
        elif args.cli == "meta":
            stem.with_suffix(".prompt").write_text(text, encoding="utf-8")
            started = time.time()
            raw, err, code = meta_call(args.model, args.effort, args.condition, store, text, args.timeout)
            meta = dict(seconds=round(time.time() - started, 1), exit=code)
            stem.with_suffix(".stdout").write_text(raw, encoding="utf-8")
            stem.with_suffix(".stderr").write_text(err, encoding="utf-8")
            stem.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")
        else:
            stem.with_suffix(".prompt").write_text(text, encoding="utf-8")
            cmd = command(args.cli, args.model, args.effort, args.condition, store, text, work)
            env = dict(os.environ, GROK_DISABLE_AUTOUPDATER="1")
            env.pop("TERMLINE_BENCH_STORE", None)
            if args.condition in MCP_CONDITIONS:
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
        calls.append(dict(**info, attempt=attempt, ok=got is not None, **meta,
                          usage=parsed["usage"], tools=parsed["tools"], turns=parsed.get("turns"),
                          denied=parsed.get("denied"), model_usage=parsed.get("model_usage"),
                          **({"finish": parsed.get("finish")} if args.cli == "meta" else {})))
        label = " ".join(f"{k} {v}" for k, v in info.items())
        print(f"[{args.cli} {args.condition}] {label} attempt {attempt}: "
              f"{'ok' if got else 'unparsed'} {meta.get('seconds')}s tools={len(parsed['tools'])}", flush=True)
        if got:
            return got, False
        if not args.replay and limit_reached(args.cli, raw, err):
            # A refused call is a harness failure, not a model answer: stop without translations.jsonl, so
            # run_scored.sh keeps this attempt as stopped and reruns the whole condition (Amendment 6, Runs).
            (args.out / "calls.json").write_text(json.dumps(calls, indent=1, ensure_ascii=False), encoding="utf-8")
            print(f"stopped: {args.cli} usage limit reached at {label}", flush=True)
            return None, True
    return None, False


def missing_line(term):
    also = f" (also: {', '.join(term['also'])})" if term["also"] else ""
    return f"{term['source']} → {' / '.join(term['use'])}{also}"


def repair_prompt(items, src, tgt):
    lines = [f"Below are {LANGS[src]} segments with their {LANGS[tgt]} translations. Each translation is missing the "
             f'listed glossary terms, given as "source term → {LANGS[tgt]} form to use"; forms after "also" are allowed '
             "too. Revise each translation so that it uses one of the given forms for every listed term, inflected as "
             "the sentence requires. Change nothing else: keep every other word, including terms that are already "
             "correct.",
             'Return only a JSON object {"translations": [{"id": "...", "text": "..."}]} with one entry for every '
             "id, in the same order. Do not add notes or other text. Do not inspect files or the workspace: "
             "everything you need is in this message. Give the JSON in this reply.",
             "", "Segments:", json.dumps(items, ensure_ascii=False, indent=1)]
    return "\n".join(lines)


def repair(args, segments, glossary, store, out, work, results, calls):
    """Check the inject run's translations with termline.verify and ask once to repair the segments that miss a
    found term. A revision is kept only if it keeps every term found before and finds at least one more."""
    from termline.verify import verify_translations
    base = args.base
    hyps = {r["id"]: r["hyp"] for r in map(json.loads, (base / "translations.jsonl").read_text().splitlines())}
    if {s["id"] for s in segments} - set(hyps):
        raise SystemExit(f"{base} does not cover these segments")
    for c in json.loads((base / "calls.json").read_text()):
        calls.append(dict(stage="inject", **c))
    src, tgt = glossary["src"], glossary["tgt"]
    found = lambda r: {tuple(t["concept_ids"]) for t in r["found"]}
    log = {}
    for b in range(0, len(segments), args.batch):
        batch = segments[b:b + args.batch]
        before = {r["id"]: r for r in verify_translations(
            store, [dict(id=s["id"], source=s["src"], translation=hyps[s["id"]] or "") for s in batch], tgt)["items"]}
        todo = [s for s in batch if before[s["id"]]["missing"] and hyps[s["id"]]]
        results.update({s["id"]: hyps[s["id"]] for s in batch if hyps[s["id"]] is not None})
        for s in batch:
            log[s["id"]] = dict(checked=before[s["id"]]["checked"], missing_before=len(before[s["id"]]["missing"]))
        if not todo:
            continue
        items = [{"id": s["id"], src: s["src"], "translation": hyps[s["id"]],
                  "missing": [missing_line(t) for t in before[s["id"]]["missing"]]} for s in todo]
        got, limited = call(args, out / "raw" / f"r{b // args.batch:03d}", repair_prompt(items, src, tgt),
                            [s["id"] for s in todo], store, work, calls, dict(stage="repair", batch=b // args.batch))
        if limited:
            return 3
        if not got:
            continue
        after = {r["id"]: r for r in verify_translations(
            store, [dict(id=s["id"], source=s["src"], translation=got[s["id"]] or "") for s in todo], tgt)["items"]}
        for s in todo:
            old, new = found(before[s["id"]]), found(after[s["id"]])
            kept = old <= new and len(new) > len(old)
            log[s["id"]].update(missing_after=len(after[s["id"]]["missing"]), accepted=kept)
            if kept:
                results[s["id"]] = got[s["id"]]
    (out / "repairs.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
    return None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cli", choices=("codex", "claude", "grok", "meta"), required=True)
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
    p.add_argument("--base", type=Path, help="inject-repair: the finished inject run of the same model and rows")
    args = p.parse_args(argv)
    if (args.condition == "inject-repair") != (args.base is not None):
        p.error("--base is required for inject-repair and only for it")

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
    binary = {"codex": ["codex"], "claude": ["claude"], "grok": [str(GROK)], "meta": None}[args.cli]
    git = ["git", "-C", str(ROOT)]
    manifest = dict(commit=version(git + ["rev-parse", "HEAD"]),
                    dirty=bool(version(git + ["status", "--porcelain", "--", "eval/external"])),
                    cli_version=version(binary + ["--version"]) if binary else f"{META_URL} (httpx)",
                    cli=args.cli, model=args.model, effort=args.effort, condition=args.condition,
                    pair=str(args.pair), ids=args.ids, segments=len(segments), batch=args.batch,
                    base=str(args.base) if args.base else None,
                    isolation=ISOLATION[args.cli], system=SYSTEM if args.cli != "codex" else None)
    if not args.replay:
        (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")

    results, calls = {}, []
    if args.condition == "inject-repair":
        status = repair(args, segments, glossary, store, out, work, results, calls)
        if status is not None:
            return status
    for b in range(0, len(segments), args.batch) if args.condition != "inject-repair" else ():
        batch = segments[b:b + args.batch]
        ids = [s["id"] for s in batch]
        text = prompt(args.condition, batch, glossary["entries"], glossary["src"], glossary["tgt"], store)
        got, limited = call(args, out / "raw" / f"b{b // args.batch:03d}", text, ids, store, work, calls,
                            dict(batch=b // args.batch))
        if got:
            results.update({i: got[i] for i in ids})
        if limited:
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
