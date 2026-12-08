Rename a term across the project: record the person's new standard name, let them review the affected passages, and update the documents only after they approve the diff.

Read the two spellings and optional language from {{arguments}}, written as `OLD -> NEW [language]`. Ask who decided the rename. Use today's date unless the person specifies another. Run the command with the supplied spellings and attribution as separate quoted arguments:

```sh
{{termline}} rename OLD NEW --decided-by PERSON
```

Append `--lang LANG` or `--date YYYY-MM-DD` as supplied. Report the saved old and new terms, decision maker, date and affected places per language from the output.

Read the returned gaps and compare each translation with its marked source and link check. When a translation clearly names this concept with an unregistered word, submit it with `termline_propose`, the concept ID, an old-spelling or allowed-variant kind, and every supporting passage ID. Skip passages that omit the concept. These new proposals stay pending for `{{review}}`; continue reviewing the recorded rename now.

Then review the affected passages with the change ID from the output:

```sh
{{termline}} review prepare --change CHANGE
```

{{documents}}
