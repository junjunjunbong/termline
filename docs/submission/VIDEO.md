# Two-minute video script

The tool is the hero. The video opens on why precise terms matter, the graph's decision follows by 0:32, and the three commands tell the rest of the story. Kubernetes appears once, as evidence.

[Hosted viewer](https://junjunjunbong.github.io/termline/) · [Claims and how to check them](../CLAIMS.md)

Every number on screen comes from one of these:
- a committed file (`eval/results/scores.md`, `eval/alone/run/comparison.md`, `examples/agents/runs/field-trial/report.md`);
- `examples/judge_check.py`;
- a live run shown on screen.

| Time | Screen | Narration |
|---|---|---|
| 0:00–0:12 | In the field-trial report, show the no-vocabulary rows for *disease recall* and *field disease recall*. Trace the writers' terms across Methods, Results and the Korean summary. | "Research agents need the team's precise terms. This team measures disease recall. Without a glossary, three agents wrote photo hit rate instead, in two languages." |
| 0:12–0:32 | Open the viewer's overview. Point to *evaluation batch* in the English source beside the Korean sentence. Click **Remove this link and rerun**. Hold on *Needs a person* and the count *3 → 2*. Point to `--test-batch` under *Kept*. | "When the team changes a term, every language must follow. The English source already says evaluation batch, so termline renames the linked Korean and Japanese sentences by itself. That link is in the Relate graph. Withhold it, and a person decides. The command flag keeps its spelling." |
| 0:32–0:52 | Claude Code in the start demo folder. Type `/termline:start`. The page opens with what it read. On "Same concept, several names", click a count to show example sentences, then choose the English and Korean names. Click **Approve all new terms**, then **Finish**. Cut to the linked document review and confirmation of the diff. | "Start reads the project. I choose the names, then review the document updates in the same flow. Claude suggests; I approve the standards and the diff." |
| 0:52–1:05 | Same session. Ask Claude to draft a Results paragraph. Show its lookup returning the standard name. Then an edit where the automatic check reports an old name and Claude fixes it. | "Now agents look the name up before writing, propose instead of inventing, and get checked after every edit." |
| 1:05–1:32 | `examples/quickstart`. `/termline:rename test batch -> evaluation batch`. Claude reports the recorded decision and opens the review page. Expand **renamed automatically**, open **Why** on the Korean row: its English source sentence and the path. On the English review card, choose B. Show **Decide later** on the other. **Finish**, confirm the diff in chat, then the Git diff. | "The team renamed test batch to evaluation batch. termline shows every passage that decision touches. Every automatic change shows its evidence, and I can overrule it. What termline isn't sure of, it asks. Nothing is written until I confirm." |
| 1:32–1:50 | Viewer, Kubernetes dataset: the Korean persistent-volumes passage, *with* and *without the translation link* side by side, and its upstream line link. Cut to the damage table: 0 / 4 / 10 / 51 of 58. | "Of 58 occurrences Kubernetes contributors kept, termline changed none, the model alone changed 4, skipping URLs and code changed 10, and find-and-replace changed 51." |
| 1:50–2:00 | The two install lines and the three commands from the README. | "Give agents the terms your team defined. When a term changes, carry that decision into every language with termline in Claude Code." |

## Before recording

- **Viewer.** Serve it with `uv run python -m http.server 8473 --bind 127.0.0.1 --directory web` and open `http://127.0.0.1:8473/#story`.
- **Start demo folder.**
  - Make a fresh folder that holds the lab notes (`examples/agents/notes/`) and the three no-vocabulary drafts from `examples/agents/runs/field-trial/none/`, saved as Markdown.
  - It needs no `termline.toml`, because start creates it.
  - Rehearse `/termline:start` there once, then delete the generated files before the real take.
- **Install from the clone.** Run `/plugin marketplace add <path to the clone>` and `/plugin install termline@termline`, then `/reload-plugins`.
- **Quickstart.**
  - Use a copy of `examples/quickstart` so the committed example stays clean.
  - Rebuild it with `uv run termline build --project <copy>`.
  - The copy already records *test batch → evaluation batch*, decided by *Evaluation team*. When Claude asks who decided, answer *Evaluation team*; rename reports that decision and opens its review. Keep the recorded decision: without it, the Korean and Japanese sentences are not renamed automatically and the scene has no Korean **Why**.

## Recording notes

- **Format.** Record at 1440×900, terminal font 18 pt, review page and viewer at 110% zoom.
- **Real output only.** Show real outputs only; no mock screens. Cut; do not speed up.
- **No test text.** No test strings (such as "Test suggestion.") may appear on screen.
- **Captions.** Captions in English. Translate any Korean or Japanese on screen in a caption.
- **Agent scene.** It is one live sample per condition on our own task. Say so in the README and the description, not in the narration.
