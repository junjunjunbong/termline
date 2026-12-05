---
description: Review a multilingual rename side by side, then confirm document edits
argument-hint: "<old> -> <new> [language]"
disable-model-invocation: true
---

Read the spellings and optional language from `$ARGUMENTS`. Get the human decision maker's name from the person or their explicit attribution. Use today's date unless given another. Quote each argument separately.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" rename OLD NEW --decided-by PERSON
```

Append `--lang LANG` and `--date YYYY-MM-DD` if supplied. Show the recorded decision, counts for each language and examples of what the rules keep. For the remaining steps use the same helper prefix through the plugin data argument, followed by:

1. `page prepare --change CHANGE`. For **every** review item, read its `why` evidence, including the matched rule, source, current passage and any English alignment. Compare the actual highlighted sentence and replacement. Suggest A to keep or B to change, with one sentence citing the evidence for that item. If it has no replacement, suggest A and explain what a person must supply.
2. `page suggest SESSION`. Supply a JSON array on stdin to write the suggestions file: one `{"id":"ITEM","choice":"B","reason":"One sentence based on this item's evidence."}` per ID (an empty array for an empty review).
3. `page open SESSION`. Give the person the returned local URL. Each click saves a decision. The documents are edited only after confirmation back in chat. For the browser-free path, show numbered cards and run `page decide SESSION --line LINE` with the person's reply, for example `1 keep, 2 change, 4 change to review batch`.
4. When the person finishes, run `page status SESSION`. If items remain, show them. Otherwise show the exact before and after spans grouped by file and list the kept passages. Ask whether to apply this preview. Wait for an explicit yes.
5. Only on yes run `page apply SESSION --token TOKEN` with the preview token. Show each file's diff summary. On a stale file or changed plan, refresh the review and obtain confirmation on the new preview.
