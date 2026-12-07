---
description: Choose terms — record a new standard name in the vocabulary
argument-hint: "<old> -> <new> [language]"
disable-model-invocation: true
---

This is part of Choose terms: record the person's new standard before reviewing its effect on documents. Read the two spellings and optional language from `$ARGUMENTS`. Ask who decided the rename. Use today's date unless the person specifies another. Run the command with the supplied spellings and attribution as separate quoted arguments:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" rename OLD NEW --decided-by PERSON
```

Append `--lang LANG` or `--date YYYY-MM-DD` as supplied. Report the saved old and new terms, decision maker, date and affected places per language from the output. Read the returned gaps and compare each translation with its marked source and link check. When a translation clearly names this concept with an unregistered word, submit the word with `termline_propose` and the IDs of every passage that uses it. Skip passages that omit the concept. Use `termline_gaps` with the change and language for more passages. Leave approval to the person. Point them to `/termline:review` for proposals and `/termline:apply` for the plan.
