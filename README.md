# termline

When a term changes, termline finds what to rename and what to keep, following the organization's own rules, and keeps LLM outputs on the agreed terms.

Built for the Relate by Neo4j Hackathon (deadline 2026-12-11 18:00 PST).

## Problem

Product and concept names change. Find-and-replace breaks things: some uses must stay (API names, error codes, quotes, history, the same word with another meaning). Translations lag behind the source. LLMs drift between synonyms.

## Approach

- The glossary is a graph in one Relate store: terms, definitions, synonyms, translations, documents and the passages that use each term.
- Write time: the LLM looks up the agreed term (MCP) and its output is checked against the glossary.
- Change time: a graph query lists each passage as rename, review, keep, or unrelated, with the rule and context that decided it.

## Answer keys written by others

| Question | Dataset | Answer key |
| --- | --- | --- |
| Rename vs keep | Microsoft Azure AD to Microsoft Entra ID (2023), MicrosoftDocs repos | Microsoft's published rename guidance and exception rules |
| Stale translations | kubernetes/website, master to control plane, Korean localization | Later human commits in `content/ko` |
| LLM term adherence | WMT terminology tasks (2023, 2025); KUEST for English to Korean | Task gold term lists and metrics |

## Status

Data checks done: Kubernetes GO, Entra PATCH, terminology benchmarks PATCH. See `docs/data_checks/README.md` and `docs/PLAN.md`.
