---
description: Compare proposed terms with existing concepts and save human decisions
disable-model-invocation: true
---

Prepare the queue in the open project:

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" page prepare
```

Read the returned cards. Compare each proposed definition with the nearest concept and its preferred spellings. For each ID suggest A (new concept), B (another name of the displayed concept), or Reject. Give one concrete sentence explaining why. Use B only if the card has a nearest concept. When there are no cards, report an empty queue.

Use the same helper prefix through `page` for each remaining step:

1. Write the suggestions file with `suggest SESSION`, passing a JSON array on stdin, one object per item: `{"id":"ITEM","choice":"A","reason":"The proposed definition describes a distinct process."}`. Keep the actual session and item IDs. This step only writes suggestions.
2. Run `open SESSION`. Show the returned local URL, say each click saves to the vocabulary, and hand control to the person. No waiting process is needed in the chat.
3. When the person returns, run `status SESSION` and show their saved decisions. For a browser-free review, show the numbered cards, unchanged wording, nearest concepts and scores. Run `decide SESSION --line LINE` with their exact reply as one quoted argument, for example `1 approve, 2 merge into photo-recall, 3 reject`. A person can also edit a proposal with `4 edit {"text":"...","definition":"...","concept":null}` (null adds a concept, an ID joins one). Never infer approval from a suggestion.
