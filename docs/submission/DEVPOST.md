# Devpost description

**Try it in your browser, nothing to install:** [junjunjunbong.github.io/termline](https://junjunjunbong.github.io/termline/). A short tour, a live Relate rerun, and the review page where you make the decisions and approve the diff. [2-minute video](https://youtu.be/WW3Wr5znwfw) · [Claims and how to check them](../CLAIMS.md)

## Name and tagline

**termline**: AI agents and people write the team's precise domain terms in every language, and every document follows when a term changes.

## Inspiration

Precise domain terms tell readers what a team measured. In our field trial, *disease recall* was the fraction of diseased photos that triggered an alert. The team defined *field disease recall* as the fraction of affected fields where at least one diseased photo triggered an alert. Each field counted once, however many photos it contributed.

Without the glossary, the Methods and Results writers called these measures *photo hit rate* and *field hit rate*. The Korean summary translated both. A reader who knows the team's terms has to check the denominators to tell whether the authors mean the same measures. [Field-trial report](../../examples/agents/runs/field-trial/report.md)

When a team changes a term, someone searches every language by hand and hopes not to break a column name, a command flag or a link. A code editor's Rename Symbol command follows references. We wanted to follow a definition through prose so that when the team changes a term, readers find the new term in every language.

## What it does

termline gives people and AI agents one reviewed project vocabulary. It runs as a Claude Code plugin or a Claude Code/Codex project installation. A vocabulary graph connects the team's glossary and documents. Agents look up the term for the meaning they intend. When the team changes a term, a person records the decision once and reviews the proposed edits across languages before termline writes them.

**What agents do with three tools: lookup, check and propose**

- **Look up the term a task needs.** When a task names, defines or translates a concept, an agent gets the agreed name, its definition, the name in each language and the spellings that must not change.
- **Propose instead of inventing.** A new name becomes a pending proposal with its nearest concepts. Agents can't approve their own terms. A proposal that reuses an existing name with a disagreeing definition goes to a person instead of being merged; a different denominator counts as disagreeing. Two agents proposing different meanings for one name get two separate proposals.
- **Get checked after every edit.** When Claude edits a Markdown file in the project, termline checks it. A check that passes says nothing. Findings go back to the agent, which fixes old, invented or undefined names before a person reads the draft. A check that fails or runs out of time is reported, never counted as a pass. If the edit respelled something termline keeps, such as a command flag, or changed wording the plan leaves to a person, the agent hears that too.
- **Name what the glossary is missing.** The graph finds translated passages whose source names a concept while the translation uses a word the glossary lacks, such as Japanese マスター for *master*. Claude proposes that word with the passages as evidence; a person approves it in review, which then renames those passages with their source evidence.

**What a person does: three commands. Documents change only after the person confirms the exact diff.**

| Command | What happens |
|---|---|
| `/termline:start` | termline reads the project and opens a local review page at once. It first says what it read and what it skipped. Each card puts the options side by side:<br>• one concept written several ways: pick the standard name per language; click a count to see example sentences;<br>• one name used with two meanings: keep one meaning or split it into two concepts;<br>• new terms: approve them all in one click.<br>Claude suggests a choice and a reason; nothing is saved without a click. The same command then continues into document review and asks for confirmation of the exact diff. |
| `/termline:review` | First settle what waits: terms agents proposed, side by side with the nearest existing concept, missing spellings in translations and cards set aside earlier. Then review every document place that does not follow the glossary, in every language:<br>• clear cases rename automatically, and each one is listed with its reason and a **Why** panel showing the source sentence and graph path;<br>• uncertain passages appear as before-and-after cards;<br>• column names, URLs and command flags stay unchanged.<br>A person can overrule any automatic rename with **Keep this one instead**, or set a card aside with **Decide later** until the next review. The person confirms the diff in chat, and termline writes the edits. |
| `/termline:rename old -> new` | Record that a standard name changes, and who decided it. Then review the passages it affects the same way and confirm the diff. |

Start, review and rename share the document review stage. Choosing a standard saves the glossary; applying it to documents requires a separate confirmation of the exact diff.

Details:

- Only people can run the three commands; Claude cannot start them on its own.
- Every decision is a row in the project's vocabulary files, with who decided it. A team shares the glossary through git. New projects merge those files line by line, and the build stops with line numbers if two people's rows conflict.
- Any saved card can be reopened with **Edit decision**.
- Korean particles follow the new word (을/를, 이/가, 은/는). A Korean term inside a longer word (창 in 창고) is never renamed automatically.
- Beyond the plugin, one command installs the same three commands, hooks and MCP server in a Claude Code or Codex project. termline also has a command line, an MCP server that many agents share over HTTP, a GitHub pull-request check and a static viewer.

## How Relate is used

**One persistent `.rl` store, built from the vocabulary files and the documents.**
- Nodes: Concept, Term, Rule, Source, Change, Document, Passage, Mention and Proposal.
- Relationships: NAMES, TRANSLATION_OF, USES, REFERS_TO, DECIDED_BY, SIMILAR_TO and others.

**The graph makes the decision; it doesn't just store it.**
- After a scan, a Cypher step upgrades a translated mention to *rename* only when its passage is `TRANSLATION_OF` a source passage that already `USES` the adopted term.
- A link made by paragraph position is first checked against content. The check compares the concepts each block names (through the graph's terms in every language), numbers, inline code, link targets and length. A link the content contradicts stays visible as evidence but cannot trigger an automatic rename.
- Each decision records the edge it used and the verdict the mention would have had without it.
- The same pattern finds gaps: a translated passage `TRANSLATION_OF` a source that names a concept in prose, with no registered spelling of that concept in its own language. On the shipped Kubernetes store it returns 15 Korean passages, two of which use spellings the Korean glossary lacks.

**You can switch the graph off and watch the result change.**
- The viewer and the review page's document step have a **Withhold translation links** switch. It changes nothing on disk.
- In the viewer, the switch and **Remove this link and rerun** load the graph into Relate 1.4.0 in the browser and run the engine's own Cypher. **Cypher and returned rows** shows each statement and its rows.
- In the quickstart, flipping it moves the Japanese and Korean sentences from *renamed automatically* to *needs a person*.
- On the Kubernetes snapshot, a Korean persistent-volumes passage flips the same way.
- Over the historical Kubernetes translations, withholding the links cut confident renames from 69 to 25 of 202.

**Judges can inspect it directly.**
- `uv run python examples/judge_check.py` opens the committed Kubernetes store and a fresh quickstart. It prints both plans with and without translation links, and PASS or FAIL.
- The viewer opens on one overview: how many mentions are renamed, kept or sent to a person, and why. Every Kubernetes verdict links to the exact upstream line at the pinned commit.
- `termline why` explains any verdict, and `termline query` runs read-only Cypher.
- The committed stores (`stores/k8s-current.rl`, the agent run's `team.rl`) open directly.

## Validation

termline is the product; these tests check it against decisions other people made.
- The protocol and answer-key hashes were fixed before scoring (`eval/PROTOCOL.md`, `docs/EVAL_FREEZE.md`).
- The vocabulary came only from each language team's own glossary.
- The scored run happened once. Every deviation is a dated amendment.

**The case.** When Kubernetes contributors renamed *master* to *control plane*, they also left some occurrences unchanged in the same files. We scored termline against what they did, at the revision before each edit.

**Damage to text people kept.**

| Method | Kept occurrences changed (of 58) |
|---|---:|
| termline | **0** |
| model alone | 4 |
| skip URLs and code | 10 |
| find-and-replace | 51 |

After termline applied its patch, every one of the 58 spellings was unchanged.

**Lines people renamed.**

*110 English lines.*
- termline flagged all 110: 32 as confident renames and 78 for a person to review.
- The registered metric counts review as a miss, so its rename recall is 32/110.
- Find-and-replace and skip-URLs-and-code both score 110/110, at the cost of the damage above.

*202 translated passages.*

| termline outcome | Passages |
|---|---:|
| Renamed with confidence | 69 |
| Sent for review | 98 |
| Kept | 1 |
| Missed, because the teams' glossaries lack the local old spelling (for example Japanese マスター) | 34 |
| **Total** | **202** |

- With translation links withheld, confident renames drop to 25 and review rises to 142.
- Find-and-replace and skip-URLs-and-code both reach 170/202.
- The model alone renamed 110/110 English lines and 170/202 translated passages. [Registered comparison](../../eval/alone/run/comparison.md)
- *After the fact* (defined after seeing these results, same archived answers, no new model call): with termline's keep decisions guarding the model's edits, the model still renames 110/110 English lines and changes 2 kept occurrences instead of 4. Both are a linked design-document title, which termline's edit guard flags for a person. [Post-hoc comparison](../../eval/posthoc/model_with_termline.md)
- *After the fact* (rules committed before one run on the historical revisions): the gap search showed a person 6 of the 34 missed passages. Approving the one spelling they share, Japanese マスター, made all 22 Japanese misses visible, 5 renamed and 17 sent to a person, and raised recall from 69 to 74 of 202. [Spelling finder on the misses](../../eval/posthoc/gap_misses.md)
- Second real case, registered and scored once: MDN Web Docs renamed *Feature Policy* to *Permissions Policy*. termline renamed 105/108 English lines contributors renamed and changed 3/81 occurrences they kept; find-and-replace renamed 107/108 and changed 18/81. It renamed 0/7 translated lines because neither the Japanese nor the Chinese glossary had the new name. After the fact, reading MDN note boxes as prose raised the English renames to 107/108 with the same 3/81 changed. A second after-the-fact fix keeps an old name in a sentence that names its successor with a word such as *superseded by*, and keeps MDN's hidden HTML comments; it changed 1/81 kept occurrences with the renames still at 107/108. Following MDN's redirect files found the English page for all 22 moved translations; translations stay at 0/7 renamed because neither language team had the new name, and a person now sees 3/7 instead of 2/7. [MDN scores](../../eval/mdn/results/scores.md) · [After-the-fact scores](../../eval/mdn/posthoc/callouts/scores.md) · [Second after-the-fact scores](../../eval/mdn/posthoc/history/scores.md) · [Translation scores](../../eval/mdn/posthoc/translations/scores.md)

**Scored engine and submitted engine.**
- The scores above come from the engine frozen before scoring.
- The submitted engine adds the fixes described here: Korean word boundaries, content checks on paragraph-order links, and proposal and language handling.
- Re-judging all 2,572 decisions on the pinned Kubernetes snapshot with it changes one: the Korean compound 마스터노드 now goes to a person instead of being renamed.
- The committed store and the saved plan still match all 2,572 verdicts.

**Agents keep one vocabulary.** Three Claude Sonnet 5.5 agents wrote one report from the same lab notes under three conditions. Findings from termline's check in the final drafts:

| Condition | Findings | Breakdown | Model requests |
|---|---:|---|---:|
| No vocabulary | 12 | 9 name drift, 1 unregistered name, 2 undefined abbreviations | 3 |
| Vocabulary pasted into the prompt | 5 | 4 unregistered names, 1 name drift | 3 |
| termline tools | 0 | — | 11 |

- This is one live sample per condition, on a task and vocabulary we wrote. It shows behavior, not an effect size.
- No condition made a proposal in this sample.
- The transcripts replay without a key.

**Public translation benchmarks.** Codex CLI (`gpt-6.2-sol`), Claude Code (`claude-opus-5-5`) and Grok Build (`grok-4.7`) translated public terminology test sets. Each agent had no glossary, the whole glossary pasted into the prompt, or termline's lookup tools over a store built from that glossary. Every condition ran once at medium effort, under a design registered before the first scored call. [Results, costs and failures](../../eval/external/results.md)

| Term success (%), Codex / Claude / Grok | No glossary | Glossary pasted | termline tools |
|---|---|---|---|
| WMT25 English–Russian, registered 200 rows | 43 / 45 / 37 | 76 / 78 / 74 | 77 / 76 / 79 |
| WMT25 English–German, 500 rows | 47 / 47 / 51 | 84 / 81 / 84 | 78 / 80 / 83 |
| WMT25 English–Spanish, 500 rows | 47 / 45 / 50 | 82 / 81 / 81 | 79 / 78 / 81 |
| WMT21 English–Korean, 695 segments | 56 / 63 / 61 | 67 / 74 / 72 | 64 / 71 / 73 |
| WMT25 Track 2 English–Chinese, 55 report chapters | 73 / 75 / 72 | 97 / 97 / 98 | 97 / 92 / 98 |
| WMT25 Track 2 Chinese–English, 56 report chapters | 77 / 79 / 77 | 96 / 96 / 97 | 96 / 91 / 97 |

- termline beat no glossary in all 21 model-and-set comparisons, by 8 to 42 points, with every 95% interval above zero.
- Against the pasted glossary, 14 comparisons showed no clear difference, 2 were higher and 5 lower. The largest gaps were Codex on German (6 points) and Claude on Track 2 (5 points).
- After the fact we found that Claude sent a median 40% of each Track 2 chapter to termline; Codex and Grok sent nearly all of it.
- termline used 2.7 to 12 times the input tokens of the pasted glossary (0.9 to 7.4 times without tokens read from cache). These glossaries (181 to 1,630 entries) fit in a prompt, so this shows agents reach about the same terms by lookup, not that lookup beats pasting. A later exploratory run, below, adds terms the text does not use to one glossary.
- Claude's safety classifier withheld 40 COVID-19 segments in the Korean test; they count as misses.

**After the fact: termline's terms in the prompt.** We then made termline find English plurals and give a short result for a whole document, and added a check that needs no model. Exploratory runs on the same sets used Codex and Grok only, for cost. [Amendment 8](../../eval/PROTOCOL.md#amendment-8-2026-12-08-exploratory-registered-after-the-amendment-6-and-7-results-and-before-any-call-it-covers) · [Results](../../eval/external/results.md#amendment-8-exploratory)

- With termline's terms for each segment put into the prompt and no tools, 11 of 14 comparisons with the pasted glossary showed no clear difference, 3 were higher and none lower.
- That condition used 0.47 to 1.03 times the pasted glossary's input tokens and 0.78 to 1.12 times its call time. Its chrF2++ was 0.1 to 4.2 points lower.
- The changed tools cut tool calls by 70 to 95%. Their input tokens fell from 3.2–12 to 2.0–5.8 times the pasted glossary.
- One repair call for missing terms changed term success by at most 0.2 points.
- On Track 1, 81 to 84% of reference terms use the glossary's preferred form, so following the glossary alone can reach little more.

**After the MCP change: the shipped tools on another model.** termline's MCP was then reduced to three tools, and a text lookup now returns the short result by default. The Codex, Claude and Grok tools runs above used the earlier tools and were not rerun. Instead, Meta's `muse-ember-1.1` ran every set in five conditions through its API, with the shipped `termline_lookup` as its only tool. Exploratory, compared within this one model. [Amendment 9](../../eval/PROTOCOL.md#amendment-9-2026-12-09-exploratory-registered-after-the-amendment-8-results-and-before-any-scored-call-it-covers) · [Results](../../eval/external/results.md#amendment-9-exploratory-the-shipped-mcp-tools-on-muse-ember-11)

- The shipped tools raised term success over no glossary in all 7 sets, by 9 to 35 points. Against the pasted glossary, 6 showed no clear difference and 1 was higher (Chinese–English); none was lower.
- termline's terms put into the prompt were again not below the pasted glossary: 4 sets were higher and 3 showed no clear difference. The tools were below the terms in the prompt in 4 of 7 sets, most on Russian (7.3 points on the registered 200 rows, 5.5 over all 500).
- Every call made a text lookup of its batch or chapter, and 110 of the 111 Track 2 chapters passed at least 90% of their text to it. On Track 1 the model also looked up 4.5 to 6.5 single terms per call. Another 12 single-term lookups failed because the model asked for the short result for a single term, which the tool then rejected; it now ignores that setting for a single term.
- The tools used 3.6 to 4.9 times the pasted glossary's input tokens on Track 1, about the same on Korean, and 0.55 to 0.58 times on Track 2, where the pasted glossary is longest. The terms in the prompt used 0.19 to 0.60 times.
- The tools' chrF2++ was within 0.5 points of the pasted glossary except on Korean (2.0 lower). The terms in the prompt were 0.4 to 2.8 points lower in all 7.

**After the fact: a glossary with terms the text does not use.** The benchmark glossaries hold only terms their test rows use, while a real termbase mostly holds terms a given text never uses. We added real English–German term pairs from another WMT task (medical abstracts) to the 234-entry English–German glossary, making 2,234 and 8,919 entries, and ran `muse-ember-1.1` again. Exploratory, one model and one pair. [Amendment 10](../../eval/PROTOCOL.md#amendment-10-2026-12-09-exploratory-registered-after-the-amendment-9-results-and-before-any-call-it-covers) · [Results](../../eval/external/results.md#amendment-10-exploratory-a-glossary-with-entries-the-rows-do-not-need)

| Term success (%), English–German, 500 rows | 234 entries | 2,234 entries | 8,919 entries |
|---|---|---|---|
| Glossary pasted | 81.0 | 76.2 | 74.8 |
| termline's terms in the prompt | 82.9 | 82.0 | 81.8 |
| termline tools | 82.1 | 80.5 | 77.2 |

- Pasting the larger glossaries lowered term success by 4.8 and 6.3 points, with both intervals below zero. termline's terms in the prompt lost about 1 point (intervals [−2.2, +0.4] and [−2.4, 0.0]) and were 5.7 and 7.0 points above pasting, with intervals above zero.
- termline's terms used 5% and 1% of the pasted glossary's input tokens, which grew to 2.7 million over the 25 calls. The API cached none of the pasted list.
- The tools were 4.2 points above pasting at 2,234 entries, but fell by 5.0 points at 8,919, where the difference from pasting was not clear. After the fact, 53 of their 138 single-term lookups at that size returned one of the added medical entries as the closest match.
- chrF2++ with termline's terms in the prompt was again lower than with the pasted glossary, by 2.6 to 5.1 points.

## How we built it

- Python 3.11 and relate-db 1.4.0.
- The MCP Python SDK (stdio and streamable HTTP).
- A Claude Code plugin: skill, MCP server, hooks and commands.
- A one-file review page with no dependencies, served only on the local machine.
- A static viewer that runs from any web server.
- The Anthropic Messages API for the agent demo.

Every change was reviewed and tested before it reached `main`.

## Challenges

- **One writer per store.** A Relate store has one writer, and even a read-only open fails beside it.
  - Many agents share one MCP server over HTTP.
  - The server opens the store only for each request, so hooks and human review can read and publish between requests.
  - Proposals are idempotent.
- **Fast human review, without letting agents approve.**
  - Only people can run the commands.
  - Choices sit side by side.
  - Every click is saved to text files and can be reopened.
- **Similar is not the same.**
  - Two scores with different denominators should not merge.
  - A paragraph that sits in the same position is not necessarily the same paragraph.
  - Both now go to a person when the evidence disagrees.
- **Keeping the evaluation honest.**
  - Answer keys frozen with SHA-256.
  - Vocabulary taken from the teams' own glossaries.
  - One scored run, with the scored and submitted engines reported separately.

## What we learned

In one live sample per condition, writers used the team's recall terms in English and Korean with either the pasted glossary or termline. The check flagged 4 unregistered names in the pasted-glossary drafts. It returned 0 findings for the termline drafts. [Field-trial report](../../examples/agents/runs/field-trial/report.md)

Knowing the preferred term answers what to write. Updating a translation also takes evidence about the passage. In the handbook, the linked English sentence already uses *evaluation batch*, so termline can suggest the team's Korean term. Withhold that link and a person has to decide. The review page shows both sentences together.

A glossary that holds only the terms of the text is the easy case for pasting. The benchmark glossaries are built that way. When we added 8,685 real terms the text does not use, pasting lost 6.3 points of term success. termline's terms for each segment lost about 1. [Results](../../eval/external/results.md#amendment-10-exploratory-a-glossary-with-entries-the-rows-do-not-need)

## What's next

- Import the terms and definitions teams already maintain in translation tools.
- Find more of the missing local spellings. After one approved Japanese spelling, 10 of the 34 missed passages are still missed, in Spanish, Russian, Chinese, Polish and Portuguese.
- Let reviewers decide proposed terms and definitions alongside the writing in a pull request.
- Keep single-term lookups within the text's domain. With 8,919 English–German entries, 53 of 138 such lookups returned one of the added medical entries as the closest match, and the tools lost 5 points.
- Tell an agent when it has looked up only part of a long text. In the Track 2 benchmark, Claude sent about 40% of each chapter to termline and trailed the pasted glossary by 5 points.

## Built with

python · relate · cypher · mcp · claude-code · anthropic · claude · github-actions · javascript

## Disclosures

- **AI assistance:** termline was built with AI assistance. OpenAI Codex and Claude Code wrote code from written briefs; Claude Code also wrote the briefs, reviewed every change, ran the tests and made the commits.
- **Reused code:** None from earlier projects. Third-party components and their licenses are listed in `THIRD_PARTY_NOTICES.md`.
- **Data:** Kubernetes website content (CC BY 4.0) and Kubernetes community documents (Apache 2.0), pinned by commit; sources, licenses and SHA-256 recorded in `docs/data_checks/`.
- **Benchmark data:** WMT25 terminology data (CC BY-NC 4.0) and the WMT21 English–Korean test, pinned by revision and hash, were used locally and are not redistributed; only aggregate scores are committed.
- **Benchmark models:** Codex CLI (`gpt-6.2-sol`), Claude Code (`claude-opus-5-5`), Grok Build (`grok-4.7`) and Meta's `muse-ember-1.1` on the Meta Model API translated the benchmark sources. Reference translations were never sent to a model.
