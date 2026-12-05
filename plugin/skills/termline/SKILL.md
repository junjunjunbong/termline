---
name: termline
user-invocable: false
description: Use the shared vocabulary before naming a concept, introducing an abbreviation, finishing a draft, or renaming a term across documents and languages.
---

# Write with the project vocabulary

1. Look up a concept before naming anything. Read the definition to select the right match. Use its `use` spelling for the target language and preserve its `keep_forms`. Never invent a term or abbreviation.

   `termline_lookup({"text":"cluster management components","lang":"en"})`

2. If nothing fits, propose the term with its definition and your identifier. For `existing`, use the returned preferred spelling. For `pending`, mark the candidate as pending with its proposal ID. Never approve a proposal. Respect a person's rejection and leave review and rename decisions to people.

   `termline_propose({"text":"snapshot window","definition":"Interval during which a snapshot may start","lang":"en","proposed_by":"docs-agent"})`

3. Before a project-wide rename, read the plan for the change ID from the project's changes table. Show the `rename` mentions, preserve `keep` and `unrelated` passages, and bring `review` mentions to the person. In Claude Code the person records the standard with `/termline:rename`. Only `/termline:apply` brings documents up to date after the person confirms the preview.

   `termline_plan({"change_id":"master=control plane","lang":"ko"})`

4. To explain a decision, pass the mention ID from the plan to the evidence tool. Follow the edges to the rule and source before editing the passage.

   `termline_why({"mention_id":"m-6d2369ba901337a3118c"})`

5. Run check on the full text of every draft before finishing. Fix the reported spans using the suggested terms and rules, then check the revised text again.

   `termline_check({"text":"The control plane manages the cluster.","lang":"en","path":"docs/overview.md"})`

6. After a glossary review or rename, look for translations without a local spelling. Read the paired passages and link checks. A contradicted link needs closer inspection. When a translation clearly names the concept with an unregistered word, propose it as an old spelling or allowed variant. Skip passages that omit the concept. Cite their IDs and leave approval to the person.

   `termline_gaps({"change_id":"master=control plane","lang":"ja","limit":50})`

   `termline_propose({"text":"マスター","lang":"ja","concept_id":"role","kind":"old-spelling","evidence_ids":["passage-a","passage-b"],"proposed_by":"docs-agent"})`
