# Two-minute video script (draft)

The tool is the hero, and the four commands are the story. Kubernetes appears once, as evidence. Every number on screen comes from a committed file (`eval/results/scores.md`, `examples/agents/runs/field-trial/report.md`) or from a live run shown on screen.

| Time | Screen | Narration |
|---|---|---|
| 0:00–0:12 | `examples/agents/runs/field-trial/report.md`, condition `none`. Highlight "photo hit rate" in Results and "사진 검출률" in the Korean summary. | "Three agents wrote one report from the same lab notes. Each named the key number its own way." |
| 0:12–0:40 | Claude Code in the start demo folder. Type `/termline:start`. The review page opens. On the card "Same concept, several names", the counts per spelling are visible. Choose the English and Korean standard names (Write my own for "disease recall" if the notes never use it). Click **Approve all new terms**, then **Finish**. The chat summary appears. | "One command reads the project and opens a page. Same concept, three names: I pick one per language. Claude suggests, but only my click saves. That's the glossary." |
| 0:40–0:58 | Same session. Ask Claude to draft a Results paragraph from the notes. Show its lookup call returning the standard name. Then show an edit where the automatic check reports an old name and Claude fixes it. | "Now the agents look the name up before writing, propose instead of inventing, and get checked after every edit. I don't have to do anything." |
| 0:58–1:30 | `examples/quickstart`. Type `/termline:rename test batch -> evaluation batch` (it reports the recorded decision), then `/termline:apply`. The page header shows the automatic renames and keeps. Cut to `termline why m-df3a3c59c732cb4acbc1`, or the viewer's evidence path, for the Korean passage renamed automatically. Back on the page, open the Korean card whose English source still says "test batch", and choose B. Show that the `--test-batch` flag is kept. **Finish**, confirm in chat, then show the Git diff. | "Weeks later we rename a term. Three commands decide; only apply changes documents. This Korean sentence changes on its own, because its English source already uses the new name: a path in the Relate graph. This one's source still says the old name, so termline asks me. The flag stays." |
| 1:30–1:48 | README validation table: the 0 / 58 vs 51 / 58 row, then 69 vs 25 of 202. | "We checked it against what Kubernetes contributors actually did. They left 58 occurrences of the old word alone. Find-and-replace changed 51; termline changed none. Translation links in the graph raised confident renames from 25 to 69." |
| 1:48–2:00 | The two install lines (`/plugin marketplace add …`, `/plugin install termline@termline`) and the four commands from the README. | "Install it in Claude Code. Start, review, rename, apply. Your agents keep one vocabulary." |

## Before recording

- **Start demo folder.** Make a fresh folder that holds the lab notes (`examples/agents/notes/`) and the three no-vocabulary drafts from `examples/agents/runs/field-trial/none/` saved as Markdown. It needs no `termline.toml`, because start creates it. Run `/termline:start` there once to rehearse, then delete the generated files before the real take.
- **Install from the clone.** Install the plugin from the clone with `/plugin marketplace add <path to the clone>` and `/plugin install termline@termline`, then `/reload-plugins`.
- **Quickstart.** Rebuild with `uv run termline build --project examples/quickstart`. If the take records a rename, use a copy of the quickstart so the committed example stays clean.

## Recording notes

- **Format.** Record at 1440×900, terminal font 18 pt, review page and viewer at 110% zoom.
- **Real output only.** Show real outputs only; no mock screens. Cut; do not speed up.
- **Captions.** Captions in English. Translate any Korean on screen in a caption.
- **Agent scene.** It is one live sample per condition on our own task. Say so in the README and the description, not in the narration.
