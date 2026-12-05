# Devpost description (draft)

Items marked **[decide]** need the owner's decision before submission.

## Name and tagline

**termline** — Rename Symbol, for human language. One vocabulary graph that agents and documents share.

## Inspiration

Code editors can rename a symbol safely because they know every reference. Prose has no such index. When several agents write one research report, each invents its own name for the same number, and the Korean summary invents a third. When a team later renames a concept, someone searches by hand through every language and hopes not to break a column name or a link.

## What it does

- **Lookup before writing.** An agent asks the graph what a phrase means and gets the registered concept, its definition, the preferred name in each language and the spellings that must not change.
- **Propose instead of inventing.** A new name becomes a pending proposal with its nearest concepts. It resolves to an existing concept only when the match is unambiguous; a metric with a different denominator waits for a person.
- **Check a draft.** Deprecated, forbidden, unregistered and drifting names, and abbreviations used before they are defined.
- **Plan a rename across languages.** Every mention gets a verdict (rename, keep, review, unrelated) and an evidence path in the graph. Protected occurrences — column names, URLs, flags, quoted records — stay as they are.
- **Apply safely.** termline writes patches only for passages whose text has not changed since the scan.
- **Connect it anywhere.** An MCP server (one process owns the store, many agents connect over HTTP), a Claude Code / Codex install command, a GitHub pull-request check, and a static viewer.

## How Relate is used

Everything lives in one persistent `.rl` store: Concept, Term, Rule, Source, Change, Document, Passage, Mention and Proposal nodes, linked by NAMES, TRANSLATION_OF, REFERS_TO, DECIDED_BY, SIMILAR_TO and more. The graph does real work, not just storage: after a scan, a Cypher step upgrades a translated mention to *rename* only when its passage is `TRANSLATION_OF` a source passage that already uses the adopted term, and records the edge it used. Turning that step off (`termline plan --without translation-links`) cuts confident renames on historical Kubernetes translations from 69 to 25 of 202. Every verdict can be explained with `termline why`, and judges can run their own Cypher with `termline query`. The committed stores (`stores/k8s-current.rl`, the agent run's `team.rl`) open directly.

## Validation

termline is the product; these tests check it against decisions other people made. The protocol and answer-key hashes were fixed before scoring (`eval/PROTOCOL.md`, `docs/EVAL_FREEZE.md`), vocabulary came only from each language team's own glossary, and every deviation is a dated amendment.

- **No damage.** When Kubernetes contributors renamed *master* to *control plane*, they left 58 occurrences unchanged in the same files. termline changed **0** of them and preserved every spelling after applying its patch; find-and-replace changed 51.
- **Found, then decided with evidence.** Of 110 English lines contributors later renamed, termline flagged all 110: 32 as confident renames, 78 for human review. The registered metric counts review as a miss, so its rename recall is 32/110; find-and-replace scores 110/110 and also changes 51 of the occurrences they left alone.
- **The graph does the work.** Of 202 translated passages translators later fixed, termline renamed 69 with confidence; with translation links withheld, 25. Another 98 went to review, and 34 were missed because the teams' glossaries lack the local old spelling. Find-and-replace: 170/202.
- **Agents keep one vocabulary.** Three Claude Sonnet 5.5 agents wrote one report under three conditions (one live sample each, our own task and vocabulary). termline check findings in the final drafts: no vocabulary 12, vocabulary pasted into the prompt 5, termline tools 0. Transcripts replay without a key.

## How we built it

Python 3.11, relate-db 1.4.0, the MCP Python SDK (stdio and streamable HTTP), a dependency-free web viewer, and the Anthropic Messages API for the agent demo. Built in parallel parts against one written contract (`docs/CONTRACT.md`), each part reviewed and tested before it reached `main`.

## Challenges

- A Relate store has one writer, and even a read-only open fails beside it. We made one process own the store and let agents connect over HTTP, and made proposals idempotent.
- Similar names are not the same concept. Two scores with different denominators must never merge.
- Keeping the evaluation honest: answer keys frozen with SHA-256, vocabulary taken from the teams' own glossaries, one scored run.

## What we learned

Pasting a short vocabulary into a prompt already helps a lot. The graph earns its place when the vocabulary is too large to paste, when a decision must be recorded and explained, and when a rename has to reach every language without breaking literals.

## What's next

Importers for existing term bases, more language packs, and proposals reviewed inside pull requests.

## Built with

python · relate · cypher · mcp · anthropic · claude · github-actions · javascript

## Disclosures

- **AI assistance [decide wording]:** Most code was written by OpenAI Codex from written briefs; Claude Code wrote the briefs, reviewed every change, ran the tests and made the commits.
- **Reused code [decide]:** list any code reused from earlier projects, with links.
- **Data:** Kubernetes website content (CC BY 4.0) and Kubernetes community documents (Apache 2.0), pinned by commit; sources, licenses and SHA-256 recorded in `docs/data_checks/`.
