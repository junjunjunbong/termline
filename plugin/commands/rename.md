---
description: "Rename a term across the project and update the documents after you approve the diff."
argument-hint: "<old> -> <new> [language]"
disable-model-invocation: true
---

Rename a term across the project: record the person's new standard name, let them review the affected passages, and update the documents only after they approve the diff.

Read the two spellings and optional language from `$ARGUMENTS`, written as `OLD -> NEW [language]`. Ask who decided the rename. Use today's date unless the person specifies another. Run the command with the supplied spellings and attribution as separate quoted arguments:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" rename OLD NEW --decided-by PERSON
```

Append `--lang LANG` or `--date YYYY-MM-DD` as supplied. Report the saved old and new terms, decision maker, date and affected places per language from the output.

Read the returned gaps and compare each translation with its marked source and link check. When a translation clearly names this concept with an unregistered word, submit the word with `termline_propose` and the IDs of every passage that uses it. Skip passages that omit the concept. Use `termline_gaps` with the change and language for more passages. Leave approval to the person: `/termline:review` settles those proposals and updates their passages later.

Then review the affected passages with the change ID from the output:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review prepare --change CHANGE
```

Inspect every uncertain item's current sentence, proposed wording, reason, graph evidence and aligned source. Write a JSON array on stdin to `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review suggest SESSION` with id, choice and one sentence explaining the evidence in plain English. Usually A keeps, B changes. If a replacement is missing, suggest keeping or let the person write one.

Run `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review open SESSION` and show the URL even when every change is automatic, so the person can inspect the evidence and keep exceptions. Explain that they can keep a passage, use the new name or enter replacement wording with **Write my own**. A person may also give numbered choices to `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review decide SESSION --line LINE`, such as `1 keep, 2 change to a custom term`.

After Finish, run `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review status SESSION`. Report its finish message and show the before and after spans grouped by file, followed by the kept passages. Undecided passages wait for the next review. Ask for explicit confirmation in chat before writing the previewed changes. Only on yes run `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review apply SESSION --token TOKEN` with the token from that exact preview. Show the returned file diff summary and any remaining gap count. A stale preview needs a fresh review and confirmation. Never approve, reject or apply anything yourself.
