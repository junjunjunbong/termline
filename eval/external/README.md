# External terminology benchmarks

These runs measure whether agents keep a glossary's terms when they reach it through termline, compared with no glossary and with the glossary pasted into the prompt. The registered design is in Amendments 6 and 7 of the [protocol](../PROTOCOL.md).

Benchmark data, model outputs and scores stay under `data/raw/` and are never committed. WMT25 is CC BY-NC 4.0, and the WMT21 Korean references carry no license.

| Step | Command |
|---|---|
| WMT25 inputs and termline stores | `uv run --frozen python eval/external/wmt25_track1/prepare.py` |
| WMT21 download, export and scorer check | see [wmt21_enko/README.md](wmt21_enko/README.md), then `uv run --frozen python eval/external/wmt21_enko/prepare_runs.py` |
| WMT25 Track 2 export and scorer check | see [wmt25_track2/README.md](wmt25_track2/README.md), then `uv run --frozen python eval/external/wmt25_track2/prepare_runs.py` |
| Scored runs (three CLIs, four conditions) | `eval/external/run_scored.sh wmt25_track1 en-ru en-de en-es`, `eval/external/run_scored.sh wmt21_enko en-ko`, and for Track 2 `IDS=pilot BATCH=1 eval/external/run_scored.sh wmt25_track2 <report>...`, then `IDS=rest` |
| One run, or a key-free re-parse with `--replay` | `uv run --frozen python eval/external/cli_translate.py --help` |
| WMT25 scores | `uv run eval/external/wmt25_track1/score.py --pair data/raw/external/wmt25_track1/en-ru RUN_DIR...` |
| WMT21 scores | `uv run eval/external/wmt21_enko/score_runs.py --pair data/raw/external/wmt21_enko/en-ko RUN_DIR...` |
| Track 2 scores | `uv run eval/external/wmt25_track2/score_runs.py --root data/raw/external/runs/wmt25_track2 --stage pilot,rest` |
| Paired differences | `uv run --frozen python eval/external/compare.py MODEL_DIR...` |

## The CLIs

Each run uses one coding CLI on its own subscription login. `ISOLATION` in [`cli_translate.py`](cli_translate.py) lists what each CLI is denied, and every run's `manifest.json` records the commit, the CLI version and those limits.

- **Codex CLI.** The termline condition passes the MCP server with `-c mcp_servers.termline...`.
- **Claude Code.** The termline condition uses `--mcp-config`.
- **Native Grok Build.** This build cannot take a per-run MCP config. Its termline condition therefore uses a user-scope entry named `termline_bench` in `~/.grok/config.toml`, which runs [`termline_mcp.sh`](termline_mcp.sh) on the store named by `TERMLINE_BENCH_STORE`. Remove that entry when the runs finish.
