---
description: Find the agreed wording, translations and spellings to preserve
argument-hint: "<word or phrase> [language]"
---

Read the phrase and optional language from `$ARGUMENTS`. Pass the entire phrase as one quoted argument. Run:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" lookup PHRASE
```

Append `--lang LANG` when supplied. For the team's HTTP writer add its configured `--url URL`. For every returned match, show the concept, definition, preferred term in each language, allowed, deprecated and forbidden forms, and the spellings in `keep_forms`. Copy these values verbatim. Keep a scored suggestion distinguishable from an exact registered spelling using its returned query status.

If the matches array is empty, say “No matching concept.” Offer to file a proposal. If the person agrees, obtain the language, a one-sentence definition and proposer, then use the same helper with `propose TEXT --definition DEFINITION --lang LANG --proposed-by AUTHOR`. Show the actual result.
