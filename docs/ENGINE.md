# The terminology engine

A project keeps its reviewed vocabulary in CSV files. `build` compiles the files into a normalized SQLite store ([`termline/schema.sql`](../termline/schema.sql)). `scan` adds documents, passages, resolved mentions and translation links. Agents and reviewers can then use the store without either the CSV files or the corpus checkout. Applying a patch also needs the target files. [Project and API contract](CONTRACT.md)

## Try a decision

Run these commands from the repository root. The Korean handbook still uses the former name for a batch. Its English counterpart already uses the preferred term. The explanation shows both passages, the alignment cue and the rule that suggested the Korean replacement.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
Q=examples/quickstart
P=packs/kubernetes
CHANGE='master=control plane'

uv run termline build --project "$Q"
uv run termline scan --project "$Q"
uv run termline why --project "$Q" m-df3a3c59c732cb4acbc1
uv run termline apply --project "$Q" --change name-the-batch --lang ko
```

The complete quickstart also looks up a synonym, proposes a term, checks clean and drifting drafts and exports the viewer file. [Quickstart commands](../examples/quickstart/README.md)

The text plan gives the reason for each decision. Use `why --format graph` or **Show graph path** on the review page to inspect the underlying nodes, relationships and rule IDs.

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

A project can declare protected syntax in a top-level `[markdown]` table. Each Python regular expression in `literal_patterns` marks a span in the original document and can cross line or passage boundaries. `literal_blocks` lists whole Markdown block kinds to preserve, such as `code` for fenced examples including comments. When `frontmatter_prose` is present, its entries name top-level YAML fields whose values can contain prose. Other fields and their continuation lines are literal. A protected occurrence receives a keep decision and supplies no evidence of prose use in an aligned source. The store carries the format rules for draft checks and the offsets for passage checks. [MDN pack configuration](../packs/mdn/termline.toml)

`[markdown].callouts` lists Python regular expressions that match the first source line of a blockquote, including the `>` marker. For example, `callouts = ['^> ?(?P<marker>\[!NOTE\])$']` recognizes a note box. The optional `marker` group marks the end of a label whose spelling is part of the format. The contents follow ordinary Markdown rules during scanning, rename planning, gap search and draft checks. Nested quotations and code keep their usual protections. By default the list is empty and blockquotes keep their wording.

The resolver tests context at the occurrence's position. Git refs and other URL destinations come first, followed by keys, vocabulary literals, lookup IDs, flags and explicit other senses. Stable metadata fields, fenced or inline code, text assets and compound identifiers follow. A code comment can contain prose. The remaining local tests consider document context, quotations, historical wording and explicit prose rules. The default prose fallback renames a deprecated source form. In a configured translation tree an unresolved occurrence starts in review, including when the source file or passage is missing. Explicit local prose rules can independently authorize a rename.

A scoped CSV rule can specialize a context kind. Authored rules for the kind replace its built-in detector for that concept, in CSV order. Include a rule with an empty pattern to retain the generic detector alongside exceptions. Most regexes must cover the mention. A `context` regex sees the path, block kind and line separated by newlines. A context rule for an unrelated sense yields to an explicit prose match at that occurrence. `source_id` on a corpus and the optional `change_sources` table attach provenance to documents and decisions.

History keeps a former name when its sentence also names its successor and links them with a succession cue. The sentence can wrap across lines. English cues include *superseded by*, *replaced by*, *renamed to/from/as*, *formerly*, *previously*, *was/now called*, *now known as* and *older/earlier/original … specification/name*. The earlier tests for *historically called/known*, *used to be called*, *formerly*, *previously known/called*, 이전…불렸, 과거에는 and 예전에는 still work before the old name alone. A cue connected to the old name without its successor sends an otherwise automatic rename to review. The same applies in the sentence immediately after a rename in the same paragraph, or in prose under a heading that names both terms. A label consisting of the two names separated by a slash or parentheses keeps both. An aligned source uses the same history checks.

The built-in Japanese cues are と呼ばれていました and に取って代わられ. Chinese has 曾经被称为, 所取代 and 更名为. Korean also recognizes a name followed by 로 or 으로 and 이름이 변경되/된 or 대체되었. Add a regex to a language under `[history.cues]`, for example `en = ['gave way to']`. A pack can list dated records with repository-relative globs in `paths` under `[history]`. An otherwise automatic rename on a matching page goes to review. A scoped CSV `history` pattern retains its preceding-clause match and can also link both names within the sentence.

Set `[markdown].html_comments = true` to keep prose inside `<!-- … -->`, including across paragraphs. A comment opener displayed in a fenced or inline code example leaves surrounding prose visible. The option defaults to false.

Translation pairing removes the language prefix and joins matching suffixes. Within a document pair, unique anchors include heading IDs, URLs, inline literals and technical names. The aligner keeps mutually strongest anchors in order, then pairs a gap by position only when the entire sequence of block kinds agrees. Renamed files, reordered sections and paraphrases can leave passages unpaired. Alignment accuracy across the full corpus has yet to be measured.

Under `[corpus.pairing]`, set `redirects = ["_redirects.txt"]` to follow moves when the same-path source is missing. Each configured language prefix can contain a redirect file with two tab-separated columns, the old and new paths. Relative paths use filenames under that prefix. MDN uses URLs such as `/en-US/docs/Web/Old` and `/en-US/docs/Web/New`. The reader maps the locale and slug to the corresponding lowercase directory and `index.md`. It follows the source locale’s moves first, then tries the translation locale’s moves and their English counterparts. External links, fragment destinations, conflicting entries and chains without a source page leave the translation unpaired. Several translations can point to the same source. Passage alignment still checks the actual documents. MDN’s front-matter `slug` identifies the translation’s own URL. Its move command records the redirect in the locale’s `_redirects.txt`. [MDN moving guide](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Howto/Creating_moving_deleting)

### Language and paragraph checks

A Korean term can stand alone or take a particle, as in 창을 or 창에서는. The draft checker skips joined forms. The scanner skips a single syllable inside a compound such as 창고, and sends a longer joined form such as 마스터 in 마스터노드 to review. A rename can adjust the particle to agree with the replacement.

Within a positional gap, the scanner compares each translation with every source block using registered concepts, numbers, inline code and link destinations. It also compares each pair’s length ratio with the other pairs. When another source fits better or the length ratio is unusually far from the typical ratio, the link remains visible and the passage needs review for possible reordering. The link records the check in `why`. A single block between anchors has only one possible partner.

Regional Chinese, Japanese and Korean codes select the matching rules for their base language. The store retains the configured code. Automatic detection uses a configured directory language first. Otherwise the scanner counts Latin, Hangul, Han and kana letters. Predominantly Latin prose stays English when it quotes a Korean word. Kana in predominantly Japanese text distinguishes it from Chinese text written in Han alone.

### The cross-language decision

Python records local context, the aligned passage pairs and the terms used by each source passage. An adopted form in prose produces a `USES` edge. URLs, flags, code, quotes and source passages that still use the former term cannot supply that evidence. The scanner also records historical uses of deprecated forms.

Before publishing the scan, `resolve_translation_links` joins `mentions`, `translation_links`, `mention_changes`, `change_adopts`, and `passage_uses` for candidates left in review. The mention must belong to the change that adopted the observed term.

The update replaces the local decision with the applicable translation rule and adds the suggested preferred term in the document language. The stored `decision_source_passage` and `decision_translated_passage` columns record the aligned passage IDs alongside the local decision columns. A separate history match takes precedence when the source describes the old name historically. Local protections remain in force. [Resolution](../termline/resolve.py) · [Scan implementation](../termline/ingest.py) · [Query a stored decision](QUERIES.md)

`plan --without translation-links` reads the local action, rule, referent and suggestion saved before the translation-link step. It leaves the store available for a normal plan immediately afterward. A test removes the physical alignment edges before `resolve_translation_links` and compares the resulting full plan with the ablation. Run `uv run --with pytest pytest -q tests/test_quickstart.py::test_without_links_equals_scan_without_graph_step`.

### Missing local spellings

Run `termline gaps --project DIR` to see aligned translations with no registered local spelling for a concept named in the source. Add `--change ID` or `--lang LANG` to narrow the list. The query follows `translation_links` and compares both passage texts against the concept's `terms` (including allowed, deprecated and forbidden forms) using Python regular expressions. This also works with a sparse scan that retained the text but omitted some mentions. The resolver checks each occurrence in its original context on both sides. Only a prose occurrence naming the concept supplies source evidence or fills the local gap. Each result marks the qualifying source spelling and shows how the blocks were paired.

A missing local name can weaken the concept match used to check paragraph order. A contradicted pair stays in the gap list with the reason. Older links can have no recorded check. The agent reads several pairs before proposing an attested spelling. A person approves, edits or rejects it on the review page.

Use `termline gaps --change ID --lang LANG --suggest` to see possible words with their passages. In a flagged translation, the finder can point to a bold phrase, the label of a link shared with the source term, or a translated heading whose entire source heading names the concept. When a language lacks a preferred term, it also looks in the retained passages for an explicit gloss of the adopted name. For example, `New Name (nom local)`, `**nom local** (New Name)` and a heading containing only `nom local (New Name)` can suggest `nom local`. The suggestion cites the page and line. A person decides which word names the concept and whether it is the old or new name.

Approval records the spelling and reviewer in the vocabulary and rescans the corpus. A language can await its first preferred form when its only entries came from spelling approvals. Without a preferred local form, a prospective rename goes to a person. An allowed variant can stay. An old spelling enters the ordinary plan, where the local context, the agreed replacement and the source evidence determine the decision. Run the model-free walkthrough with `uv run python examples/quickstart/spelling_demo.py`. Add `--review` to decide the spelling yourself.

## Vocabulary operations

- `lookup` resolves a form, name or concept ID to preferred forms by language and known protected spellings. Unknown text returns ranked candidates.
- `propose` groups submissions by normalized term, language and definition. Authors who submit the same meaning share a row. A different definition gets its own proposal and decision. Replays retain the original ID, including IDs from older stores. Approving creates a concept or attaches an alias to a human-selected concept.
- A name shared by active concepts stays pending. For a unique active owner, an empty definition or a compatible paraphrase can resolve to the existing term. An unrelated definition, a different stated denominator, or stronger definition evidence for another concept sends the proposal to review with the owner first. Approval and vocabulary rebuilds use the same matching rule.
- For non-exact names, termline computes exact cosine similarity in Python over a signed character n-gram vector stored as a BLOB on each concept (name, definition and terms). Ranking also uses spelling overlap and translation neighbors. A supplied definition contributes to the proposal score. The top candidate needs a high score and a clear margin over the runner-up.
- Run `uv run python -c 'from termline.similarity import DIMENSIONS, COINED_THRESHOLD, EXISTING_THRESHOLD, EXISTING_MARGIN, DEFINITION_THRESHOLD; print(DIMENSIONS, COINED_THRESHOLD, EXISTING_THRESHOLD, EXISTING_MARGIN, DEFINITION_THRESHOLD)'` to inspect the settings. The vector has 256 dimensions. The coined-name threshold is 0.56. A non-exact proposal needs a score of 0.92 and a lead of 0.12. To challenge a unique exact name with a similar definition, the other definition needs at least 0.75 agreement and the same 0.12 lead.
- `check` accepts a file, stdin or a Git diff. It checks complete text for context and can filter findings to changed lines. Findings are advisory and include character offsets, rule and suggestion.
- `plan` records the SHA-256 digest of each mention’s exact UTF-8 passage. `apply` validates file digests, passage hashes and occurrence spans before publishing any edit. A missing or modified rename file refuses the batch and reports the affected IDs by path. `--format json` writes that list to stderr. `--write` stages edited files and restores already-published files on replacement failure. The default previews the same diffs.
- `export --project` writes the plans, evidence, proposal candidates and live checks of the configured draft files. Store-only export needs no corpus checkout. The evidence limit for keeps is exercised by `uv run --with pytest pytest -q tests/test_quickstart.py::test_export_evidence_limit`.

### Shared access

The SQLite store uses transactions, `busy_timeout`, and advisory file locks (`writer()` in [`termline/graph.py`](../termline/graph.py)) to serialize writes and atomic `publish()` replacements (`PRAGMA journal_mode=DELETE` on publish so no stale `-wal`/`-shm` sidecars remain across replaced inodes). An optional HTTP MCP server serves multiple clients against one store endpoint. Proposal lookup, decision and insertion share one transaction. Stdio opens and closes per call. The read-only query command opens the store with `?mode=ro`, `PRAGMA query_only=ON`, and a strict SQLite authorizer allowing only read-only `SELECT` queries. [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)

Run `uv sync --extra agent` followed by `uv run --with pytest pytest -q tests/test_shared_store.py`. The HTTP test initializes two independent SDK clients, releases them to propose the same normalized term with different authors and definitions, checks both responses and counts proposal nodes after shutdown. The stdio test holds a competing writer, observes the busy message and releases the lock during the next call.

### Draft checks

| Finding | Trigger |
|---|---|
| Deprecated or forbidden | A registered form has that status and occurs outside a protected context. Suggest the preferred form in the draft language. |
| Synonym drift | An allowed form appears, or different registered forms name the same concept in one text. Flag the non-preferred form. |
| Undefined abbreviation | An unregistered all-caps token of two to six ASCII letters lacks a matching expansion anywhere in the text. The checker recognizes both `quality assurance (QA)` and `QA (quality assurance)` using initials. |
| Unregistered name | A Title Case multiword span, quoted or backticked phrase, or hyphenated compound resembles a registered concept above the threshold. The message says “may mean” and gives the preferred form. |
| Kept spelling changed | An edit respells a registered occurrence the policy protects, such as a flag, code literal, link destination or project exception. The finding gives the original spelling and the reason to restore it. |
| Person decides | An edit respells an occurrence marked for review. The finding gives the policy's reason to ask a person. |

To compare drafts, run `termline check FILE --before OLD_FILE` or pass the previous text as `before` to `termline_check`. The CLI reads the language from the configured corpus or draft. Supply `--lang LANG` for other files. Character offsets refer to the revised text. The guard checks the original Markdown context and uses the recorded decision when the original passage matches the scan. Removing a whole sentence or code block produces no respelling advisory.

The Claude Code hook checks Markdown edits automatically. An overwrite can supply its previous content in `tool_response.originalFile`. When that content is unavailable, the hook compares a Write with the file at Git HEAD if available. For an Edit it can also use the tool's old and new strings. A new untracked file still gets the ordinary draft checks. Findings give the agent advice and the edit proceeds. [Claude Code hook input](https://code.claude.com/docs/en/hooks#posttooluse-input) · [Write tool output](https://code.claude.com/docs/en/agent-sdk/typescript)

These checks use spelling and local structure. Arbitrary lowercase inventions, long-distance references, language-specific inflection and many paraphrases fall outside the heuristics. Suggested replacements are exact preferred strings. Read the patch for articles, agreement and particles before writing it.

## Kubernetes regression

Only the Kubernetes website revision pinned in `packs/kubernetes/termline.toml` was used. Read the shipped store or regenerate it from the same pinned source checkout. [Pack commands and provenance](../packs/kubernetes/README.md)

```sh
P=packs/kubernetes
CHANGE='master=control plane'
uv run python packs/kubernetes/compare.py < data/plans/current_master_control-plane.json
uv run termline plan --project "$P" --change "$CHANGE" --lang ko --without translation-links
uv run termline why --project "$P" m-6d2369ba901337a3118c
```

The comparison command checked 2,572 committed IDs. There were zero additions, removals, action changes or rule changes. The second command gives the third row below.

The comparison reads decisions already in the shipped store. To rerun the engine on its retained passages, use `uv run --with pytest pytest -q -s tests/test_store.py::test_resolve_shipped_passages`. The Korean compound 마스터노드 changes from rename to review in the DNS autoscaling guide. The test checks the verdicts with positional links enabled and withheld because the sparse store omits some neighboring blocks.

| Snapshot | Rename | Keep | Review | Unrelated |
|---|---:|---:|---:|---:|
| English, links enabled | 57 | 2,010 | 125 | 37 |
| Korean, links enabled | 10 | 322 | 7 | 4 |
| Korean, links disabled | 9 | 322 | 8 | 4 |

One Korean verdict changes. On the persistent-volumes page the source passage uses *control plane* and shares the literal `ClaimRef` with the translation. With the edge, the rule recommends *컨트롤 플레인*. Without it, that mention needs review. Nine other Korean renames already have local prose evidence. A historical source changes one review's rule to `tense` while preserving its action. Inspect both graph-derived decisions directly.

```sh
uv run termline query --store stores/k8s-current.db "SELECT m.decision_local_action AS local, r.action AS linked, r.id AS rule, count(*) AS mentions FROM mentions m
JOIN rules r ON r.id = m.rule_id
WHERE m.decision_source_passage IS NOT NULL
GROUP BY m.decision_local_action, r.action, r.id ORDER BY rule"
```

Agreement with the pinned plan measures a regression. The independent human-edit evaluation has its own protocol and results. [Evaluation protocol](../eval/PROTOCOL.md)

## Walkthrough timing

The README's first block runs `uv sync --frozen`, the judge check and the viewer server. The timing script runs that block and stops at the first successful requests for the viewer and its quickstart export.

```sh
uv run --isolated --no-project python examples/quickstart/time_walkthrough.py
```

On a MacBook Pro with an Apple M1 Max (`system_profiler SPHardwareDataType | rg 'Model Name|Chip:'`), the block took **3.22 seconds** in a fresh clone of commit `a57d043`. The clone had an empty uv cache and no virtual environment. The time includes dependency downloads. It excludes Git transfer, installing Python 3.11 and time spent reading the browser. In that clone, `uv sync --frozen` took 2.41 seconds and `examples/judge_check.py` printed PASS after 0.33 seconds of checks.
