---
description: Check a draft or changed corpus Markdown and review exact fixes
argument-hint: "[file]"
---

Use the optional file in `$ARGUMENTS`. With no file, check the staged, unstaged and untracked Markdown files in the configured corpus. Run:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" check
```

Append the file as one quoted argument if supplied. For a file with no configured language, establish its language and pass `--lang LANG`. When using the team's HTTP writer, pass its configured `--url URL`.

Show each finding's file, line, kind, surface text, suggested term, rule and message verbatim. Say when there are no findings. If there are suggestions, ask the person whether to apply them and wait. Only on yes, repeat the identical command with `--fix FIX_TOKEN` from the displayed report. Show the new check output, including findings with no registered replacement. If the token is stale, show a fresh check and ask again.
