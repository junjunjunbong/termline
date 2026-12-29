# One fraction, three writers

The field team caught 36 of 40 diseased photos. What do the Methods writer, Results writer and Korean summarizer call that fraction? Then change the unit. The team caught disease in 9 of 12 affected fields. A name that drops the word “field” can change which result a reader thinks they are seeing.

Open the first table for the video. It shows the detected names for the photo-level fraction, with one column per writer. Each condition below it has the field-level comparison and the three final paragraphs. **The bundled recording is scripted.** Its paragraphs and tool calls are test inputs. Use the reviewer's live recording to describe model behavior, including ties or unexpected outcomes. [Open the rehearsal](runs/scripted-example/report.md)

## Replay and inspect

From the repository root, replay the supplied recording without credentials or the Anthropic SDK.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
uv run python examples/agents/run.py --replay scripted-example
```

Replay builds a temporary SQLite store from the run's project snapshot, extracts the final text from each role's last response, and runs the scorer again. It re-files recorded proposals in the temporary store and verifies their IDs and outcomes. A mismatch with saved metrics exits with an error. The run folder also contains an inspectable store with the original tool decisions. The `scripted-example` and `field-trial` recordings predate the SQLite store. Their `team.db` files are converted copies, and their transcripts, scores and manifests are unchanged, so the manifests still name the earlier engine as `relate_db`.

```sh
STORE=examples/agents/runs/scripted-example/team.db
uv run termline stats --store "$STORE" --format json
uv run termline lookup --store "$STORE" --lang ko 'field hit rate' --format json
```

The lookup returns the definition, the preferred English and Korean names, and the protected spellings `field_hit` and `field-hit-rate.csv`. To exercise recording from scratch with the fake client, run `uv run python examples/agents/run.py --scripted`. The first output line includes the new run ID.

## Record once with Anthropic

After the reviewer has fixed the code and scoring revision, supply their Anthropic API key through the exported environment variable `ANTHROPIC_API_KEY`. The harness passes that key directly to the official Messages client. Requests use standard pricing, a single model, a fixed output limit and fresh message history for each section. Each role receives the same writing brief and bilingual notes in every condition. The Messages API exposes no seed parameter. [Python SDK](https://github.com/anthropics/anthropic-sdk-python) · [Messages and client tools](https://platform.claude.com/docs/en/agents-and-tools/tool-use/implement-tool-use)

If the key is not yet exported, run `read -rs ANTHROPIC_API_KEY` in Bash or zsh, paste it at the hidden input and press Return. Run `export ANTHROPIC_API_KEY` in the same shell.

```sh
uv run --with 'anthropic==2.17.0' python examples/agents/run.py --live --run-id field-trial --max-usd 3
uv run python examples/agents/run.py --replay field-trial
```

| Condition | What the writer receives |
|---|---|
| `none` | The role brief and shared notes. |
| `prompt` | The same input plus the complete bilingual table, definitions, statuses and keep forms in the system prompt. |
| `termline` | The same input plus tool instructions. The harness executes lookup, propose and check sequentially against one store and binds language and proposal author to the role. |

A tool-enabled writer must submit the exact final paragraph to `termline_check`. A revision goes back through check. Findings stay visible even when the writer accepts them. The two baselines each get one response. The tool condition has a bounded dialogue. A truncated response, an exhausted turn limit or a budget stop leaves an incomplete recording and its receipts. Each new ID is exclusive, and automatic SDK retries are disabled.

**Settings.** Run `uv run python examples/agents/run.py --help` for the defaults and supported options. The default model is `claude-sonnet-5-5`. The requested temperature defaults to zero. This model rejects temperature on the wire, so the manifest records the request and a null effective temperature. It uses low effort and thinking between tool calls. The dated Haiku option accepts an explicit temperature on the older API version. Both settings apply across all three conditions. [Sonnet model guide](https://platform.claude.com/docs/en/models/sonnet-5-5/overview) · [Haiku model guide](https://platform.claude.com/docs/en/models/haiku-4-5/overview)

**Expected cost.** For a dialogue shaped like the rehearsal, budget about USD 0.05 at Sonnet's published standard prices of USD 2 per million input tokens and USD 10 per million output tokens. The rehearsal estimates token counts from text length. Real tokenization, additional tool turns and thinking change the bill. Replay prints the usage and calculation for the supplied dialogue with `uv run python examples/agents/run.py --replay scripted-example`. Live estimates use the provider's usage on every response. [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)

**Hard cap.** The per-run ceiling is USD 3 at the recorded rates. Before each serial request the guard reserves the cost of the model's entire input context plus the selected maximum output. After the response it charges actual usage and releases the unused reserve. This deliberately conservative guard can stop well below the ceiling. At the default Sonnet settings, a cap below USD 2.107392 cannot start a request. Reproduce the reservation from the repository root.

```sh
uv run --directory examples/agents python -c 'from run import Budget, Settings; b = Budget(Settings()); print(b.dollars(b.context, b.settings.max_tokens))'
```

The live run folder holds `manifest.json` (revision, source hashes, settings, status and prices), `project/` (the vocabulary snapshot), `team.db`, and a JSON transcript per condition and role. Each transcript includes the full SDK request arguments, response blocks, tool IDs, inputs and results. The reviewer can retain the complete live folder with the code revision that produced it. [Example transcript](runs/scripted-example/termline/methods.json)

## Reading the scores

The same scorer runs for all conditions. The Markdown tables summarize the JSON, which also contains each final draft, the engine findings, and name spans with source offsets. [Scoring code](score.py) · [Rehearsal metrics](runs/scripted-example/metrics.json) · [Registered Test 3](../../eval/PROTOCOL.md)

| Measure | Counting rule |
|---|---|
| Distinct names per concept | Match the longest registered form at each position, resolve it by lookup, then union the names across drafts. English case, regular plurals covered by the scorer, and Korean particles do not create extra names. A translation counts as a separate name. A dash means no name was detected in that section. |
| Deprecated, forbidden, coined, undefined | Count occurrences in final-draft findings from the public `check` API used by the CLI. Exclude spans inside the authored keep literals. A coined-name finding also adds its surface to the suggested concept's names. The JSON preserves the original check output. |
| Proposals | Count unique proposal IDs and their recorded statuses. A pending proposal still needs a person. Repeated calls for the same ID count once. |
| Accepted Korean uses | Count preferred or allowed Korean mentions over all detected concept mentions in the summary. English borrowings, flagged inventions and deprecated or forbidden Korean names stay in the denominator. |
| Shared concepts | Among concepts detected in English and Korean sections, count those whose summary mentions are all accepted Korean forms. The adjacent recall column uses the two required recall concepts as a fixed denominator, so an omitted score stays visible. |

These are terminology measures. The checker detects certain marked or similar coined phrases and recognizes abbreviation expansions anywhere in a draft. Some paraphrases will escape it. Read the actual paragraphs to assess the numbers and their denominators. We authored the vocabulary, notes and task. A live comparison on this scene describes a single controlled exercise.

## Offline tests

Run both suites from the repository root. The root configuration discovers `tests/`. The second command selects the demo tests.

```sh
uv run --with pytest pytest -q
uv run --with pytest pytest -q examples/agents
```

The demo tests exercise the complete recording, key-free replay, exact checked text after revisions, nested names, protected literals, Korean forms, durable proposals, budget stops and truncated responses.
