# Kubernetes vocabulary pack

The checked-in store covers the English and Korean website at the revision in `termline.toml`. The localization team's terminology table supplies the vocabulary. The two former terms and their successors name the same concept. The naming recommendation, website discussion and kubeadm migration are attached to the change. Literal names, other senses and rules specific to this corpus are in `vocab/rules.csv`.

From the repository root, inspect the published store directly.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
P=packs/kubernetes
uv run termline lookup --project "$P" 마스터 --lang ko
uv run termline plan --project "$P" --change 'master=control plane' --lang ko
uv run termline why --project "$P" m-6d2369ba901337a3118c
```

For a fresh rebuild, fetch the pinned snapshot once. Skip the fetch when the two pinned content trees already exist.

```sh
REV=d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f
REPO=data/raw/website
mkdir -p data/raw .cache
git init -q "$REPO"
git -C "$REPO" remote add origin https://github.com/kubernetes/website.git
git -C "$REPO" config remote.origin.promisor true
git -C "$REPO" config remote.origin.partialclonefilter blob:none
git -C "$REPO" sparse-checkout set --no-cone '/content/en/' '/content/ko/'
git -C "$REPO" fetch --depth=1 --filter=blob:none origin "$REV"
git -C "$REPO" checkout --detach "$REV"
```

Refresh the import and rebuild. Reimporting merges on the source-language form and preserves the pack's reviewed concept IDs, statuses and sources. The scan reads immutable Git blobs at the configured revision.

```sh
git -C "$REPO" show "${REV}:content/ko/docs/contribute/localization_ko.md" > .cache/localization_ko.md
uv run termline import markdown-table .cache/localization_ko.md --columns 'English=en,한글=ko' --source-id glossary --project "$P"
uv run termline build --project "$P"
uv run termline scan --project "$P"
uv run termline export --project "$P" --out web/data/k8s-current.json.gz
git show e4751c451a2bf4bccf87a402f01e81fa16014305:data/plans/current_master_control-plane.json | uv run python packs/kubernetes/compare.py
```

The English and Korean excerpts and glossary entries are licensed CC BY 4.0 by the Kubernetes Authors and website contributors. The graph adds passage alignment, term statuses and mention decisions. [Website license](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/LICENSE) · [Localization glossary](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/content/ko/docs/contribute/localization_ko.md)
