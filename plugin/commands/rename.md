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

Read the returned gaps and compare each translation with its marked source and link check. When a translation clearly names this concept with an unregistered word, submit it with `termline_propose`, the concept ID, an old-spelling or allowed-variant kind, and every supporting passage ID. Skip passages that omit the concept. These new proposals stay pending for `/termline:review`; continue reviewing the recorded rename now.

Then review the affected passages with the change ID from the output:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review prepare --change CHANGE
```

Use the returned document SESSION for the rest of this review. If continuation returns `ready: false`, report its message and any remaining gap notice, then finish. Otherwise the session contains the affected passages, their evidence and any automatic replacements. If no items need a decision, run `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review status SESSION`; when its `changes` is also empty, report that there is nothing to apply, include any remaining gap notice, and finish.

Inspect each uncertain item's current sentence, proposed wording, reason, graph evidence and aligned source. Send one suggestion per item to `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review suggest SESSION` as a JSON array on stdin of id, choice and a one-sentence reason. Usually A keeps and B changes. For a split, A and B select the displayed names in order and Keep preserves the original. If a replacement is missing, suggest keeping or let the person write one.

Run `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review open SESSION` and show the URL even when every change is automatic, so the person can inspect the evidence and keep exceptions. They can keep a passage, select a replacement or use **Write my own**. A numbered chat answer can instead be recorded with `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review decide SESSION --line LINE`, such as `1 keep, 2 change to a custom term`. Reuse the session's reviewer; ask for a name only if the session needs one.

After the person finishes the document review, run `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review status SESSION`. Show the before and after spans grouped by file, followed by the kept passages. Undecided passages wait for another review. If `changes` is empty, report that there is nothing to apply and finish.

Ask for explicit confirmation in chat before writing the previewed changes. Only on yes run `sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" review apply SESSION --token TOKEN` with the token from that exact preview. Show the returned file diff summary and any remaining gap count. A stale preview needs a fresh review and confirmation. Selecting glossary standards or finishing a review page does not approve document writes.
