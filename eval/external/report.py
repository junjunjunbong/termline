"""Write eval/external/results.md from the scored external runs (Amendments 6 to 10).

Reads the scores.json files the three scorers wrote under data/raw/external/runs/ and the run logs, and writes
aggregate numbers only: no source, reference or model text, so the file can be committed while the benchmark data
and outputs stay uncommitted.

Run after scoring: uv run --frozen python eval/external/report.py
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from eval.external.cli_translate import events, limit_reached  # noqa: E402
from eval.external.compare import PAIRS, compare  # noqa: E402

RUNS = ROOT / "data/raw/external/runs"
OUT = Path(__file__).with_name("results.md")
MODELS = (("codex", "Codex CLI, gpt-6.2-sol"), ("claude", "Claude Code, claude-opus-5-5"), ("grok", "Grok Build, grok-4.7"))
CONDITIONS = ("none", "glossary", "oracle", "termline")
CONDITIONS8 = ("inject", "inject-repair", "termline2")  # Amendment 8, exploratory
CONDITIONS9 = ("none", "glossary", "oracle", "inject", "termline3")  # Amendment 9, exploratory, muse-ember-1.1 only
CONDITION_NAMES = dict(none="no glossary", glossary="glossary in prompt", oracle="row's own terms",
                       termline="termline tools", inject="termline terms in prompt",
                       **{"inject-repair": "termline terms + repair"}, termline2="termline tools, changed",
                       termline3="termline tools, shipped")
MCP = ("termline", "termline2", "termline3")
PAIRS8 = (("inject", "glossary"), ("inject", "termline"), ("inject-repair", "inject"), ("termline2", "termline"),
          ("inject", "none"))
MODELS8 = tuple(m for m in MODELS if m[0] != "claude")
MODELS9 = (("meta", "Meta Model API, muse-ember-1.1"),)
PAIRS9 = (("termline3", "none"), ("termline3", "glossary"), ("inject", "glossary"), ("inject", "none"),
          ("termline3", "inject"))
NAMES = dict(MODELS + MODELS9)


def tokens(cli, usage):
    """Input tokens with cached ones included, input tokens not read from cache, and output tokens, from each CLI's
    own usage fields."""
    u = {k: int(v or 0) for k, v in usage.items() if isinstance(v, (int, float))}
    if cli in ("codex", "meta"):  # cached_input_tokens is part of input_tokens
        total = u.get("input_tokens", 0)
        return total, total - u.get("cached_input_tokens", 0), u.get("output_tokens", 0)
    uncached = u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
    return uncached + u.get("cache_read_input_tokens", 0), uncached, u.get("output_tokens", 0)


def unparsed(log):
    text = log.read_text(encoding="utf-8") if log.is_file() else ""
    return len(re.findall(r": unparsed ", text))


def results_table(sets, conds=CONDITIONS, models=MODELS):
    """sets: list of (label, {cli: {cond: (scores, log paths)}})"""
    lines = ["| set | model | condition | translated | term success | chrF2++ | BLEU | calls (unparsed) | tool calls "
             "| call minutes | input tokens | not from cache | output tokens |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for label, by_cli in sets:
        for cli, name in models:
            for cond in conds:
                if cond not in by_cli.get(cli, {}):
                    continue
                s, logs = by_cli[cli][cond]
                t = s["term_success"]
                if "matched" in t:
                    success = f"{t['percent']:.1f}% ({t['matched']}/{t['eligible']})"
                    translated = f"{s['translated']}/{s['rows']}"
                else:
                    success = f"{t['percent']:.1f}% ({t['eligible']} entries)"
                    translated = f"{s['chapters'] - s['untranslated']}/{s['chapters']}"
                bad = sum(unparsed(l) for l in logs)
                tin, fresh, tout = tokens(cli, s["usage"])
                lines.append(f"| {label} | {name} | {CONDITION_NAMES[cond]} | {translated} | {success} | "
                             f"{s['chrf2pp']:.1f} | {s['bleu4']:.1f} | {s['calls']} ({bad}) | {s['tool_calls']} | "
                             f"{s['seconds'] / 60:.0f} | {tin:,} | {fresh:,} | {tout:,} |")
    return lines


def diff_table(sets, pairs=PAIRS, models=MODELS):
    lines = ["| set | model | " + " | ".join(f"{a} − {b}" for a, b in pairs) + " |",
             "|---|---|" + "---:|" * len(pairs)]
    for label, by_cli in sets:
        for cli, name in models:
            if cli not in by_cli:
                continue
            per_row = {c: s["per_row"] for c, (s, _) in by_cli.get(cli, {}).items()}
            cells = []
            for a, b in pairs:
                if a in per_row and b in per_row:
                    d, lo, hi = compare(per_row[a], per_row[b])
                    cells.append(f"{100 * d:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]")
                else:
                    cells.append("—")
            lines.append(f"| {label} | {name} | " + " | ".join(cells) + " |")
    return lines


def cost_table(sets, conds=("termline", "inject", "inject-repair", "termline2"), models=MODELS8):
    """Each condition's cost as a multiple of the glossary-in-prompt condition of the same model and set."""
    lines = ["| set | model | condition | input tokens | not from cache | output tokens | call minutes | calls |",
             "|---|---|---|---:|---:|---:|---:|---:|"]
    for label, by_cli in sets:
        for cli, name in models:
            runs = by_cli.get(cli, {})
            if "glossary" not in runs:
                continue
            g, _ = runs["glossary"]
            gt = tokens(cli, g["usage"])
            for cond in conds:
                if cond not in runs:
                    continue
                s, _ = runs[cond]
                t = tokens(cli, s["usage"])
                x = [f"{a / b:.2f}×" if b else "—" for a, b in zip(t, gt)]
                lines.append(f"| {label} | {name} | {CONDITION_NAMES[cond]} | {x[0]} | {x[1]} | {x[2]} | "
                             f"{s['seconds'] / g['seconds']:.2f}× | {s['calls']} vs {g['calls']} |")
    return lines


def repair_rows():
    """For each inject-repair run: segments with a term verify found missing, repair calls, and revisions kept."""
    rows = []
    groups = {}
    for f in sorted(f for stage in ("scored", "pilot", "rest")  # not the harness tests
                    for f in RUNS.glob(f"*/*/{stage}/*-medium/inject-repair/repairs.json")):
        rel = f.relative_to(RUNS)
        bench, pair, cli = rel.parts[0], rel.parts[1], rel.parts[3].removesuffix("-medium")
        key = (bench, pair.split("_")[0] if bench == "wmt25_track2" else pair, cli)
        g = groups.setdefault(key, dict(segments=0, terms=0, missing=0, sent=0, kept=0, still=0, calls=0))
        log = json.loads(f.read_text())
        g["segments"] += len(log)
        g["terms"] += sum(r["checked"] for r in log.values())
        g["missing"] += sum(r["missing_before"] > 0 for r in log.values())
        g["sent"] += sum("accepted" in r for r in log.values())
        g["kept"] += sum(bool(r.get("accepted")) for r in log.values())
        g["still"] += sum(r["missing_before"] for r in log.values() if not r.get("accepted"))
        g["still"] += sum(r.get("missing_after", 0) for r in log.values() if r.get("accepted"))
        g["calls"] += sum(c.get("stage") == "repair" for c in json.loads((f.parent / "calls.json").read_text()))
    for (bench, pair, cli), g in sorted(groups.items()):
        rows.append(f"| {bench} | {pair} | {NAMES[cli]} | {g['segments']} | {g['terms']} | {g['missing']} | "
                    f"{g['calls']} | {g['sent']} | {g['kept']} | {g['still']} |")
    return rows


def preferred_share():
    """After the fact: for each Track 1 pair, how each eligible reference term (its source side occurs in the row's
    source) relates to the glossary entry: the preferred form, an allowed form, or neither."""
    rows = []
    for pair in ("en-ru", "en-de", "en-es"):
        base = ROOT / "data/raw/external/wmt25_track1" / pair
        if not (base / "glossary.json").is_file():
            continue
        glossary = {e["source"].casefold(): e for e in
                    json.loads((base / "glossary.json").read_text(encoding="utf-8"))["entries"]}
        n = Counter()
        for s in map(json.loads, (base / "segments.jsonl").read_text(encoding="utf-8").splitlines()):
            for src, tgt in s["terms"]:
                if src.casefold() not in s["src"].casefold():
                    continue
                e = glossary.get(src.casefold())
                n["preferred" if e and e["preferred"].casefold() == tgt.casefold() else
                  "allowed" if e and tgt.casefold() in {a.casefold() for a in e["allowed"]} else "other"] += 1
        total = sum(n.values())
        rows.append(f"| {pair} | {total} | " + " | ".join(f"{100 * n[k] / total:.1f}%"
                                                         for k in ("preferred", "allowed", "other")) + " |")
    return rows


def run_sets(bench, pair, stage, name="scores.json"):
    out = {}
    for cli, _ in MODELS + MODELS9:
        for cond in dict.fromkeys(CONDITIONS + CONDITIONS8 + CONDITIONS9):
            f = RUNS / bench / pair / stage / f"{cli}-medium" / cond / name
            if f.is_file():
                log = f.parent.with_suffix(".log")
                out.setdefault(cli, {})[cond] = (json.loads(f.read_text()), [log])
    return out


def track2_sets(direction):
    out = {}
    root = RUNS / "wmt25_track2"
    for cli, _ in MODELS + MODELS9:
        for cond in dict.fromkeys(CONDITIONS + CONDITIONS8 + CONDITIONS9):
            f = root / "_scores" / "pilot+rest" / direction / f"{cli}-medium" / cond / "scores.json"
            if f.is_file():
                logs = sorted(l for stage in ("pilot", "rest")
                              for l in root.glob(f"{direction}_*/{stage}/{cli}-medium/{cond}.log"))
                out.setdefault(cli, {})[cond] = (json.loads(f.read_text()), logs)
    return out


def safety_stops():
    """Claude Code calls in the scored runs whose final result reports a safety-classifier stop."""
    rows = []
    for stage in ("scored", "pilot", "rest"):
        for run in sorted(RUNS.glob(f"*/*/{stage}/claude-medium/*")):
            if not run.is_dir() or ".stopped-" in run.name:
                continue
            stopped = total = 0
            for f in (run / "raw").glob("*.stdout"):
                total += 1
                for e in (json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.startswith("{")):
                    if e.get("type") == "result" and e.get("safety_stops"):
                        stopped += 1
            if stopped:
                rel = run.relative_to(RUNS)
                rows.append(f"| {rel.parts[0]} | {rel.parts[1]} | {CONDITION_NAMES[rel.parts[4]]} | {stopped} of {total} |")
    return rows


def context_texts(cli, raw):
    """Texts one call passed to termline_context (termline_lookup with scope "text" for the shipped tools), read
    from the CLI's raw event stream."""
    texts, seen = [], set()
    for line in raw.splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if cli == "meta" and e.get("type") == "tool_result" and e.get("name") == "termline_lookup":
            if not e.get("refused") and (e.get("arguments") or {}).get("scope") == "text":
                texts.append(e["arguments"].get("text", ""))
        elif cli == "claude" and e.get("type") == "assistant":
            texts += [b["input"].get("text", "") for b in e.get("message", {}).get("content", [])
                      if b.get("type") == "tool_use" and b.get("name", "").endswith("termline_context")]
        elif cli == "codex" and e.get("type") == "item.completed":
            item = e.get("item", {})
            if item.get("type") == "mcp_tool_call" and item.get("tool") == "termline_context":
                texts.append((item.get("arguments") or {}).get("text", ""))
        elif cli == "grok" and e.get("type") == "tool_call" and e.get("toolCallId") not in seen:
            seen.add(e.get("toolCallId"))
            raw_input = e.get("rawInput") or {}
            if str(raw_input.get("tool_name", "")).endswith("termline_context"):  # called through use_tool
                texts.append((raw_input.get("tool_input") or {}).get("text", ""))
            elif str(e.get("toolName", "")).endswith("termline_context"):
                texts.append(raw_input.get("text", ""))
    return texts


def track2_coverage(cond="termline", models=MODELS):
    """Share of each chapter's source characters a tools condition passed to termline_context."""
    data = ROOT / "data/raw/external/wmt25_track2"
    rows = []
    for direction in ("en-zh", "zh-en"):
        for cli, name in models:
            shares = []
            for report in sorted(data.glob(f"{direction}_*")):
                src = {r["id"]: r["src"] for r in map(json.loads, (report / "segments.jsonl").read_text(
                    encoding="utf-8").splitlines())}
                for stage in ("pilot", "rest"):
                    run = RUNS / "wmt25_track2" / report.name / stage / f"{cli}-medium" / cond
                    if not (run / "calls.json").is_file():
                        continue
                    ids = json.loads((report / f"{stage}.json").read_text())["ids"]
                    for c in json.loads((run / "calls.json").read_text()):
                        if c["ok"]:
                            raw = (run / "raw" / f"b{c['batch']:03d}-a{c['attempt']}.stdout").read_text(encoding="utf-8")
                            sent = sum(len(t) for t in context_texts(cli, raw))
                            shares.append(min(sent / len(src[ids[c["batch"]]]), 1.0))
            if shares:
                shares.sort()
                rows.append(f"| {direction} | {name} | {len(shares)} | {100 * shares[len(shares) // 2]:.0f}% | "
                            f"{sum(x < 0.9 for x in shares)} |")
    return rows


def lookup_kinds(cond="termline3", cli="meta"):
    """For each set of a tools run on the shipped MCP: the model calls, the text-scope and single-term lookups they
    made, the calls without a text-scope lookup, and tool calls refused or failed."""
    groups = {}
    for stage in ("scored", "pilot", "rest"):
        for run in sorted(RUNS.glob(f"*/*/{stage}/{cli}-medium/{cond}")):
            if not (run / "calls.json").is_file():
                continue
            rel = run.relative_to(RUNS)
            key = (rel.parts[0], rel.parts[1].split("_")[0] if rel.parts[0] == "wmt25_track2" else rel.parts[1])
            g = groups.setdefault(key, Counter())
            for c in json.loads((run / "calls.json").read_text()):
                raw = (run / "raw" / f"b{c['batch']:03d}-a{c['attempt']}.stdout").read_text(encoding="utf-8")
                kinds = Counter()
                for e in events(raw):
                    if e.get("type") == "tool_result":
                        scope = (e.get("arguments") or {}).get("scope", "term")
                        kinds["failed" if e.get("refused") or e.get("error") else scope] += 1
                g.update(kinds, calls=1, without=not kinds["text"])
    return [f"| {bench} | {pair} | {g['calls']} | {g['text']} | {g['term']} | {g['without']} | {g['failed']} |"
            for (bench, pair), g in sorted(groups.items())]


def size_rows(sets, conds=("glossary", "inject", "termline3"), cli="meta"):
    """Amendment 10: per glossary size and condition, the share of rows with every eligible term matched, and each
    enlarged size's paired difference in term success from the smallest glossary of the same condition."""
    rows = []
    first = sets[0][1].get(cli, {})
    for label, by_cli in sets:
        for cond in conds:
            if cond not in by_cli.get(cli, {}):
                continue
            per_row = by_cli[cli][cond][0]["per_row"]
            scored = [r for r in per_row if r["eligible"]]
            share = sum(r["matched"] == r["eligible"] for r in scored) / len(scored)
            diff = "—"
            if label != sets[0][0] and cond in first:
                d, lo, hi = compare(per_row, first[cond][0]["per_row"])
                diff = f"{100 * d:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]"
            rows.append(f"| {label} | {CONDITION_NAMES[cond]} | {100 * share:.1f}% ({len(scored)} rows) | {diff} |")
    return rows


def isolation_audit():
    """Tool calls outside each condition's tools in the scored runs, and whether the CLI refused them."""
    allowed = ("termline_context", "termline_lookup", "search_tool")  # search_tool: Grok's tool discovery
    rows = {}
    for stage in ("scored", "pilot", "rest"):
        for f in sorted(RUNS.glob(f"*/*/{stage}/*-medium/*/calls.json")):
            if ".stopped-" in f.parent.name:
                continue
            cli, cond = f.parent.parent.name.removesuffix("-medium"), f.parent.name
            for c in json.loads(f.read_text()):
                if c.get("stage") == "inject":  # audited in the inject run itself
                    continue
                odd = [t for t in c.get("tools") or []
                       if cond not in MCP or not str(t).split("__")[-1].endswith(allowed)]
                if not odd:
                    continue
                if cli in ("claude", "meta"):
                    denied = len([d for d in c.get("denied") or []])
                else:
                    prefix = "r" if c.get("stage") == "repair" else "b"
                    raw = f.parent / "raw" / f"{prefix}{c['batch']:03d}-a{c['attempt']}.stdout"
                    denied = raw.read_text(encoding="utf-8").count("Denied by permission policy")
                for t in odd:
                    key = (cli, CONDITION_NAMES[cond], str(t).split(":")[-1].split("__")[-1])
                    r = rows.setdefault(key, [0, 0])
                    r[0] += 1
                    r[1] += min(denied, 1)
                    denied = max(denied - 1, 0)
    return [f"| {NAMES[cli]} | {cond} | `{tool}` | {n} | {d} |" for (cli, cond, tool), (n, d) in sorted(rows.items())]


def stopped_attempts():
    """One row per stop: the attempts set aside at the same time, which run_scored.sh names with one timestamp."""
    groups = {}
    for d in sorted(d for stage in ("scored", "pilot", "rest") for d in RUNS.glob(f"*/*/{stage}/*-medium/*.stopped-*")):
        if not d.is_dir():
            continue
        rel = d.relative_to(RUNS)
        cli = rel.parts[3].removesuffix("-medium")
        calls = json.loads((d / "calls.json").read_text()) if (d / "calls.json").is_file() else []
        limit = any(limit_reached(cli, f.read_text(encoding="utf-8"), f.with_suffix(".stderr").read_text(encoding="utf-8"))
                    for f in (d / "raw").glob("*.stdout"))
        g = groups.setdefault((d.name.split(".stopped-")[1], rel.parts[0], rel.parts[2], cli),
                              dict(sets=set(), conditions=0, calls=0, ok=0, causes=set()))
        g["sets"].add(rel.parts[1])
        g["conditions"] += 1
        g["calls"] += len(calls)
        g["ok"] += sum(c["ok"] for c in calls)
        g["causes"].add("usage limit" if limit else "other")
    return [f"| {ts[:4]}-{ts[4:6]}-{ts[6:8]} {ts[8:10]}:{ts[10:12]} | {bench} | {stage} | {cli} | "
            f"{', '.join(sorted(g['sets']))} | {g['conditions']} | {g['calls']} | {g['ok']} | {', '.join(sorted(g['causes']))} |"
            for (ts, bench, stage, cli), g in sorted(groups.items())]


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    t1 = [("en-ru, registered 200 (primary)", run_sets("wmt25_track1", "en-ru", "scored", "scores-registered.json")),
          ("en-ru, all 500", run_sets("wmt25_track1", "en-ru", "scored")),
          ("en-de, all 500", run_sets("wmt25_track1", "en-de", "scored")),
          ("en-es, all 500", run_sets("wmt25_track1", "en-es", "scored"))]
    w21 = [("en-ko, 695 annotated test segments", run_sets("wmt21_enko", "en-ko", "scored"))]
    t2 = [(f"{d}, all chapters", track2_sets(d)) for d in ("en-zh", "zh-en")]
    s10 = [("en-de, 234 entries (Amendment 9)", t1[2][1]),
           ("en-de, 2,234 entries", run_sets("wmt25_track1", "en-de-plus2000", "scored")),
           ("en-de, 8,919 entries", run_sets("wmt25_track1", "en-de-plusall", "scored"))]
    md = ["# External terminology benchmarks: results",
          "",
          "Generated by [`report.py`](report.py) from the scored runs registered in "
          "[Amendments 6 to 9](../PROTOCOL.md). Aggregate numbers only; the benchmark data and model outputs stay "
          "uncommitted under `data/raw/`. Each model and condition ran once at medium effort on its own subscription "
          "CLI. Conditions: no glossary; the whole glossary in the prompt; only the row's own glossary terms (an "
          "upper reference); termline's MCP tools over a store built from the same glossary. The exploratory "
          "Amendments 8 and 9 are reported apart, in the last sections.",
          "",
          "Term success is the official measure of each benchmark: WMT25 Track 1's per-sentence lemma or surface "
          "match, WMT21's exact match after Moses tokenization (a Korean particle attached to a correct term counts "
          "as a miss), and WMT25 Track 2's micro-averaged entry ratio. An untranslated row or chapter counts as an "
          "empty translation. Calls include retries after unparsed output, which the retries column counts. Call "
          "minutes add the time of every call; conditions ran in parallel. Input tokens include cached tokens, so "
          "they are not comparable across CLIs, which count them differently.",
          "",
          "## Paired differences in term success",
          "",
          "Percentage points, with a 95% interval from 10,000 bootstrap resamples of rows (Track 2: chapters), "
          "seed 20261208. The registered comparisons are termline against no glossary and termline against the "
          "glossary in the prompt.",
          "",
          *diff_table(t1 + w21 + t2),
          "",
          "## WMT25 Track 1",
          "",
          "The registered 200 English–Russian rows are scored from the 500-row run, so their calls, time and tokens "
          "are those of the whole run.",
          "",
          *results_table(t1),
          "",
          "## WMT21 English–Korean",
          "",
          *results_table(w21),
          "",
          "Claude Code's safety classifier interrupted some of its calls on this COVID-19 medical text. Claude Code "
          "then continued the reply, and most interrupted calls still returned every translation. One batch of 20 "
          "segments in each of the row's-own-terms and termline conditions was stopped in all three attempts, so "
          "these 40 rows count as empty translations.",
          "",
          "| benchmark | set | condition | Claude Code calls with a safety stop |",
          "|---|---|---|---:|",
          *safety_stops(),
          "",
          "## WMT25 Track 2",
          "",
          "One chapter per call. The pilot (five chapters per direction) ran first; every pilot chapter parsed in "
          "every condition, so the remaining chapters ran with the same settings and the results include both.",
          "",
          *results_table(t2),
          "",
          "**After the fact: how much of each chapter reached termline.** Defined after the results were seen. For each "
          "chapter in the termline condition, the characters the answering call passed to `termline_context`, as a "
          "share of the chapter's source (capped at 100%). The prompt says the tool reads at most 20,000 characters "
          "and returns at most 32 terms per call, and asks for one paragraph at a time. Claude Code looked up part "
          "of most chapters and translated the rest without the glossary, which fits its lower termline score here.",
          "",
          "| direction | model | chapters | median share sent | chapters under 90% |",
          "|---|---|---:|---:|---:|",
          *track2_coverage(),
          "",
          "## Amendment 8 (exploratory)",
          "",
          "termline was changed after the Amendment 6 and 7 results were seen, so these runs are exploratory and do "
          "not replace the registered results above. Claude Code was not run, for cost. Conditions: termline terms "
          "in prompt (no tools; the runner lists termline's compact result under each segment or chapter); termline "
          "terms + repair (`termline.verify` checks those translations, and batches with a missing term get one "
          "repair call, kept only if it adds a term and loses none; its cost includes the first calls); termline "
          "tools, changed (compact results, plurals, and one call per batch asked for). The glossary-in-prompt and "
          "termline-tools rows are the Amendment 6 and 7 runs of the same model, repeated here for comparison.",
          "",
          *results_table(t1 + w21 + t2, ("none", "glossary", "termline") + CONDITIONS8, MODELS8),
          "",
          "### Paired differences in term success",
          "",
          "Percentage points, 95% bootstrap interval as above. All exploratory.",
          "",
          *diff_table(t1 + w21 + t2, PAIRS8, MODELS8),
          "",
          "### Cost against the glossary in the prompt",
          "",
          "Each run's totals divided by those of the glossary-in-prompt run of the same model and set. Input "
          "tokens include tokens read from cache; \"not from cache\" leaves them out. Call minutes add the time "
          "of every call.",
          "",
          *cost_table(t1[1:] + w21 + t2),
          "",
          "### Repairs",
          "",
          "From each repair run's log. Terms checked are those termline found in the source with a target form "
          "registered. A revision is kept only if verify finds every term it found before, plus at least one more. "
          "verify is more lenient than the official scorers (Amendment 8, Caveats).",
          "",
          "| benchmark | set | model | segments | terms checked | segments with a missing term | repair calls | "
          "segments sent | revisions kept | terms still missing |",
          "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
          *repair_rows(),
          "",
          "### How much of each chapter reached termline (changed tools)",
          "",
          "As above, for the changed tools, whose prompt asks for one call with the whole chapter.",
          "",
          "| direction | model | chapters | median share sent | chapters under 90% |",
          "|---|---|---:|---:|---:|",
          *track2_coverage("termline2"),
          "",
          "### After the fact: which form the Track 1 references use",
          "",
          "Defined after these results were seen. For each Track 1 row's reference term whose source side occurs in "
          "the source, whether the reference uses the glossary's preferred form, one of its allowed forms, or "
          "neither. A translation that always uses the preferred form can match an allowed-form reference only "
          "when the scorer's lemma match accepts it, so the preferred share bounds what following the glossary "
          "alone can reach.",
          "",
          "| pair | eligible reference terms | preferred form | allowed form | neither |",
          "|---|---:|---:|---:|---:|",
          *preferred_share(),
          "",
          "## Amendment 9 (exploratory): the shipped MCP tools on muse-ember-1.1",
          "",
          "The termline and changed-tools runs above used termline's MCP before it was reduced to three tools "
          "(`termline_lookup`, `termline_check`, `termline_propose`), so the shipped tools were not measured on "
          "Codex or Grok. Amendment 9 runs one more model, Meta's `muse-ember-1.1` at medium reasoning effort, on "
          "the Meta Model API: the runner calls the chat completions endpoint itself, with its own system prompt "
          "and no built-in tools. termline tools, shipped: the runner offers only `termline_lookup`, as the shipped "
          "MCP server lists it, runs each call through that server, and the prompt asks for one text-scope call "
          "with the whole batch (or chapter). The other four conditions are those of Amendments 6 and 8. Compare "
          "within this model only.",
          "",
          *results_table(t1 + w21 + t2, CONDITIONS9, MODELS9),
          "",
          "### Paired differences in term success",
          "",
          "Percentage points, 95% bootstrap interval as above. All exploratory.",
          "",
          *diff_table(t1 + w21 + t2, PAIRS9, MODELS9),
          "",
          "### Cost against the glossary in the prompt",
          "",
          "As in Amendment 8.",
          "",
          *cost_table(t1[1:] + w21 + t2, ("inject", "termline3"), MODELS9),
          "",
          "### Lookups in the shipped-tools runs",
          "",
          "Per set, from each answering or retried call's raw record: text-scope lookups, single-term lookups, "
          "calls that made no text-scope lookup, and tool calls refused or returning an error.",
          "",
          "| benchmark | set | model calls | text-scope lookups | single-term lookups | calls without a text-scope "
          "lookup | refused or failed |",
          "|---|---|---:|---:|---:|---:|---:|",
          *lookup_kinds(),
          "",
          "### How much of each chapter reached termline (shipped tools)",
          "",
          "As above: the characters passed to text-scope lookups, as a share of the chapter's source.",
          "",
          "| direction | model | chapters | median share sent | chapters under 90% |",
          "|---|---|---:|---:|---:|",
          *track2_coverage("termline3", MODELS9),
          "",
          "## Amendment 10 (exploratory): a glossary with entries the rows do not need",
          "",
          "The WMT25 en-de glossary holds only terms its 500 rows use (234 entries). Amendment 10 adds real "
          "English–German term pairs the rows do not need, from the WMT23 terminology task's medical abstracts, "
          "to 2,234 and 8,919 entries, and runs `muse-ember-1.1` as in Amendment 9 with the enlarged glossary "
          "pasted, termline's terms in the prompt, and the shipped tools. The 234-entry rows are the Amendment 9 "
          "runs.",
          "",
          *results_table(s10, ("glossary", "inject", "termline3"), MODELS9),
          "",
          "### Paired differences in term success",
          "",
          "Percentage points, 95% bootstrap interval as above. All exploratory.",
          "",
          *diff_table(s10, (("inject", "glossary"), ("termline3", "glossary")), MODELS9),
          "",
          "### Against the 234-entry glossary, and rows with every term right",
          "",
          "The difference pairs each row with the same condition's Amendment 9 run. Rows with every term right "
          "count the rows with at least one eligible term.",
          "",
          "| glossary | condition | rows with every term right | term success − 234 entries |",
          "|---|---|---:|---:|",
          *size_rows(s10),
          "",
          "### Cost against the glossary in the prompt",
          "",
          "As in Amendment 8, within each glossary size.",
          "",
          *cost_table(s10, ("inject", "termline3"), MODELS9),
          "",
          "## Isolation audit",
          "",
          "Tool calls outside `termline_context` and `termline_lookup` (or any tool call in a condition without "
          "tools) in the scored runs, read from each call's record and raw output. In Amendment 9 the runner "
          "answers any other tool call with an error and runs nothing. In Amendments 6 and 7 every one "
          "was refused by the CLI's permission rules before it ran. In Amendment 8, Grok's changed-tools runs made "
          "calls its rules did not refuse. The two `termline_check` calls passed text only to that read-only tool, "
          "which checks the text it is given. Each `use_tool` call without a tool name gave an input file under "
          "`/tmp` that did not exist, since these runs have no tool that writes files, and failed before reaching a "
          "tool. No termline store changed.",
          "",
          "| model | condition | tool | calls | refused |",
          "|---|---|---|---:|---:|",
          *isolation_audit(),
          "",
          "## Stopped attempts",
          "",
          "A run stopped by a harness failure was kept and the whole condition rerun (Amendment 6, Runs); the "
          "results above come from the completed reruns. The cause column checks each attempt's raw output for a "
          "refused call. After the first stop the runner was changed to stop at the first refused call instead of "
          "retrying it (commit 731b368); prompts and settings did not change.",
          "",
          "| set aside (KST) | benchmark | stage | model | sets | conditions | calls | calls answered | cause |",
          "|---|---|---|---|---|---:|---:|---:|---|",
          *stopped_attempts(),
          ""]
    OUT.write_text("\n".join(md), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
