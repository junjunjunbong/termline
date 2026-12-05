# Evaluation protocol (pre-registered)

Registered on 2026-12-05, after the method was committed (`d305212`) and before any scored run. Answer-key files and their hashes are in [EVAL_FREEZE.md](../docs/EVAL_FREEZE.md). Each scored run happens once; its raw outputs are committed with the code revision that produced them. Any later method change is reported as a separate post-hoc result next to the registered one.

termline is the product. These tests check it against decisions other people made.

## Test 1. Rename recall across translations

- **Key.** Korean: `data/checks/B/ko_fix_commits.csv`, scored rows of the `master` family (76 rows in 26 files per check B). Other languages: `data/checks/D/local_fixes.csv.gz`, rows with `use=published` (126 rows, 10 languages per check D). The 9 Korean `whitelist` rows are reported as not attempted: termline has no registered change for that family, and all 9 are paraphrases.
- **Input.** For each `eval_rev`, build the Kubernetes pack at that revision with the change `master=control plane`. Vocabulary per language comes from that language team's own glossary entries (`data/checks/D/guide_entries.csv`, the Korean guide for Korean) and nothing from the key. Later diffs, after-lines and future commits are never read by the predictor.
- **Prediction and score.** The action of the mention at `(eval_rev, eval_path, eval_line)` for the old term. `rename` is a hit; `review`, `keep`, `unrelated` or no mention is a miss.
- **Report.** Recall overall (micro), per language, and macro-averaged by file; the same with translation links withheld (ablation); the count of rows whose page was moved or deleted before the evaluation revision.

## Test 2. Keep accuracy and rename recall on English contributor edits

- **Key.** `data/checks/D/english_renames.csv.gz` (110 renamed lines with `use=published`) and `data/checks/D/english_retained.csv.gz` (rows with `eligible=1`: 58 positions contributors left unchanged in the same files).
- **Input.** The English tree at the parent of each contributor commit.
- **Score.** Renamed lines: `rename` is a hit. Retained positions: `keep` or `unrelated` is correct, `rename` is damage, `review` is reported separately. Also apply the plan and verify that every retained token keeps its original spelling.
- **Report.** Rename recall, keep accuracy, damage count, file-macro scores.

## Baselines (same inputs, same scorer)

1. Find-and-replace: every whole-word old form is a rename.
2. Find-and-replace that skips URLs and fenced or inline code.
3. Optional, if a model key is available: one long-context model call per document asked to list the occurrences to rename. Model, prompt and cost are recorded.

## Test 3. Agents keep one vocabulary (examples/agents)

- **Setup.** A research-writing task with a registered vocabulary in English and Korean. Several agents each draft a section from the same notes. Three conditions: no vocabulary; the vocabulary pasted into the prompt; termline tools (lookup, propose, check) through one shared server.
- **Model.** One Anthropic model fixed before the run and recorded with its settings; same prompts and seeds across conditions; transcripts committed for key-free replay.
- **Score (by `termline check`, rules fixed before the run).** Per concept, the number of distinct names across agents; uses of deprecated or forbidden terms; unregistered coined terms; undefined abbreviations; proposals filed and their outcome.
- **Caveat stated with the result.** The task and vocabulary are ours, so this shows behavior under controlled conditions, not an effect size on real projects.

## Test 4. Term adherence on an external benchmark (optional)

WMT 2025 terminology, English to Russian, the 200 seeded rows in `data/checks/C/selection.json`, official scorer, with and without the termline lookup tool. Run only if time allows; the data stays uncommitted under its CC BY-NC 4.0 license.

## Amendment 1 (2026-12-05, before any scored run)

Written before any answer-key file was opened or scored.

1. **Method.** The scored run uses the code at the commit that adds this amendment; `eval/results/run.json` records it. That code resolves translation evidence in Cypher after the scan, and `termline plan --without translation-links` is the ablation named in Test 1.
2. **Vocabulary.** For every language, the registered vocabulary is the team's own glossary entries (`data/checks/D/guide_entries.csv`; the Korean guide for Korean) plus the change's own from-term `master`, which defines the change rather than coming from any team. Spanish has no team entry for the successor; its rows stay in the denominator. Files: `eval/k8s_history/vocab/`.
3. **Sensitivity analysis.** The same run also scores a broader vocabulary (`eval/k8s_history/vocab_observed/`) that adds spellings recorded in `data/checks/D/form_evidence.csv`. Some were found in contributor history, which overlaps the key source, so this result is reported after the registered one and is never the headline.

## Amendment 2 (2026-12-05, after a stopped attempt, before any score)

The first scored attempt at `b56f5c7` stopped in the Test 2 spelling check before any score was computed ([record](attempts/1-aborted/NOTE.md)). Seven retained positions are *master* right after an underscore, inside identifiers; the answer key counts them as tokens, but the scorer's spelling tracker treated the underscore as part of a word and found no token there. The diagnosis compared only coordinates and spellings, never actions or scores. The tracker now uses the key's token boundary (ASCII letters and digits). Methods, predictions, baselines and vocabularies are unchanged. The reported run uses the commit that adds this amendment.
