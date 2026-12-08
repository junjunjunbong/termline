Use the returned glossary SESSION throughout this stage. If it has no items, continue to the documents without opening an empty glossary page.

For every card, write one suggestion with `{{termline}} review suggest SESSION`: a JSON array on stdin of id, choice and a one-sentence reason grounded in the examples. For a proposal, compare the nearest concept, definition and preferred names: A adds, B merges when a nearest concept exists, and Reject declines. For a spelling card, compare every cited passage with its source and link check, then suggest A or Reject. For a new-term card use A or Reject. For variants use `"choice":"Standards","values":{"en":"recall","ko":"검출률"}` with one spelling per displayed language. For meanings use `"choice":"One","values":{"definition":"…"}` or `"choice":"Split","values":{"names":["first name","second name"]}`. Suggestions require the person's choice.

Run `{{termline}} review open SESSION` and show the URL. Explain that the person can select a suggestion, use **Write my own** for wording and definitions, use **Edit text** for a spelling, or **Decide later** to leave a card for another review. Saving records the glossary; document edits come next in this command.

The person may decide in chat instead: run `{{termline}} review decide SESSION --line LINE` with their numbered answer, for example `1 approve, 2 merge into photo-recall, 3 reject`. If a decision needs a reviewer name, ask once and add `--decided-by PERSON`; the session remembers it. Record only decisions the person makes.

When the person finishes this stage, run `{{termline}} review status SESSION` and report the saved standards and decisions. Carry on with the same SESSION; do not ask the person to invoke another command. Cards left for later stay pending.
