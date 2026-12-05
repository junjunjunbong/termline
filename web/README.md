# Vocabulary viewer

From the repository root, start the static server and open the viewer. Select **Quickstart** or **Kubernetes** in the dataset menu. The viewer reads the compressed files in `web/data` using the browser's gzip support. [Open viewer](http://127.0.0.1:8473/)

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
uv run python -m http.server 8473 --bind 127.0.0.1 --directory web
```

- **Change plan** shows per-language totals. Filter by document, action or rule and open a mention.
- **Evidence** highlights the mention and aligned source passage. The graph shows which term the source uses and which rule decided the action. Select a node to inspect its properties.
- **Vocabulary** lists terms, rules and sources. **Proposals** shows the submitted definition, status and ranked concepts.
- **Draft checks** shows the project-relative draft, language, findings, offsets and suggestions for each checked draft. A clean draft has its own entry.

## Regenerate the snapshots

Run the quickstart walkthrough through its proposal step to populate the store, then export both projects. The shipped Kubernetes store contains the pinned corpus. The CLI reads the quickstart's configured drafts when making its export. A custom export in the same directory can be opened with `?data=your-file.json.gz`. [Export contract](../docs/CONTRACT.md#viewer-file) · [Kubernetes license](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/LICENSE)

```sh
cp examples/quickstart/quickstart.rl examples/quickstart/snapshot.rl
uv run termline export --project examples/quickstart --store examples/quickstart/snapshot.rl --out web/data/quickstart.json.gz
uv run termline export --project packs/kubernetes --out web/data/k8s-current.json.gz
```

The optional DOM test loads both real exports, exercises the screens and verifies highlight offsets for every exported Kubernetes evidence graph.

```sh
npm install --prefix .cache/viewer-check --cache .cache/npm --no-audit --no-fund jsdom@27
NODE_PATH=.cache/viewer-check/node_modules node web/tools/check_viewer.cjs
```
