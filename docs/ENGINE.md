# Resolving a Kubernetes term change

The [Relate store](../stores/k8s-current.rl) and the [Markdown](../data/plans/current_master_control-plane.md) and [JSON](../data/plans/current_master_control-plane.json) plans cover English and Korean at the pinned website revision. A judge can inspect a decision with the sample store and the Python package. Ingest reads the website checkout.

Run these commands from the repository root. The variables also apply to the measurements below.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
mkdir -p .cache
REV=d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f
STORE=stores/k8s-current.rl
CHANGE='master=control plane'
PLAN=data/plans/current_master_control-plane
uv run termline plan --store "$STORE" --change "$CHANGE" --lang ko
uv run termline why --store "$STORE" m-6d2369ba901337a3118c
```

The example explains **rename 마스터 → 컨트롤 플레인** on the persistent volumes page. The Korean paragraph at line 66 and the English paragraph beginning at line 95 share the identifier `ClaimRef`. The English paragraph describes the control loop in the control plane. The mention points to that concept and the translation rule. Its suggested Korean term links to the English successor through glossary row 339. Inspect the text, coordinates, alignment cue, rule and provenance with `uv run termline why --store "$STORE" m-6d2369ba901337a3118c`.

On the Korean control-plane glossary page, the visible 마스터 gets **review** because the English counterpart uses historical tense. The adjacent `term_id="master"` gets **keep** because it identifies the tooltip target. Inspect them with `uv run termline why --store "$STORE" m-81981aa983eef8a75ce4` and `uv run termline why --store "$STORE" m-5f76d3a97618be0f9c02`. Add `--format json` for the evidence nodes and directed edges as data.

## Current plan

Read the measured counts from the generated plan with `head -n 9 "$PLAN.md"`. The same CLI is available through `uv run python -m termline`.

| Language | Rename | Keep | Review | Unrelated |
|---|---:|---:|---:|---:|
| English | 57 | 2,010 | 125 | 37 |
| Korean | 10 | 322 | 7 | 4 |

An independent text scan found 2,229 English occurrences and 343 Korean occurrences in the sparse checkout. Repeat with `for lang in en ko; do rg --no-unicode -i -o --no-filename '\bmasters?\b|마스터' "data/raw/website/content/$lang" | wc -l; done`. The plan includes docs, blog posts and text assets, including cases where both languages still use the old term. Its rename counts measure suggested wording changes at this revision. Translation lag requires a separate historical comparison.

## What the graph records

All node counts, relationship counts, coverage figures and development counts below come from the same read-only inspection command.

```sh
uv run termline stats --store "$STORE" --audit data/checks/B/keep_audit.csv
```

| Node label | Count | Properties used to explain decisions |
|---|---:|---|
| Change | 1 | The old and new English terms, deciding group, recommendation date and corpus revision |
| Concept | 17 | Sense name and description, including the control plane, Git branch, kubeadm label key, command-line option and unresolved sense |
| Document | 1,249 | Repo-relative path, language, revision, same-path pair status and block counts |
| Mention | 2,572 | Matched surface, source line and column, start and end in its passage |
| Passage | 4,239 | Source block, first line, kind and language |
| Rule | 24 | Action, kind, pattern or matching condition, and rationale |
| Source | 7 | Source URL or repository path, revision or fingerprint, and license |
| Term | 514 | Spelling, language and status in the glossary or rename decision |

Each node has a unique `id` within its label. Document IDs incorporate the revision and path. Mention IDs incorporate the document and source position. Lines and columns start at one. Passage offsets start at zero and exclude the end position. Offsets count Unicode code points after normalizing line endings to LF. Repository paths, glossary text and excerpts use the feasibility check's public percent-escape convention, including escaping literal percent signs. Decode once with `urllib.parse.unquote` before opening a path or slicing stored passage text. Text-mode `why` decodes excerpts for display.

| Relationship | Count | Direction and meaning |
|---|---:|---|
| ADOPTS | 1 | Change → current English Term |
| DECIDED_BY | 2,572 | Mention → Rule that determined the action |
| FOR_CHANGE | 2,572 | Mention → Change under consideration |
| FROM | 1,815 | Rule, Term, Document or Change → Source. Change edges describe the role of each source. |
| HAS_FORM | 2,572 | Mention → former Term corresponding to its surface spelling |
| IN | 6,811 | Mention → Passage and Passage → Document |
| NAMES | 4 | Former and current rename-family Terms in both languages → control-plane Concept |
| REFERS_TO | 2,572 | Mention → resolved Concept or the unresolved sense |
| REPLACED_BY | 2 | Former Term → current Term in the same language |
| RETIRES | 1 | Change → former English Term |
| SUGGESTS | 67 | Rename Mention → current Term in the document's language |
| TRANSLATES | 257 | Korean Term → English Term, with the corresponding glossary row's line |
| TRANSLATION_OF | 708 | Korean Passage → English Passage, with alignment method and evidence |

A Git ref inside a URL has the old English spelling through `HAS_FORM` and the Git branch referent through `REFERS_TO`. The plan follows the occurrence's rule, referent and suggested term. The `why` command traverses outgoing edges from the mention and includes the governing change, rule sources, documents and available translations. Both commands work with the checkout absent.

## Ingest and resolution

Ingest reads tracked UTF-8 text from Git blobs at the requested full commit SHA. It skips media, binary files and symlinks. It selects paths containing the old or successor spelling in either requested language, then includes the same relative path in the other requested language when present. It parses complete selected documents for alignment. The store retains blocks containing a matched old or new spelling and their aligned counterparts. Document totals include the other parsed blocks. A rebuild writes a fresh single-file store and replaces the destination after closing the writer.

The old forms are case-insensitive ASCII-boundary `master` and `masters`, and Korean `마스터` with particles allowed. Successor detection accepts a space, hyphen or wrapped line between the English words and optional whitespace between the Korean words. The localization guide supplies both languages' terms directly from its English-to-Korean table. `listed` records other glossary terms. The rename decision supplies the `former` and `current` status for this change.

The resolver uses the occurrence's position within the line. It first checks link destinations and Git refs, literal API keys and groups, flags, lookup IDs and explicit other senses. Front matter identifiers, code, and compound service or host names have their own rules. A comment in a code example can still use the old name in prose. A release entry, dated meeting record, quotation or explicit former name can retain the recorded wording. Blog location alone does not decide an action. The position-sensitive literal rules are adapted from [check B](../scripts/data_checks/B_terms.py).

Explicit node-role prose receives the glossary successor. A Korean occurrence can also receive it when its aligned English block uses the successor in prose and contains no old form. Historical wording in the English counterpart can trigger review of the Korean tense. A remaining ambiguous occurrence goes to review. The suggested term is a glossary form. A human or later editing stage still has to handle inflection, particles, hyphenation and component-specific wording.

The Change links the accepted WG Naming recommendation, the website issue that raised the terminology question, and the separate kubeadm label and taint migration. Its date is the recommendation's last-updated date. Each source's role is visible in `why`. [WG Naming recommendation](https://github.com/kubernetes/community/blob/66c4e8d5510591da8a44b1c30b4e8aa140607891/sig-architecture/naming/recommendations/001-master-control-plane.md) · [Website discussion](https://github.com/kubernetes/website/issues/21621) · [Kubeadm migration](https://github.com/kubernetes/enhancements/blob/a08f18b475dbb440bbd38ff85f6be89a273fbfe1/keps/sig-cluster-lifecycle/kubeadm/2067-rename-master-label-taint/README.md)

## Alignment coverage

The aligner pairs documents by the path below their language directory. Within a pair it identifies heading depth, paragraphs, list items, table rows, front matter, fenced code, quotes and link definitions. A shared heading anchor, URL, inline literal, technical name or identical text can identify a block of the same kind when the cue occurs once on each side. Candidate anchors must be each other's unique highest vote. A longest increasing subsequence keeps them in document order. Between anchors or document boundaries, a gap is aligned by position only when the complete sequence of block kinds matches.

| Population | Aligned / eligible | Measurement |
|---|---:|---|
| Selected Korean documents with an English path | 245 / 264 | Same-path English document exists |
| All blocks in selected Korean documents | 15,927 / 20,741 | Includes documents lacking an English path |
| Blocks in paired Korean documents | 15,927 / 19,217 | Includes blocks used only during structural matching |
| Stored Korean blocks containing an old form | 243 / 311 | The old-form block has a stored English evidence edge |

Reproduce this table with `uv run termline stats --store "$STORE" --audit data/checks/B/keep_audit.csv`. Structural coverage measures which passages received a counterpart. Corpus-wide alignment accuracy is **not measured**. Renamed paths, reordered sections, repeated boilerplate and large rewrites can cause missing or incorrect alignments.

## Development agreement and limits

Of 50 positions in the **in-sample development audit**, 49 belong to the master family and all 49 were found by decoded path, line, column and surface. The action matched the human annotation at 49/49 positions. The rule category also matched at 49/49. Of 47 predicted keeps, all 47 had a keep annotation. The other position belongs to the whitelist family. Reproduce with `uv run termline stats --store "$STORE" --audit data/checks/B/keep_audit.csv`.

The comparison reads the human `review` column. It maps literal and historical categories to keep, plain node-role wording to rename, and the unrelated category to unrelated. The feasibility check and this resolver both used the development sample to refine rules. Full-corpus action precision and historical recall are **not measured**. The engine handles this literal rename family. Paraphrases, misspellings, other languages and names embedded inside unbroken ASCII identifiers fall outside its matching contract. Code, history and application roles can require context beyond a block.

## Rebuild and verify

Run the environment and variable assignments at the top first. For a fresh download, initialize a blob-filtered partial clone with a shallow fetch of the pinned commit. Non-cone sparse checkout materializes only the English and Korean trees.

```sh
mkdir -p data/raw
git -C data/raw init -q website
git -C data/raw/website remote add origin https://github.com/kubernetes/website.git
git -C data/raw/website config remote.origin.promisor true
git -C data/raw/website config remote.origin.partialclonefilter blob:none
git -C data/raw/website sparse-checkout set --no-cone '/content/en/' '/content/ko/'
git -C data/raw/website fetch --depth=1 --filter=blob:none origin "$REV"
git -C data/raw/website checkout --detach FETCH_HEAD
git -C data/raw/website rev-parse HEAD
```

The measured engine version was `1.4.0` (`uv run python -c 'from importlib.metadata import version; print(version("relate-db"))'`). These elapsed times include CLI startup, with the clone and dependency cache already present. Cold download and installation time are **not measured**.

| Operation | Seconds | Command |
|---|---:|---|
| Ingest | 3.74 | `env time -p uv run termline ingest --repo data/raw/website --rev "$REV" --langs en,ko --store "$STORE"` |
| Write JSON | 0.21 | `env time -p uv run termline plan --store "$STORE" --change "$CHANGE" --format json > "$PLAN.json"` |
| Write Markdown | 0.20 | `env time -p uv run termline plan --store "$STORE" --change "$CHANGE" --format md > "$PLAN.md"` |
| Explain one mention | 0.14 | `env time -p uv run termline why --store "$STORE" m-6d2369ba901337a3118c > .cache/pvc-why.txt` |
| Tests | 0.95 | `env time -p uv run --with pytest pytest -q` |

The store occupies **9,826,304 bytes** (`uv run termline stats --store "$STORE"`). The JSON and Markdown exports occupy **604,423** and **358,174 bytes**, respectively (`wc -c "$PLAN.json" "$PLAN.md"`). **24 tests passed** (`uv run --with pytest pytest -q`). The store integration test checks unique mention IDs, plan counts, Korean filtering, suggested terms, all stored mention offsets and an explanation that reaches both the glossary and the aligned English text.

Website excerpts and glossary entries are by the Kubernetes Authors and website contributors, licensed CC BY 4.0. The store adds block segmentation, inferred alignments, sense assignments and terminology decisions. Paths, source coordinates and revisions identify the originals. [Website license](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/LICENSE) · [Korean localization guide](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/content/ko/docs/contribute/localization_ko.md)
