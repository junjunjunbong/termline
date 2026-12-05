# The terminology engine

A project keeps its reviewed vocabulary in CSV files. `build` compiles the files into a Relate store. `scan` adds documents, passages, resolved mentions and translation links. Agents and reviewers can then use the store without either the CSV files or the corpus checkout. Applying a patch also needs the target files. [Project and API contract](CONTRACT.md)

## Try a decision

Run these commands from the repository root. The Korean handbook still uses the former name for a batch. Its English counterpart already uses the preferred term. The explanation shows both passages, the alignment cue and the rule that suggested the Korean replacement.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
Q=examples/quickstart
P=packs/kubernetes
CHANGE='master=control plane'
PLAN=data/plans/current_master_control-plane

uv run termline build --project "$Q"
uv run termline scan --project "$Q"
uv run termline why --project "$Q" m-df3a3c59c732cb4acbc1
uv run termline apply --project "$Q" --change name-the-batch --lang ko
```

The complete quickstart also looks up a synonym, proposes a term, checks clean and drifting drafts and exports the viewer file. [Quickstart commands](../examples/quickstart/README.md)

## Project files

`termline init --project DIR` creates `termline.toml`, a docs folder and CSV headers. Paths for `store`, `vocab` and each corpus `root` are relative to the project file. Each corpus uses `include` globs, a fixed `lang` or a `langs` prefix map, and optionally a Git `rev` and translation pairing. A working-tree scan reads UTF-8 text. A revision scan resolves the revision once and reads Git blobs. Both skip binary files and symlinks.

| File | What to edit |
|---|---|
| `concepts.csv` | Persistent concept ID, name, definition and active or retired status. |
| `terms.csv` | Forms by concept and language. Each populated language needs one preferred form. Others can be allowed, deprecated or forbidden. |
| `rules.csv` | Action, context kind, optional regular expression, governing concept, rationale and source. An empty concept applies to any concept. The optional `referent_id` identifies a different sense for the evidence path. |
| `sources.csv` | Source ID, URL or project path, revision and license. |
| `changes.csv` | The decision, stable concept ID, new term, decision maker, date and note. Register the target as preferred or allowed. Compiling an allowed target retires its previous preferred form in that language. Record each translation's agreed forms in the term table. |

Import an existing term table into an initialized project. The leftmost mapped language identifies the concept. Another translation for that language pair becomes an allowed form. Reimporting the same table preserves reviewed statuses and records the source line on each new term.

```sh
uv run termline import markdown-table glossary.md --columns 'English=en,한글=ko' --project DIR
uv run termline import csv-dictionary dictionary.csv --from-col English --to-col Korean --lang ko --project DIR
```

The dictionary import defaults the source language to English. `--from-lang` changes it. `--source-id` attaches an existing citation. Build and scan publish through a temporary store and atomic replacement. Build starts a new corpus snapshot and carries forward proposals and approvals. Scan replaces the previous corpus snapshot while retaining the stored vocabulary. Writer serialization uses POSIX file locks.

## Resolution and alignment

A term occurrence has an exact surface, position and passage offsets. Lines and columns start at one. Offsets count Unicode code points and exclude the end position. Passages preserve source characters and internal line endings. Source digests detect edits between scan and apply. An English form can appear in a Korean document. Suggestions use the document language. A missing preferred translation or competing concepts sends a prospective rename to review.

The scanner looks for registered spellings, longest alternatives first. ASCII word boundaries keep a term out of longer words. Spaces in a multiword form can match a hyphen or line wrap. Korean stems can take particles. The default scan retains all included documents and their passages and matches registered forms. The pack option `mentions = "changes"` selects changed concepts, retains old and preferred passages plus aligned counterparts, and resolves the deprecated mentions. `english_plurals = true` admits a simple English plural suffix during scan.

The resolver tests context at the occurrence's position. Git refs and other URL destinations come first, followed by keys, vocabulary literals, lookup IDs, flags and explicit other senses. Stable metadata fields, fenced or inline code, text assets and compound identifiers follow. A code comment can contain prose. The remaining tests consider document context, quotations, historical wording, the aligned passage and explicit prose rules. The default prose fallback renames a deprecated form. A pack can send ambiguous prose to review.

A scoped CSV rule can specialize a context kind. Authored rules for the kind replace its built-in detector for that concept, in CSV order. Include a rule with an empty pattern to retain the generic detector alongside exceptions. Most regexes must cover the mention. A `history` regex tests the preceding clause. A `context` regex sees the path, block kind and line separated by newlines. A context rule for an unrelated sense yields to an explicit prose match at that occurrence. `source_id` on a corpus and the optional `change_sources` table attach provenance to documents and decisions.

Translation pairing removes the language prefix and joins matching suffixes. Within a document pair, unique anchors include heading IDs, URLs, inline literals and technical names. The aligner keeps mutually strongest anchors in order, then pairs a gap by position only when the entire sequence of block kinds agrees. A source passage containing the successor in prose can support a translated rename. Historical use of the former term in the source passage can trigger review. Renamed files, reordered sections and paraphrases can leave passages unpaired. Alignment accuracy across the full corpus has yet to be measured.

## Vocabulary operations

- `lookup` matches a form, name or concept ID and returns the definition and preferred forms by language. Literal keep rules and examples observed in protected contexts supply the keep forms. An unknown phrase returns ranked candidates.
- `propose` saves a proposal with weighted `SIMILAR_TO` edges. A strong match returns `existing` and its preferred term. Other proposals enter the review queue. `approve` creates a concept or attaches the term to a chosen concept. Approval with no concept ID uses the best match for an existing proposal and creates a concept for a pending proposal. A language with an existing preferred form receives the approved alias as allowed. Repeated approval returns the original term ID.
- `check` accepts a file or stdin. `check --diff BASE` checks whole changed texts for context and reports findings on changed lines. Findings carry exact offsets, a rule, a suggestion where available and a message. A successful check returns its findings with exit status zero, including when the draft needs edits.
- `plan` returns decisions per language and action. `why` follows outgoing evidence edges to the rule, referent, source documents, terms and available translations. `apply` previews unified diffs and returns review IDs. `--write` changes only rename spans after checking all affected files. A stale file aborts the batch.
- `export` writes the compressed viewer payload. It includes the full plans, all rename and review evidence and up to 50 keep explanations for each rule. Inspect the export-limit test with `uv run --with pytest pytest -q tests/test_quickstart.py::test_export_evidence_limit`.

The search index holds a signed, normalized character n-gram vector derived from each concept's name, definition and registered terms. Search runs in Relate. Python combines cosine similarity with the best character-gram overlap among neighboring terms and a smaller contribution from explicit translation edges. Exact terms receive the highest score. Ties use the concept ID. Matching uses Unicode normalization and works with Korean text. Similar spelling supplies a review cue. Different words with the same meaning can have a low score.

The stored vector has 256 dimensions. A coined-name candidate needs a score of 0.56, and a proposal needs 0.78 for the existing-concept response. Inspect the settings with `uv run python -c 'from termline.similarity import DIMENSIONS, COINED_THRESHOLD, EXISTING_THRESHOLD; print(DIMENSIONS, COINED_THRESHOLD, EXISTING_THRESHOLD)'`. The pinned Relate version is 1.4.0 (`uv run python -c 'from importlib.metadata import version; print(version("relate-db"))'`). The integration test creates a vector index, reloads its stored concept vector and queries the nearest concept with Cypher `SEARCH`. Run `uv run --with pytest pytest -q tests/test_api.py::test_lookup_exact_unknown_and_index`. [Relate vector search](https://relatedb.ai/docs/guides/cypher/vector-search/)

### Draft checks

| Finding | Trigger |
|---|---|
| Deprecated or forbidden | A registered form has that status and occurs outside a protected context. Suggest the preferred form in the draft language. |
| Synonym drift | An allowed form appears, or different registered forms name the same concept in one text. Flag the non-preferred form. |
| Undefined abbreviation | An unregistered all-caps token of two to six ASCII letters lacks a matching expansion anywhere in the text. The checker recognizes both `quality assurance (QA)` and `QA (quality assurance)` using initials. |
| Unregistered name | A Title Case multiword span, quoted or backticked phrase, or hyphenated compound resembles a registered concept above the threshold. The message says “may mean” and gives the preferred form. |

These checks use spelling and local structure. Arbitrary lowercase inventions, long-distance references, language-specific inflection and many paraphrases fall outside the heuristics. Suggested replacements are exact preferred strings. Read the patch for articles, agreement and particles before writing it.

## Kubernetes regression

The pack imports the Korean localization glossary at the pinned website revision. The refresh read 257 complete rows and added zero duplicate terms (`uv run termline import markdown-table .cache/localization_ko.md --columns 'English=en,한글=ko' --source-id glossary --project "$P"`). The pack includes citation data, explicit branch names, option names, application senses, role prose and historical records. [Pack and rebuild commands](../packs/kubernetes/README.md)

The rebuilt plan matched all 2,572 baseline mention IDs and actions. No mentions were added or removed. Two rule IDs became more specific without changing the decision. The dated-record rule accounts for 35 former record keeps, and the application-page rule accounts for two former other-sense decisions. Reproduce the ID comparison and the counts below from the repository root.

```sh
git show e4751c451a2bf4bccf87a402f01e81fa16014305:data/plans/current_master_control-plane.json | uv run python packs/kubernetes/compare.py
```

| Language | Rename | Keep | Review | Unrelated |
|---|---:|---:|---:|---:|
| English | 57 | 2,010 | 125 | 37 |
| Korean | 10 | 322 | 7 | 4 |

For a Korean rename with alignment and glossary evidence, run `uv run termline why --project "$P" m-6d2369ba901337a3118c`. The regression measures agreement with the earlier engine at this snapshot. Historical recall and independent full-corpus precision remain unmeasured.

The committed text plans use stable document IDs for path references. Use `why`, a default `plan`, or the viewer's document table to get the exact filename. The store and viewer retain the upstream paths and text. These commands regenerate the text reports.

```sh
uv run termline plan --project "$P" --change "$CHANGE" --document-ids --format json > "$PLAN.json"
uv run termline plan --project "$P" --change "$CHANGE" --document-ids --format md > "$PLAN.md"
```

## Measurements

These elapsed times include CLI startup with the dependencies installed and the pinned corpus already present.

| Operation | Seconds | Command |
|---|---:|---|
| Quickstart vocabulary | 0.13 | `env time -p uv run termline build --project "$Q"` |
| Quickstart scan | 0.17 | `env time -p uv run termline scan --project "$Q"` |
| Kubernetes vocabulary | 0.31 | `env time -p uv run termline build --project "$P"` |
| Kubernetes scan | 3.65 | `env time -p uv run termline scan --project "$P"` |
| Kubernetes viewer export | 0.58 | `env time -p uv run termline export --project "$P" --out web/data/k8s-current.json.gz` |
| Korean explanation | 0.15 | `env time -p uv run termline why --project "$P" m-6d2369ba901337a3118c > .cache/pvc-why.txt` |

The rebuilt store occupies 12,148,736 bytes. It contains 272 concepts, 514 terms, 1,249 documents and 4,239 passages. Run `uv run termline stats --project "$P" --format json`. The regression uses the generated store and the committed plan. The test suite exercises both importers, generic and pack rules, source offsets, alignment, proposals, approvals, draft checks, safe patching and viewer evidence. All 59 tests passed with `uv run --with pytest pytest -q` and with `uv run --isolated --python 3.10 --with pytest pytest -q`. Python 3.10 uses the bundled MIT-licensed TOML reader. Newer Python versions use the standard library.
