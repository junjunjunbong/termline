# An evaluation handbook in three languages

The team renamed *test batch* to *evaluation batch*. The first Japanese and Korean passages still use *テストバッチ* and *시험 묶음*. Their English source already uses the agreed name, so the graph recommends *評価バッチ* and *평가 묶음*. In the next Korean passage the English still uses the old name, so the mention stays in review. The graph preserves the external fixture name and command-line option.

Open the viewer to compare both verdicts, or run `uv run python examples/quickstart/review_demo.py` to try the document review page on a temporary handbook. [Viewer and judge check](../../web/README.md)

Run the build, draft checks, plan, patch and viewer commands from the repository root. The walkthrough applies changes to a temporary copy. Build and scan create the working store `quickstart.rl`. The shipped `snapshot.rl` and viewer export contain a pending *pause interval* proposal. [Five-minute walkthrough](../../README.md#five-minutes-from-a-clone) · [Pasteable queries](../../docs/QUERIES.md)

To compare the same plan without source evidence, register another spelling, or accept the pending proposal, run these commands from the repository root. Approval updates the store.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
Q=examples/quickstart
uv run termline plan --project "$Q" --change name-the-batch --lang ko --without translation-links
uv run termline propose --project "$Q" 'scoring guide' --definition 'Instructions for assigning scores' --lang en --proposed-by guide-editor
uv run termline approve --project "$Q" proposal-e4bb31a8ef6c60100f9b
```

The guide proposal resolves to the existing concept. The approved *pause interval* becomes a preferred term. To approve a pending term as an alias instead, supply the reviewed concept with `--concept-id ID`.
