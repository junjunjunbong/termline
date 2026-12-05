# termline

termline keeps research agents on the team's precise domain terms, in every language. In Claude Code, agents look up terms and definitions, propose missing terms instead of coining them, and get each Markdown edit checked. When the team changes a term, a person decides once, and termline carries that decision into every document and every language. It keeps literals such as column names and command flags, and one [Relate](https://relatedb.ai) graph shows why each passage changes or stays.

Without the glossary, three agents called the team's *disease recall* (per photo) “photo hit rate” and *field disease recall* (per field) “field hit rate”, in English and Korean. [Field trial](examples/agents/runs/field-trial/report.md)

[<img src="docs/img/story-links-withheld.png" width="720" alt="With translation links withheld, Japanese and Korean renames drop from 1 to 0.">](docs/img/story-links-withheld.png)

*Tick **Withhold translation links**. Automatic renames drop from 1 to 0 in Japanese and Korean. A person decides.*

## See it in one minute

From the repository root, with [uv](https://docs.astral.sh/uv/) installed. No model key and no Claude Code are needed.

```sh
uv sync --frozen
uv run python examples/judge_check.py   # PASS: committed Kubernetes store + a fresh quickstart, with and without translation links
uv run python -m http.server 8473 --bind 127.0.0.1 --directory web
```

From a fresh clone with an empty uv cache, this block reached the served viewer in 3.2 seconds on a MacBook Pro. [Timing](docs/ENGINE.md#walkthrough-timing)

Open [http://127.0.0.1:8473/](http://127.0.0.1:8473/). The viewer opens on **One rename, end to end**: a team renamed *test batch* to *evaluation batch* in an English, Japanese and Korean handbook.

- **The Korean and Japanese sentences were renamed automatically.** Their English source already uses the new name. The card shows both sentences.
- **Click Remove this link and rerun** on the Korean sentence. Relate runs the engine's Cypher in your browser, and the sentence now needs a person. **Restore the link** brings the rename back. **Withhold translation links** does the same for the whole plan. Nothing changes on disk.
- **The `--test-batch` command flag is kept.** The pilot sentence goes to a person.
- **Switch Dataset to Kubernetes.** The same switch works on 2,572 real verdicts. Every verdict links to its upstream line.

Then open the page a person decides on, the `/termline:apply` review page, on a temporary copy:

```sh
uv run python examples/quickstart/review_demo.py
```

On that page:
- Expand **renamed automatically** and open **Why**. It shows the source sentence and the graph path.
- **Keep this one instead** overrules an automatic rename.
- **Decide later** sets a card aside.
- Ctrl-C stops the page and removes the copy.

## Use it in Claude Code

```text
/plugin marketplace add junjunjunbong/termline
/plugin install termline@termline
```

Run `/reload-plugins` with uv on your PATH. Claude gets the vocabulary skill, the tools to look up and propose terms, and an automatic check after every Markdown edit in the project.

**Three commands decide. Only apply changes documents.**

| Command | What you get |
| --- | --- |
| `/termline:start [folder]` | Reads the project, says what it read and skipped, and opens a page to choose standard names, separate meanings and approve new terms. Click a count to see example sentences. |
| `/termline:review` | Decide agent proposals and finish any cards left for later. |
| `/termline:rename <old> -> <new> [language]` | Record who chose the new standard and see how many passages it affects. |
| `/termline:apply [file or folder]` | See every automatic change with its evidence, overrule any of them, decide the uncertain passages, then confirm the diff in chat. |

**Day one**

1. Run `/termline:start` and decide the first glossary on the local review page.
2. Run `/termline:apply` and confirm the edits you want.
3. Agents look up definitions, propose missing terms and get each draft checked.

Decisions are rows in `vocab/*.csv`, with who decided each one, so a team shares the glossary through git. Projects that start creates merge those files line by line. If two people's rows conflict, the build stops with the line numbers. Any saved card can be reopened with **Edit decision**.

To try it on the clone, launch Claude Code in `examples/quickstart` and run `/plugin marketplace add ../..`.

**Share one writer.** A Relate store has one writer. To let several agents share one graph, start a server from the repository root:

```sh
uv run --extra agent termline mcp --project examples/quickstart --http 127.0.0.1:8765
```

In the client project, register the server:

1. Run `claude mcp add --scope project --transport http termline-team http://127.0.0.1:8765/mcp` in that project's shell.
2. Approve `termline-team` when Claude Code prompts.
3. Disable `plugin:termline:termline` in `/mcp`.

The shared server supports lookup, proposals and checks. While it runs, the automatic edit check finds it and asks it. Stop the server for local vocabulary maintenance.

**Codex and other clients.**
- `uv run termline install-agent --client codex --url http://127.0.0.1:8765/mcp` prints the Codex configuration. Other MCP clients can use the same URL.
- For standalone stdio, run the installer with `--store examples/quickstart/quickstart.rl`. Run the client with `termline` on its PATH and the `agent` extra installed.

[Agent usage guide](skills/termline/SKILL.md) · [Relate store locking](https://relatedb.ai/docs/guides/operate/two-processes-one-store/)

## How the graph decides

One persistent `.rl` store is built from the vocabulary files and the documents.
- **Nodes:** Concept, Term, Rule, Source, Change, Document, Passage, Mention and Proposal.
- **Relationships:** NAMES, TRANSLATION_OF, USES, REFERS_TO, DECIDED_BY, SIMILAR_TO and others.

How a decision is made:
- **The rename rule.** After a scan, a Cypher step upgrades a translated mention to *rename* only when its passage is `TRANSLATION_OF` a source passage that already `USES` the adopted term.
- **Paragraph-position links are checked first.** A link made by paragraph position is compared against content: the concepts each block names (through the terms in every language), numbers, inline code, link targets and length. If the content contradicts the link, the link stays as evidence but cannot rename anything automatically.
- **Every decision is recorded, and the viewer replays it.** Each decision keeps the edge it used and the verdict it would have had without that edge. The viewer loads the graph into Relate 1.4.0 in the browser and runs the engine's own Cypher, so the switch and **Remove this link and rerun** are computed in the page. **Cypher and returned rows** shows each statement.

How to inspect a decision:
- `termline why` explains any verdict.
- `termline query` runs any Cypher.
- `termline plan --without translation-links` repeats a plan with the links withheld.

[Five queries with answers](docs/QUERIES.md) · [Engine](docs/ENGINE.md)

## Command-line walkthrough

Every step runs locally without a key.

```sh
. .venv/bin/activate
Q=examples/quickstart
termline build --project "$Q"                              # 4 concepts, 19 terms
termline scan --project "$Q"                               # 6 documents, 24 passages, 26 mentions
termline lookup --project "$Q" 'score guide' --lang en      # allowed; en scoring guide, ja 採点ガイド, ko 채점 지침
termline propose --project "$Q" 'pause interval' --definition 'Time between evaluation runs.' --lang en --proposed-by writer
# pending proposal-e4bb31a8ef6c60100f9b; repeat to get the same ID
termline check --project "$Q" "$Q/drafts/clean.md" --lang en # No findings.
termline check --project "$Q" "$Q/drafts/drift.md" --lang en # score guide, test batch, QZX, Scoring Guidebook
termline plan --project "$Q" --change name-the-batch        # rename / keep / review: en 1/2/1, ja 1/2/0, ko 1/1/1
termline why --project "$Q" m-df3a3c59c732cb4acbc1          # 시험 묶음 → 평가 묶음, with its English source sentence

mkdir -p .cache
copy=$(mktemp -d .cache/handbook.XXXXXX)
cp -R "$Q/docs/." "$copy"
termline apply --project "$Q" --change name-the-batch --root "$copy" --write
# Diffs for en, ja and ko evaluation.md; two mentions remain for review.
termline export --project "$Q" --out web/data/quickstart.json.gz # prints gzip path and byte count
termline query --store stores/k8s-current.rl "MATCH (d:Document) RETURN d.lang AS lang, count(d) AS documents ORDER BY lang"
# en 985, ko 264
```

## GitHub check

The example workflow:
- checks changed Markdown lines;
- plans newly registered renames;
- updates one advisory PR comment;
- writes a job summary.

[Install the workflow](examples/github/README.md)

## Validation

termline is the product; these tests check it against decisions other people made. The protocol and answer-key hashes were fixed before scoring. The scored run happened once, and every deviation is a dated amendment. [Evaluation protocol](eval/PROTOCOL.md) · [Results](eval/results/scores.md)

**Kubernetes renamed *master* to *control plane*.** We scored termline against what contributors and translators actually did, at the revision before each edit. The vocabulary came only from each language team's own glossary.

| | termline | skip URLs and code | find-and-replace |
|---|---:|---:|---:|
| Occurrences contributors kept, changed anyway (damage) | **0 / 58** | 10 / 58 | 51 / 58 |
| English lines contributors renamed, renamed automatically | 32 / 110 | 110 / 110 | 110 / 110 |
| Translated passages translators fixed, renamed automatically | 69 / 202 | 170 / 202 | 170 / 202 |
| … the same with translation links withheld | 25 / 202 | — | — |

termline is conservative by design. It renames only with evidence and sends the rest to a person.

- **Damage.** After termline applied its patch, all 58 kept spellings were unchanged.
- **English lines.** All 110 were found: 32 renamed and 78 sent for review.
- **Translated passages.** Of the 202:
  - 69 renamed;
  - 98 sent for review;
  - 1 kept;
  - 34 missed, because the team glossaries lack the local old spelling (for example Japanese マスター).
- **Translation links.** The links in the graph turn review into a confident rename. Withholding them drops confident renames from 69 to 25.
- **How review is scored.** The registered metric counts review as a miss.

[Breakdown, post hoc](eval/posthoc/breakdown.json)

**Scored engine and submitted engine.** The scores come from the engine frozen before scoring. The submitted engine adds Korean word boundaries, content checks on paragraph-position links, and proposal and language handling. Re-judging all 2,572 decisions on the pinned Kubernetes snapshot with it changes one: the Korean compound 마스터노드 now goes to a person. [Pinned regression](docs/ENGINE.md#kubernetes-regression)

**Which terms did the agents use?** Three Claude Sonnet 5.5 agents drafted Methods, Results and a Korean summary from the same notes.

| Condition | Findings from termline's check in the final drafts | Model requests |
|---|---:|---:|
| No vocabulary | 12 (9 name drift, 1 unregistered name, 2 undefined abbreviations) | 3 |
| Vocabulary pasted into the prompt | 5 (4 unregistered names, 1 name drift) | 3 |
| termline tools | 0 | 11 |

- This is one live sample per condition, on a task and vocabulary we wrote. It shows behavior, not an effect size.
- No condition made a proposal in this sample.

[Recording and report](examples/agents/runs/field-trial/report.md)

## How it differs

- **Agent Lexicon** gives coding agents a reviewed vocabulary, scoped aliases and a check before a tool call. termline helps writers choose the team's term for a concept. When that term changes, a linked translation can follow its English source. Literals keep their spelling, and a person decides uncertain cases. [Agent Lexicon](https://github.com/SkeinRank/agent-lexicon)
- **Vale and alex** check prose against word lists. [Vale substitution checks](https://docs.vale.sh/checks/substitution) · [alex](https://github.com/get-alex/alex)
- **Translation platforms** maintain multilingual term bases for translators. [Crowdin](https://support.crowdin.com/glossary/) · [Lokalise](https://docs.lokalise.com/en/articles/1400629-glossary) · [Phrase](https://support.phrase.com/hc/en-us/articles/5709733372188-Term-Bases-Overview) · [Smartling](https://help.smartling.com/en-us/articles/16965806-introduction-to-the-glossary)

termline connects vocabulary proposals, document mentions and translated passages to concepts in one graph. Its rename plan protects individual occurrences and exposes the evidence for each decision.

## Model and key

Lookup, proposals, checks, plans, exports, the viewer, the review page and the MCP server all run locally.

The recorded live demo used Anthropic Claude Sonnet 5.5 (`claude-sonnet-5-5`).
- Replay the recording without credentials: `uv run python examples/agents/run.py --replay field-trial`.
- For a new live run, set `ANTHROPIC_API_KEY` in the shell that launches the demo.

[Agent demo](examples/agents/) · [Recorded model setting](examples/agents/runs/field-trial/manifest.json)
