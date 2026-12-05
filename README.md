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

Install the MCP SDK and start one server for the team. Run these commands from the repository root.

```sh
uv sync --extra agent
. .venv/bin/activate
termline install-agent --client claude-code --url http://127.0.0.1:8765/mcp --write
termline mcp --http 127.0.0.1:8765 --store examples/quickstart/quickstart.rl
```

Reopen the project in Claude Code. Other clients can use the same streamable HTTP URL. For Codex, `termline install-agent --client codex --url http://127.0.0.1:8765/mcp` prints the project configuration. For one stdio client, pass `--store examples/quickstart/quickstart.rl` to the installer. Stop the HTTP writer before opening its store from the CLI. [Agent usage guide](skills/termline/SKILL.md) · [Relate store locking](https://relatedb.ai/docs/guides/operate/two-processes-one-store/)

## GitHub check

The example workflow checks changed Markdown lines, plans newly registered renames and updates one advisory PR comment. It also writes a job summary. [Install the workflow](examples/github/README.md)

## How it differs

- Agent Lexicon provides deterministic canonical terminology, drift detection, CLI, MCP, review and GitHub Actions for coding agents. It focuses on identifiers and tool calls in one language, describes its implementation as graph-free and benchmarks synthetic tasks. [Agent Lexicon](https://github.com/skeinrank/agent-lexicon)
- Vale and alex check prose against word lists. [Vale substitution checks](https://docs.vale.sh/checks/substitution) · [alex](https://github.com/get-alex/alex)
- Translation platforms maintain multilingual term bases for translators. [Crowdin](https://support.crowdin.com/glossary/) · [Lokalise](https://docs.lokalise.com/en/articles/1400629-glossary) · [Phrase](https://support.phrase.com/hc/en-us/articles/5709733372188-Term-Bases-Overview) · [Smartling](https://help.smartling.com/en-us/articles/16965806-introduction-to-the-glossary)

termline connects vocabulary proposals, document mentions and translated passages to concepts in the same graph. Its rename plan protects individual occurrences and exposes the evidence for each decision.

## Validation

The evaluation protocol compares termline decisions with edits made by human maintainers. The pinned Kubernetes regression is available now. The scorer publishes the independent results separately. [Evaluation protocol](eval/PROTOCOL.md) · [Pinned regression and translation-link comparison](docs/ENGINE.md#kubernetes-regression)

## Model and key

Lookup, proposals, checks, plans, exports and MCP run locally. The recorded live demo used Anthropic Claude Sonnet 5.5 (`claude-sonnet-5-5`). For a new live run, set `ANTHROPIC_API_KEY` in the shell that launches the demo. Replay the recording without credentials using `uv run python examples/agents/run.py --replay field-trial`. [Agent demo](examples/agents/) · [Recorded model setting](examples/agents/runs/field-trial/manifest.json)
