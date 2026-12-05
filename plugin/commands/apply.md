---
description: Preview all recorded decisions and update the chosen documents after confirmation
argument-hint: "[file or folder]"
disable-model-invocation: true
---

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" page prepare --all
```

Append `--path PATH` as one quoted project-relative argument if supplied. If the helper says “Nothing to apply.”, repeat that line and finish.

Use the same helper prefix through `page` for each step. Inspect every uncertain item's current sentence, proposed wording, rule, graph evidence and aligned source. Write a JSON array on stdin to `suggest SESSION` with id, choice and one sentence of evidence per item. Usually A keeps, B changes. For a split, A and B select the displayed names in order and Keep preserves the original. If a replacement is missing, suggest keeping or let the person write one. Run `open SESSION` and show the URL if any cards need decisions. A person may also give numbered choices to `decide SESSION --line LINE` such as `1 keep, 2 change to a custom term`.

After Finish, or immediately when every case was clear, run `status SESSION`. If any decisions remain, show them. Otherwise show all before and after spans grouped by file, followed by the kept passages. Ask for explicit confirmation in chat. Only on yes run `apply SESSION --token TOKEN` with the token from that exact preview. Show the returned file diff summary. A stale preview needs a fresh review and confirmation.
