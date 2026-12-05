# termline

**One vocabulary for your agents and your docs.** termline keeps a shared vocabulary graph in one Relate store. Agents look up the agreed term before they write, must register a new term instead of inventing one, and get their drafts checked. When people change a term, termline finds every place in every language that should follow, and every place that must stay, with the evidence for each.

Built for the Relate by Neo4j Hackathon (deadline 2026-12-11 18:00 PST).

## The problem

- Agents invent words. Several agents on one project name the same metric, component or concept in different ways, coin abbreviations, and drift between synonyms. Nobody notices until the report, the paper or the docs disagree with themselves.
- Renames break things. Find-and-replace also changes links, command-line flags, label keys, product names and quotations that must stay. Translations fall behind the source for months or years.

## How termline works

A code editor can rename a symbol safely because it resolves each occurrence to its definition. termline does the same for words. Every term, in every language, names a concept; every mention in a document is resolved to the concept it refers to, through rules the organization writes down.

| Feature | What it does |
| --- | --- |
| Vocabulary | People edit one term table (concepts, terms per language with preferred, allowed, deprecated or forbidden status, keep rules, sources). termline builds the store from it and imports existing glossaries. |
| Lookup | Before writing, an agent asks for the agreed term for a concept or a phrase, in its language, and the strings that must not change. |
| Propose | To use a new term, an agent files a proposal. The store compares it with existing concepts by graph and vector search and answers "this already exists as X", or queues it for a person to approve. |
| Check | A finished draft is checked for deprecated or forbidden terms, unregistered coined terms, synonym drift and undefined abbreviations. |
| Plan and apply a change | One command lists, per language, what to rename, keep and review, with the evidence path for each mention, then writes the change set. Agents can split the work per language through the shared store. |
| Connect | A tool server and a usage guide install into coding agents in one line. A GitHub check comments on pull requests. A viewer shows the graph and every decision's path. |

## Validation

termline is tested on data and answer keys written by other people. These are test sets, not the product.

| Test | Data | Answer key | Status |
| --- | --- | --- | --- |
| Safe rename across translations | kubernetes/website, master to control plane | Passages that Korean contributors fixed after the English change | Frozen ([freeze](docs/EVAL_FREEZE.md)) |
| Agents keep the agreed term | Kubernetes Korean localization glossary; WMT 2025 terminology task, English to Russian | The glossary written by the Korean team; the task's term lists and official scorer | Planned |
| Rename against written rules | Microsoft Azure AD to Microsoft Entra ID | Correction and undo commits by writers | Optional ([check A](docs/data_checks/A.md)) |

## Status

Engine slice working (resolve, plan, why) on English and Korean Kubernetes docs: [docs/ENGINE.md](docs/ENGINE.md). Plan for today: [docs/PLAN.md](docs/PLAN.md). Interfaces shared by all parts: [docs/CONTRACT.md](docs/CONTRACT.md).
