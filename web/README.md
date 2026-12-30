# Vocabulary viewer

From the repository root, serve the viewer. It opens on one overview page. Both datasets run in the browser from compressed snapshots. The project requires [Python 3.10 or newer](../pyproject.toml) and [CI tests Python 3.11](../.github/workflows/ci.yml). [Open the local viewer](http://127.0.0.1:8473/)

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
uv run python -m http.server 8473 --bind 127.0.0.1 --directory web
```

The overview counts every place that uses the old name: how many termline renames, keeps or sends to a person, and the reasons the rest are not renamed. Select a reason to list its mentions. Quickstart also shows a graph of the sentences that mention the term, and a five-step tour starts on the first visit (**Take the tour** replays it). The Kubernetes paragraphs are too long for the graph, so its overview shows the counts and reasons, with a three-step tour of its own. The **Selected sentence** panel shows a Korean handbook sentence before and after the rename, alongside its English source. Select **Remove this link and rerun**. The viewer removes that passage’s link in memory and applies the translation rules again in JavaScript, with nothing more to download. The sentence changes from **Renamed automatically** to **Needs a person**, its link turns dashed in the graph, and the panel shows the reason. Then select **Restore the link**. Select any other sentence in the graph to see its verdict; **Open evidence →** follows it to the Evidence screen. **Withhold translation links** on **All mentions** repeats the trial for all links. Expand **Resolution steps and returned rows** to see each rule, the decisions it updated and the verdict readback.

- **Review** (**Decide the 2 that need a person** on the Quickstart overview, `review.html`) is the product's review page, `termline/review.html`, with one added script, [`review_demo.js`](review_demo.js). The page sends its requests through `fetch`; the script answers them from [`data/review-demo.json.gz`](data/review-demo.json.gz), a recording of the real review server on the Quickstart handbook. The recording holds the first state, every saved decision and evidence text, and for each of the 72 combinations of button choices the finish summary, the apply result and the Git diff. Wording a person writes is filled in with the page's own agreement rules. After **Finish document review**, the script adds the step the agent does in chat: the preview, **Approve and write the files**, and the `git diff`. Nothing is saved.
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

Record the browser review again whenever the Quickstart documents, its vocabulary or the review code change. The script also rewrites `review.html` from `termline/review.html`. [The review tests](../tests/test_review_demo.py) fail while the recording is out of date, and drive the page with jsdom to compare written wording, the diff, the evidence and the saved decisions with the real server.

```sh
uv run python web/tools/export_review_demo.py
```

[`live.js`](live.js) holds the translation rules, in the order of `resolve_translation_links` in [`termline/resolve.py`](../termline/resolve.py). Change the two together. The disk check runs `live.js` on both snapshots and compares each verdict against the saved plan in both switch positions. It also removes and restores the two Korean example links, and covers contradicted links and reviewer choices with a small graph of its own.

```sh
node web/tools/check_live.mjs
```

The optional DOM check opens both shipped exports and exercises the story, verdict switch, passage trials, source highlights, upstream links and navigation.

```sh
npm install --prefix .cache/viewer-check --cache .cache/npm --no-audit --no-fund jsdom@27
NODE_PATH=.cache/viewer-check/node_modules node web/tools/check_viewer.cjs
```

To test deployment under a subpath, follow **Open the viewer under the Pages path** in the [CI workflow](../.github/workflows/ci.yml). It mounts the viewer in a temporary site and checks its stylesheet, modules, snapshot and live results.
