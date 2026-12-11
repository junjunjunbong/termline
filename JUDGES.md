# Judging termline

Precise domain terms tell a reader whether a team measured *disease recall* per photo or *field disease recall* per field. termline gives research agents the team's definitions in each language and carries a person's naming decision across documents, showing which passages can change, which literals must stay and which translations need review.

Demo video (1:56): [youtu.be/WW3Wr5znwfw](https://youtu.be/WW3Wr5znwfw)

Hosted viewer: [junjunjunbong.github.io/termline](https://junjunjunbong.github.io/termline/), in the browser with nothing to install. The steps below run the same viewer locally.

The viewer opens with a five-step tour of its first screen, and the Kubernetes dataset with a three-step one. **Take the tour** in the header replays either.

## Try one rename, then review it

termline’s search for missing local spellings found three of the four occurrences of 제어 플레인 or 콘트롤 플레인 that an open Kubernetes pull request corrects to 컨트롤 플레인, the Korean glossary term for *control plane*. [Kubernetes pull request](https://github.com/kubernetes/website/pull/60099)

**Start the viewer.** From the repository root with [uv](https://docs.astral.sh/uv/) installed, run the README block. The project requires [Python 3.10 or newer](pyproject.toml) and [CI tests Python 3.11](.github/workflows/ci.yml). A fresh clone with an empty uv cache reached the viewer and its data in **3.2 seconds** on a MacBook Pro. That recorded time includes downloads and excludes installing Python, cloning and reading the page. [Timing record](docs/ENGINE.md#walkthrough-timing)

```sh
uv sync --frozen
uv run python examples/judge_check.py
uv run python -m http.server 8473 --bind 127.0.0.1 --directory web
```

1. Look for **PASS**. The check opens the shipped Kubernetes store, builds a fresh handbook and tests their Korean evidence paths in both switch positions.
2. In the [local viewer](http://127.0.0.1:8473/), the English source already uses *evaluation batch*. In the **Selected sentence** panel beside the graph, click **Remove this link and rerun** for the Korean sentence. The verdict changes from **Renamed automatically** to **Needs a person**, and the link turns dashed in the graph. Open **Cypher and returned rows**, then **Restore the link**. Open **See all 10 →** and tick **Withhold translation links**. The Japanese and Korean automatic counts each drop from 1 to 0. The `--test-batch` flag keeps its spelling.
3. Switch **Dataset** to **Kubernetes**, or [open the persistent-volumes example](http://127.0.0.1:8473/?data=k8s-current.json.gz#mention=m-6d2369ba901337a3118c) ([hosted](https://junjunjunbong.github.io/termline/?data=k8s-current.json.gz#mention=m-6d2369ba901337a3118c)). Follow either passage to its pinned upstream line.

**Open the human review page.** Run this in a second terminal and open the printed address. We measured **0.27 seconds** from launching the demo with `--no-browser` after sync to receiving its first local HTML response. This measures startup only.

```sh
uv run python examples/quickstart/review_demo.py --no-browser
```

Expand **renamed automatically** and open **Why** on the Korean row. Inspect the source sentence and graph path, then choose **Keep this one instead**. On an uncertain passage, choose **Decide later**. This is the document stage shared by start, review and rename, here on a temporary handbook. Ctrl-C stops it and removes the copy.

**See a missing spelling found and approved.** This runs without a model in under a second on a temporary handbook.

```sh
uv run python examples/quickstart/spelling_demo.py
```

The graph finds a Japanese sentence that says 試験組 where its English source says *evaluation batch*. A scripted agent proposes 試験組 as an old spelling and a scripted person approves it, both labeled on screen. The plan then renames it with the source sentence as evidence. Add `--review` to make the approval yourself on the real review page. On the shipped Kubernetes store, `uv run termline gaps --project packs/kubernetes --store stores/k8s-current.rl --change 'master=control plane' --lang ko` lists 15 Korean passages: two use spellings the Korean glossary lacks (제어 플레인, 콘트롤 플레인) and 13 leave the term out.

## How termline uses Relate

**One file, one writer.** `build` compiles the vocabulary CSVs and `scan` adds documents and mentions to a persistent `.rl` file. Open the [Kubernetes store](stores/k8s-current.rl) or the [field-trial store](examples/agents/runs/field-trial/team.rl) directly. When agents work together, one HTTP MCP process owns the store and handles their requests. [Store schema](docs/CONTRACT.md#store-schema) · [Shared access](docs/ENGINE.md#shared-access)

A Term `NAMES` a Concept. A Mention sits in a Passage of a Document, `REFERS_TO` the Concept and is `DECIDED_BY` a Rule. A Change adopts a Term, a Source records provenance and a Proposal can be `SIMILAR_TO` a Concept. These clauses from the Cypher rule identify eligible mentions and check the source.

```cypher
MATCH (m:Mention)-[:IN]->(p:Passage)-[link:TRANSLATION_OF]->(s:Passage)
MATCH (m)-[decision:DECIDED_BY]->(local:Rule)
MATCH (m)-[:FOR_CHANGE]->(:Change)-[:ADOPTS]->(term:Term)<-[:USES]-(s)
MATCH (rule:Rule {id:m.translation_rule})
WHERE decision.source_passage IS NULL AND link.consistent=true
```

For an eligible mention, a consistent link and the adopted term in the source can turn review into rename. The decision keeps the link and the previous local verdict. The engine runs `TRANSLATION_STATEMENTS` after scanning. The export carries those statements verbatim, and Relate WebAssembly executes them against a fresh in-memory graph on each rerun. [Cypher](termline/resolve.py) · [Engine execution](termline/ingest.py) · [Export contract](docs/CONTRACT.md#viewer-file) · [Browser execution](web/live.js)

These read-only commands use the shipped Kubernetes store. They explain the Korean example, query the graph directly and show the plan with the links withheld. [Queries with expected answers](docs/QUERIES.md)

```sh
uv run termline why --project packs/kubernetes m-6d2369ba901337a3118c
uv run termline query --store stores/k8s-current.rl "MATCH (d:Document) RETURN d.lang AS language, count(d) AS documents ORDER BY language"
uv run termline plan --project packs/kubernetes --change 'master=control plane' --lang ko --without translation-links
```

## Claims and how to check them

For the automated checks together, see the [CI workflow](.github/workflows/ci.yml). It uses both shipped stores and replays the recordings without credentials.

| Claim | Check |
|---|---|
| The engine and browser run identical Cypher. | Run `node web/tools/check_live.mjs` for both datasets in both switch positions. Look for **rename → review → rename** on removing and restoring each Korean example's link. The [export test](tests/test_viewer.py) compares statement text and order. |
| Paragraph position alone can be misleading. A contradictory link stays visible and cannot authorize a rename. | The [alignment tests](tests/test_alignment.py) exercise reordered paragraphs. The [engine](docs/ENGINE.md#language-and-paragraph-checks) lists the content cues. |
| Agents can look up agreed forms, definitions and protected spellings. | In the [CLI walkthrough](README.md#five-minutes-from-a-clone), look up *score guide*. Compare the returned forms with the [agent instructions](skills/termline/SKILL.md). |
| Agents can propose terms. Repeated submissions are idempotent, different definitions remain distinct and a person approves. | The [proposal tests](tests/test_api.py) vary the denominator under the same name and rebuild the vocabulary. [Review decisions](plugin/commands/review.md) |
| A Markdown edit gets feedback, including when the shared writer is running. Passing checks stay silent; pending work appears in review. | [Plugin hook and startup checks](tests/test_plugin.py) · [Shared-server tests](tests/test_shared_store.py) |
| Only people invoke the three commands. All three lead to document review and require confirmation of the exact diff before applying it. | Read [start](plugin/commands/start.md), [review](plugin/commands/review.md) and [rename](plugin/commands/rename.md), rendered from [termline/commands](termline/commands) for every client. All three tie confirmation to the exact preview; [installed-command tests](tests/test_user_commands.py) exercise the flow. |
| A person can choose between meanings, overrule an automatic change, defer a passage and reopen a choice. | Use the review demo above. The [glossary workflow tests](tests/test_glossary_workflows.py) cover the initial glossary cards, suggestions and undo. |
| Decisions have authors and survive a rebuild from CSVs shared in Git. Conflicting rows identify their lines. | [Rebuild from vocabulary](tests/test_review.py) · [Conflicting CSV rows](tests/test_project.py) |
| Protected flags, column names and URLs keep their spelling. Korean replacements handle particles and send ambiguous compounds to review. | [Context cases](tests/test_context.py) · [Korean boundary and particle tests](tests/test_resolution.py) |
| The agents' terminology changed with the vocabulary they received. | Run `uv run python examples/agents/run.py --replay field-trial`. Read the names in the Methods, Results and Korean summary alongside the [finding and request counts](examples/agents/runs/field-trial/metrics.json). |
| On the historical Kubernetes rename, termline preserved every kept spelling. Withholding links reduced automatic translation renames. | [Registered scores](eval/results/scores.md) cover both simple baselines and the links-withheld run. [Protocol and amendments](eval/PROTOCOL.md) · [Review breakdown](eval/posthoc/breakdown.json) |
| The registered model alone found more renames and damaged some kept occurrences. | In the [comparison](eval/alone/run/comparison.md), read the English **Damage** and **Rename recall** columns and the translation **Micro** column. The [method](eval/alone/README.md#rescore-committed-answers-without-a-model) reproduces the table from archived answers without a model call. |
| The graph finds translations that name a concept with no registered spelling, ignoring URLs and code. Agents only propose the word; a person approves it. | Run the spelling demo above, or the Kubernetes gap command. [Gap tests](tests/test_gaps.py) cover URL-only, code-only and link-target-only sources. [Spelling tests](tests/test_spelling.py) cover proposal, approval, rejection and the plan afterwards. |
| An agent's own edit that respells a protected occurrence gets a warning, and one that changes wording left to a person gets the reason. | [Guard tests](tests/test_guard.py) cover a command flag, ordinary prose, the pilot sentence and deleted text. From the command line: `termline check FILE --before OLD_FILE`. |
| After the fact, termline's keep decisions guarding the model's edits keep all 110 English renames and cut kept occurrences changed from 4 to 2. | [Post-hoc comparison](eval/posthoc/model_with_termline.md) · [Amendment 4](eval/PROTOCOL.md#amendment-4-2026-12-05-post-hoc). Reproduce with `TERMLINE_SCORED_RUN=1 uv run python -m eval.posthoc.model_with_termline scored --answers eval/alone/run`. |
| After the fact, the gap search showed a person 6 of the 34 missed translations. One approved spelling then raised translation recall from 69 to 74 of 202 without changing an English verdict. | [Spelling finder on the misses](eval/posthoc/gap_misses.md) · [Amendment 5](eval/PROTOCOL.md#amendment-5-2026-12-06-exploratory-post-hoc). The rules were committed before the single run. |
| On a second real rename, MDN's *Feature Policy* → *Permissions Policy*, termline renamed 105 of the 108 English lines contributors renamed and changed 3 of the 81 occurrences they kept. Find-and-replace changed 18. After the fact, reading MDN note boxes as prose raised the renames to 107 with the same 3 changed. Keeping sentences about the rename itself and hidden comments then cut the kept occurrences changed to 1, with the renames still at 107. Following MDN's redirect files found the English page for all 22 moved translations, but translations stay at 0 of 7 renamed because neither language team had the new name. | [MDN protocol](eval/mdn/PROTOCOL.md) · [Registered MDN scores](eval/mdn/results/scores.md). A separate run built the answer key from Git history without seeing the method. [MDN Amendment 1](eval/mdn/PROTOCOL.md#amendment-1-2026-12-06-after-the-fact) · [After-the-fact scores](eval/mdn/posthoc/callouts/scores.md) · [MDN Amendment 2](eval/mdn/PROTOCOL.md#amendment-2-2026-12-06-after-the-fact) · [Second after-the-fact scores](eval/mdn/posthoc/history/scores.md) · [Amendment 3 scores](eval/mdn/posthoc/past/scores.md) · [Translation scores](eval/mdn/posthoc/translations/scores.md) |
| On public translation benchmarks, agents with termline's lookup tools kept more glossary terms than agents with no glossary in all 21 model-and-set comparisons, and about as many as agents given the whole glossary in the prompt. | [Results, costs and failures](eval/external/results.md) for WMT25 Tracks 1 and 2 and the WMT21 English–Korean test, three CLIs and four conditions, registered in [Amendments 6 and 7](eval/PROTOCOL.md#amendment-6-2026-12-08-registered-before-any-scored-external-run). The data stay local under their licenses; [eval/external](eval/external/README.md) rebuilds the inputs, reruns any condition and re-parses kept raw output without a model with `--replay`. |
| After the fact, putting termline's terms for each segment into the prompt was not clearly below the pasted glossary in any of 14 Codex and Grok comparisons, at 0.47 to 1.03 times its input tokens. | Exploratory runs after changes made on seeing the registered results; Claude was not run, for cost. 11 showed no clear difference and 3 were higher. chrF2++ was 0.1 to 4.2 points lower. A repair call changed term success by at most 0.2 points. [Amendment 8](eval/PROTOCOL.md#amendment-8-2026-12-08-exploratory-registered-after-the-amendment-6-and-7-results-and-before-any-call-it-covers) · [Results](eval/external/results.md#amendment-8-exploratory) |
| After the MCP was reduced to three tools, a fourth model, Meta's `muse-ember-1.1`, with the shipped `termline_lookup` kept more terms than with no glossary in all 7 sets and was not clearly below the pasted glossary in any. | Exploratory; the Codex, Claude and Grok tools runs used the earlier MCP and were not rerun. Against the pasted glossary, 6 showed no clear difference and 1 was higher. The tools used 0.55 to 4.9 times its input tokens, and termline's terms in the prompt were above the tools in 4 of 7 sets. [Amendment 9](eval/PROTOCOL.md#amendment-9-2026-12-09-exploratory-registered-after-the-amendment-8-results-and-before-any-scored-call-it-covers) · [Results](eval/external/results.md#amendment-9-exploratory-the-shipped-mcp-tools-on-muse-ember-11) |
| After the fact, with 8,919 English–German glossary entries, most of them terms the text does not use, pasting the glossary lost 6.3 points of term success. termline's terms in the prompt lost about 1 point and stayed 7.0 points above pasting, at 1% of its input tokens. | Exploratory: one model (`muse-ember-1.1`), one pair, added entries from medical abstracts. The tools also lost 5.0 points at that size. chrF2++ with termline's terms in the prompt was 5.1 points below pasting. [Amendment 10](eval/PROTOCOL.md#amendment-10-2026-12-09-exploratory-registered-after-the-amendment-9-results-and-before-any-call-it-covers) · [Results](eval/external/results.md#amendment-10-exploratory-a-glossary-with-entries-the-rows-do-not-need) |
| The saved Kubernetes plan agrees with the shipped store. | Run `uv run python packs/kubernetes/compare.py < data/plans/current_master_control-plane.json`. Expect 2,572 compared and no added, removed or changed verdicts. |
| Local use and replay need no model key. A new live agent trial uses Anthropic. | The walkthrough above runs locally. [Agent demo modes](examples/agents/README.md) · [Recorded model](examples/agents/runs/field-trial/manifest.json) |
| The optional PR check reviews changed lines and new renames and updates one advisory comment and a job summary. | Run `uv run python examples/github/render_comment.py examples/github/fixture.json` for the comment. [Workflow and installation](examples/github/README.md) |
| A writer can trace an individual rename through the translated passage to the team's decision. | Follow **Open evidence** in the viewer. Compare that workflow with the linked vocabulary, prose-checking and translation tools in [How it differs](README.md#how-it-differs). |

## Limits

| Where to be cautious | What the evidence covers |
|---|---|
| Human review is a real cost. | Of 110 English lines contributors renamed, 32 were automatic and 78 needed a person. The registered score counts review as a miss. [Protocol](eval/PROTOCOL.md) · [Breakdown](eval/posthoc/breakdown.json) |
| A team glossary can omit local spellings. | Of 202 translated passages, 69 were renamed, 98 referred, one kept and 34 missed. Missing old forms include Japanese マスター. Withholding links reduced automatic renames to 25. The gap search was built for these misses after scoring. Measured once afterwards, it showed a person 6 of the 34. Approving the one spelling they share, マスター, made all 22 Japanese misses visible (5 renamed, 17 to a person). The other 10 stay missed. [Spelling finder on the misses](eval/posthoc/gap_misses.md) · [Scores](eval/results/scores.md) · [Breakdown](eval/posthoc/breakdown.json) · [Example](docs/submission/DEVPOST.md#validation) |
| The historical comparisons cover two renames, and the second has few translations. | For Kubernetes *master* → *control plane*, the model alone renamed 110/110 English lines and 170/202 translated passages, and changed 4/58 kept occurrences. termline changed 0/58. [Registered comparison](eval/alone/run/comparison.md) For MDN *Feature Policy* → *Permissions Policy*, only 7 translated lines changed, and neither team glossary had the new name. termline renamed none of them. [MDN protocol](eval/mdn/PROTOCOL.md) · [Registered MDN scores](eval/mdn/results/scores.md) |
| The model-with-termline combinations are post hoc. | They were defined after the model-alone results were seen and reuse the archived answers. They are not registered measures. [Amendment 4](eval/PROTOCOL.md#amendment-4-2026-12-05-post-hoc) |
| The agent field trial has one live sample per condition. | We wrote the task and vocabulary. The three agents made no proposals in this sample. These drafts show behavior on that task. [Recording and report](examples/agents/runs/field-trial/report.md) |
| Looking terms up is not better than pasting a glossary that fits in the prompt. | Against the pasted glossary, 14 of 21 comparisons showed no clear difference, 2 were higher and 5 lower, at 2.7 to 12 times the input tokens (0.9 to 7.4 without tokens read from cache). After the fact, putting termline's terms into the prompt cost about as much as pasting, but its chrF2++ was 0.1 to 4.2 points lower, and on Track 1 the references use the glossary's preferred form for only 81 to 84% of terms. Claude sent a median 40% of each Track 2 chapter to termline and trailed by 5 points. Claude's safety classifier withheld 40 Korean COVID-19 segments, counted as misses. With 8,919 English–German entries, most of them terms the text does not use, the tools also lost 5.0 points and were not clearly above pasting (one model, one pair). [Results](eval/external/results.md) · [Amendment 10](eval/external/results.md#amendment-10-exploratory-a-glossary-with-entries-the-rows-do-not-need) |
| The scored and submitted engines differ. | Re-running the submitted resolver changes one of 2,572 pinned decisions. The Korean compound 마스터노드 now needs a person. [Pinned regression and reproduction command](docs/ENGINE.md#kubernetes-regression) |
