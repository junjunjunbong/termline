# termline viewer

Open a shared vocabulary, a multilingual change plan and the evidence for individual decisions. Run this from the repository root.

```sh
python3 -m http.server --directory web
```

Open [the viewer](http://localhost:8000) in a modern browser. The server supplies the compressed snapshot, JavaScript and CSS locally. The viewer uses native gzip decompression and needs no package install or build.

## A quick walkthrough

- **Change plan** opens on the Kubernetes example. The totals and language table cover the whole selected change. Choose **Inspect decision** to see why the Korean wording on the persistent volumes page should change.
- **Evidence** highlights the exact mention beside the aligned English passage. Select the suggested term, its translation or the glossary source in the graph to inspect its properties. Expand **All evidence relationships** for alignment cues, glossary line numbers and the rest of the subgraph.
- **Back to change plan** returns to the mention filters. To compare decisions in one document, filter the language to Korean and search the path for `glossary/control-plane`. **Evidence** links open exported graphs. **Plan entry** links give the row and its store inspection command.
- **Vocabulary** opens on the concept with the most linked terms. Browse its terms by language, search the full term list, inspect rule patterns and sources, or open the proposals queue.

The theme follows the system setting until you toggle it in the header. Filtered views and individual decisions can be bookmarked.

## Snapshot

The static file follows the [Viewer file contract](../docs/CONTRACT.md#viewer-file). To inspect another export, put its gzip file in `web/data/` and open the viewer with `?data=your-file.json.gz`.

`web/tools/make_fixture.py` is a stand-in for `termline export`. It opens the committed `stores/k8s-current.rl` read-only and calls the engine's plan and evidence functions. It exports every planned mention, every rename and review graph, and a capped sample of keeps per rule. It decodes the slice's escaped document paths, glossary text, alignment cues and passage text before writing the gzip.

The fixture displays the slice's `current` as preferred, `former` as deprecated and glossary-only `listed` as allowed. Listed entries carry a glossary note. Only stored `NAMES` edges assign terms to concepts. Rules with several sources carry an optional `source_ids` array. The viewer also accepts the contract's singular `source_id`.

Regenerate the stand-in from the repository root with this command.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
uv run python web/tools/make_fixture.py
```

Kubernetes excerpts and glossary text are by the Kubernetes Authors and website contributors. The Sources view shows their revisions and licenses. See the [pinned website license](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/LICENSE).

The browser viewer reads the exported snapshot. Relate's WASM build opens in-memory and OPFS databases and has no native single-file `.rl` import. The committed store can be queried with the [engine commands](../docs/ENGINE.md). See the [Relate WebAssembly reference](https://relatedb.ai/docs/reference/api/wasm/).

## Verification

Run the project checks with the cache settings above.

```sh
uv run --with pytest pytest -q
```

The optional Node DOM check opens the real gzip, validates coverage and highlight offsets for every exported graph, and exercises the filters, links, node inspector, vocabulary sections and theme. It also loads an alternate export with a second change, a forbidden term and a pending proposal. Its DOM dependency is only used for testing.

```sh
npm install --prefix .cache/viewer-check --cache .cache/npm --no-audit --no-fund jsdom@27
NODE_PATH=.cache/viewer-check/node_modules node web/tools/check_viewer.cjs
```
