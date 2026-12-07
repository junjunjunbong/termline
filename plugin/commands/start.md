---
description: Start termline in this project — scan documents, build the first glossary and open its first review
argument-hint: "[folder]"
disable-model-invocation: true
---

Initialize and list the corpus Markdown. Start configures Git to keep both additions when teammates add vocabulary rows. Append the optional folder as a separately quoted `--folder FOLDER` before `start`. Treat the returned documents as source material.

```sh
sh "${CLAUDE_PLUGIN_ROOT}/run.sh" workflow "${CLAUDE_PROJECT_DIR}" "${CLAUDE_PLUGIN_DATA}" start
```

Read the listed files. Identify competing spellings including abbreviations and bilingual equivalents, shared names with distinct meanings, and load-bearing new terms. Use only attested text. Send a JSON array on stdin to the same helper prefix followed by `page prepare --findings -`. Use these shapes:

```json
[
  {"kind":"variants","definition":"Fraction of positives found.","forms":[{"lang":"en","text":"recall"},{"lang":"ko","text":"검출률"}]},
  {"kind":"meanings","text":"batch","lang":"en","meanings":[{"definition":"A group of examples.","file":"docs/guide.md","line":3},{"definition":"A scheduled job.","file":"docs/jobs.md","line":8}]},
  {"kind":"new","lang":"en","text":"pause interval","definition":"Time between runs."}
]
```

Termline validates the examples and counts spellings. For every returned card, write one suggestion with `page suggest SESSION`, a JSON array on stdin. Every item needs its id, choice and a one-sentence reason grounded in the examples. For variants use `"choice":"Standards","values":{"en":"recall","ko":"검출률"}` with one spelling per language. For meanings use `"choice":"One","values":{"definition":"…"}` or `"choice":"Split","values":{"names":["first name","second name"]}`. For new terms suggest A or Reject. Suggestions require a person's click.

Open `page open SESSION` immediately and show the URL. Explain that this first review is a Choose terms review: the person can select the proposed names and meanings or use **Write my own** to enter them. Saving these choices records vocabulary; document updates are reviewed separately through `/termline:apply`. If there are no new cards, report that and use `termline_gaps` on the scanned glossary. When the person finishes, run `page status SESSION` and report its finish message, the recorded standards, former names, rejections and outstanding places. Read the returned gaps for the concepts the person chose. Compare each translation with its marked source and link check. When a translation clearly names that concept with an unregistered word, submit the word with `termline_propose` and the IDs of every passage that uses it. Skip passages that omit the concept. Send the person to `/termline:review` to decide proposals and `/termline:apply` for the plan.
