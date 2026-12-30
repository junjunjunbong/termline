# Contract between parts

The parallel implementation parts have finished. The reviewer integrates changes against this contract.

## Layout and ownership

| Path | Owner | Contents |
| --- | --- | --- |
| `termline/`, `tests/` | Plugin | store, vocabulary, importers, corpus scan, resolution, plan, why, apply, lookup, propose, approve, check, export, `api.py`, `cli.py` |
| `.claude-plugin/`, `plugin/`, `skills/termline/` | Plugin | marketplace, commands, skill and automatic checks |
| `packs/` | Core | dataset-specific vocabulary |
| `action.yml`, `examples/github/` | Agent connection | GitHub check |
| `web/` | Viewer | static viewer |
| `eval/`, `examples/agents/` | Validation (later) | scored runs, agent demos |

Kubernetes, Microsoft and WMT specifics live only in `packs/<name>/` and `eval/`, never in core modules.

## Project files (human-editable)

A project is a folder with `termline.toml`:

```toml
store = "termline.db"                 # SQLite single-file store, relative to this file
vocab = "vocab"                       # folder with the CSV files below
[[corpus]]                            # zero or more document sets to scan
root = "docs"                         # folder, or a Git checkout with `rev`
rev = ""                              # optional Git revision; empty means working tree
include = ["**/*.md"]
lang = "en"                           # or a mapping, see below
[corpus.langs]                        # optional: path prefix -> language, for translated trees
"content/en/" = "en"
"content/ko/" = "ko"
[corpus.pairing]                      # optional: how a translated file maps to its source
source_lang = "en"
rule = "same-path-after-lang-prefix"
```

A project may list draft inputs for export as `[[checks]]` entries with a project-relative `path` and a `lang`. An optional `[agent]` table sets `context_injection`: `"on_demand"`, the default, leaves vocabulary lookups to the agent's tools, and `"auto"` lets the lifecycle hooks add the vocabulary relevant to each request at `SessionStart` and `UserPromptSubmit`. The hooks refuse any other value or key in that table.

`vocab/` holds UTF-8 CSV files with a header row:

- `concepts.csv`: `id,name,definition,status` (status `active` or `retired`)
- `terms.csv`: `concept_id,lang,text,status,note,source_id` (status `preferred`, `allowed`, `deprecated` or `forbidden`; one `preferred` per concept and language, except while a language has only approved spelling proposals and awaits its first standard)
- `rules.csv`: `id,action,kind,pattern,concept_id,rationale,source_id` (action `rename`, `keep`, `review` or `unrelated`; kind names a generic context such as `url`, `git-ref`, `flag`, `key`, `code`, `quote`, `history`, `identifier`, `metadata`, `sense`, `prose`; pattern is a Python regular expression, optional for generic kinds)
- `sources.csv`: `id,url,rev,license`
- `changes.csv` records the decision maker, date, language, retired spelling and adopted spelling for each rename. Earlier compact rows are supported.
- `proposals.csv` and `passages.csv` record submissions and human decisions. See [Vocabulary decisions and local review](#vocabulary-decisions-and-local-review) for their columns.

Importers write these files: `termline import markdown-table FILE --columns "English=en,한글=ko"` (covers a localization glossary table or a researcher's term table) and `termline import csv-dictionary FILE --from-col --to-col --lang`.

## Store schema

Labels: `Concept, Term, Rule, Source, Change, Document, Passage, Mention, Proposal, Finding, PassageDecision`.

Relationships: `(Term)-[:NAMES]->(Concept)`, `(Term)-[:REPLACED_BY]->(Term)`, `(Term)-[:TRANSLATES]->(Term)`, `(Term|Rule|Change|Document)-[:FROM]->(Source)`, `(Rule)-[:APPLIES_TO]->(Concept)`, `(Change)-[:RETIRES|ADOPTS]->(Term)`, `(Passage)-[:IN]->(Document)`, `(Passage)-[:TRANSLATION_OF]->(Passage)`, `(Mention)-[:IN]->(Passage)`, `(Mention)-[:REFERS_TO]->(Concept)`, `(Mention)-[:DECIDED_BY]->(Rule)`, `(Mention)-[:FOR_CHANGE]->(Change)`, `(Mention)-[:SUGGESTS]->(Term)`, `(Mention)-[:HAS_FORM]->(Term)`, `(Proposal)-[:SIMILAR_TO {score, method}]->(Concept)`, `(Proposal)-[:BECAME]->(Term)`.

Every node has a string `id`. A reviewed mention links to its saved passage choice through `REVIEWED_BY`, which appears in its evidence. Concepts carry a vector of their name, definition and terms for similarity search (a deterministic local embedding; no network model).

A source `Passage` links to an observed `Term` with `USES`. A graph-derived `DECIDED_BY` edge records the `translated_passage` and `source_passage` IDs of the `TRANSLATION_OF` edge it used, plus the local decision for comparison. Passage `digest` is the SHA-256 of its UTF-8 text.

Physical storage uses normalized SQLite tables defined in [`termline/schema.sql`](../termline/schema.sql) (11 node tables plus 10 edge/join tables), with vectors packed as 256 float32 values in `concepts.vector`. The in-memory `Graph` and `why()` APIs expose the logical node/edge view above.

## Python API (`termline/api.py`)

All functions return JSON-serializable dicts. `store` is a path (or an open `sqlite3.Connection`); functions open and close SQLite themselves.

```python
lookup(store, text, lang=None) -> {"query", "matches": [{"concept_id", "concept", "definition",
    "query_status": "preferred|allowed|deprecated|forbidden|unknown",
    "use": {lang: preferred_text}, "keep_forms": [str], "score"}]}
gaps(store, change_id=None, lang=None, limit=None) -> {"groups": [{"concept_id", "concept", "lang", "count", "passages"}]}
propose(store, text, definition=None, lang=None, proposed_by=None, *, concept_id=None, kind=None, evidence_ids=None) -> {"proposal_id",
    "status": "existing|pending|rejected", "similar": [{"concept_id", "concept", "preferred", "score"}], "message"}
approve(store, proposal_id, concept_id=None, *, decided_by="") -> {"term_id", "concept_id"}
check(store, text, lang, path=None, before=None) -> {"findings": [{"start", "end", "surface",
    "kind": "deprecated|forbidden|unregistered|synonym_drift|undefined_abbreviation|kept_spelling|needs_review",
    "concept_id", "suggest", "rule", "message"}], "counts": {kind: n}}
plan(store, change_id, lang=None, *, translation_links=True) -> {"change", "rev", "counts": {lang: {action: n}},
    "mentions": [{"id", "lang", "path", "line", "col", "surface", "action", "concept", "rule", "replacement", "passage_hash"}]}
why(store, mention_id) -> {"nodes": [{"label", "id", ...}], "edges": [{"from": [label, id], "rel", "to": [label, id], ...}]}
apply(store, change_id, root, lang=None, write=False) -> {"patches": [{"lang", "path", "diff"}], "review": [mention_id]}
export(store, out, *, drafts=()) -> {"path", "bytes"}   # optional (relative path, lang, text) triples
```

## Command line

`termline query --store PATH "SQL"` runs one read-only SQLite `SELECT` (enforced via `mode=ro`, `PRAGMA query_only=ON`, and an authorizer) and returns a table or a JSON array of records. `plan --without translation-links` selects the local decisions. `apply` refuses the batch if any rename is stale. Its JSON error on stderr lists the refused mention IDs by path under `stale`.

The CLI includes the people's commands `start`, `review` and `rename`, and `init`, `import`, `build`, `scan`, `gaps`, `plan`, `why`, `apply`, `check`, `lookup`, `context`, `propose`, `approve`, `reject`, `record-rename`, `export`, `stats`, `query`, `mcp` and `install-agent`. Store queries accept `--project DIR` or `--store PATH`. Decisions on the store configured in a project update its vocabulary CSV files. A detached store owns its proposals, approvals and rejections, including across a rebuild of that store. `check` reads a file, `-` for stdin, or `--diff BASE` for changed lines in Git. With `--before OLD_FILE`, or `before` in the API and `termline_check`, it also compares the previous text: a `kept_spelling` finding gives the protected spelling to restore, and a `needs_review` finding gives the reason a person decides. Both point to the span in the revised text.

### Missing local spellings

`termline gaps --project DIR [--store PATH] [--change ID] [--lang LANG] [--json]` groups translated passages by concept and language. The source must use a registered form in prose, and the translation must lack a local form in prose. The same position-specific keep and different-meaning decisions used by the resolver exclude occurrences on either side. A detached store can be read with `--store PATH` alone. Each group's count covers all matching passages. The read-only API `gaps(store, change_id=None, lang=None, limit=50)` limits the total number of examples in concept, language, document and line order. Use a larger limit or narrow the language to see more. A limit of zero gives counts alone.

Each passage has `id, path, line, text, source_id, source_text, source_spans, marked_source, method, basis, consistent, check`. Source spans are half-open Unicode code-point offsets. Brackets mark them in the text transcript. The link's method and basis describe the pairing. A false consistency flag means the content check contradicted it. A null flag means no check was recorded. New scans save the corpus's English plural setting on the document. For older snapshots the gap query recognizes regular English plurals.

Use the existing proposal command to submit either kind of spelling. The corresponding fields on `termline_propose` are `text, lang, proposed_by, concept_id, kind, evidence_ids`. The kind is `old-spelling` or `allowed-variant`. Supply translated passage IDs from the gap query. Each must show the proposed spelling for this concept in the requested corpus language. A registered form in that language is ineligible. Matching proposals share an ID by normalized word, concept, language and kind. Repeated submissions can add evidence and authors. A rejection survives resubmission and rebuild.

```sh
termline propose --project DIR WORD --lang LANG --concept-id CONCEPT --kind old-spelling --evidence PASSAGE_A PASSAGE_B --proposed-by AGENT
termline review --project DIR prepare
termline review --project DIR open SESSION
```

The spelling card shows paired text, the alignment check and the number of scanned passages in that language containing the word. Approve or Reject saves the person's choice. **Edit text** allows a correction before **Approve edited spelling**. The same evidence checks apply to edited wording. Project approval writes one term, records the person and date, and rebuilds the corpus index. The CLI equivalent is `termline approve --project DIR PROPOSAL --decided-by PERSON`. Spelling approval needs the owning project and its corpus. No approval tool is exposed to agents.

## Tool server

`termline mcp --http HOST:PORT` serves the same tools at the streamable HTTP endpoint `/mcp`. `install-agent --url URL` configures clients for that endpoint. Both HTTP and stdio open and close the store per call and briefly retry a busy store; a saved human decision is visible on the next request without restarting the client. New-term proposals reuse the first record for matching wording, language and definition across clients and authors.

`termline mcp --store PATH` serves exactly three tools over stdio; HTTP exposes the same set:

| Tool | Contract |
|---|---|
| `termline_lookup(text, lang=None, include_forms=False, scope="term", limit=None, max_chars=None)` | Read one concept or the vocabulary relevant to a passage. |
| `termline_check(text=None, lang=None, path=None, before=None, grouped=False)` | Check supplied text or a managed saved document. |
| `termline_propose(text, lang, proposed_by, definition=None, concept_id=None, kind=None, evidence_ids=None)` | File a candidate for human review; never approve it. |

Lookup's default `scope="term"` preserves the existing `query` and `matches` response for a term, concept ID or definition search. With `scope="text"`, the default `detail="compact"` result is `{"context": str, "terms": int, "truncated": bool, "coverage": {"read_chars": int, "total_chars": int}}`: one line per term with the form to use, allowed and avoided forms, protected spellings and a definition of at most 120 characters, from up to 200,000 input characters, with defaults of 200 terms and 16,000 characters (caps 400 and 40,000). For agents it also finds regular English plurals of a term's last word. With `detail="full"` the result is `{"matches": [...], "truncated": bool}`. Term scope ignores `detail`. Text scope does not echo the input passage or announce pending proposals. Full matches preserve concept IDs, full definitions, preferred spellings, protected forms, matched forms, ambiguity and relevance. Registered names take priority over similar candidates; a missing target-language spelling remains missing. Full text scope defaults to 12 concepts and 6,000 characters of serialized matches, with caps of 32 concepts and 20,000 characters. The character budget excludes the response envelope and any echoed term query. It reads at most 20,000 input characters. Output budgets omit complete records rather than cutting definitions; any omission sets `truncated`. Explicit `limit` and `max_chars` also bound term-scope output.

`termline_check` checks `text` when it is given, even empty, with `path` as the document's location; without `text` it reads the saved document at `path` through `api.check_document`, which accepts only Markdown that `termline.toml` manages (corpus files and configured drafts), uses its configured language unless `lang` is given, and adds each finding's line and the file's path, language and SHA-256 digest. Missing input, other paths, symbolic links and unreadable files are errors.

With `grouped=true` the result has `groups` in place of `findings`, which keeps a long document's result short. A group holds everything its findings share, `spans` with the `[start, end]` pair of every place, and for a saved document `lines` in the same order. Findings that differ in any other field, such as the letter case of `surface`, stay in separate groups. Groups appear in the order of their first place. Sorting all places by start, longest first, then by `kind` and by group gives back `findings` exactly. The other fields and the default result do not change.

`context`, `gaps`, `plan` and `why` remain CLI or internal review operations. They are not additional MCP tools. Approval and document application stay in the human review workflow.

People use three commands: start, review and rename. `termline/commands/*.md` holds their steps once. `termline.user_commands` renders them as the Claude Code plugin's `plugin/commands/{start,review,rename}.md` (`/termline:start`, `/termline:review`, `/termline:rename`) and, through `install-agent --project`, as project skills: `.claude/skills/termline-NAME/SKILL.md` for Claude Code (`/termline-NAME`, `disable-model-invocation: true`) and `.agents/skills/termline-NAME/SKILL.md` with `agents/openai.yaml` (`allow_implicit_invocation: false`) for Codex (`$termline-NAME`). A test keeps the plugin files identical to the rendering. Project skills run `PYTHON -P -m termline --project DIR`; the plugin runs `run.sh workflow`. Both accept the same steps: `start`, `rename OLD NEW --decided-by PERSON [--lang LANG] [--date DATE]` and `review scan|prepare|suggest|open|status|decide|continue|apply`.

`/termline:start [folder]` prepares the first glossary review and then continues into document review. `/termline:review [path]` first settles agent proposals, spellings for translations, new findings and unfinished cards, then reviews every document place that does not follow the glossary. `/termline:rename OLD -> NEW [language]` records the decision maker and date, then reviews the passages of that change. All three commands use the same document review and require explicit confirmation of the exact preview before applying it. The vocabulary skill loads automatically. The plugin's hooks run `termline.agent_hooks` for SessionStart, UserPromptSubmit, PreToolUse, PostToolUse and Stop, the same lifecycle a project installation configures for Claude Code and Codex. [Claude Code invocation control](https://code.claude.com/docs/en/skills#control-who-invokes-a-skill) · [Codex skills](https://developers.openai.com/codex/skills)

With `include_forms=true`, either lookup scope returns each concept's registered `forms` as language, text and status. In term scope it includes exact names and scored candidates at or above the local coined-term threshold. The default term lookup retains its original result.

`review continue SESSION` connects a glossary review to its document review. It persists the parent-child link and carries the reviewer and optional `--path` scope forward; repeated calls return the existing document session. Deferred glossary choices remain pending. A document preview still requires its own exact token at apply time, and stale input still requires a new preview. `review prepare --documents` remains the direct CLI entry to the document stage.

`termline reject PROPOSAL_ID` records a human rejection. `termline record-rename OLD NEW --project DIR --decided-by PERSON [--date YYYY-MM-DD] [--lang LANG]` records the preferred and deprecated spellings in the vocabulary CSV files. New change rows include `from_term` and `lang`; existing rows remain readable. Build and scan publish the recorded decision. `termline rename` takes the same arguments, records the decision, rebuilds and reports the change ID, the affected passages per language and the translation gaps for the review that follows.

SessionStart tells the agent once that the termline hooks are active. It does not count or announce document places, proposals or findings that wait for review; the person sees them when running review. The plugin's first SessionStart hook only prepares dependencies and prints nothing. Installing termline again removes the separate `termline.notice` SessionStart hook that earlier versions added; until then, that entry exits without output. [Claude Code hook JSON output](https://code.claude.com/docs/en/hooks#json-output) · [SessionStart](https://code.claude.com/docs/en/hooks#sessionstart)

## Viewer file

`export` writes `web/data/<name>.json.gz` (gzip, so large upstream text stays out of text diffs):

```json
{"meta": {"name", "rev", "built_at", "store", "store_sha256"}, "concepts": [], "terms": [], "rules": [], "sources": [],
 "changes": [], "plans": {"<change_id>": <plan>}, "evidence": {"<mention_id>": <why>},
 "proposals": [], "documents": [{"id", "lang", "path"}], "stats": {},
 "checks": [{"path", "lang", "findings": []}],
 "translation_run": {"engine": "termline-js", "engine_version": "1", "nodes": {}, "edges": {}, "unplanned": {}}}
```

`evidence` holds every rename, review and aligned mention, including aligned keeps and different meanings. It also includes the original sample of up to 50 keeps per rule. Its entries follow the order of the plans, so that passages shared by neighbors compress well. Look an entry up by its mention ID. Every other object has sorted keys, and exporting the same store again gives the same bytes.

A plan with `translation_comparison: true` includes the evidence needed to withhold translation links for every mention. Use the mention's `DECIDED_BY` edge properties `local_action`, `local_rule`, `local_concept` and `local_replacement` when `local_rule` is present. A missing local replacement means no suggestion. Read the rationale from the referenced rule. Otherwise keep the plan row, including any human decision. Recount the resulting actions by language. Older files without the flag can still display their recorded plan and evidence.

An aligned plan row may include `source_highlights`, keyed by source passage ID. Each pair is a half-open range of Unicode code points in that passage's text matching the adopted name for this change. An empty list means the name does not occur. The deciding edge's `source_passage`, when present, identifies the alignment used. Document paths and one-based mention and passage lines refer to the exported revision.

Each check holds the findings from `check` for that draft. Store-only exports with no draft inputs use an empty list. Viewers may treat a missing list in an older export as empty.

`export --live` (Python: `export(..., live=True)`) includes the optional `translation_run` section and `meta.store_sha256`, which identifies the bytes of the store read for this export. The default writes the saved-only format. `translation_run.engine` and `translation_run.engine_version` identify the pure JavaScript replay engine (`web/live.js`). Nodes are grouped by label and carry their store properties except similarity vectors. Edges are grouped by relationship type. Each entry contains the source and destination IDs in `src` and `dst` and the relationship properties in `props`.

The replay includes all plan mentions, all mentions in aligned translations and the source passages used by those translations. It restores each upgraded mention’s local rule, referent and suggestion before exporting. Older stores treated every saved alignment as eligible. Their missing `consistent` flag becomes true in the replay graph. Explicit false flags and historical `USES` properties are preserved. Recorded human choices still take precedence in the plan.

`unplanned` contains the saved verdicts for other vocabulary mentions in those translations so a passage trial can also show the terms that stay put. Each live run starts from a fresh in-memory graph, optionally deletes links, applies the four resolution rules in JavaScript, and reads back the verdicts. The saved plans remain available if replay is unsupported for an export version.

## Repository hygiene

Committed text never contains absolute paths or the owner's private project words. Upstream text is stored verbatim inside the binary store and gzip files; no escaping or word lists in code.


## Vocabulary decisions and local review

The project vocabulary is the source for a rebuild. New changes record one row per retired spelling in `changes.csv`, with `id,from_concept,from_term,lang,to_term,decided_by,date,note`. Rows for the same multilingual decision share an ID. On a subsequent rename, termline expands earlier compact rows for that concept into explicit old/new pairs before changing any spelling. Earlier plans retain their own targets.

- `proposals.csv` has `id,text,lang,definition,proposed_by,date,status,decision,concept_id,term_id,edited_text,edited_definition,decided_on,decided_by,spelling_kind,evidence_ids,change_targets`. The original submission remains visible after an edit. A decision is add, merge, edit-add, edit-merge or reject. New concepts and adopted spellings also enter `concepts.csv` and `terms.csv`. Pending similarity scores come from the built vocabulary.
- Older proposal headers may omit all three spelling columns. Empty cells describe an ordinary new-term proposal. For a spelling, `concept_id` is the proposed owner, `spelling_kind` is the submitted kind, and `evidence_ids` is a JSON array of translated passage IDs. A human decision is `approve-spelling`, `edit-spelling` or `reject`. Approval of an old spelling writes a deprecated term and freezes the currently applicable change IDs and local targets in the `change_targets` JSON object. A later recorded rename of the same concept adds its decision and local target for any still-deprecated reviewed spelling. An allowed variant writes an allowed term. A language awaiting a preferred term has no automatic replacement.
- `passages.csv` has `id,change_id,scope,path,lang,sentence,occurrence,occurrences,start,surface,action,replacement,date`. The project-relative file, exact sentence, its occurrence among identical sentences, their count, and the offset and spelling identify the choice. Offsets count Unicode code points. Keep suppresses checks on that span. Rename may carry custom wording. Changed context requires a new decision.
- Build compiles the decision tables and scans available working-tree corpora. Recorded passage choices also require their configured corpus at rebuild. A legacy project with store-only proposals migrates them on build. A publisher with a live HTTP store should stop it before rebuilding or opening a human review.
- The plugin stdio server discovers `termline.toml` at each tool call and builds an initialized project's missing store on demand. Before start, tools return `No termline project here.` and name the start command of each client. Start with a subfolder remembers its relative path in the open folder's local `.cache/termline-review/active-project` for the tools, commands and hook. Start without an argument selects the open folder.

Run the following from the project with the agent extra installed. The plugin's `review` helper (formerly `page`) exposes these same operations. Each prepare creates an ignored local session and prints its ID, its `mode` (`start`, `terms`, `documents` or `rename`) and items. Rename items include the graph evidence returned by why.

```sh
termline review scan                          # documents, open items, document places, gaps
termline review prepare                       # terms: proposals, findings, deferred cards
termline review prepare --add-findings -      # terms, after filing the agent's findings
termline review prepare --documents           # every document place (alias: --all)
termline review prepare --change CHANGE       # rename passages
termline review suggest SESSION --file suggestions.json
termline review open SESSION
termline review status SESSION
termline review decide SESSION --line '1 keep, 2 change to evaluation group'
termline review apply SESSION --token TOKEN
```

Suggest also reads stdin and writes `SESSION/suggestions.json`. The input is a JSON array with one object per item, e.g. `[{"id":"ITEM","choice":"A","reason":"The fixture name is a literal."}]`. A and B refer to the two displayed choices. Reject is available for proposals. Suggestions have no effect until a person chooses. The tokenized loopback page saves each click, closes its server on Finish and expires after thirty idle minutes. Status returns the changes and kept passages. Apply requires the latest preview token and a completed rename review.

Session arguments accept the bare ID, its printed project-relative folder or its absolute folder inside this project. **Change** reverses the saved decision on that card and reopens it. The local session retains the information needed to undo that choice until the rename is applied.

Start and review use the project's effective `git config user.name` as the reviewer. If Git supplies no name, enter it once at the top of the page or pass `--decided-by PERSON` to `review decide` in chat. The session remembers the name. Each saved proposal, grouped finding and resulting spelling change records it in `decided_by`. Older proposal and finding tables can omit this column.

For a Korean rename that changes an attached particle, a plan mention also includes `edit` with the full `surface` and `replacement` spans. The top-level fields retain the term spellings. The page preview, text plan and patch use the inflected spans. Writing the project's corpus refreshes the store before returning. Applying to a separate copy leaves the source project's index intact.

## Starting a glossary and applying its decisions

A fresh plugin project includes Markdown throughout the chosen folder. Its `lang = "auto"` uses an English or Korean path component first, then Hangul in the text. Existing corpus configuration takes precedence.

`termline review prepare --findings FILE` reads a JSON array, validates every entry against the corpus, and returns a session of newly filed cards. Use `--findings -` to read stdin. The finding formats are:

```json
[
  {"kind":"variants","definition":"Fraction of positive cases found.","forms":[{"lang":"en","text":"recall"},{"lang":"en","text":"hit rate"},{"lang":"ko","text":"검출률"}]},
  {"kind":"meanings","text":"window","lang":"en","meanings":[{"definition":"A time interval.","file":"docs/metrics.md","line":3},{"definition":"An application view.","file":"docs/metrics.md","line":5}]},
  {"kind":"new","text":"pause interval","lang":"en","definition":"Time between runs."}
]
```

The engine counts matched spellings across Markdown blocks, including counts by document language, using the same spelling rules as the scanner. For meanings it verifies each cited line and extracts the sentence. Review without a findings file also includes outstanding cards from earlier sessions. The spelling group identity is independent of ordering, counts and example wording.

- `findings.csv` has `id,kind,text,lang,definition,forms,meanings,status,decision,date,decided_by`. The JSON columns preserve spellings with counts, cited examples, and the human selection. Build copies these rows into Finding nodes. A new-term submission uses the ordinary proposal ledger.
- A registered spelling in a split, a variants group or edited proposal identifies its existing concept in that language. The form shows its approved definition before saving. Only the explicit **Replace this approved definition with my selection** choice on a one-meaning card changes that definition (`edit_approved_definition: true` in human decision values). Suggestions cannot set this field.
- Suggested split names appear in the two editable fields. A suggested standard absent from the listed spellings appears in **Write my own** for that language. The person still chooses and saves.
- Standards create a preferred term in each selected language, deprecated alternatives, and a change per retired spelling. A split records two concepts, their definitions, and the shared spelling. Its passage decisions use the finding ID in `passages.csv`. Check-only decisions use `check/RULE`. Each decision still requires its exact sentence and span. When a person deliberately retains the shared spelling inside custom wording, apply remembers that occurrence in its resulting sentence.
- For suggestions, variants use `"choice":"Standards","values":{"en":"recall","ko":"검출률"}`. Meanings use `"choice":"One","values":{"definition":"…"}` or `"choice":"Split","values":{"names":["scoring period","alert display"]}`. All entries include the item ID and a reason. Split passage choices are A, B or Keep. Opening without a suggestions file displays the cards without labels. **Approve all new terms** applies only to outstanding new-term cards.
- `termline review prepare --documents [--path PATH]` (formerly `--all`) rebuilds the index, combines all changes, splits and check findings, and limits the review and write to the chosen project file or directory. The preview follows current preferred terms through successive renames, preserves graph keep decisions, and includes the evidence for uncertain passages. A matching preview token is required for the write. A successful apply rescans the corpus.
- A numbered chat reply can use `1 standards {"en":"recall","ko":"검출률"}`, `2 one {"definition":"…"}`, or `2 split {"names":["scoring period","alert display"]}`. For a split passage use `1 a`, `1 b`, `1 keep` or `1 change to your wording`.
