---
description: Record a new standard spelling in the vocabulary
argument-hint: "<old> -> <new> [language]"
disable-model-invocation: true
---

Read the two spellings and optional language from `$ARGUMENTS`. Ask who decided the rename. Use today's date unless the person specifies another. Run the command with the supplied spellings and attribution as separate quoted arguments:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" rename OLD NEW --decided-by PERSON
```

Append `--lang LANG` or `--date YYYY-MM-DD` as supplied. Report the saved old and new terms, decision maker, date and affected places per language from the output. Finish with “Run `/termline:apply`.” This command ends here. Leave the documents alone.
