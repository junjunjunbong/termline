# termline

Agents look up the agreed term before they write and propose a new one when the vocabulary has a gap. Termline checks their drafts against that shared vocabulary. When a term changes, termline plans the rename in every language and shows the evidence for changing or keeping the wording in each passage.

## Five minutes from a clone

Run this block from the repository root with uv installed. The example is a bilingual handbook whose team renamed *test batch* to *evaluation batch*. The shipped stores and this walkthrough run locally without a model key.

```sh
uv sync --frozen
. .venv/bin/activate
Q=examples/quickstart
termline build --project "$Q"                              # 4 concepts, 14 terms
termline scan --project "$Q"                               # 4 documents, 16 passages, 17 mentions
termline lookup --project "$Q" 'score guide' --lang en      # allowed; use scoring guide / 채점 지침
termline propose --project "$Q" 'pause interval' --definition 'Time between evaluation runs.' --lang en --proposed-by writer
# pending proposal-e4bb31a8ef6c60100f9b; repeat to get the same ID
termline check --project "$Q" "$Q/drafts/clean.md" --lang en # No findings.
termline check --project "$Q" "$Q/drafts/drift.md" --lang en # score guide, test batch, QZX, Scoring Guidebook
termline plan --project "$Q" --change name-the-batch        # rename / keep / review: en 1/2/1, ko 1/1/1
termline why --project "$Q" m-df3a3c59c732cb4acbc1          # 시험 묶음 → 평가 묶음; English passage uses evaluation batch

mkdir -p .cache
copy=$(mktemp -d .cache/handbook.XXXXXX)
cp -R "$Q/docs/." "$copy"
termline apply --project "$Q" --change name-the-batch --root "$copy" --write
# Diffs for en/evaluation.md and ko/evaluation.md; two mentions remain for review.
termline export --project "$Q" --out web/data/quickstart.json.gz # prints gzip path and byte count
termline query --store stores/k8s-current.rl "MATCH (d:Document) RETURN d.lang AS lang, count(d) AS documents ORDER BY lang"
# en 985, ko 264
uv run python -m http.server 8473 --bind 127.0.0.1 --directory web
```

Open the local viewer. Select **Draft checks** for the two drafts, **Vocabulary → Proposals** for the pending term, or switch **Dataset** to Kubernetes and inspect the Korean persistent-volumes decision. Stop the server with Ctrl-C. [Open viewer](http://127.0.0.1:8473/) · [Five queries with answers](docs/QUERIES.md)

On a MacBook Pro the block took 2.5 seconds through serving the export from a fresh clone with uv's package cache warm, and 4.7 seconds with an empty project cache. Time your checkout with `uv run --isolated --no-project python examples/quickstart/time_walkthrough.py`. [Timing conditions](docs/ENGINE.md#walkthrough-timing)

## Connect an agent

```text
/plugin marketplace add junjunjunbong/termline
/plugin install termline@termline
```

Run `/reload-plugins` with uv on your PATH. Claude gets the vocabulary skill, the MCP tools, and automatic feedback after a Markdown edit in the corpus.

| Claude Code command | What you get |
| --- | --- |
| `/termline:setup [folder]` | Start the vocabulary, read the project's Markdown and propose terms for a person to review. |
| `/termline:check [file]` | Inspect the file or all changed corpus Markdown. Confirm to fix the reported spans and check again. |
| `/termline:lookup <phrase> [language]` | See definitions, translations, accepted and retired spellings, and forms to preserve. |
| `/termline:review` | Compare each proposal with its nearest concept. Add, merge, reject or write your own. |
| `/termline:rename <old> -> <new> [language]` | Inspect the plan and evidence, decide each uncertain passage, then confirm the document diff in chat. |

Review and rename open a local side-by-side page. Each click saves to the vocabulary CSV files. Use **Change** to reopen a saved card before applying. A numbered chat reply also works.

**Try the clone.** Run `uv run termline build --project examples/quickstart`, then launch Claude Code in `examples/quickstart`. Use `/plugin marketplace add ../..` there for a local install. Try `/termline:check drafts/drift.md` or `/termline:lookup "test batch" en`.

**Share one writer.** Start the server from the repository root.

```sh
uv run --extra agent termline mcp --project examples/quickstart --http 127.0.0.1:8765
```

Run `claude mcp add --scope project --transport http termline-team http://127.0.0.1:8765/mcp` in the client project's shell. Use the team's reachable URL on other machines. Approve `termline-team` when Claude Code prompts, then disable `plugin:termline:termline` in `/mcp`. The shared endpoint supports lookup, proposals and checks. Stop the writer for local vocabulary maintenance. The automatic edit hook stays quiet while the writer holds the store.

**Codex and other clients.** `uv run termline install-agent --client codex --url http://127.0.0.1:8765/mcp` prints the Codex configuration. Other MCP clients can use the same URL. For standalone stdio, use the installer with `--store examples/quickstart/quickstart.rl` and run the client with `termline` on its PATH and the `agent` extra installed. [Agent usage guide](skills/termline/SKILL.md) · [Relate store locking](https://relatedb.ai/docs/guides/operate/two-processes-one-store/)

## GitHub check

The example workflow checks changed Markdown lines, plans newly registered renames and updates one advisory PR comment. It also writes a job summary. [Install the workflow](examples/github/README.md)

## How it differs

- Agent Lexicon provides deterministic canonical terminology, drift detection, CLI, MCP, review and GitHub Actions for coding agents. It focuses on identifiers and tool calls in one language, describes its implementation as graph-free and benchmarks synthetic tasks. [Agent Lexicon](https://github.com/skeinrank/agent-lexicon)
- Vale and alex check prose against word lists. [Vale substitution checks](https://docs.vale.sh/checks/substitution) · [alex](https://github.com/get-alex/alex)
- Translation platforms maintain multilingual term bases for translators. [Crowdin](https://support.crowdin.com/glossary/) · [Lokalise](https://docs.lokalise.com/en/articles/1400629-glossary) · [Phrase](https://support.phrase.com/hc/en-us/articles/5709733372188-Term-Bases-Overview) · [Smartling](https://help.smartling.com/en-us/articles/16965806-introduction-to-the-glossary)

termline connects vocabulary proposals, document mentions and translated passages to concepts in the same graph. Its rename plan protects individual occurrences and exposes the evidence for each decision.

## Validation

termline is the product; these tests check it against decisions other people made. The protocol and answer-key hashes were fixed before scoring. Every deviation is a dated amendment, including a first attempt that stopped in the scorer before producing any score. [Evaluation protocol](eval/PROTOCOL.md) · [Results](eval/results/scores.md)

**Kubernetes renamed *master* to *control plane*.** At the revision before each human edit, with vocabulary taken only from each language team's own glossary:

| | termline | find-and-replace |
|---|---:|---:|
| Translated passages later fixed by translators, renamed | 69 / 202 | 170 / 202 |
| … the same with translation links withheld | 25 / 202 | — |
| English lines later renamed by contributors, renamed | 32 / 110 | 110 / 110 |
| English occurrences contributors left unchanged in the same files, changed (damage) | **0 / 58** | 51 / 58 |

termline is conservative by design. It renames only with evidence and sends the rest to a person: of the 110 English lines, the other 78 went to review, so every one was found; of the 202 translated passages, 98 went to review and 34 were missed because the team glossaries do not list the local old spelling (for example Japanese マスター). Translation links in the graph are what turn review into a confident rename: withholding them drops confident renames from 69 to 25. The registered metric counts review as a miss. [Breakdown, post hoc](eval/posthoc/breakdown.json) · [Pinned regression](docs/ENGINE.md#kubernetes-regression)

**Agents keep one vocabulary.** Three Claude Sonnet 5.5 agents drafted Methods, Results and a Korean summary from the same notes. termline check findings in the final drafts: no vocabulary 12, vocabulary pasted into the prompt 5, termline tools 0. One live sample per condition on a task and vocabulary we wrote, so this shows behavior, not an effect size. [Recording and report](examples/agents/runs/field-trial/report.md)

## Model and key

Lookup, proposals, checks, plans, exports and MCP run locally. The recorded live demo used Anthropic Claude Sonnet 5.5 (`claude-sonnet-5-5`). For a new live run, set `ANTHROPIC_API_KEY` in the shell that launches the demo. Replay the recording without credentials using `uv run python examples/agents/run.py --replay field-trial`. [Agent demo](examples/agents/) · [Recorded model setting](examples/agents/runs/field-trial/manifest.json)
