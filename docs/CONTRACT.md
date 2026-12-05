# Contract between parts

Parts are built in parallel against this file. Change it only through the reviewer.

## Layout and ownership

| Path | Owner | Contents |
| --- | --- | --- |
| `termline/` core modules, `tests/`, `packs/` | Core | store, vocabulary, importers, corpus scan, resolution, plan, why, apply, lookup, propose, approve, check, export, `api.py`, `cli.py` |
| `termline/mcp_server.py`, `termline/install.py`, `skills/termline/`, `action.yml`, `examples/github/`, `tests/test_agent_*.py` | Agent connection | tool server, usage guide, install command, GitHub check |
| `web/` | Viewer | static viewer |
| `eval/`, `examples/agents/` | Validation (later) | scored runs, agent demos |

Kubernetes, Microsoft and WMT specifics live only in `packs/<name>/` and `eval/`, never in core modules.

## Project files (human-editable)

A project is a folder with `termline.toml`:

```toml
store = "termline.rl"                 # Relate single-file store, relative to this file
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

A project may list draft inputs for export as `[[checks]]` entries with a project-relative `path` and a `lang`.

`vocab/` holds UTF-8 CSV files with a header row:

- `concepts.csv`: `id,name,definition,status` (status `active` or `retired`)
- `terms.csv`: `concept_id,lang,text,status,note,source_id` (status `preferred`, `allowed`, `deprecated` or `forbidden`; exactly one `preferred` per concept and language)
- `rules.csv`: `id,action,kind,pattern,concept_id,rationale,source_id` (action `rename`, `keep`, `review` or `unrelated`; kind names a generic context such as `url`, `git-ref`, `flag`, `key`, `code`, `quote`, `history`, `identifier`, `metadata`, `sense`, `prose`; pattern is a Python regular expression, optional for generic kinds)
- `sources.csv`: `id,url,rev,license`
- `changes.csv`: `id,from_concept,to_term,decided_by,date,note` (a rename: the concept keeps its id, the new term becomes preferred, the old one deprecated)

Importers write these files: `termline import markdown-table FILE --columns "English=en,한글=ko"` (covers a localization glossary table or a researcher's term table) and `termline import csv-dictionary FILE --from-col --to-col --lang`.

## Store schema

Labels: `Concept, Term, Rule, Source, Change, Document, Passage, Mention, Proposal`.

Relationships: `(Term)-[:NAMES]->(Concept)`, `(Term)-[:REPLACED_BY]->(Term)`, `(Term)-[:TRANSLATES]->(Term)`, `(Term|Rule|Change|Document)-[:FROM]->(Source)`, `(Rule)-[:APPLIES_TO]->(Concept)`, `(Change)-[:RETIRES|ADOPTS]->(Term)`, `(Passage)-[:IN]->(Document)`, `(Passage)-[:TRANSLATION_OF]->(Passage)`, `(Mention)-[:IN]->(Passage)`, `(Mention)-[:REFERS_TO]->(Concept)`, `(Mention)-[:DECIDED_BY]->(Rule)`, `(Mention)-[:FOR_CHANGE]->(Change)`, `(Mention)-[:SUGGESTS]->(Term)`, `(Mention)-[:HAS_FORM]->(Term)`, `(Proposal)-[:SIMILAR_TO {score, method}]->(Concept)`, `(Proposal)-[:BECAME]->(Term)`.

Every node has a string `id`. Concepts carry a vector of their name, definition and terms for similarity search (a deterministic local embedding; no network model).

A source `Passage` links to an observed `Term` with `USES`. A graph-derived `DECIDED_BY` edge records the `translated_passage` and `source_passage` IDs of the `TRANSLATION_OF` edge it used, plus the local decision for comparison. Passage `digest` is the SHA-256 of its UTF-8 text.

## Python API (`termline/api.py`)

All functions return JSON-serializable dicts. `store` is a path; functions open and close Relate themselves.

```python
lookup(store, text, lang=None) -> {"query", "matches": [{"concept_id", "concept", "definition",
    "query_status": "preferred|allowed|deprecated|forbidden|unknown",
    "use": {lang: preferred_text}, "keep_forms": [str], "score"}]}
propose(store, text, definition, lang, proposed_by) -> {"proposal_id",
    "status": "existing|pending", "similar": [{"concept_id", "concept", "preferred", "score"}], "message"}
approve(store, proposal_id, concept_id=None) -> {"term_id", "concept_id"}
check(store, text, lang, path=None) -> {"findings": [{"start", "end", "surface",
    "kind": "deprecated|forbidden|unregistered|synonym_drift|undefined_abbreviation",
    "concept_id", "suggest", "rule", "message"}], "counts": {kind: n}}
plan(store, change_id, lang=None, *, translation_links=True) -> {"change", "rev", "counts": {lang: {action: n}},
    "mentions": [{"id", "lang", "path", "line", "col", "surface", "action", "concept", "rule", "replacement", "passage_hash"}]}
why(store, mention_id) -> {"nodes": [{"label", "id", ...}], "edges": [{"from": [label, id], "rel", "to": [label, id], ...}]}
apply(store, change_id, root, lang=None, write=False) -> {"patches": [{"lang", "path", "diff"}], "review": [mention_id]}
export(store, out, *, drafts=()) -> {"path", "bytes"}   # optional (relative path, lang, text) triples
```

## Command line

`termline query --store PATH "CYPHER"` runs on a read-only connection and returns a table or a JSON array of records. `plan --without translation-links` selects the local decisions. `apply` refuses the batch if any rename is stale. Its JSON error on stderr lists the refused mention IDs by path under `stale`.

`termline init | import | build | scan | plan | why | apply | check | lookup | propose | approve | export | stats | query | mcp | install-agent`. Every command takes `--project DIR` (default `.`) or `--store PATH`, and `--format md|json` where output is tabular. `check` reads a file, `-` for stdin, or `--diff BASE` for changed lines in Git.

## Tool server

`termline mcp --http HOST:PORT` serves the same tools at the streamable HTTP endpoint `/mcp` through one store connection. `install-agent --url URL` configures clients for that endpoint. Stdio opens per call and briefly retries a busy store. Proposals reuse the first record for the normalized text and language across clients and authors.

`termline mcp --store PATH` serves over stdio: `termline_lookup`, `termline_propose`, `termline_check`, `termline_plan`, `termline_why`, each a thin wrapper of the API above with the same arguments and results.

## Viewer file

`export` writes `web/data/<name>.json.gz` (gzip, so large upstream text stays out of text diffs):

```json
{"meta": {"name", "rev", "built_at", "store"}, "concepts": [], "terms": [], "rules": [], "sources": [],
 "changes": [], "plans": {"<change_id>": <plan>}, "evidence": {"<mention_id>": <why>},
 "proposals": [], "documents": [{"id", "lang", "path"}], "stats": {},
 "checks": [{"path", "lang", "findings": []}]}
```

`evidence` holds every rename and review mention and up to 50 keep mentions per rule.

Each check holds the findings from `check` for that draft. Store-only exports with no draft inputs use an empty list. Viewers may treat a missing list in an older export as empty.

## Repository hygiene

Committed text never contains absolute paths or the owner's private project words. Upstream text is stored verbatim inside the binary store and gzip files; no escaping or word lists in code.
