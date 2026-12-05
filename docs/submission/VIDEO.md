# Two-minute video script (draft)

The tool is the hero. The graph's decision appears in the first 20 seconds, and the four commands tell the rest of the story. Kubernetes appears once, as evidence.

Every number on screen comes from one of these:
- a committed file (`eval/results/scores.md`, `examples/agents/runs/field-trial/report.md`);
- `examples/judge_check.py`;
- a live run shown on screen.

| Time | Screen | Narration |
|---|---|---|
| 0:00–0:20 | The viewer's opening page, **One rename, end to end** (`test batch → evaluation batch`). Hover the translated-sentence card: the Korean sentence beside its English source. Tick **Withhold translation links**: the card turns to *needs a person*, and the Japanese and Korean counts change. Untick. Point at the `--test-batch` card marked *Kept*. | "We renamed one term. termline changed the Korean and Japanese sentences by itself, because their English source already uses the new name. That's a link in the Relate graph. Take the link away, and a person has to decide. The command flag stays as it is." |
| 0:20–0:32 | `examples/agents/runs/field-trial/report.md`, condition `none`. Highlight *photo hit rate* in Methods, Results and the Korean summary. | "Without a shared vocabulary, three agents writing one report used a name the team never agreed on, in two languages." |
| 0:32–0:52 | Claude Code in the start demo folder. Type `/termline:start`. The page opens with what it read. On "Same concept, several names", click a count to show example sentences, then choose the English and Korean names. Click **Approve all new terms**, then **Finish**. | "One command reads the project and opens a page. I pick one name per language. Claude suggests; only my click saves." |
| 0:52–1:05 | Same session. Ask Claude to draft a Results paragraph. Show its lookup returning the standard name. Then an edit where the automatic check reports an old name and Claude fixes it. | "Now agents look the name up before writing, propose instead of inventing, and get checked after every edit." |
| 1:05–1:32 | `examples/quickstart`. `/termline:rename test batch -> evaluation batch`, then `/termline:apply`. Expand **renamed automatically**, open **Why** on the Korean row: its English source sentence and the path. On the English review card, choose B. Show **Decide later** on the other. **Finish**, confirm in chat, then the Git diff. | "Three commands decide; only apply changes documents. Every automatic change shows its evidence, and I can overrule it. What termline isn't sure of, it asks." |
| 1:32–1:50 | Viewer, Kubernetes dataset: the Korean persistent-volumes passage, *with* and *without the translation link* side by side, and its upstream line link. Cut to the damage table: 0 / 10 / 51 of 58. | "We checked it against what Kubernetes contributors actually did when they renamed master. Of 58 places they kept, find-and-replace changed 51, skipping URLs and code still changed 10, termline changed none." |
| 1:50–2:00 | The two install lines and the four commands from the README. | "Install it in Claude Code. Start, review, rename, apply. One vocabulary for your agents, in every language." |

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

## Recording notes

- **Format.** Record at 1440×900, terminal font 18 pt, review page and viewer at 110% zoom.
- **Real output only.** Show real outputs only; no mock screens. Cut; do not speed up.
- **No test text.** No test strings (such as "Test suggestion.") may appear on screen.
- **Captions.** Captions in English. Translate any Korean or Japanese on screen in a caption.
- **Agent scene.** It is one live sample per condition on our own task. Say so in the README and the description, not in the narration.
