<p align="center">
  <a href="https://junjunjunbong.github.io/termline/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/img/banner-dark.png">
      <img src="docs/img/banner.png" width="840" alt="termline. Terminology guardrails for AI agents. Keep agents on your team's exact terms via MCP and edit hooks, and review every rename before it touches a doc. SQLite store plan (handbook.db): test batch becomes evaluation batch; MCP lookup returns evaluation batch; Korean renames 시험 묶음 to 평가 묶음; Japanese renames テストバッチ to 評価バッチ; edit hook keeps command flag --test-batch.">
    </picture>
  </a>
</p>

<p align="center">
  <a href="https://junjunjunbong.github.io/termline/"><img src="docs/img/nav-try.svg" height="34" alt="Try it in your browser"></a>&nbsp;
  <a href="https://youtu.be/WW3Wr5znwfw"><img src="docs/img/nav-demo.svg" height="34" alt="Watch the 2-minute demo video"></a>&nbsp;
  <a href="#get-started"><img src="docs/img/nav-get-started.svg" height="34" alt="Get started"></a>&nbsp;
  <a href="#results"><img src="docs/img/nav-results.svg" height="34" alt="Results"></a>
</p>

<p align="center">
  <a href="https://github.com/junjunjunbong/termline/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/junjunjunbong/termline/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="License: Apache-2.0" src="https://img.shields.io/badge/license-Apache--2.0-3a3a38"></a>
  <a href="pyproject.toml"><img alt="Python 3.10 or newer" src="https://img.shields.io/badge/python-3.10%2B-3a3a38"></a>
  <a href="#how-it-stores-the-graph"><img alt="SQLite (stdlib)" src="https://img.shields.io/badge/storage-SQLite%20(stdlib)-3a3a38"></a>
  <a href="#connect-an-agent"><img alt="MCP: three tools" src="https://img.shields.io/badge/MCP-3%20tools-3a3a38"></a>
</p>

<p align="center">
  <img src="docs/img/demo.gif" width="840" alt="The termline viewer in six steps. The overview: termline renames 3 of the 10 places that use the old name. A Korean sentence is renamed because the English sentence it translates uses the new term. Removing that translation link makes pure JavaScript recompute the verdicts in the browser, and the sentence goes to a person. The Kubernetes overview: 67 of 2,572 places renamed. The saved evidence path from SQLite. The review page where a person keeps or changes each passage.">
</p>

<p align="center">
  <a href="#results">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/img/results-dark.png">
      <img src="docs/img/results.png" width="840" alt="What the measurements show. 0 findings: in agents' final drafts with termline, against 12 without a glossary and 5 with it pasted. One live sample per condition. +7.0 points: term success with termline's terms in the prompt instead of a pasted 8,919-entry glossary, at 1% of its input tokens. Exploratory, one model. 21 of 21: benchmark comparisons where termline raised term success over no glossary, by 8 to 42 points. Registered. 0 of 58: occurrences Kubernetes contributors kept were changed by termline; find-and-replace changed 51. Registered, scored once.">
    </picture>
  </a>
</p>

## Why termline

AI coding and writing agents drift from team vocabulary. In our field trial, *disease recall* is counted per photo and *field disease recall* per field. Without guardrails, three agents called them “photo hit rate” and “field hit rate”, in English and Korean—forcing readers to check denominators just to know what was measured. [Field trial](examples/agents/runs/field-trial/report.md)

Pasting a big glossary into the prompt degrades too: when we diluted an English–German glossary to 8,919 entries, pasting lost 6.3 points of term success, while injecting only termline's matched terms kept term success 7.0 points higher at 1% of the input tokens. [Results](#why-not-just-paste-the-glossary)

And when the team renames a term, edits have to reach every language without breaking literals. A command flag such as `--test-batch`, a URL or a quoted old name must stay. On the Kubernetes rename of *master* to *control plane*, find-and-replace changed 51 of the 58 occurrences contributors kept; termline changed **0 of 58**.

termline keeps one vocabulary in a zero-dependency SQLite store (`.db`) and puts it in the loop for both agents and people:

- **Guardrails while agents write.** Via MCP (`termline_lookup`, `termline_propose`, `termline_check`) and automatic edit hooks, agents look up agreed terms before writing, get checked after every edit, and propose missing terms instead of inventing them.
- **Safe, inspectable rename plans.** Every affected passage is classified as renamed, kept or needing a person, with its translation-link evidence saved in SQLite and replayable in pure JavaScript (`web/live.js`).
- **A person approves the exact diff.** The review page shows each passage, its source sentence and why. Nothing touches a document until a person approves the exact diff.

termline's search for missing local spellings found three of the four occurrences of 제어 플레인 or 콘트롤 플레인 that an open Kubernetes pull request corrects to 컨트롤 플레인, the Korean glossary term for *control plane*. [Kubernetes pull request](https://github.com/kubernetes/website/pull/60099)

## How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/img/how-it-works-dark.png">
    <img src="docs/img/how-it-works.png" width="840" alt="While an agent writes: a task goes to termline_lookup for the team's terms, the agent writes, and termline_check runs after every edit by hooks; an old or invented name loops back for a fix, and a missing term goes to termline_propose to wait for a person. termline_lookup and termline_check read one SQLite store in a single .db file with zero required dependencies and pure JS replay (no WASM). When a term changes: rename, SQLite plan with translation-link resolution, each passage renamed, kept or sent to a person, review page, and exact diff approved and then written.">
  </picture>
</p>

People use three commands. All three end in one review flow: **choose standards → review affected passages → confirm the diff**.

| Command | What a person does | In Claude Code |
|---|---|---|
| **start** | See what was read or skipped, choose standard names and meanings, then review the resulting document updates. | `/termline:start [folder]` |
| **review** | Settle agent proposals, missing translations and deferred cards, then inspect or overrule every document change. | `/termline:review [file or folder]` |
| **rename** | Record the new standard and who chose it, decide the affected passages, then confirm the diff. | `/termline:rename <old> -> <new> [language]` |

A [project installation](#connect-an-agent) names them `/termline-start`, `/termline-review` and `/termline-rename` in Claude Code, and `$termline-start`, `$termline-review` and `$termline-rename` in Codex.

Merging, splitting, editing a definition and writing your own wording are choices within the same review flow. Agents use three MCP tools:

| Tool | What it does |
|---|---|
| `termline_lookup` | Returns the agreed term, definition, allowed and avoided forms and protected spellings for one concept. With `scope: "text"`, returns one short line per term found in a task, passage or whole document. |
| `termline_propose` | Submits a missing term or an unregistered local spelling, with its evidence, for a person to decide in review. |
| `termline_check` | Checks a draft or a saved document for old, invented or undefined names, and for edits to spellings termline keeps. The hooks run it after every Markdown edit. |

<p align="center">
  <img src="docs/img/review-page.png" width="840" alt="The review page. Each passage shows A, before, and B, after, with its file and line, the reason and a Why panel. Buttons: A, keep; B, change; Write my own; Decide later.">
</p>
<p align="center"><sub>The review page. A person keeps, changes or rewrites each passage, or decides later. Every automatic change shows its evidence and can be overruled.</sub></p>

## How it stores the graph

- **Mode: single SQLite file (Python stdlib `sqlite3`).** Each project builds one persistent `.db` file from its vocabulary CSVs and documents using [termline/schema.sql](termline/schema.sql) (11 node tables and 10 join tables). Core `termline` has **zero required external dependencies**. The viewer replays an exported copy directly in JavaScript (`web/live.js`) with no WASM download.
- **Why this mode:** the file ships with the repository and opens directly, so every agent shares the same definitions and a reviewer can reopen the exact store behind a decision. WAL/file locking and transactions serialize updates safely, and an optional HTTP MCP server can serve several agents through one endpoint. [Shared access](docs/ENGINE.md#shared-access)
- **What the schema models:** concepts (with 256-dim signed character n-gram vectors stored as BLOBs) and their terms in each language; documents, passages and the mentions in them; translation links between passages; renames, proposed terms, and the rule that decided each mention.

<p align="center">
  <img src="docs/img/evidence-path.png" width="840" alt="The saved evidence path for the Korean mention 마스터: the mention is in a Korean passage at line 66, which is a translation of an English passage at line 95, which uses the term control plane. The mention was decided by the translated rule and suggests the Korean term 컨트롤 플레인.">
</p>
<p align="center"><sub>Why one Korean Kubernetes sentence was renamed: the mention, its passage, the English source passage and the term that source uses.</sub></p>

A mention **refers to a concept** and belongs to a passage. For an eligible translated mention, `resolve_translation_links` follows `translation_links` to the source passage and checks whether `passage_uses` records the term the change adopts.

Every decision can be queried again in read-only SQL. This query reads the evidence above from the shipped store:

```sh
uv run termline query --store stores/k8s-current.db "SELECT m.rule_id AS rule, link.basis AS alignment, s.line AS source_line, t.text AS term FROM mentions m
JOIN translation_links link ON link.passage_id = m.passage_id AND link.source_passage_id = m.decision_source_passage
JOIN passages s ON s.id = link.source_passage_id
JOIN passage_uses u ON u.passage_id = s.id JOIN terms t ON t.id = u.term_id
WHERE m.id = 'm-6d2369ba901337a3118c'"
```

| rule | alignment | source_line | term |
| --- | --- | --- | --- |
| translated | literal:ClaimRef | 95 | control plane |

- **Links are checked, not trusted.** Paragraph-position links are checked against concepts across languages, numbers, inline code, link targets and length. A contradictory link remains visible and sends the case to review. [Schema](docs/CONTRACT.md#store-schema) · [Resolution and alignment](docs/ENGINE.md#resolution-and-alignment)
- **The decision records its alternative.** It stores the link and the local verdict without it. The viewer runs the same four resolution rules in pure JavaScript ([`web/live.js`](web/live.js)): **Withhold translation links** recomputes the verdicts without the links in memory, and **Resolution steps and returned rows** shows each step. From the CLI, `termline why` explains a verdict, `termline query` runs read-only SQL, and `termline plan --without translation-links` shows the alternative. [Five queries with answers](docs/QUERIES.md)
- **The graph finds what the glossary is missing.** `termline gaps` returns translated passages whose source names a concept in prose while the translation names it with no registered spelling. Positions the plan keeps, such as URLs and code, do not count. On the shipped Kubernetes store it returns 15 Korean passages: two use spellings the Korean glossary lacks (제어 플레인 and 콘트롤 플레인), and 13 leave the term out. `uv run python examples/quickstart/spelling_demo.py` shows the whole path without a model. [Missing local spellings](docs/ENGINE.md#missing-local-spellings)
- **The same rules guard agents' edits.** After a Markdown edit, the check compares the previous text and warns when the agent respelled a protected occurrence or changed one the plan leaves to a person. [Draft checks](docs/ENGINE.md#draft-checks)

### Where the data lives

| Path | What it holds |
|---|---|
| [`stores/k8s-current.db`](stores/k8s-current.db) | The Kubernetes snapshot: 2,572 decisions, 8,895 nodes and 21,523 relationships (5.2 MB SQLite) |
| [`examples/quickstart/snapshot.db`](examples/quickstart/snapshot.db) | The Quickstart handbook, with a pending *pause interval* proposal. [Queries](docs/QUERIES.md) run on it |
| [`examples/agents/runs/field-trial/team.db`](examples/agents/runs/field-trial/team.db) | The recorded agent field trial |
| [`packs/kubernetes/vocab/`](packs/kubernetes/vocab), [`examples/quickstart/vocab/`](examples/quickstart/vocab) | The vocabulary CSVs the stores are built from |
| [`web/data/`](web/data) | The viewer's exports of both plans, and the recorded review for the browser review page |

## Why not just paste the glossary?

On the benchmark glossaries, pasting works about as well. Those glossaries hold only the terms their test rows use (181 to 1,630 entries). A real termbase mostly holds terms a given text never uses. We added real English–German term pairs from another WMT task (medical abstracts) to the 234-entry English–German glossary and ran `muse-ember-1.1` again.

| Term success (%), English–German, 500 rows | 234 entries | 2,234 entries | 8,919 entries | Input tokens at 8,919 |
|---|---:|---:|---:|---:|
| Glossary pasted | 81.0 | 76.2 | **74.8** | 2,733,785 |
| termline's terms in the prompt | 82.9 | 82.0 | **81.8** | 36,557 |
| termline tools | 82.1 | 80.5 | 77.2 | 239,773 |

- Pasting the larger glossaries lowered term success by 4.8 and 6.3 points, with both intervals below zero. termline's terms in the prompt lost about 1 point (intervals [−2.2, +0.4] and [−2.4, 0.0]) and were 5.7 and 7.0 points above pasting, with intervals above zero.
- The API cached none of the pasted list.
- The tools were 4.2 points above pasting at 2,234 entries but fell by 5.0 points at 8,919, where the difference from pasting was not clear. After the fact, 53 of their 138 single-term lookups at that size returned one of the added medical entries as the closest match.
- chrF2++ with termline's terms in the prompt was lower than with the pasted glossary, by 2.6 to 5.1 points.

Exploratory: one model, one language pair, added entries from another domain. [Amendment 10](eval/PROTOCOL.md#amendment-10-2026-12-09-exploratory-registered-after-the-amendment-9-results-and-before-any-call-it-covers) · [Results](eval/external/results.md#amendment-10-exploratory-a-glossary-with-entries-the-rows-do-not-need)

## Get started

### In the browser

Open the [hosted viewer](https://junjunjunbong.github.io/termline/). Nothing to install. It runs the same pure JavaScript resolution engine as the local viewer. A tour opens on the first visit. **Decide the 2 that need a person** opens the review page: keep, change or write your own wording, then approve the diff and read the `git diff` of exactly those lines. In the browser that page answers from a recording of the real review server.

### On your machine, in one minute

Run these commands from the repository root with [uv](https://docs.astral.sh/uv/) installed. The project requires [Python 3.10 or newer](pyproject.toml) and [CI tests Python 3.11](.github/workflows/ci.yml). The demo runs locally without Claude Code or a model key.

```sh
uv sync --frozen
uv run python examples/judge_check.py
uv run python -m http.server 8473 --bind 127.0.0.1 --directory web
```

The check prints **PASS** after opening the Kubernetes store and building a fresh handbook. On a MacBook Pro, this block reached the viewer and its data in **3.2 seconds** from a fresh clone with an empty uv cache. [Recorded timing](docs/ENGINE.md#walkthrough-timing)

Open the [local viewer](http://127.0.0.1:8473/). Its overview counts how many of the 10 mentions termline renames, keeps or sends to a person, and why. The English handbook already uses *evaluation batch* for *test batch*. Its linked Japanese and Korean sentences can follow the rename. A five-step tour opens on the first visit. In the **Selected sentence** panel beside the graph, see *시험 묶음* change to *평가 묶음*. Click **Remove this link and rerun**, then **Restore the link**. The `--test-batch` flag keeps its spelling and the pilot passage goes to a person. Switch **Dataset** to Kubernetes to inspect a verdict at its upstream line.

For the human review page, run this in a second terminal and open the printed address.

```sh
uv run python examples/quickstart/review_demo.py --no-browser
```

On this temporary handbook, open **renamed automatically → Why** to see the source sentence and graph path. Choose **Keep this one instead** to overrule a rename or **Decide later** on an uncertain passage. Ctrl-C removes the copy.

### In Claude Code, as a plugin

```text
/plugin marketplace add junjunjunbong/termline
/plugin install termline@termline
```

With uv on your PATH, run `/reload-plugins`. To install from this clone, launch Claude Code in `examples/quickstart` and use `/plugin marketplace add ../..` for the first line.

Propagating a glossary decision to documents always requires the person's confirmation of the exact diff, including during start. When a translation names a concept with a word the glossary lacks, such as Japanese マスター for *master*, the agent proposes that word after start, review or rename, citing the passages. In review a person compares each passage with its source, edits the word if needed, and approves or rejects it; review then renames those passages like any other.

Human decisions and their authors live in `vocab/*.csv`, shared through Git. New projects merge these files line by line. Conflicting rows stop the build with their line numbers. **Edit decision** reopens a saved card. [Plugin commands](plugin/commands/)

<a id="connect-an-agent"></a>
### In Claude Code and Codex, as a project installation

Install both clients in a project with one command from this clone. The project needs no setup first:

```sh
uv sync --frozen --extra agent
uv run termline install-agent --client both --project /absolute/path/to/project --write
```

This installs the MCP server, the Agent Skill, the three commands and lifecycle hooks while preserving unrelated settings. Accept Claude Code's project MCP prompt. In Codex, open `/hooks` to review and trust the generated hooks; installation does not grant trust. Then run `/termline-start` in Claude Code or `$termline-start` in Codex.

Ask either agent to write or edit a document normally. `termline_lookup` reads one concept by default, or, with `scope: "text"`, one short line per term found in a task, passage or whole document. Reuse vocabulary already supplied; only missing or ambiguous terms need another lookup. Set `context_injection = "auto"` under `[agent]` in `termline.toml` to add relevant vocabulary to every request. The hooks check Markdown edits, including edits made through the shell, stay silent when a check passes, and request one correction for clear errors. Agents propose missing terms; the person decides them in review. A saved decision is visible on the next tool call in the same agent session. Claude Code's plugin runs the same hooks.

[Setup, review and removal walkthrough](docs/AGENT_WORKFLOW.md). This project installation and the Claude marketplace plugin are alternative entry points; avoid enabling both hook sets in the same project.

## Results

Each real case was scored once against what contributors and translators did. Designs, answer keys and hashes were fixed in advance; later changes are dated amendments and reported apart. [Protocol](eval/PROTOCOL.md) · [Claims and how to check them](docs/CLAIMS.md) · [Limits](#limits)

| Evaluation | Status | Result |
|---|---|---|
| [Kubernetes: *master* → *control plane*](#kubernetes-master--control-plane) | registered, scored once | Changed **0 of 58** kept occurrences (model alone 4, find-and-replace 51). Renamed 32 of 110 English lines and 69 of 202 translated passages automatically. |
| [MDN: *Feature Policy* → *Permissions Policy*](#mdn-feature-policy--permissions-policy) | registered, scored once | Changed **3 of 81** kept occurrences (find-and-replace 18). Renamed 105 of 108 English lines automatically. |
| [Agents writing one report](#agents-writing-one-report) | one live sample per condition | **0** term findings in final drafts, against 12 without a glossary and 5 with it pasted. |
| [Public translation benchmarks](#public-translation-benchmarks) | registered | Raised term success over no glossary in **21 of 21** comparisons, by 8 to 42 points. Against the pasted glossary: 14 no clear difference, 2 higher, 5 lower. |
| [Larger glossaries](#why-not-just-paste-the-glossary) | exploratory | Pasting lost 6.3 points at 8,919 entries; termline's terms in the prompt lost about 1. |

### Kubernetes: *master* → *control plane*

The frozen engine was scored once against what contributors and translators did, using the revision before each edit and the language teams' own glossaries. The protocol and answer-key hashes were fixed in advance. [Registered scores](eval/results/scores.md)

| Check against contributor edits | termline | Model alone | Skip URLs and code | Find-and-replace |
|---|---:|---:|---:|---:|
| Kept occurrences changed anyway (damage) | **0 / 58** | 4 / 58 | 10 / 58 | 51 / 58 |
| English lines renamed automatically | 32 / 110 | 110 / 110 | 110 / 110 | 110 / 110 |
| Translated passages renamed automatically | 69 / 202 | 170 / 202 | 170 / 202 | 170 / 202 |
| Translated passages renamed with translation links withheld | 25 / 202 | not run | not run | not run |

A strong model alone found more renames, but it changed 4 occurrences contributors kept. termline changed none. The registered model was `gpt-6.2-sol` with `xhigh` reasoning, one call per document. [Comparison](eval/alone/run/comparison.md) · [Method and offline rescoring](eval/alone/README.md#rescore-committed-answers-without-a-model)

Review counts as a miss. termline found all 110 English lines and referred 78 to a person. Among the translations, 98 went to review, one was kept and 34 were missed because team glossaries lacked local spellings such as Japanese マスター. [Post-hoc breakdown](eval/posthoc/breakdown.json)

<details>
<summary>After the fact: the model with termline, the gap search on the 34 misses, and the submitted engine</summary>

**The model with termline.** Defined after these results were seen and scored on the same archived answers, without a new model call. When termline's keep decisions guard the model's edits, the model still renames all 110 English lines, and kept occurrences changed drop from 4 to 2. The two left are a linked design-document title, which termline's edit guard flags for a person. [Post-hoc comparison](eval/posthoc/model_with_termline.md) · [Amendment 4](eval/PROTOCOL.md#amendment-4-2026-12-05-post-hoc)

**The gap search on those 34 misses.** The gap search was built after the scoring. Its measurement rules were committed before it ran once on the historical revisions. It showed a person 6 of the 34 missed passages, all Japanese, sharing one spelling the Japanese glossary lacks, マスター. Approving that one spelling made all 22 Japanese misses visible: 5 renamed automatically and 17 sent to a person. Translation recall rose from 69 to 74 of 202. The 10 misses in other languages stay missed, and English verdicts did not change. [Spelling finder on the misses](eval/posthoc/gap_misses.md) · [Amendment 5](eval/PROTOCOL.md#amendment-5-2026-12-06-exploratory-post-hoc)

**The submitted engine.** It adds Korean word boundaries, checks on paragraph-position links, and changes to proposal and language handling. Re-running it on the pinned snapshot changes one of 2,572 decisions. The Korean compound 마스터노드 goes to review. [Pinned regression](docs/ENGINE.md#kubernetes-regression)

</details>

### MDN: *Feature Policy* → *Permissions Policy*

This second real case was registered and scored once in the same way. The W3C renamed the specification, and MDN's English pages followed in one migration. A separate run built the answer key from MDN's Git history without seeing termline's method. [MDN protocol](eval/mdn/PROTOCOL.md) · [Registered MDN scores](eval/mdn/results/scores.md)

| Check against contributor edits | termline | Skip URLs and code | Find-and-replace |
|---|---:|---:|---:|
| Kept occurrences changed anyway (damage) | **3 / 81** | 15 / 81 | 18 / 81 |
| English lines renamed automatically | 105 / 108 | 107 / 108 | 107 / 108 |
| Translated lines renamed automatically | 0 / 7 | 3 / 7 | 3 / 7 |

No method changed 63 of the 81 kept occurrences, which are API names such as `FeaturePolicy`. Of the 18 written as words, termline changed 3: a heading on Firefox's experimental-features page and two hidden HTML comments on the privacy page. The MDN pack protects API and header names, macros and code, as the protocol records. Neither the Japanese nor the Chinese glossary had the new name, so termline renamed none of the 7 translated lines. It sent the two lines that use the English name to a person, kept an English gloss in parentheses, and did not see four Japanese lines that use the local name 機能ポリシー. Find-and-replace scores 3 because any rename on a line counts. On two Chinese lines it wrote the English name where translators wrote 权限策略.

<details>
<summary>After the fact: note boxes, sentences about the rename, and translations</summary>

**MDN note boxes.** After scoring we found that two renamed lines sat in MDN note boxes, which Markdown marks like quotations, so termline had kept their wording. The MDN pack now reads note boxes as prose. Run once more on the same inputs and key, termline renames 107 of 108 English lines and still changes 3 of 81 kept occurrences. The registered result above stays as it is. [MDN Amendment 1](eval/mdn/PROTOCOL.md#amendment-1-2026-12-06-after-the-fact) · [After-the-fact scores](eval/mdn/posthoc/callouts/scores.md)

**Sentences about the rename.** On a current MDN page, termline also renamed a sentence that explains the rename itself, turning "the older Feature Policy specification, which was superseded by Permissions Policy" into nonsense. termline now keeps an old name when the same sentence names its successor next to a word such as *superseded by* or *renamed to*. The MDN pack also treats hidden HTML comments as literal. Run once more on the same inputs and key, termline still renames 107 of 108 English lines and changes 1 of 81 kept occurrences instead of 3. Both fixed occurrences are the hidden comments; the sentence rule changed nothing on the scored pages. The one left is the Firefox heading, which gives the name Firefox shipped. A third fix, found on current pages, sends an old name used on purpose without the new name to a person and keeps a heading that lists both names. On current English pages it stopped five unwanted renames and still renames the one real leftover; it changed no scored number. Kubernetes verdicts did not change. [MDN Amendment 2](eval/mdn/PROTOCOL.md#amendment-2-2026-12-06-after-the-fact) · [After-the-fact scores](eval/mdn/posthoc/history/scores.md) · [MDN Amendment 3](eval/mdn/PROTOCOL.md#amendment-3-2026-12-06-after-the-fact) · [Current pages before and after](eval/mdn/METHOD.md#amendment-3-development-check-after-the-fact) · [Amendment 3 scores](eval/mdn/posthoc/past/scores.md)

**MDN translations.** MDN moves English pages and records each move in a redirect file. termline now follows those files, and found the English page for all 22 of the 53 translations that had none at the same path. termline still renamed 0 of 7 translated lines, because neither the Japanese nor the Chinese team had a word for the new name; a person now sees 3 of the 7 instead of 2. The spelling finder showed 2 of the 7 passages but proposed no old spelling, so the four Japanese lines that use the local old name stay unseen, and termline found no local new name in the text. [MDN Amendment 4](eval/mdn/PROTOCOL.md#amendment-4-2026-12-06-after-the-fact-exploratory) · [Translation scores](eval/mdn/posthoc/translations/scores.md)

</details>

### Agents writing one report

Three Claude Sonnet 5.5 agents wrote Methods, Results and a Korean summary from the same notes.

| Vocabulary available | Findings in final drafts | Model requests |
|---|---|---:|
| None | 12 (9 name drift, 1 unregistered name, 2 undefined abbreviations) | 3 |
| Pasted into the prompt | 5 (4 unregistered names, 1 name drift) | 3 |
| termline tools | **0** | 11 |

One live sample per condition on a task and vocabulary we wrote shows what these agents did. An effect size would need independent tasks. No agent made a proposal in this trial. [Drafts and report](examples/agents/runs/field-trial/report.md) · [Counts](examples/agents/runs/field-trial/metrics.json)

### Public translation benchmarks

Three coding agents translated public terminology test sets: WMT25 Track 1 (English to German, Spanish and Russian), the WMT21 English–Korean test, and WMT25 Track 2 (Hong Kong Monetary Authority annual-report chapters between English and Traditional Chinese). Each agent had no glossary, the whole glossary pasted into the prompt, or termline's lookup tools over a store built from that glossary. Codex CLI (`gpt-6.2-sol`), Claude Code (`claude-opus-5-5`) and Grok Build (`grok-4.7`) ran each condition once at medium effort. The design was registered before the first scored call. [Amendments 6 and 7](eval/PROTOCOL.md#amendment-6-2026-12-08-registered-before-any-scored-external-run) · [Results, costs and failures](eval/external/results.md)

| Term success (%), Codex / Claude / Grok | No glossary | Glossary pasted | termline tools |
|---|---|---|---|
| WMT25 English–Russian, registered 200 rows | 43 / 45 / 37 | 76 / 78 / 74 | 77 / 76 / 79 |
| WMT25 English–German, 500 rows | 47 / 47 / 51 | 84 / 81 / 84 | 78 / 80 / 83 |
| WMT25 English–Spanish, 500 rows | 47 / 45 / 50 | 82 / 81 / 81 | 79 / 78 / 81 |
| WMT21 English–Korean, 695 segments | 56 / 63 / 61 | 67 / 74 / 72 | 64 / 71 / 73 |
| WMT25 Track 2 English–Chinese, 55 chapters | 73 / 75 / 72 | 97 / 97 / 98 | 97 / 92 / 98 |
| WMT25 Track 2 Chinese–English, 56 chapters | 77 / 79 / 77 | 96 / 96 / 97 | 96 / 91 / 97 |

termline raised term success over no glossary in all 21 model-and-set comparisons, by 8 to 42 points, with every 95% interval above zero. The 21 include the 500 Russian rows, of which the registered 200 are part. Against the pasted glossary, 14 comparisons showed no clear difference, 2 were higher (Grok on Russian) and 5 lower. The largest gaps were Codex on German (6 points) and Claude on Track 2 (5 points). After the fact we found that Claude sent a median 40% of each Track 2 chapter to termline and translated the rest without looking terms up, while Codex and Grok sent nearly all of it. termline used 2.7 to 12 times the input tokens of the pasted glossary (0.9 to 7.4 times without tokens read from cache) and 1.0 to 2.5 times the call time. These glossaries hold 181 to 1,630 entries and fit in a prompt. So the result is that agents reached about the same terms by looking them up as by reading the whole glossary, not that lookup beats pasting. [A later exploratory run](#why-not-just-paste-the-glossary) adds terms the text does not use to one glossary.

Claude's safety classifier withheld 40 COVID-19 segments in the Korean test, which count as misses. Claude runs stopped by its subscription limit were set aside and rerun in full; both attempts are reported.

<details>
<summary>After the fact: termline's terms in the prompt, and the shipped tools on another model</summary>

**termline's terms in the prompt.** After these results, termline learned to find English plurals and to give a short result for a whole document, and gained a check that needs no model. Exploratory runs on the same sets used Codex and Grok; Claude was not run, for cost. In the main new condition, the runner put termline's terms for each segment into the prompt, with no tools.

- Against the pasted glossary, 11 of 14 comparisons showed no clear difference, 3 were higher (Grok on Russian, Codex on English–Chinese) and none lower.
- It used 0.47 to 1.03 times the pasted glossary's input tokens and 0.78 to 1.12 times its call time.
- chrF2++ was 0.1 to 4.2 points lower in all 14.
- The changed tools cut tool calls by 70 to 95%, and their input tokens fell from 3.2–12 to 2.0–5.8 times the pasted glossary.
- One repair call per batch with a missing term changed term success by at most 0.2 points.
- On Track 1, 81 to 84% of reference terms use the glossary's preferred form, so following the glossary alone can reach little more.

[Amendment 8](eval/PROTOCOL.md#amendment-8-2026-12-08-exploratory-registered-after-the-amendment-6-and-7-results-and-before-any-call-it-covers) · [Results](eval/external/results.md#amendment-8-exploratory)

**The shipped tools on another model.** termline's MCP was then reduced to three tools, and a text lookup now returns the short result by default. The Codex, Claude and Grok tools runs above used the earlier tools and were not rerun. Instead, Meta's `muse-ember-1.1` ran every set in five conditions through its API, with the shipped `termline_lookup` as its only tool. These runs are exploratory, and the comparisons are within this one model.

- The shipped tools raised term success over no glossary in all 7 sets, by 9 to 35 points. Against the pasted glossary, 6 showed no clear difference and 1 was higher (Chinese–English); none was lower.
- termline's terms put into the prompt were again not below the pasted glossary: 4 sets were higher and 3 showed no clear difference. The tools were below the terms in the prompt in 4 of 7 sets, most on Russian (7.3 points on the registered 200 rows, 5.5 over all 500).
- Every call made a text lookup of its batch or chapter, and 110 of the 111 Track 2 chapters passed at least 90% of their text to it. On Track 1 the model also looked up 4.5 to 6.5 single terms per call. Another 12 single-term lookups failed because the model asked for the short result for a single term, which the tool then rejected; it now ignores that setting for a single term.
- The tools used 3.6 to 4.9 times the pasted glossary's input tokens on Track 1, about the same on Korean, and 0.55 to 0.58 times on Track 2, where the pasted glossary is longest. The terms in the prompt used 0.19 to 0.60 times.
- The tools' chrF2++ was within 0.5 points of the pasted glossary except on Korean (2.0 lower). The terms in the prompt were 0.4 to 2.8 points lower in all 7.

[Amendment 9](eval/PROTOCOL.md#amendment-9-2026-12-09-exploratory-registered-after-the-amendment-8-results-and-before-any-scored-call-it-covers) · [Results](eval/external/results.md#amendment-9-exploratory-the-shipped-mcp-tools-on-muse-ember-11)

</details>

### Limits

Where to be cautious, and what the evidence covers. [Every claim and how to check it](docs/CLAIMS.md)

| Where to be cautious | What the evidence covers |
|---|---|
| Human review is a real cost. | Of 110 English lines contributors renamed, 32 were automatic and 78 needed a person. The registered score counts review as a miss. [Protocol](eval/PROTOCOL.md) · [Breakdown](eval/posthoc/breakdown.json) |
| A team glossary can omit local spellings. | Of 202 translated passages, 69 were renamed, 98 referred, one kept and 34 missed. Missing old forms include Japanese マスター. Withholding links reduced automatic renames to 25. The gap search was built for these misses after scoring. Measured once afterwards, it showed a person 6 of the 34. Approving the one spelling they share, マスター, made all 22 Japanese misses visible (5 renamed, 17 to a person). The other 10 stay missed. [Spelling finder on the misses](eval/posthoc/gap_misses.md) · [Scores](eval/results/scores.md) · [Breakdown](eval/posthoc/breakdown.json) |
| The historical comparisons cover two renames, and the second has few translations. | For Kubernetes *master* → *control plane*, the model alone renamed 110/110 English lines and 170/202 translated passages, and changed 4/58 kept occurrences. termline changed 0/58. [Registered comparison](eval/alone/run/comparison.md) For MDN *Feature Policy* → *Permissions Policy*, only 7 translated lines changed, and neither team glossary had the new name. termline renamed none of them. [MDN protocol](eval/mdn/PROTOCOL.md) · [Registered MDN scores](eval/mdn/results/scores.md) |
| The model-with-termline combinations are post hoc. | They were defined after the model-alone results were seen and reuse the archived answers. They are not registered measures. [Amendment 4](eval/PROTOCOL.md#amendment-4-2026-12-05-post-hoc) |
| The agent field trial has one live sample per condition. | We wrote the task and vocabulary. The three agents made no proposals in this sample. These drafts show behavior on that task. [Recording and report](examples/agents/runs/field-trial/report.md) |
| Looking terms up is not better than pasting a glossary that fits in the prompt. | Against the pasted glossary, 14 of 21 comparisons showed no clear difference, 2 were higher and 5 lower, at 2.7 to 12 times the input tokens (0.9 to 7.4 without tokens read from cache). After the fact, putting termline's terms into the prompt cost about as much as pasting, but its chrF2++ was 0.1 to 4.2 points lower, and on Track 1 the references use the glossary's preferred form for only 81 to 84% of terms. Claude sent a median 40% of each Track 2 chapter to termline and trailed by 5 points. Claude's safety classifier withheld 40 Korean COVID-19 segments, counted as misses. With 8,919 English–German entries, most of them terms the text does not use, the tools also lost 5.0 points and were not clearly above pasting (one model, one pair). [Results](eval/external/results.md) · [Amendment 10](eval/external/results.md#amendment-10-exploratory-a-glossary-with-entries-the-rows-do-not-need) |
| The scored and submitted engines differ. | Re-running the submitted resolver changes one of 2,572 pinned decisions. The Korean compound 마스터노드 now needs a person. [Pinned regression and reproduction command](docs/ENGINE.md#kubernetes-regression) |

## How it differs

| Tool | Focus |
|---|---|
| [Agent Lexicon](https://github.com/SkeinRank/agent-lexicon) | Gives coding agents a reviewed vocabulary, scoped aliases and a pre-tool-call check. |
| [Vale](https://docs.vale.sh/checks/substitution), [alex](https://github.com/get-alex/alex) | Check prose against word lists. |
| [Crowdin](https://support.crowdin.com/glossary/), [Lokalise](https://docs.lokalise.com/en/articles/1400629-glossary), [Phrase](https://support.phrase.com/hc/en-us/articles/5709733372188-Term-Bases-Overview), [Smartling](https://help.smartling.com/en-us/articles/16965806-introduction-to-the-glossary) | Maintain multilingual glossaries for translators. |
| **termline** | Connects a writer's proposal, each mention and its translated passage to the same concept. A reviewer can follow that path to see why an individual occurrence should change or stay. |

## Other ways to use termline

<details>
<summary>Share one graph with several agents</summary>

A single SQLite store serializes writers cleanly via file locking and transactions. To share one endpoint across multiple agents, start the HTTP MCP server from the repository root and run the second command in the client project.

```sh
uv run --extra agent termline mcp --project examples/quickstart --http 127.0.0.1:8765
```

```sh
claude mcp add --scope project --transport http termline-team http://127.0.0.1:8765/mcp
```

Approve `termline-team` and disable `plugin:termline:termline` in `/mcp`. Agents send lookups, proposals and checks to this endpoint. Automatic edit checks find it too. Each request opens and closes the store, so human approval and graph rebuilds can run while clients stay connected. The next request reads the published vocabulary.

For Codex, `uv run termline install-agent --client codex --url http://127.0.0.1:8765/mcp` prints the configuration. Other MCP clients use the same URL. For standalone stdio use `--store examples/quickstart/quickstart.db` with the installer and put `termline` on the client's PATH with the `agent` extra installed. [Agent guide](skills/termline/SKILL.md)

</details>

<a id="five-minutes-from-a-clone"></a>
<details>
<summary>Run the command-line walkthrough on a copy</summary>

Run these commands from the repository root after `uv sync --frozen`.

```sh
. .venv/bin/activate
mkdir -p .cache
Q=$(mktemp -d .cache/handbook.XXXXXX)
cp -R examples/quickstart/docs examples/quickstart/drafts examples/quickstart/vocab examples/quickstart/termline.toml "$Q"
termline build --project "$Q"       # 4 concepts, 19 terms
termline scan --project "$Q"        # 6 documents, 24 passages, 26 mentions
termline lookup --project "$Q" 'score guide' --lang en
termline propose --project "$Q" 'pause interval' --definition 'Time between evaluation runs.' --lang en --proposed-by writer
termline check --project "$Q" "$Q/drafts/clean.md" --lang en
termline check --project "$Q" "$Q/drafts/drift.md" --lang en
sed 's/--test-batch/--evaluation-batch/' "$Q/docs/en/release.md" > "$Q/drafts/release-edit.md"
termline check "$Q/drafts/release-edit.md" --before "$Q/docs/en/release.md" --project "$Q" --lang en
termline plan --project "$Q" --change name-the-batch
termline why --project "$Q" m-df3a3c59c732cb4acbc1
termline apply --project "$Q" --change name-the-batch --root "$Q/docs" --write
termline export --live --project "$Q" --out "$Q/quickstart.json.gz"
termline query --store stores/k8s-current.db "SELECT lang, count(*) AS documents FROM documents GROUP BY lang ORDER BY lang"
```

The lookup accepts *score guide* and returns *scoring guide*, *採点ガイド* and *채점 지침*. Repeating the proposal returns the [same pending ID](examples/quickstart/vocab/proposals.csv). The clean draft passes. The drifting draft flags *score guide*, *test batch*, *QZX* and *Scoring Guidebook*.

The release draft check suggests *evaluation batch* in prose and asks you to restore the protected command-line option `--test-batch`.

The rename/keep/review counts are 1/2/1 in English, 1/2/0 in Japanese and 1/1/1 in Korean. Apply edits each language's evaluation document and leaves two mentions for review. Export prints the gzip path and byte count. The store query returns 985 English and 264 Korean documents. [Handbook](examples/quickstart/) · [Expected verdicts](examples/judge_check.py)

</details>

The optional GitHub pull-request check reviews changed Markdown lines, plans newly registered renames, updates one advisory comment and writes a job summary. [Install the PR check](examples/github/README.md)

## Model and key

Lookup, proposals, checks, plans, exports, the viewer, the review page and the MCP server run locally without a model key. Replay the recorded trial with `uv run python examples/agents/run.py --replay field-trial`. For a new live trial, set `ANTHROPIC_API_KEY` in the launching shell. The recording used Anthropic Claude Sonnet 5.5 (`claude-sonnet-5-5`). [Demo setup](examples/agents/README.md) · [Recorded settings](examples/agents/runs/field-trial/manifest.json)

## Prior work and AI use

termline began from the `v0.1.6` (`baseline-relate` tag) snapshot built on 2026-12-04 and has since migrated off Relate to a zero-dependency SQLite store and pure JavaScript browser engine. The baseline evaluations in `eval/` and `examples/agents/runs/` remain archived as measured on that baseline.

## License

Apache-2.0. See [LICENSE](LICENSE). Bundled third-party components and their licenses are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
