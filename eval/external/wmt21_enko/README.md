# WMT21 Terminology, English to Korean

An external benchmark for term accuracy in English-to-Korean machine translation. It uses the WMT21 Terminology shared task test set, the organizers' glossary and the organizers' scorer at a pinned commit. Nothing here calls a language model. The data stays in the ignored `data/raw/WMT21/`; this folder holds scripts, the source lock, counts and aggregate control scores.

## Counts

Counts come from the pinned downloads. Run `export` to reproduce them; they are also in [inventory.json](inventory.json).

| | Test | Dev |
|---|---:|---:|
| Segments | 2,100 | 971 |
| Documents | 19 | 13 |
| Segments with at least one annotated term | 695 | 286 |
| Annotated term occurrences | 1,040 | 405 |
| Distinct terms among them | 142 | 89 |
| Occurrences of type `src_lemma_and_tgt_original` (the rest are `src_original_and_tgt_original`) | 62 | 18 |

The English-Korean glossary has **594 rows**, one per English string. Five English strings differ only by case (for example `COVID-19` and `covid-19`), which leaves 589 distinct English strings when case is ignored. 63 rows list Korean alternatives separated by `|`, for 719 Korean forms in all. Every test tag ID is a glossary row ID. 1,030 of the 1,040 test occurrences repeat that row's English and Korean exactly. The other 10 are all term 203 (`epidemic`), whose tag puts spaces around the parentheses in `감염증 2019 ( COVID-19 ) 유행`.

The earlier estimate of roughly 2,100 / 695 / 1,040 / 971 / 594 is exact.

## Sources and license

The lock [sources.json](sources.json) lists every file's SHA-256, its URL, the revision or fetch date (UTC) and the license evidence. The hash column below is the SHA-256 of each source's path-and-hash manifest. Google Drive files have no revision, so the archive hashes are the pin. All downloads work without an account.

| Name and URL | Revision or fetch date | License evidence | Manifest SHA-256 |
|---|---|---|---|
| [WMT21 task page](https://statmt.org/wmt21/terminology-task.html) | `2026-12-07` | No license stated | `a6fc697573ba695f47729a1bd15a5a0b53f166d0fe734bf7f38bac6bf7acd912` |
| [WMT21 test set](https://drive.google.com/file/d/1cnESz8Tc_0V7VDOzsOwcVykFPo1Pu2Cr/view) (`TEST.zip`, linked from the task page on November 5) | `2026-12-07` | None in the archive. See below. | `cb909d91f5e99ee49574b63766e6bb451d03291e55ebad27f32b4ac7dc0b391e` |
| [WMT21 development set](https://drive.google.com/file/d/17UUY7I7-rNk3g2uYsp_LRk7kJ0mIQHiW/view) (`dev.zip`) | `2026-12-07` | None in the archive | `02816f2096926bef787fc3b51be2aa18b50e12b1063bb7e9c1812ce6478b60f8` |
| [WMT21 terminologies](https://drive.google.com/file/d/1eKBWESzy7UJ9y9Q9Z04idrQ_6wiOoc17/view) (`terminologies.zip`) | `2026-12-07` | None in the archive. TICO-19 states CC0. | `cd097244eb86fc6ff1a92ef68e8f19362f165a83cf6889ba16f07149ef2d2bd8` |
| [WMT21 findings paper](https://aclanthology.org/2021.wmt-1.69/) | `2026-12-07` | ACL Anthology, CC BY 4.0 | `5161279a386eb1f458cc91eb9b51b241c597b3b592691f98a5ba2b775ff30a5c` |
| [Terminology metric paper](https://arxiv.org/abs/2106.11891v2) | `2106.11891v2` | arXiv non-exclusive distribution license | `1507648eb9be3e5bad7d431bf0a2d51e24599525ba8d3a5f9873cf71352d0594` |
| [WMT21 terminology scorer](https://github.com/mahfuzibnalam/terminology_evaluation) | `040906f012d25539e0ec8d9c9ab0b61cdfc0a83e` | `LICENSE`, MIT | `0f9b88230522b516f350c267e3f44ebd30dc2d7a547445b1d4c4b5dcc893fff7` |
| [TICO-19 site](https://github.com/tico-19/tico-19.github.io) | `d97615f9cffa28ec7de571e00fbd513e5a1c7fc7` | `LICENSE.md` CC0 1.0, `index.md` and `terminologies.md` | `aa2c0614ae0507357211d4148f3e1c49c3cefe561181cc6f20ab1c1bb8606c49` |
| [Stanza resource index](https://github.com/stanfordnlp/stanza-resources) | `101d0edc6fc05913d7f4ba3c1ab56f25ddb525fe` | Same pin and manifest hash as data check C | `5dfd2f399a8e786a890b8f5bbd2a371c3ec8c00239d9f086d46cdb0baeae2877` |
| [Stanza ko](https://huggingface.co/stanfordnlp/stanza-ko) (tag `v1.11.0`) | `a0af055a3eefd51fdfed7779fce2aaa660b014a6` | Model card, Apache-2.0 | `7bba770437df9491c1d408682b9ab389594d6f395d1cb753dd71ca9746020696` |

**License.** Neither the WMT21 archives nor the task page state a license. The findings paper (Sec. 2.1) says the English sentences and the glossaries come from TICO-19. It also says the organizers created the Korean translations and would release them as part of TICO-19. TICO-19 releases all content under CC0 (`index.md`, `LICENSE.md`). Its `terminologies.md` lists the English-Korean Facebook and Google terminologies, "free to use under a CC0 license". The pinned TICO-19 site (last commit February 2021) does not list Korean among its benchmark languages, and no license is published for the WMT21 Korean references. Treat the glossary and English side as CC0. Treat the Korean references as unlicensed: use them locally for research and do not redistribute them. Only scripts, hashes, counts and aggregate scores are committed. The scorer is MIT; its `LICENSE` file was added in March 2022, and the term functions are unchanged since July 2021.

## Scorer

`score.py` runs the organizers' exact-match term accuracy and window-overlap accuracy from `evaluate_term_wmt.py` at commit `040906f`. It extracts the function definitions `read_reference_data_wmt`, `read_outputs_wmt`, `compare_EXACT`, `exact_match`, `compare_exact_window_overlap` and `exact_window_overlap_match` from the hash-checked file and executes them unchanged. Upstream's own printed exact-match total is compared with the wrapper's sum on every run. The official ranking metric is exact-match accuracy: (`correct` + `correct_lemma`) / all annotated term occurrences.

### Stanza finding: true

The reported branch exists. Lines 413–421 wrap `stanza.download` and `stanza.Pipeline` in a bare `except:` that prints a warning, sets `SUPPORTED = False` and continues. In `compare_EXACT`, a term whose required Korean form is missing from the hypothesis reaches line 119:

```python
if not flag and SUPPORTED:      # line 119: lemma search only when Stanza loaded
    ...
else:
    count_correct += 1          # lines 132-133: also reached when SUPPORTED is False
```

With Stanza unavailable, every unmatched term is therefore counted as correct, and any hypothesis scores 100%. Tests:

- The unmodified upstream script was run with `STANZA_RESOURCES_URL` pointing to a closed port, so the Korean model download fails. On source copies it printed the warning, then `Total correct: 1040`, `Total wrong: 0`, `Exact-Match Accuracy: 1.0`.
- In-process with `SUPPORTED = False`, source copies and references with the terms removed both score 1,040/1,040 (the `none_with_stanza_disabled` rows in [controls.json](controls.json)). `test_upstream_fallback_counts_an_unmatched_term_as_correct` checks the same branch on a single term.

### What the wrapper changes

1. **Fails loudly.** The module-level setup is replaced. The wrapper builds the Korean pipeline without `try`, from local files whose hashes are in the lock, with downloading disabled. It then requires lemmas for every token of a probe sentence. Any failure stops the run, and `SUPPORTED` is always `True`. `test_wrapper_stops_when_stanza_fails` covers a failing constructor and a pipeline that returns no lemmas.
2. **English.** Upstream builds only one pipeline, for `--language` (the target language). English text is never lemmatized, so the wrapper loads no English pipeline and has none to check.
3. **Pipeline options.** Processors are `tokenize,pos,lemma` instead of `tokenize,pos,lemma,depparse`. The dependency parser runs after the lemmatizer and only sets heads and relations, which the metric never reads. The wrapper runs on CPU instead of `use_gpu=True` and keeps `tokenize_pretokenized=True`. Models are the Stanza 1.11.0 `kaist` defaults. The 2021 runs used an older Stanza release whose models are not recorded.
4. **Input checks.** Hypothesis IDs must match the gold IDs exactly. Upstream silently drops a missing segment's terms from the denominator, so missing IDs are an error unless `--allow-missing` is given.
5. **Tokenization (default on).** The official pipeline (`preprocess_outputs.sh`) tokenized and truecased hypotheses before scoring. Its `util_preprocessor.py` and truecaser models are not published. `--tokenize moses` (default) applies sacremoses 0.2.0 (`lang="ko"`, no escaping, no aggressive dash splitting) so that a term followed by punctuation stays a separate token. Truecasing is skipped. `--tokenize none` scores the text as given.

Cross-check: the unmodified upstream script with its own model download (identical model file hashes, depparse included, `use_gpu=True`) gives the same counts as the wrapper with `--tokenize none` on every control below, including both window-overlap values.

## Controls on the full test set

Scored on all 2,100 segments, so there are 1,040 annotated term occurrences. "Low" means at most 10%. Window overlap is listed for the reference only.

| Control | Exact match, `--tokenize none` | Exact match, `--tokenize moses` | Upstream fallback, Stanza disabled |
|---|---:|---:|---:|
| (a) Reference translation | **1,040/1,040 (100%)**, 1 via lemma | **1,040/1,040 (100%)**, 1 via lemma | |
| (b) Source copy (English text) | **123/1,040 (11.83%)** | **123/1,040 (11.83%)** | 1,040/1,040 (100%) |
| (c) Reference with annotated terms removed | **33/1,040 (3.17%)**, 1 via lemma | **35/1,040 (3.37%)** | 1,040/1,040 (100%) |
| (c) Reference with each term replaced by `[TERM]` | **33/1,040 (3.17%)** | **35/1,040 (3.37%)** | |
| (d) Diagnostic: subject particle glued to each term | 41/1,040 (3.94%) | 43/1,040 (4.13%) | |

Window overlap on the reference is 0.3152 (window 2) and 0.3187 (window 3) without tokenization, and 0.3104 and 0.3128 with it. The single EN-KO system in WMT21 (KEP) scored 0.569 exact match and 0.067 / 0.065 window overlap (findings paper, Table 5).

- **(a) reaches the maximum.** 1,039 terms match on the surface. One, in segment 1226, matches only through the lemma fallback. In `compare_EXACT` the `break` leaves only the inner loop, so a term with several alternatives (`호흡기|호흡`) records a start position for each alternative it finds. The later term `호흡 곤란` then finds its surface position taken, and the lemma string supplies a match.
- **(b) is low but not zero, as expected.** All 123 hits are exactly the 123 occurrences whose glossary entry accepts the Latin-script form: SARS-CoV-2 (55), RNA (23), SARS-CoV (19), WHO (16), CDC (6), HIV (3) and H1N1 (1). Copying earns 0 on the other 917 occurrences. These are legitimate keep cases, so 11.83% is the floor for any system that leaves these acronyms in English.
- **(c) is low.** Every remaining surface hit is a term whose accepted Korean form also occurs elsewhere in the same reference, outside the tagged spans. Examples are 코로나바이러스 (5), CDC (5) and RNA (4). Annotators did not tag every occurrence. One more hit, in segment 1228, comes through the lemma fallback. Moses tokenization adds 2 hits (segments 2699 and 3022) by splitting a quotation mark off such an untagged occurrence, as in `'백신`.
- **(d) shows that the metric is strict about Korean particles.** Attaching 이 or 가 to every term (`당뇨병` becomes `당뇨병이`) drops term accuracy from 100% to 3.94%. That is barely above removing the terms. Of the 8 extra hits, 7 are `감염` + 이, which the glossary lists as an inflected alternative (`감염이`). The eighth attaches the particle to the last word of `호흡 곤란`, which leaves a bare `호흡` that satisfies another term. The lemma fallback cannot recover these terms because the `kaist` lemmas keep the particle as a morpheme (`당뇨병이` becomes `당뇨병+이`). The references avoid this by keeping every tagged term as a separate token. Natural Korean output that attaches a particle to a required term is scored as a miss. Read low scores with this in mind, and inspect per-segment results before attributing a miss to wrong terminology.

Other properties of the upstream metric, left unchanged:

- Window overlap divides by all 2,100 segments, not by the 695 with terms. Its ceiling on the references is therefore about 0.32, not 1.
- Alternatives are used as regular expressions without escaping. The parentheses in term 203's tokenized alternative form a group, so that alternative can never match. Its other alternatives still can.
- In 71 test segments, the source and target tags appear in different orders. Upstream pairs them by position. That affects only the term labels and the token indices used by window overlap and 1-TERm, not exact match. The export pairs each Korean term with the English in its own tag.
- 1-TERm, BLEU and COMET are not wrapped.
- Some references start with a truncated syllable. For example, segment 5 begins `리고 현재` where `그리고 현재` was intended.

## Exports (local, uncommitted)

`export` writes these files to `data/raw/WMT21/export/`. Their hashes are in [inventory.json](inventory.json).

- `test.en-ko.jsonl`, `dev.en-ko.jsonl`: one object per segment, `{"id", "doc", "src", "ref", "terms": [[en, ko], ...], "term_ids": [...]}`. `src` and `ref` are the tag-free texts, whitespace-normalized exactly as the scorer sees them. The sentences are already tokenized, with spaces before punctuation. `terms` follows the target-side tag order the scorer iterates over. It repeats a term once per occurrence and is empty for the 1,405 test segments without annotations. `ko` holds the annotation's accepted forms, separated by `|`. The scorer also accepts the reference's own form, which always appears among them.
- `glossary.en-ko.csv` (`id,en,ko`): one row per Korean alternative, with the glossary's first alternative first. `glossary.en-ko.jsonl` keeps one object per row: `{"id", "en", "ko", "ko_alternatives"}`, where `ko` is the first alternative.

To build a termline vocabulary with one concept per English term:

```sh
termline import csv-dictionary data/raw/WMT21/export/glossary.en-ko.csv --from-col en --to-col ko --lang ko --source-id wmt21-terminology-en-ko
```

In a scratch project this created 589 concepts, named by their English terms. Termline matches English case-insensitively, so the five case pairs merge. Each concept got one preferred Korean term and 130 alternatives became allowed terms, 719 Korean terms in all. Some preferred forms carry translator notes, such as `코로나바이러스감염증-19 : 코로나19` for COVID-19.

## Reproduce

Run from the repository root with curl and Python 3.12. `fetch.py` and `export.py` use only the standard library. `score.py` declares its pinned dependencies as uv script metadata. Stanza runs locally on CPU with downloading disabled.

```sh
export UV_CACHE_DIR="$PWD/.uv-cache"
python3.12 eval/external/wmt21_enko/fetch.py            # download, extract, verify against sources.json
python3.12 eval/external/wmt21_enko/export.py           # counts -> inventory.json, exports -> data/raw/WMT21/export
uv run --python python3.12 eval/external/wmt21_enko/score.py --controls   # -> controls.json
```

Score a system: write one JSON object per test segment, `{"id": "<segment id>", "hyp": "<Korean translation>"}`, for all 2,100 IDs in `test.en-ko.jsonl`, then run:

```sh
uv run --python python3.12 eval/external/wmt21_enko/score.py --hypotheses FILE --out result.json
```

The printed JSON gives `exact_match.accuracy` (the official ranking metric), the correct and wrong counts, and window overlap. With `--out`, per-segment counts for every annotated segment are written too. `--split dev` scores the development set, `--tokenize none` skips tokenization, and `--raw DIR` reads downloads from `DIR/WMT21` instead of `data/raw/WMT21`.

Tests (skip without the downloads or the scorer dependencies; `TERMLINE_RAW` overrides `data/raw`):

```sh
uv run --python python3.12 --with stanza==1.11.0 --with torch==2.15.0 --with numpy==2.5.5 \
  --with beautifulsoup4==4.15.0 --with lxml==6.2.1 --with sacremoses==0.2.0 --with pytest \
  python -m pytest -q eval/external/wmt21_enko
```

| Local command | Measured elapsed time |
|---|---:|
| `fetch.py`, first download (about 150 MB, mostly Stanza) | 28.1 s |
| `fetch.py`, files already on disk | 0.1 s |
| `score.py --controls` (12 scored runs, one CPU thread) | 226.7 s |
| `score.py --hypotheses` on 2,100 references | 36.7 s |
| pytest, 4 tests | 21.6 s |
