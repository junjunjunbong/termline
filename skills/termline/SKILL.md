---
name: termline
description: Use the shared vocabulary before naming a concept, introducing an abbreviation, finishing a draft, or renaming a term across documents and languages.
---

# Write with the project vocabulary

1. Look up a concept before naming anything. Read the definition to select the right match. Use its `use` spelling for the target language and preserve its `keep_forms`. Never invent a term or abbreviation.

   `termline_lookup({"text":"cluster management components","lang":"en"})`

2. If nothing fits, propose the term with its definition and your identifier. For `existing`, use the returned preferred spelling. For `pending`, mark the candidate as pending with its proposal ID and leave approval to a person.

   `termline_propose({"text":"snapshot window","definition":"Interval during which a snapshot may start","lang":"en","proposed_by":"docs-agent"})`

3. Before renaming, run the plan for the change ID from the project's changes table. Edit `rename` mentions, follow every `keep` decision, leave `unrelated` mentions alone, and flag `review` mentions for a person.

   `termline_plan({"change_id":"master=control plane","lang":"ko"})`

4. To explain a decision, pass the mention ID from the plan to the evidence tool. Follow the edges to the rule and source before editing the passage.

   `termline_why({"mention_id":"m-6d2369ba901337a3118c"})`

5. Run check on the full text of every draft before finishing. Fix the reported spans using the suggested terms and rules, then check the revised text again.

   `termline_check({"text":"The control plane manages the cluster.","lang":"en","path":"docs/overview.md"})`
