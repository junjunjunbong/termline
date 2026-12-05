# Plan

Build everything on 2026-12-05. Deadline 2026-12-11 18:00 PST. Demo video at most 2 minutes. Judges clone the repository, run it, and inspect the committed Relate store without asking us anything; they use their own model key.

The product is the tool. Kubernetes, Microsoft and WMT data are validation sets.

## Done

- Data checks: Kubernetes GO, Microsoft PATCH, terminology benchmarks PATCH ([summary](data_checks/README.md)).
- Answer keys frozen before engine work ([EVAL_FREEZE.md](EVAL_FREEZE.md)).
- Engine slice: resolve, plan and why on English and Korean Kubernetes docs ([ENGINE.md](ENGINE.md)).

## Today

| Wave | Part | Hours | Owns |
| --- | --- | --- | --- |
| 1 | Core: vocabulary files and importers, generic corpus scan, rule-driven resolution, plan, why, apply, lookup, propose, approve, check, export; Kubernetes specifics move to a pack | 2-3 | `termline/` core modules, `packs/`, `tests/` |
| 1 | Agent connection: tool server, usage guide, one-line install, GitHub check | 2 | `termline/mcp_server.py`, `termline/install.py`, `skills/`, `action.yml`, `examples/github/` |
| 1 | Viewer: graph, per-language plan, evidence path, proposals | 2 | `web/` |
| 1 | Languages survey (running) | 1-2 | `docs/data_checks/D.md` |
| 2 | Agent team demo: several agents write with and without the vocabulary; per-language apply | 2 | `examples/agents/` |
| 2 | Validation: Kubernetes backtest (single scored run), Korean glossary adherence with and without the tool, WMT 2025 adherence | 2-3 | `eval/` |
| 3 | README for judges, Devpost text, 2-minute video script | 2 | docs |

Interfaces between parts are fixed in [CONTRACT.md](CONTRACT.md); parts code against it in parallel.

## Cut order if time runs short

1. Microsoft validation.
2. WMT 2025 adherence run.
3. Per-language agent team (one agent instead).
4. Keep: vocabulary, lookup, propose, check, plan with evidence, tool server, viewer, Kubernetes backtest.

## Before submission (needs the owner's decision)

- Make the repository public and add the GitHub topic `relate`.
- Disclose reused code from the owner's earlier project and significant AI use, as the rules require.
