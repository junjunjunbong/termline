---
description: Update documents — review term changes and confirm the diff before applying
argument-hint: "[file or folder]"
disable-model-invocation: true
---

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" page prepare --all
```

This is the Update documents review. Vocabulary approval alone does not authorize a batch document edit. Explain that the person can keep a passage, use a suggested replacement or enter replacement wording with **Write my own**, then inspect the diff before applying it.

Append `--path PATH` as one quoted project-relative argument if supplied. If the helper says “Nothing to apply.”, report it along with any remaining gap count and the link to `/termline:review`, then finish.

Use the same helper prefix through `page` for each step. Inspect every uncertain item's current sentence, proposed wording, reason, graph evidence and aligned source. Write a JSON array on stdin to `suggest SESSION` with id, choice and one sentence explaining the evidence in plain English. Usually A keeps, B changes. For a split, A and B select the displayed names in order and Keep preserves the original. If a replacement is missing, suggest keeping or let the person write one. A person may also give numbered choices to `decide SESSION --line LINE` such as `1 keep, 2 change to a custom term`.

Run `open SESSION` and show the URL even when all renames are automatic so the person can inspect their evidence and keep exceptions. After Finish, run `status SESSION`. Report its finish message and show the before and after spans grouped by file, followed by the kept passages. Leave undecided passages for the next apply. Ask for explicit confirmation in chat before writing the previewed changes. Only on yes run `apply SESSION --token TOKEN` with the token from that exact preview. Show the returned file diff summary and any remaining gap count. Point to `/termline:review` for spelling proposals. A stale preview needs a fresh review and confirmation.
