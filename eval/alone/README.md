# Model-alone baseline

This is the optional document-level comparison in [the evaluation protocol](../PROTOCOL.md). The reviewer registers the draft amendment and commits the method and prompt before making any calls. From the repository root, check the instruction template against the digest in the amendment:

```sh
shasum -a 256 eval/alone/prompt.md
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
```

## Prepare

Preparation needs the historical Git object database named in the [backtest setup](../README.md#run-from-the-repository-root). To populate it in a fresh checkout, use the registered pin:

```sh
pin=d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f
mkdir -p data/raw/kubernetes-D
test -d data/raw/kubernetes-D/website/.git || git clone --revision="$pin" --shallow-since=2019-01-01T00:00:00Z --no-tags --no-checkout --filter=blob:none https://github.com/kubernetes/website.git data/raw/kubernetes-D/website
```

Choose an empty prompt directory and a single permanent answer directory for the run:

```sh
prompts=.cache/alone/prompts
answers=eval/alone/run
TERMLINE_SCORED_RUN=1 uv run python -m eval.alone prepare --out "$prompts"
```

The existing guarded loader verifies the frozen table hashes. Only the selected revision and path identify what to read. Each translated target gets its own vocabulary and same-revision English reference. Absent targets are listed in the manifest and receive no call. The manifest records the method commit and gives each present document a stable ID, revision, path, language, prompt digest and UTF-8 byte count.

## Call

Use a Codex CLI session already signed in to the registered model. The following command **calls the model**. Run it only after registration.

```sh
eval/alone/call.sh "$prompts" "$answers"
```

The optional final argument is the parallel call limit (default 4). Each invocation receives one prompt on standard input in a new empty directory. The answer directory keeps a copy of the prepared prompts and manifest, the original answer, JSON event log, standard error and a call receipt for each document. Receipts record the model, effort, CLI version, UTC start and end, answer digest, and usage reported on completed turns. Missing usage stays unknown. Cached input and reasoning tokens are subsets of their respective totals.

## Resume

After an interruption, use the same directories and command:

```sh
eval/alone/call.sh "$prompts" "$answers"
```

Completed answers, including invalid JSON, are preserved. The runner records each dispatch before starting Codex. If the parent stopped after Codex delivered the answer and logged a completed turn, resume recovers the receipt and uses the last output write as its end time. An interrupted call with no confirmed answer counts as failed. Unstarted documents continue. A directory lock prevents overlapping runs. A nonzero exit reports failed or interrupted calls. Inspect their receipts and event logs and retain them for scoring.

## Score

Record the attributable charge and its basis in `$answers/cost.json` as fields `usd` and `basis`. Use the actual amount as a decimal string when available. If the provider gives no per-run price, use JSON `null` for `usd` and explain the billing arrangement in `basis`. The report includes the recorded token counts and identifies documents without usage.

```sh
TERMLINE_SCORED_RUN=1 uv run python -m eval.alone score --answers "$answers" > "$answers/comparison.md"
```

The report uses the archived target lines, the same frozen scoring tables and the other methods' committed registered predictions. It shows line recall, per-language and file averages, retained-position accuracy, damage, reviews, spelling after applying the model's lines, and edits to lines with no registered old term. It identifies failed answers and unexpected CLI activity for inspection. Add `--json` to print the same measures as data. Publish the comparison with the full answer directory and the commit of the registered method.

## Rescore committed answers without a model

With the method, frozen tables, registered predictions and answer directory in the checkout:

```sh
TERMLINE_SCORED_RUN=1 uv run python -m eval.alone score --answers eval/alone/run
```

Rescoring reads the archived prompts and answers locally and verifies their recorded digests. It requires neither Codex nor a Kubernetes checkout.

## Offline fixture check

```sh
uv run --with pytest pytest -q eval/tests/test_alone.py
```

The fixture tests run the prepare, call, resume and score commands with a fake Codex executable on PATH. They also compare before and after snapshots of synthetic documents. Fixture metrics exercise the machinery and carry no model performance claim.
