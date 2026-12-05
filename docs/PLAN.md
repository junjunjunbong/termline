# Plan

Deadline: 2026-12-11 18:00 PST. Demo video: at most 2 minutes. Judges clone the repository, run it, and inspect the committed Relate store without asking us anything; they use their own model key.

## Done

- Data checks (2026-12-04/05): Kubernetes GO, Microsoft PATCH, terminology benchmarks PATCH. [Summary](data_checks/README.md)
- Vision fixed (2026-12-05): see [README](../README.md).
- Answer keys frozen before any engine work: [EVAL_FREEZE.md](EVAL_FREEZE.md).

## Next, in parallel (about 2 to 3 hours)

- **D. Other languages.** For every kubernetes/website localization: stale passages today, later human fixes and their lag, the language team's glossary, and whether the English rename commits can serve as a second answer key that judges can read. Picks the demo languages by pre-decided criteria.
- **E. Graph core.** Store schema, ingest of English and Korean at a given revision, mention-to-concept resolution, the plan query with evidence paths, and a command line. Developed on the current revision only; the historical answer key stays unread.

## Then (about 14 to 18 hours)

| Step | Hours | Output |
| --- | --- | --- |
| Ingest the chosen languages and their glossaries | 2 | One store, several languages |
| Agent team apply: per-language agents claim passages in the shared store and write change sets | 4 | Change sets with evidence |
| Tool server for agents: look up a term, list strings to keep, check a draft | 2 | Write-time guidance |
| Baselines: find-and-replace, keyword search, one long-context model call | 2 | Comparison rows |
| Viewer: graph, plan per language, time slider from the English change to the human fixes | 3 | Demo screen |
| Single scored run against the frozen answer keys | 1 | Backtest scoreboard |
| Write-time benchmark: with and without the tool, WMT 2025 English to Russian | 2 | Adherence scores |
| README for judges, Devpost text, 2-minute video | 3 | Submission |

## Cut order if time runs short

1. Fewer languages: Korean plus one or two.
2. One agent instead of a team.
3. Keep the backtest; it is the evidence for every claim.

## Before submission (needs the owner's decision)

- Make the repository public and add the GitHub topic `relate`.
- Disclose reused code from the owner's earlier project and significant AI use, as the rules require.
