# Devpost description (draft)

Items marked **[decide]** need the owner's decision before submission.

## Name and tagline

**termline**: Rename Symbol, for human language. Research agents look up the team's glossary instead of inventing names, and a person changes a term once for every document and every language.

## Inspiration

Code editors can rename a symbol safely because they know every reference. Prose has no such index.

Several agents writing one research report each invent a name for the same number. The Korean summary invents a third.

When the team later renames the concept, someone searches every language by hand and hopes not to break a column name or a link.

## What it does

termline installs as a Claude Code plugin. Agents follow the glossary on their own. A person steps in only to decide.

**What agents do, automatically**

- **Look up before writing.** An agent gets:
  - the agreed name and its definition;
  - the name in each language;
  - the spellings that must not change.
- **Propose instead of inventing.** A new name becomes a pending proposal with its nearest concepts. A metric with a different denominator is never merged into an old one, and an agent can never approve its own term.
- **Get checked after every edit.** When Claude edits a Markdown file in the project, termline checks it and hands the findings back. The agent fixes old, invented or undefined names before a person reads the draft.

**What a person does: four commands. Three decide; only apply changes documents.**

| Command | What happens |
|---|---|
| `/termline:start` | termline reads the project and opens a local review page at once. Each card puts the options side by side:<br>• one concept written several ways: pick the standard name per language, with counts from the documents;<br>• one name used with two meanings: keep one meaning or split it into two concepts;<br>• new terms: approve them all in one click.<br>Claude suggests a choice and a reason; nothing is saved without a click. |
| `/termline:review` | Decide the terms agents proposed since. |
| `/termline:rename old -> new` | Record that a standard name changes, and who decided it. |
| `/termline:apply` | Plan every recorded decision across every language:<br>• clear cases rename automatically;<br>• uncertain passages appear as before-and-after cards, with the evidence and Claude's suggestion;<br>• column names, URLs and command flags stay unchanged.<br>The person confirms the preview, and termline writes the edits. |

Details:

- Only people can run the four commands; Claude cannot start them on its own.
- Every decision is a row in the project's vocabulary files, so a team shares the glossary through git and a rebuild gives the same answers.
- Each saved card can be undone. Korean particles follow the new word (을/를, 이/가, 은/는).
- When Claude Code opens, one line says what is waiting, for example "3 glossary items wait for /termline:review · 19 places need /termline:apply".
- termline also has a command line, an MCP server that many agents share over HTTP, a GitHub pull-request check and a static viewer.

## How Relate is used

**One persistent `.rl` store, built from the vocabulary files and the documents.**
- Nodes: Concept, Term, Rule, Source, Change, Document, Passage, Mention and Proposal.
- Relationships: NAMES, TRANSLATION_OF, USES, REFERS_TO, DECIDED_BY, SIMILAR_TO and others.

**The graph does the deciding, not just the storing.**
- After a scan, a Cypher step upgrades a translated mention to *rename* only when its passage is `TRANSLATION_OF` a source passage that already `USES` the adopted term.
- It records the edge it used.
- Turning that step off (`termline plan --without translation-links`) cuts confident renames on historical Kubernetes translations from 69 to 25 of 202.
- The cards in `/termline:apply` show the same evidence.

**Judges can inspect it directly.**
- `termline why` explains any verdict.
- `termline query` runs any Cypher.
- The committed stores (`stores/k8s-current.rl`, the agent run's `team.rl`) open directly.

## Validation

termline is the product; these tests check it against decisions other people made.
- The protocol and answer-key hashes were fixed before scoring (`eval/PROTOCOL.md`, `docs/EVAL_FREEZE.md`).
- The vocabulary came only from each language team's own glossary.
- Every deviation is a dated amendment.

Results:

- **No damage.** When Kubernetes contributors renamed *master* to *control plane*, they left 58 occurrences unchanged in the same files. termline changed **0** of them and kept every spelling after applying its patch. Find-and-replace changed 51.
- **Found, then decided with evidence.** Contributors later renamed 110 English lines. termline flagged all 110: 32 as confident renames and 78 for human review.
  - The registered metric counts review as a miss, so its rename recall is 32/110.
  - Find-and-replace scores 110/110, but also changes 51 of the occurrences contributors left alone.
- **The graph does the work.** Translators later fixed 202 translated passages.
  - termline renamed 69 with confidence, or 25 with translation links withheld.
  - Another 98 went to review.
  - 34 were missed because the teams' glossaries lack the local old spelling (for example Japanese マスター).
  - Find-and-replace: 170/202.
- **Agents keep one vocabulary.** Three Claude Sonnet 5.5 agents wrote one report under three conditions (one live sample each, on our own task and vocabulary). termline check findings in the final drafts:
  - no vocabulary: 12;
  - vocabulary pasted into the prompt: 5;
  - termline tools: 0.

  The transcripts replay without a key.
- **The plugin did not change the engine.** On the pinned Kubernetes snapshot, every one of the 2,572 verdicts is identical to the engine that was scored.

## How we built it

- Python 3.11 and relate-db 1.4.0.
- The MCP Python SDK (stdio and streamable HTTP).
- A Claude Code plugin: skill, MCP server, hooks and commands.
- A one-file review page with no dependencies, served only on the local machine.
- The Anthropic Messages API for the agent demo.

Every change was reviewed and tested before it reached `main`.

## Challenges

- **One writer per store.** A Relate store has one writer, and even a read-only open fails beside it. We made one process own the store, let agents connect over HTTP, and made proposals idempotent.
- **Fast human review, without letting agents approve.**
  - Only people can run the commands.
  - Choices sit side by side.
  - Every click is saved to text files and can be undone.
- **Similar names are not the same concept.** Two scores with different denominators must never merge.
- **Keeping the evaluation honest.** Answer keys frozen with SHA-256, vocabulary taken from the teams' own glossaries, one scored run.

## What we learned

Pasting a short vocabulary into a prompt already helps a lot. The graph earns its place when:
- the vocabulary is too large to paste;
- a decision must be recorded and explained;
- a rename has to reach every language without breaking literals.

The slow part is the human decision, so we made that step as short as possible.

## What's next

- Importers for existing term bases.
- More language packs.
- Reviewing proposals inside pull requests.
- Measuring whether the start page's per-language old spellings close the 34 translations the team glossaries missed (not measured yet).

## Built with

python · relate · cypher · mcp · claude-code · anthropic · claude · github-actions · javascript

## Disclosures

- **AI assistance [decide wording]:** Most code was written by OpenAI Codex from written briefs; Claude Code wrote the briefs, reviewed every change, ran the tests and made the commits.
- **Reused code [decide]:** list any code reused from earlier projects, with links.
- **Data:** Kubernetes website content (CC BY 4.0) and Kubernetes community documents (Apache 2.0), pinned by commit; sources, licenses and SHA-256 recorded in `docs/data_checks/`.
