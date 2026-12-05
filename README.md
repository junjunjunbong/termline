# termline

**Rename Symbol, for human language.** Change a term once, and every document, every translation and every AI agent follows. Links, command-line flags, label keys and quotations that must stay are left alone.

Built for the Relate by Neo4j Hackathon (deadline 2026-12-11 18:00 PST).

## The goal

Within one hour of an organization deciding a new term, every document in every language and every agent that writes for it uses the new term, and nothing that must stay is broken.

Today it takes much longer. In kubernetes/website the Korean docs replaced "master" a median of 29 days after the English docs, and the Korean NetworkPolicy page took 2,287 days to drop "whitelist", from June 2020 to September 2026 ([check B](docs/data_checks/B.md)). When Microsoft renamed Azure AD to Microsoft Entra ID, a bulk replacement also renamed retired product names, and writers restored them by hand ([check A](docs/data_checks/A.md)).

## Why it needs a graph

A code editor can rename a symbol safely because it resolves each occurrence to its definition. termline does the same for words: every mention, in every language, is resolved to the concept it refers to.

"master" can be a node role (rename), a Git branch inside a URL (keep), the `--master` flag (keep), the `node-role.kubernetes.io/master` label (keep), or something unrelated. A Korean 마스터 links to the English sentence it translates, and through the Korean localization team's glossary to 컨트롤 플레인. The plan and its evidence come from following these links in one Relate store.

## What it does

1. **Resolve.** Link every mention in every language to its concept, using the organization's own glossary and rules.
2. **Plan.** One command lists, per language, what to rename, keep and review, with the evidence path for each passage. Nothing changes yet.
3. **Apply with an agent team.** One agent per language claims passages in the shared store and writes the change in its language from that language's glossary. People approve only the review items. The output is one change set per language.
4. **Guide agents while they write.** Any agent can ask the store for the agreed term and the strings that must not change, and its draft is checked against the store. A term change reaches every agent like a software update.
5. **Backtest on history.** Replay the 2020 Kubernetes rename and score the plan against what people actually changed later, against find-and-replace, and against one long-context model call.

## Answer keys written by others

| Question | Dataset | Answer key | Status |
| --- | --- | --- | --- |
| Rename vs keep across translations | kubernetes/website, master to control plane | 85 Korean passages in 28 files that Korean contributors fixed after the English change | Frozen ([freeze](docs/EVAL_FREEZE.md)) |
| Other languages | kubernetes/website localizations | Later fixes in each localization | Being checked |
| Rename vs keep against written rules | Microsoft Azure AD to Microsoft Entra ID | Correction and undo commits by writers | Needs mining ([check A](docs/data_checks/A.md)) |
| Agents keep the agreed term | WMT 2025 terminology task, English to Russian | Task term lists and official scorer | Ready ([check C](docs/data_checks/C.md)) |

## Status

Vision fixed on 2026-12-05. Plan and cut order: [docs/PLAN.md](docs/PLAN.md). Data checks: [docs/data_checks/README.md](docs/data_checks/README.md).
