# Kubernetes backtest

One reviewer invocation applies both declared vocabularies to the same snapshots and labels. The registered result appears first, followed by the sensitivity analysis. The dry-run exercises both with synthetic documents and the development set. [Registered protocol](PROTOCOL.md)

## Run from the repository root

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
uv run --with pytest pytest -q tests eval/tests
uv run python eval/run.py --dry-run
```

Dry-run output is in `eval/.cache/dry-run/`. `fixture.md` scores synthetic Korean, Spanish and English documents. They include a Spanish source form without a local successor and an English URL token following a rename on the same line. `dry-run.json` contains timings and development action counts at the marked positions in `data/checks/B/keep_audit.csv`. The historical timing probe runs only `termline build` and `termline scan` for the English and Korean components overview.

The two Git object databases are prerequisites. For a fresh clone, run the following once with Git supporting `clone --revision`. The runner reads Git blobs directly, so the upstream worktrees may be empty. A filtered clone can fetch missing blobs on demand.

```sh
pin=d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f
upstream=https://github.com/kubernetes/website.git
mkdir -p data/raw/kubernetes-D
test -d data/raw/website/.git || git clone --revision="$pin" --depth=1 --no-checkout --filter=blob:none "$upstream" data/raw/website
test -d data/raw/kubernetes-D/website/.git || git clone --revision="$pin" --shallow-since=2019-01-01T00:00:00Z --no-tags --no-checkout --filter=blob:none "$upstream" data/raw/kubernetes-D/website
```

## Reviewer’s single scored run

After the method is committed, verify the published freeze receipt, then grant the release flag to this invocation only. The runner independently verifies the compressed or plain bytes of its four input tables against the receipt. It reserves `eval/results/` before opening them and refuses to overwrite an earlier run. An interrupted run can leave partial evidence in that directory.

```sh
awk -F'`' '/^\| `data\/checks\// { print $4 "  " $2 }' docs/EVAL_FREEZE.md | shasum -a 256 -c - &&
  TERMLINE_SCORED_RUN=1 uv run python eval/run.py
```

Commit `eval/results/` with the recorded method revision. Stores under `eval/.cache/scored/<vocabulary>/<revision>/` are reusable and Git-ignored. A change to the requested file set, project settings, product code or vocabulary invalidates the cached build.

## Inputs and vocabulary

**Registered result** uses `eval/k8s_history/vocab/`. It asks how well the product follows the naming change using the teams’ own terminology. Local forms cite the pinned Korean guide (`glossary`) or a line in the team guide and reference glossary inventory (`guide`). Each language also has the deprecated English spelling `master`, cited to the change itself (`naming`). The Kubernetes pack supplies the context rules. The form-evidence table contributes no terms to this analysis. [Guide entries and glossary titles](../data/checks/D/guide_entries.csv)

Spanish has no team-guide successor for this change. Its registered table contains only `master`. The product compiler requires a preferred term for every populated language, so the runner omits the redundant Spanish copy of `master` from the compiler input in the cache. The scanner already recognizes the English spelling in Spanish documents. The project retains the Spanish corpus and passes the actual plan to the scorer, including review, keep and absent mentions. Every eligible Spanish row remains in recall.

**Sensitivity analysis** uses `eval/k8s_history/vocab_observed/`. Its label is “observed forms: includes spellings found in contributor history, which overlaps the key source; added after registration and before the scored run; not the registered result”. It asks how results change with the original, broader vocabulary. The five CSVs are byte-for-byte copies of the earlier tables. They include the aligned Spanish successor “Plano de Control” and observed old spellings such as “maestro”. The comparison changes only the vocabulary supplied to the product and baselines. [Form evidence](../data/checks/D/form_evidence.csv)

The predictor receives input coordinates for all candidate files before eligibility filtering. For each revision it scans the complete requested documents and same-suffix English paths, runs the plan, and records every mention with its one-based line and column. A missing counterpart supplies no translation evidence. The standalone current-revision entry point accepts a CSV with exactly `eval_rev,eval_path,eval_line,lang`. Its optional `--vocab` argument accepts either declared directory and defaults to the registered one.

```sh
uv run python eval/predict.py coordinates.csv eval/.cache/current-plans.jsonl.gz
```

## Reading the scores

| Output in `eval/results/` | Contents |
|---|---|
| `run.json` | Method commit, digest covering both vocabularies, input hashes, analysis labels, revision count and registered ablation availability. |
| `{registered,sensitivity}/predictions.jsonl.gz` | One labeled record per analysis and revision with present and absent paths, every method’s mentions, actual English product diffs and spelling checks. |
| `scores.json` | Registered and sensitivity sections with separate labels, vocabulary paths, numerators, denominators and rates. Both must pass the protocol denominator checks. Each file has equal weight in its file-macro score. |
| `scores.md` | Registered full plan, translation-link ablation and both baselines. A separate sensitivity section reports its full plan and both baselines. |

**Test 1.** Korean `use=score` master lines and other languages’ `use=published` lines use the old `(eval_rev, eval_path, eval_line)`. Any rename of the old term on that exact line hits. Keep, unrelated, review and absence miss. The Korean whitelist count is outside the recall denominator. A file is the language and input path pooled across revisions. The moved/deleted count measures target paths absent from the input Git tree, both across all candidate rows and within attempted rows. A missing line in an existing file is a different case. For the registered result, if the CLI supports it, the runner repeats the plan with `--without translation-links` on the same store.

**Test 2.** Published English positives use `parent, parent_path, before_line`. For retained rows with `eligible=1`, the scorer joins the contributor ID and parent path to the English parent revision and uses `parent_line, parent_col`. Inference only needs the union of those parent files. Keep and unrelated earn credit at the exact position. Rename counts as damage. Review and no mention have separate counts and remain in the denominator. The spelling check reads the actual output of `termline.api.apply(write=True)` on disposable copies. Earlier replacements shift the checked position by their length changes. The original whole token must survive there with identical case. This check can succeed even when the planner returned review.

**Baselines.** Both use the selected vocabulary’s old spellings for the document language plus English, including English “masters”. The first replaces every whole-word match. The second keeps URL destinations, including relative Markdown destinations, and code in fences, backticks or HTML code elements. Test 1 scores the action. A baseline records a rename for an unprotected registered Spanish `master` and leaves the replacement null because no Spanish successor is registered. Test 2 also applies the English edits and checks the resulting spelling. Results measure performance at labeled positions. Full-corpus precision and agreement with the contributor’s exact replacement wording are outside these scores.

## Time and disk

With local Git objects and installed dependencies, both analyses together took **6.48 seconds** in the dry-run (`env time -p uv run python eval/run.py --dry-run`). The probes below used fresh stores. The historical probe used the first commit by UTC committer time on or after 2021-06-01, `5e269e1069`.

| Input | Registered build and scan, seconds | Registered store, bytes | Sensitivity build and scan, seconds | Sensitivity store, bytes |
|---|---:|---:|---:|---:|
| Pinned current English and Korean pair | 0.390 | 266,240 | 0.397 | 303,104 |
| Historical pair | 0.395 | 270,336 | 0.409 | 307,200 |
| Development set, 50 positions in 48 files plus English counterparts | 1.454 | 1,048,576 | 1.547 | 1,089,536 |

The same command measured a further 0.229 seconds for registered development predictions and 0.221 seconds for sensitivity predictions, including both baselines, apply and compressed output. The installed CLI reported the registered ablation unavailable (`uv run termline plan --help`).

For 100 distinct revisions, the example below estimates **124-345 seconds and 54-204 MiB of stores** for both analyses combined, plus compressed evidence and temporary files. It adds each analysis’s development prediction time to the selected build time. Actual cost depends on the file mix, missing Git objects and ablation availability. The existing input repositories occupy 180 MiB and 434 MiB respectively (`du -sh data/raw/website data/raw/kubernetes-D/website`).

```sh
uv run python - <<'PYTHON'
import json
from pathlib import Path
reports = json.loads(Path("eval/.cache/dry-run/dry-run.json").read_text())
for sample in ("current", "historical", "development"):
    seconds = size = 0
    for report in reports.values():
        dev = report["development"]
        probe = dev if sample == "development" else report["timing_builds"][int(sample == "historical")]
        seconds += probe.get("seconds", dev["build_seconds"]) + dev["predict_seconds"]
        size += probe["store_bytes"]
    print(sample, round(100 * seconds), round(100 * size / 2**20))
PYTHON
```
