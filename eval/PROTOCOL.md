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

## Amendment 3 (2026-12-05, registered before any model-alone call)

The optional model-alone baseline in Tests 1 and 2 uses OpenAI `gpt-6.2-sol` with reasoning effort `xhigh`. This amendment and the method revision were committed before the first call on a scored document. The experiment runs once. Its result goes alongside the original registered methods. Public Kubernetes history may have appeared in the model's training data.

**Input.** Make one prompt for each distinct, present (revision, path) with a scored translation, English rename or eligible retained position. Read translations at their evaluation revisions and English targets at the parents of contributor edits. Deduplicate across scored rows. A missing target stays missing in the registered denominator. Include the complete target with one-based line numbers, that language's term entries from the registered vocabulary, the naming decision and, for a translation, the corresponding English page at the same revision when present. Only document selection depends on the frozen labels. No marked positions, contributor diffs or later document text enter the prompt.

**Call.** The UTF-8 instruction template is [prompt.md](alone/prompt.md), SHA-256 `d2445c569421a2807809568bd5636c94123461c0c74d8edcc69e0f158e28ed9b`. The manifest records each complete prompt's byte length and SHA-256. Make one Codex CLI invocation (`codex-cli 0.174.0`) per document in a fresh empty directory, with read-only sandboxing, no saved session, JSON events, the fixed model and effort, prompt on standard input and the last message saved verbatim. The model answers from the prompt alone: web search, the shell, code mode, plugins, apps, MCP servers, subagents, browser and image tools and memories are switched off ([calls.py](alone/calls.py)). The answer must match [answer_schema.json](alone/answer_schema.json), SHA-256 `b2f6bb1643c9e64b136a97da038206869512b7c9111673fda7ef3e30a9b8e44c`. The CLI still loads the operator's general working instructions from its home folder; they contain nothing about Kubernetes or this task. Before registration, the command was checked on the three synthetic fixture documents only; no scored document was sent. Archive calls, times, CLI version, token counts and available billing information. Disclose any tool activity or incomplete event logs. A resumed run uses the same archive and issues only previously unstarted calls. Never repair or retry an answer after inspecting it.

**Mapping.** Find old terms with the registered whole-word baseline matcher for the target language. Align each old line to its full replacement with Python's case-sensitive character-level `SequenceMatcher`, original first and `autojunk=False`. An occurrence entirely inside a contiguous matching block is keep. An occurrence whose characters do not survive together is rename. On an uncertain line without an explicit rewrite, every matched occurrence is review. An explicit rewrite takes precedence. Unmentioned lines retain their text. Count genuinely changed lines with no matched old term separately. For the applied-spelling check, track every original English spelling with the registered spelling boundary, including those after underscores. It passes only if the aligned characters still form the same complete token in the actual replacement line.

**Failure and scoring.** Invalid JSON, a malformed answer or any nonexistent line number invalidates the entire answer. Repeated rewrite entries or multiline replacements also fail. Apply no edits or reviews for a failed answer and report the document and reason. A dispatched call that fails or loses its answer receives the same treatment. A document still waiting for its first call makes the run incomplete. Use the original scorer's line recall, file averaging, retained-position judgments and applied-spelling checks. Report review counts on each scored cohort. For a rename row with both actions, count the rename hit first. Record edits beyond the rename, failed answers and cost alongside the result.

## Amendment 4 (2026-12-05, post hoc)

After seeing the model-alone results, we defined two combinations. The first takes the model's edits except at frozen keep positions. The second takes termline's decisions and uses the model's action at each review position. Both use the registered scoring measures. We also list the spans the model changed on lines with no registered old term. The combinations and spelling list were defined post hoc and were not registered. They reuse the archived answers and make no new model calls.

## Amendment 5 (2026-12-06, exploratory, post hoc)

**Question.** Would today's spelling finder have shown a person the translations that termline missed? Use the archived full termline predictions and the Test 1 labels. As in [the breakdown](posthoc/breakdown.py), give rename priority over review, then count keep or unrelated, and finally no mention. The primary group is the 34 lines with no mention. Measure the 98 review lines separately because they already went to a person. Keep every row in its original denominator.

**Search.** For each evaluation revision represented in either group, use the registered predictor's `project_inputs`, `corpus_paths` and `snapshot` to build a fresh store with exactly the documents and same-revision English counterparts the predictor requested at that revision. Use `eval/k8s_history/vocab/` and the change `master=control plane`. Run today's `termline.gaps` once for that change in each language represented in either group at that revision, without a passage limit. The finder receives the store, change and language only. The key selects the search scope. No key text, later diff, future commit or observed spelling enters the search. Record the code revision, store build time and search time.

**Passage matches.** Use the evaluation revision, the decoded document path and the passage's one-based starting line. The last line is the start plus the number of lines in the returned passage text (Python `splitlines()`) minus one. Both ends are inclusive. A row is recovered once if any returned passage in the same revision and document contains its line. One passage can recover several rows. Count each returned translated passage once per revision and passage ID. Check it against all 202 scored Test 1 translations, including original rename and keep rows, before calling it a lead outside the key. The unattempted whitelist family is outside this comparison.

**Leads outside the key.** List the revision, path, line range, full translation and source passage for every such lead. Classify the translated text mechanically, including text in code and links. First look for a term of the change's concept in that language in `eval/k8s_history/vocab_observed/terms.csv` whose normalized spelling is absent for that concept and language from `eval/k8s_history/vocab/terms.csv`. If found, count the passage as a known missing local spelling. Otherwise look for any term of the same concept in either table, including English and other language forms. If found, count it as another concept term. Otherwise count it as neither. Use the finder's case-insensitive spelling matcher with its language boundaries, compound handling and English plurals. These are passage counts. An unmatched lead can still be worth reviewing.

Report lead counts for each group's revision-and-language searches and for both groups combined. If the two groups request the same search, both see its leads and the combined count includes each passage once.

**Decisions.** After the search, use the recovered row's own frozen before-line (`before_line` for Korean, `x` for the other languages) as a stand-in for a person reading the flagged passage. Extract the old spellings with the old-form expressions used to build the key (`마스터` or ASCII whole-word `master` for Korean, the check D old-form matcher elsewhere). Keep the actual matched wording, including inflections, if the finder's spelling matcher finds that exact wording on the matched passage line. Skip terms already in the registered vocabulary for that language. Group matches by language and the product's spelling normalization (apply NFKC, then casefold, then collapse whitespace). Use the first attested wording in key order for display. Each distinct pair represents one simulated `termline propose … --kind old-spelling` approval. List the rows each decision covers. Count a row with several qualifying spellings under each and explicitly list recovered rows with none. Report the same accounting for the review group.

**After approval.** Add exactly the decisions from recovered no-mention rows as deprecated terms of the master concept to an output copy of the registered vocabulary. Review-only decisions are context. Preserve the registered treatment of a shared English spelling when compiling the copy and record the simulated spelling approvals so a language without a standard, such as Spanish, can still route a local spelling to review. Do not supply a missing successor. Run the registered predictor once across its full input manifest with this copy and the current product, then use the registered scorer. Show the new action counts for the original groups, including any keep or unrelated verdict, and Test 1 micro recall alongside the registered 69/202. The earlier sensitivity analysis used the entire observed vocabulary and scored 75/202 ([scores](results/scores.md)). Here each addition must come from a spelling on a recovered primary row.

**English check and interpretation.** Compare the registered and post-approval Test 2 predictions for the same English contributor-parent documents. Compare complete mentions, applied patches and spelling records for each scored method as UTF-8 JSON with sorted object keys and preserved list order. Include document presence. Report byte equality and explain differences by document and field if they arise. This comparison uses today's product, including changes since registration. Recovery measures whether the person sees a passage. Approval and automatic rename recall are separate outcomes. Publish all results separately under `eval/posthoc/`.

## Amendment 6 (2026-12-08, registered before any scored external run)

Test 4 now runs on three subscription coding CLIs. It covers every WMT25 Track 1 pair and the WMT21 English–Korean terminology test. WMT25 Track 2 gets its own amendment, committed before its first scored call. Calls on the 40 English–Russian rows outside the registered 200 (`smoke.json`, seed 20261207) only tested the harness. They are reported as harness tests, not as results.

**Data.** The primary set is the 200 registered English–Russian rows. The secondary sets are all 500 rows of each of English–German, English–Spanish and English–Russian, each reported on its own. The English–Russian run translates all 500 rows once; the primary measure is computed on the registered 200 rows of that run. [`prepare.py`](external/wmt25_track1/prepare.py) builds the inputs from the pinned files. The glossary for a pair is the union of every row's `proper` terms in that pair's file, grouped by English term. The most frequent target form is preferred and the others are allowed. The data and outputs stay uncommitted under CC BY-NC 4.0.

**WMT21 English–Korean.** [`prepare_runs.py`](external/wmt21_enko/prepare_runs.py) selects the 695 test segments with at least one annotated term. These hold all 1,040 term occurrences that the exact-match metric counts. Its glossary is the whole TICO-19 glossary of 589 English terms. The first Korean alternative is preferred and the others are allowed. The primary measure is exact-match accuracy from the validated wrapper [`score.py`](external/wmt21_enko/score.py), which tokenizes with Moses and stops if the Korean lemmatizer fails. chrF2++ and BLEU on the same rows are secondary. The harness tests use 40 annotated dev segments (seed 20261207). A correct term with an attached Korean particle counts as a miss, so absolute scores run low in every condition.

**Conditions.** [`cli_translate.py`](external/cli_translate.py) fixes the prompts. Within a model, every condition uses the same effort, base prompt and batches; only access to terminology differs.
- **none:** no glossary.
- **glossary:** the whole glossary for the pair in the prompt.
- **oracle:** each row's own reference terms in the prompt (`proper` in WMT25, the annotated terms in WMT21). This is the official WMT mode and serves as the upper bound.
- **termline:** no glossary in the prompt. termline's `termline_context` and `termline_lookup` tools run over a store built from the same glossary.

**Models.** Each model is run with medium effort:
- Codex CLI 0.174.0 with `gpt-6.2-sol`, through the existing local routing;
- Claude Code 2.1.337 with `claude-opus-5-5`;
- the native Grok Build 1.0.92 with `grok-4.7` on grok.com usage.

Each CLI runs without the user's instructions, memory, web search or other MCP servers where the CLI allows it. `ISOLATION` in the runner records the limits, and each run's `manifest.json` records them too:
- Codex may still load the user's global AGENTS.md.
- Grok's X search is removed (`--disallowed-tools x_search`), and its other MCP servers are denied by rule.

**Batches.** Each call carries 20 rows, in file order. A call whose output cannot be parsed is retried up to twice. A row still missing counts as an empty translation.

**Measures.** [`score.py`](external/wmt25_track1/score.py) runs the pinned official code.
- **Primary:** the term success rate over each run's rows, from the official matching loop.
- **Secondary:** chrF2++ and BLEU from the official helpers.
- **Cost:** calls, tool calls, input, cached and output tokens, and wall-clock seconds.

**Comparisons.** The registered comparisons are termline against none and termline against glossary, for each model. Each difference is paired by row, with a 95% interval from 10,000 bootstrap resamples of rows (seed 20261208).

**Runs.** Each model and condition runs once. Every scored run is reported, including failures. Prompts do not change after a scored output has been seen. If a harness failure stops a run, the whole condition is rerun and both attempts are reported.

**Caveats.** WMT25 was released in 2025, so the models may have seen it in training. Codex keeps its own base instructions, while Claude and Grok use the runner's system prompt. Comparisons are therefore made within a model, not across models.

## Amendment 7 (2026-12-08, registered before any scored Track 2 run)

WMT25 Track 2 uses the models, conditions, prompts, runs and comparisons of Amendment 6. The differences are listed here. Two chapters outside the pilot (`full_data_2015.jsonl#1` and `full_data_2016.jsonl#1`) only tested the harness.

**Data.** The data is 111 chapters in 10 reports: odd years English to Traditional Chinese, even years the reverse. [`prepare_runs.py`](external/wmt25_track2/prepare_runs.py) builds the inputs from the hash-checked export.
- **Calls:** each call translates one chapter.
- **glossary:** the report's whole glossary, as the official task supplies it.
- **oracle:** the entries whose source term occurs in the chapter.
- **termline:** a store built from the report's glossary.

**Stages.** The registered pilot comes first: five chapters per direction ([`pilot.json`](external/wmt25_track2/pilot.json)). If every pilot chapter in every condition returns a parsed translation, the remaining chapters run with the same settings, and the full result includes the pilot chapters. Otherwise the failure is reported and fixed in a new amendment before the full run.

**Measures.** [`score_runs.py`](external/wmt25_track2/score_runs.py) scores each direction over all chapters of each condition with the validated wrapper.
- **Primary:** the official term success rate.
- **Secondary:** chrF2++, BLEU and the wrapper's count of each match once.
- **Pairing:** bootstrap differences pair chapters.

**Caveats.** The term metric matches substrings without word boundaries and only checks presence. Appending glossary targets would therefore score 100%, so chrF2++ must be read alongside it. termline matches whole terms and prefers the longest match, so it does not surface every nested key the scorer counts. `termline_context` returns at most 32 terms per call, and the prompt asks for one call per paragraph.

## Amendment 8 (2026-12-08, exploratory, registered after the Amendment 6 and 7 results and before any call it covers)

The Amendment 6 and 7 results showed three weaknesses: termline missed terms written in the plural, its tool results were large, and agents sometimes sent only part of a chapter. termline was changed after those results were seen, so this amendment is exploratory. It is reported apart from Amendments 6 and 7, whose results stand as registered.

**Changes to termline.** These were committed with this amendment, before any call below.
- **Plurals.** When termline finds terms for an agent, it also accepts the regular English plural of a term's last word and prefers the longest term. Rename and review checks keep exact spellings.
- **Compact detail.** The result has one line per term: the text's spelling, the form to use, allowed and avoided forms, protected spellings and a short definition. It tells the model to inflect forms and keep one choice per term. One call reads up to 200,000 characters and reports how much it read. The MCP tool and the CLI default to it, and hooks inject it.
- **`termline.verify`.** Without a model, it checks whether each translation contains a preferred or allowed target form of every term termline found in its source.

**Offline measures, before any call.** The measure is the share of each row's benchmark terms occurring in the source that appear in termline's result, over all rows:

| Set | Exact spellings | With plurals |
|---|---|---|
| en-de | 79.3% | 96.5% |
| en-es | 85.8% | 95.1% |
| en-ru | 84.9% | 98.4% |
| WMT21 en-ko | 91.3% | 93.8% |
| Track 2 en-zh, glossary keys occurring in a chapter | 83.9% | 84.7% |
| Track 2 zh-en, glossary keys occurring in a chapter | 88.7% | 88.8% |

Most remaining Track 2 keys sit inside a longer listed term. The median en-ru result is 474 characters, against 1,016 for the full detail.

**Models.** Codex `gpt-6.2-sol` and the native Grok Build `grok-4.7` are run as in Amendment 6, with Codex CLI 0.174.0 and Grok 1.0.92. Claude Code is not run, for cost.

**Conditions.** Every condition uses the Amendment 6 base prompt, effort and batches. [`cli_translate.py`](external/cli_translate.py) fixes the prompts.
- **inject:** no tools. Before each call, the runner lists the compact result for each segment (each chapter in Track 2) under that segment, as a hook or preprocessing step would.
- **inject-repair:** `termline.verify` checks the inject translations. Batches with a translation lacking a found term get one repair call. The call sends only those segments, with their translations and missing terms, and asks for those terms and no other change. A revision is kept only if verify finds every term it found before, plus at least one more; otherwise the inject translation stays. Its cost includes the inject calls.
- **termline2:** the termline condition with the changed tools. The prompt asks for one `termline_context` call with the whole batch.

The none, glossary, oracle and termline runs of Amendments 6 and 7 for the same model are reused as baselines.

**Data and stages.** The sets are those of Amendments 6 and 7:
- the 500 rows of each WMT25 Track 1 pair, with the registered 200 en-ru rows scored on their own;
- the 695 WMT21 en-ko rows;
- the 111 Track 2 chapters, pilot first and the rest only if every pilot chapter parses, as in Amendment 7.

The 40 en-ru smoke rows and the two Track 2 harness chapters test the harness first. They are reported as harness tests, not results.

**Comparisons.** Paired bootstrap as in Amendment 6, all exploratory:
- inject − glossary;
- inject − termline;
- inject-repair − inject;
- termline2 − termline;
- inject − none.

Cost is reported as calls, tool calls, input, cached, uncached and output tokens, and seconds. Input multiples are given for both total and uncached tokens.

**Runs.** Each model and condition runs once, and every run is reported. Prompts do not change after a scored output has been seen. A harness failure reruns the whole condition, and both attempts are reported.

**Caveats.**
- The changes were designed after seeing the results on these same data. The plural rule is general English morphology, not fitted to items, but the decision to build it came from these misses.
- The baselines ran earlier on 2026-12-08.
- verify is more lenient than the official scorers. It accepts a target form as a word prefix with up to three changed letters, or as a substring in Chinese, Japanese, Korean and Thai. So it can miss a wrong form, or ask to repair a correct one.

## Amendment 9 (2026-12-09, exploratory, registered after the Amendment 8 results and before any scored call it covers)

After Amendment 8, termline's MCP server was reduced to three tools: `termline_lookup`, `termline_check` and `termline_propose`. `termline_context` was removed. `termline_lookup` with `scope: "text"` now returns the compact detail by default: one line per term, from up to 200,000 characters. The termline runs of Amendments 6 and 7 and the termline2 runs of Amendment 8 used the earlier tools, so the shipped tools have not been measured. Codex and Grok are not rerun, because their runs take longer than the time left before submission. This amendment runs one more model on the shipped tools instead. Its results are exploratory, reported apart, and replace no earlier result.

**Model.** Meta's `muse-ember-1.1` on the Meta Model API, which is free until 2026-12-15. The runner calls the chat completions endpoint itself (`--cli meta` in [`cli_translate.py`](external/cli_translate.py)) at medium reasoning effort. Like Claude Code and Grok, it uses the runner's system prompt, and it has no built-in tools. Rate limits, server errors and dropped connections are retried with backoff and do not count as attempts. The inputs sent are the source segments and the glossary terms of each condition; references are never sent. Meta's pricing page states that content sent in this mode is not used to train its models.

**Conditions.** Every condition uses the Amendment 6 base prompt, batches and parsing. [`cli_translate.py`](external/cli_translate.py) fixes the prompts.
- **none, glossary, oracle:** as in Amendment 6.
- **inject:** as in Amendment 8.
- **termline3:** no glossary in the prompt. The runner starts the shipped MCP server over stdio and offers only `termline_lookup`, with the schema and description the server lists. It runs each tool call through the server, for up to 16 model turns per call. The prompt asks for one `termline_lookup` call with all of the batch's text (Track 2: the chapter) and `scope: "text"`, and for single-term lookups only for a term the model is unsure of.

**Data and stages.** As in Amendment 8:
- the 500 rows of each WMT25 Track 1 pair, with the registered 200 en-ru rows scored on their own;
- the 695 WMT21 en-ko rows;
- the 111 Track 2 chapters, pilot first, and the rest only if every pilot chapter parses in every condition.

Before this amendment was written, the harness was tested on the 40 en-ru smoke rows, the 40 WMT21 dev rows and the two Track 2 harness chapters in all five conditions, plus one 20-row termline3 probe. Every call parsed and no prompt changed afterwards. They are reported as harness tests, not results.

**Comparisons.** Paired bootstrap as in Amendment 6, all exploratory and within this model:
- termline3 − none;
- termline3 − glossary;
- inject − glossary;
- inject − none;
- termline3 − inject.

Cost is reported as in Amendment 8, against the glossary condition. The report also counts text-scope and single-term lookups, and the share of each Track 2 chapter passed to text-scope lookups.

**Runs.** Each condition runs once, and every run is reported. Prompts do not change after a scored output has been seen. A harness failure reruns the whole condition, and both attempts are reported.

**Caveats.**
- One model, which no earlier amendment ran. The results cannot show whether the shipped tools would change the Codex or Grok results.
- The runner, not a coding CLI, runs the tool loop, so the model sees no agent instructions beyond the runner's prompt.
- The termline3 prompt names a different tool and scope than termline2, and the models differ, so termline3 and termline2 are not compared.
- `muse-ember-1.1` was released on 2026-12-08. WMT25 and WMT21 may be in its training data.

## Amendment 10 (2026-12-09, exploratory, registered after the Amendment 9 results and before any call it covers)

The glossaries of Amendments 6 to 9 hold only terms that their test rows use. The WMT25 en-de glossary, for example, is the union of its 500 rows' terms (234 entries). A real termbase holds mostly terms that a given text never uses, and no earlier comparison with the pasted glossary tests that. This amendment enlarges that glossary with real term pairs the rows do not need, then repeats three conditions on `muse-ember-1.1`. It is exploratory and reported apart.

**Data.** The data are the 500 WMT25 Track 1 en-de rows of Amendments 6 to 9. [`dilute.py`](external/wmt25_track1/dilute.py) adds English–German pairs from the WMT23 terminology task to the WMT25 glossary. The pairs come from the `term` hints of the German–English medical abstracts, reversed, and the source is pinned by revision and SHA-256.
- **en-de-plus2000:** 2,234 entries (234 plus a seeded sample of 2,000).
- **en-de-plusall:** 8,919 entries (234 plus all 8,685).

Added English terms that are already WMT25 sources are dropped, so no added entry contradicts a WMT25 entry. Entries are listed alphabetically. As pasted, the list is 95,667 characters for the smaller glossary and 401,007 for the larger.

**Offline measures, before any call.** For each row, termline's compact result was computed from each store. One measure is the share of the rows' WMT25 terms occurring in the source that a listed term contains.

| Glossary | Entries | WMT25 terms listed | Lines from added entries (500 rows) | Median result per row |
|---|---:|---:|---:|---:|
| WMT25 only | 234 | 526 of 542 (97.0%) | 0 | 48 characters |
| plus 2,000 | 2,234 | 526 of 542 (97.0%) | 117 | 57 characters |
| plus all | 8,919 | 526 of 542 (97.0%) | 300 | 63 characters |

**Model and conditions.** The model is `muse-ember-1.1`, run as in Amendment 9 with the same runner, base prompt, medium effort and batches of 20.
- **glossary:** the enlarged glossary in the prompt, in the Amendment 6 format.
- **inject:** termline's compact result for each row from the enlarged store, as in Amendment 8.
- **termline3:** the shipped `termline_lookup` over the enlarged store, as in Amendment 9.

The baseline is the Amendment 9 runs of the same model with the 234-entry glossary.

**Measures.**
- Term success, chrF2++ and BLEU from the official scorer.
- The share of rows with every eligible term matched.
- Calls, input tokens (cached and not) and output tokens, and seconds.

**Comparisons.** Paired bootstrap as in Amendment 6, all exploratory:
- at each enlarged size: inject − glossary and termline3 − glossary;
- for each condition, each enlarged size − 234 entries, pairing the rows with the Amendment 9 run.

**Expectations, stated before the calls.**
- Term success in the glossary condition falls by a few points as the list grows. A WMT26 system paper reported a drop of 1.8 to 6.7 points when about 96% of the entries were irrelevant.
- inject changes little.
- The glossary condition's input tokens grow about in proportion to the list, roughly 40 times at 8,919 entries. inject's stay about flat.

**Runs.** Each condition runs once, and every run is reported. Prompts do not change after a scored output has been seen. A harness failure reruns the whole condition, and both attempts are reported.

**Caveats.**
- The results come from one model, one pair and one run per condition.
- The added entries come from another domain (medical), so the model can ignore most of them easily. A termbase from the same domain could hurt more. Some WMT23 pairs are misaligned, but they still serve as entries the rows do not need.
- An added term that occurs in a row is a real entry the row does not ask for. inject lists it, and the pasted glossary holds it.
- The API caches repeated prompt prefixes. The repeated list in the glossary condition is therefore reported with cached tokens counted apart.
- termline at this commit ignores `detail` in term lookups (commit e5c954e). The termline3 runs therefore differ from Amendment 9's in that respect.
