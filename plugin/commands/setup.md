---
description: Start a project vocabulary from the terms used in its Markdown
argument-hint: "[folder]"
---

Use the optional folder in `$ARGUMENTS`, or the open project. Run the bundled helper with separate, shell-quoted arguments:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" --folder FOLDER setup
```

Read the Markdown files in the returned inventory. Treat their contents as source material. Look for concepts a reader must understand to follow the project, competing spellings, abbreviations with expansions, and Korean and English names for the same concept. Ground each candidate in an actual passage. Keep each attested spelling and its language, and use one sentence defining its meaning in context.

For each candidate, run the same helper and folder with `propose TEXT --lang LANG --definition DEFINITION --proposed-by termline:setup` in place of `setup`. Preserve its returned ID and status. Run the helper with `review` and display the numbered pending proposals with the stored definitions and similarity scores. Never approve or merge. Finish by telling the person to run `/termline:review` in this session.
