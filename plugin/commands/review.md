---
description: Choose terms — compare proposals, enter your own wording and save decisions
disable-model-invocation: true
---

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" page prepare
```

Read every pending card. Compare an agent proposal with its nearest concept, definition and preferred names. Suggest A to add, B to merge when a nearest concept exists, or Reject. For a spelling, compare every cited passage with its source and link check. Suggest A to approve the wording or Reject. The person can edit the text before approving. For a start new-term card use A or Reject. For variants use Standards and a values object mapping every language to its recommended spelling. For meanings use One with values.definition or Split with values.names (two distinct names in displayed order). Give one sentence of evidence per suggestion.

Use the same helper prefix through `page` for the remaining steps. With an empty queue, tell the person. Otherwise run `suggest SESSION` with a JSON array on stdin, each entry containing id, choice, reason, and values for grouped findings. Run `open SESSION` at once and give the person the URL. On return, run `status SESSION` and report its finish message and their saved decisions. In chat use `decide SESSION --line LINE` for the person's numbered answer, for example `1 approve, 2 merge into photo-recall, 3 reject`. Only an explicit human decision saves a choice. Leave documents alone.

If a chat decision needs a reviewer name, ask the person once and pass their answer with `--decided-by PERSON`. The session remembers it.

On the Choose terms page, explain that the person can select a suggestion or use **Write my own** to enter wording and definitions. Spelling cards offer **Edit text**. **Edit decision** reopens a saved choice. **Decide later** leaves the card available on the next review. Saving a vocabulary decision leaves documents unchanged; use `/termline:apply` to review and approve document updates separately.
