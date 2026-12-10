# Vocabulary viewer

From the repository root, serve the viewer. It opens on one overview page. Both datasets run in the browser from compressed snapshots. The project requires [Python 3.10 or newer](../pyproject.toml) and [CI tests Python 3.11](../.github/workflows/ci.yml). [Open the local viewer](http://127.0.0.1:8473/)

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
uv run python -m http.server 8473 --bind 127.0.0.1 --directory web
```

The overview counts every place that uses the old name: how many termline renames, keeps or sends to a person, and the reasons the rest are not renamed. Select a reason to list its mentions. Quickstart also shows a graph of the sentences that mention the term, and a five-step tour starts on the first visit (**Take the tour** replays it). The Kubernetes paragraphs are too long for the graph, so its overview shows the counts and reasons, with a three-step tour of its own. The **Selected sentence** panel shows a Korean handbook sentence before and after the rename, alongside its English source. Select **Remove this link and rerun**. Relate loads on the first click, removes that passage’s link in memory and runs the engine’s Cypher. The sentence changes from **Renamed automatically** to **Needs a person**, its link turns dashed in the graph, and the panel shows the reason. Then select **Restore the link**. Select any other sentence in the graph to see its verdict; **Open evidence →** follows it to the Evidence screen. **Withhold translation links** on **All mentions** repeats the trial for all links. Expand **Cypher and returned rows** to inspect the writes and the verdict readback.

- **All mentions** (**See all** on the overview, or the footer) lists the mentions in the selected plan with filters. The switch updates totals, reasons, suggestions and filters. Switching back restores the linked plan.
- **Evidence** (**Open evidence →** or a row's **Evidence →**) shows the translated passage alongside its source. Select a graph node to inspect its properties. Kubernetes document locations open the exact file and line at the snapshot revision.
- **Vocabulary** (footer) lists terms, rules, sources and proposals.
- **Draft checks** (footer) shows each checked draft with its findings and suggestions.

Share a mention with `#mention=<id>`. Keep the dataset parameter in Kubernetes links. A custom export in the viewer's data directory opens with `?data=your-file.json.gz`. [Quickstart example](http://127.0.0.1:8473/#mention=m-df3a3c59c732cb4acbc1) · [Kubernetes example](http://127.0.0.1:8473/?data=k8s-current.json.gz#mention=m-6d2369ba901337a3118c)

## Check the decisions

Run the judge check from the repository root. It reads the shipped Kubernetes store, builds an isolated handbook and checks the totals and the Korean evidence paths. For the editable review, run the second command and open the printed address.

```sh
uv run python examples/judge_check.py
uv run python examples/quickstart/review_demo.py --no-browser
```

## Regenerate the snapshots

Build the Quickstart working store from its current CSV files and documents. Export Kubernetes directly from the shipped store. [Export contract](../docs/CONTRACT.md#viewer-file) · [Kubernetes license](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/LICENSE)

```sh
uv run termline build --project examples/quickstart
uv run termline export --live --project examples/quickstart --out web/data/quickstart.json.gz
uv run termline export --live --project packs/kubernetes --out web/data/k8s-current.json.gz
```

The disk check uses the vendored WebAssembly to compare each verdict against the saved plan in both switch positions. It also removes and restores the two Korean example links.

```sh
node web/tools/check_live.mjs
```

The optional DOM check opens both shipped exports and exercises the story, verdict switch, passage trials, source highlights, upstream links and navigation.

```sh
npm install --prefix .cache/viewer-check --cache .cache/npm --no-audit --no-fund jsdom@27
NODE_PATH=.cache/viewer-check/node_modules node web/tools/check_viewer.cjs
```

To test deployment under a subpath, follow **Open the viewer under the Pages path** in the [CI workflow](../.github/workflows/ci.yml). It mounts the viewer in a temporary site and checks its stylesheet, modules, snapshot and live results.
