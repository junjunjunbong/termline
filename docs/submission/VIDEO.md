# Two-minute video script (draft)

The tool is the hero. Kubernetes appears once, as evidence. Every number on screen comes from a committed file (`eval/results/scores.md`, `examples/agents/runs/field-trial/report.md`).

| Time | Screen | Narration |
|---|---|---|
| 0:00–0:15 | `examples/agents/runs/field-trial/report.md`, condition `none`. Highlight "photo hit rate" (Methods, Results) and "사진 검출률" (Korean summary). | "Three agents wrote one report from the same lab notes. Without a shared vocabulary they named the key number 'photo hit rate', and the Korean summary invented its own name." |
| 0:15–0:35 | Same report, condition `termline`. Then the recorded tool calls in `termline/methods.json`: lookup "photo hit rate" → existing concept "disease recall", definition, Korean "사진 단위 질병 재현율". | "With termline, each agent looks a name up before using it. The notes said 'photo hit rate'; the graph answered with the team's term, its definition and its Korean form." |
| 0:35–0:50 | `termline check examples/quickstart/drafts/drift.md`: four finding kinds. Then `termline propose` for a metric with a different denominator → `pending` with candidates. | "Before a draft is returned, check flags deprecated, coined and undefined names. A genuinely new metric is not merged into an old one: it waits for a person." |
| 0:50–1:25 | Viewer, change plan. Click a Korean passage → evidence path: Mention → Passage → TRANSLATION_OF → English passage → Term → Concept → Rule. Click a protected dataset column (keep). Then `termline apply --write` and the Git diff. | "When the team renames a concept, termline plans the change in every language. Each verdict is a path in the Relate graph: this Korean sentence changes because its English source already uses the new name. This one stays, because it is a column name." |
| 1:25–1:45 | README validation table: the 0 / 58 vs 51 / 58 row, then 69 vs 25 of 202. | "We checked it against what Kubernetes contributors actually did. In the files they edited, they left 58 occurrences of the old word alone; find-and-replace changed 51, termline none. And the translation links are what let it rename with confidence: 69 translated passages instead of 25." |
| 1:45–2:00 | README five-minute path; `termline mcp --http`; `stores/k8s-current.rl`; one `termline query`. | "One store, many agents. Clone it, connect your agent, and query the graph yourself." |

## Recording notes

- Record at 1440×900, terminal font 18 pt, viewer at 110% zoom.
- Show real outputs only; no mock screens. Cut, do not speed up.
- Captions in English. Korean on screen is translated in a caption.
- The agent scene is one live sample per condition on our own task. Say so in the README and the description, not in the narration.
