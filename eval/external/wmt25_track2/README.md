# WMT25 Terminology Track 2: long-document scoring

WMT25 Terminology Track 2 translates chapters of the Hong Kong Monetary Authority annual reports between English and Traditional Chinese. Each report comes with one glossary shared by all of its chapters. This folder makes the benchmark usable for scoring long-document translations with the organizers' own metric. It contains an inventory, a seeded pilot, a local export for building termline vocabularies, a scorer with fail-loud checks, and controls. No model was run.

**Verdict.** Ready for a non-commercial research comparison. The wrapper executes the pinned official code. It reproduced all 16 published numbers for two submitted systems exactly, to the last float bit. On every chapter the reference scores 96.99% (en → zh) and 95.84% (zh → en). The shortfalls are explained below. A source copy scores 0.49% and 2.24%. Removing the scored glossary targets from the reference gives 0.00%. Term success only checks that target strings are present, so always report chrF2++ alongside it.

Source: [wmt-conference/wmt25-terminology](https://github.com/wmt-conference/wmt25-terminology) at `b8aedb75b0cb37e4533ead83607367b9fb44588c`, CC BY-NC 4.0. The scripts verify the same SHA-256 values as [sources.json](../../../data/checks/C/sources.json). Paper: [Findings of the WMT25 Terminology Translation Task](https://aclanthology.org/2025.wmt-1.30/).

## Direction

Odd report years (2015, 2017, 2019, 2021, 2023) are en → zh. Even years (2016–2024) are zh → en. Three sources agree: `direction_map` in `evaluate_track2.py`, the upstream public-test file names (`2015.enzh.*`, `2016.zhen.*`) and the paper, §3.2. `scripts/data_checks/C_audit.py::w25_rows` already uses this mapping. No correction was needed.

## Inventory

`inventory.py` writes [inventory.json](inventory.json), which holds only numbers and IDs. A chapter ID is the reference file name and its one-based line, e.g. `full_data_2015.jsonl#4`, the same IDs as `C_audit.py`. Texts are measured after the official `.strip()`. Approximate tokens follow the repository convention of UTF-8 bytes / 4, rounded up. That is about 0.75 per Chinese character and probably underestimates Chinese. It was **not checked** against a model tokenizer.

| Per chapter, min / median / max | en → zh | zh → en |
|---|---|---|
| Chapters (reports) | 55 (5) | 56 (5) |
| Source characters | 1,817 / 13,059 / 14,281 | 802 / 3,622.5 / 4,127 |
| Source tokens, approx. | 455 / 3,275 / 3,586 | 569 / 2,493.5 / 2,816 |
| Reference characters | 579 / 3,603 / 4,139 | 3,274 / 13,186.5 / 14,552 |
| Reference tokens, approx. | 357 / 2,461 / 2,791 | 820 / 3,304.5 / 3,654 |
| English words, source or reference side | 274 / 1,997 / 2,192 | 475 / 2,007.5 / 2,144 |
| Paragraphs (`\n\n`) | 14 / 40 / 119 | 15 / 39.5 / 121 |
| Glossary entries whose source term occurs in the source | 52 / 132 / 208 | 37 / 106.5 / 184 |
| Of those, scored, because a target also occurs in the reference | 40 / 109 / 186 | 29 / 97 / 168 |
| Totals: source / reference tokens, approx. | 161,168 / 122,939 | 130,182 / 170,013 |
| Totals: in-source / scored chapter-entry pairs | 7,006 / 5,865 | 5,889 / 5,291 |

**Glossaries.** Each report has one `proper` glossary, identical on all of its chapters. The pinned scorer scores only this glossary. en → zh reports have 1,324 to 1,664 entries, median 1,364, 7,156 in total. Every entry has exactly one target. There are 298 source keys that differ only in case, such as a capitalized and a lowercase spelling of one phrase. Some of them carry different targets. zh → en reports have 948 to 1,428 entries, median 1,380, 6,421 in total with 7,313 target forms.

**Multiple targets (zh → en only).** 825 of the 6,421 entries list several acceptable targets. The scorer adds up occurrences of all of them. A heuristic classification follows. The labels overlap, and the counts are per report in `inventory.json`.

| Label | Entries | Example spellings |
|---|---:|---|
| Full name and abbreviation | 564 | Faster Payment System / FPS, Liquidity Maintenance Ratio / LMR |
| One form inside another, mostly singular and plural | 95 | financial asset / financial assets |
| Case-only duplicate | 43 | balance sheet / Balance sheet |
| None of these | 159 | fintech / financial technology. Also split fragments such as `Social` |

The `random` glossaries are not used for proper-term scoring. 155 of their entries contain an empty-string target: 40 in en → zh and 115 in zh → en, with 81 in 2018. See the scorer findings below.

## The official scorer

| Metric | Implementation at the pin | Run here |
|---|---|---|
| Term success rate (`proper_term_success_rate`) | `evaluate_track2.py`, standard library | Yes, by executing the pinned function and loop |
| chrF2++ and BLEU | `evaluate_track2_utils.py`, sacrebleu, each chapter as one segment, corpus score | Yes, through the pinned helpers, sacrebleu 2.4.1 as in the paper's signatures |
| Term consistency | `additional_metrics/term-consistency`. Aligns terms by prompting gpt-4o-mini through the OpenAI API, then compares them with pseudo-references | No. It needs an API key, which is out of scope |
| Document AutoMQM | GPT-4o or GPT-5 as judge, paper §4.1 | No |

**Term success, as executed.** For each chapter and each glossary entry, everything is lowercased and matched as a raw substring. An entry is scored only if its source term occurs in the source **and** at least one target form occurs in the reference. Its ratio is the total occurrences of all target forms in the hypothesis divided by the source term's occurrences, capped at 1. The direction score is the mean ratio over all scored chapter-entry pairs, pooled across the 5 reports. Chapters with more scored entries therefore weigh more. chrF2++ and BLEU are corpus scores over the same chapters. BLEU uses the `zh` tokenizer for Chinese output and `13a` for English.

**Differences between paper and code.** Paper §4.2 describes surface matching plus lemma matching, taking the higher value. The Track 2 code matches lowercased surface strings only, with no lemmas. Algorithm 2 in the paper has no reference gate and returns 0 when nothing is scored. The code has the gate and returns -1.0. The upstream README calls Table 7 an average of 5 texts. The code pools all chapters into one score. The published tables match the code.

### Fragile branches and what the wrapper does

| Behavior of the official code | Effect | Wrapper |
|---|---|---|
| An empty target string is counted with `str.count("")`, which returns `len + 1` | The entry is scored in every chapter that contains its source term, and any hypothesis gets 1.0, so a miss counts as a hit. No `proper` entry has this, but 155 `random` entries do. A source copy scores 8.54% / 9.46% on the random glossaries, 7.39% / 7.13% once the empty strings are removed. For the two systems below, the published random-glossary success rates are 0.30 to 0.59 points higher than without the empty strings | Raises `ScorerHazard` |
| A target with outer whitespace is tested unstripped for eligibility but counted stripped | Eligibility and counting disagree. None occur | Raises |
| No scored entries returns the sentinel -1.0 | Can be averaged in by mistake | Raises |
| Counts of all target forms are added, including case duplicates and nested forms | A hypothesis can reach 1.0 with fewer distinct occurrences. 30 reference entries in zh → en are inflated | Reports a non-overlapping diagnostic next to the official number |
| Substrings without word boundaries | Acronyms match inside words, for example `AIs`, `IP`, `EF`. In en → zh, 817 of the 7,006 in-source chapter-entry pairs match only inside longer words. Where a key also matches inside words, its source count is too high: 92 of the reference shortfall entries. In zh → en the same rule can credit an English acronym found inside an unrelated word | Documented, not changed |
| A source term inside a longer glossary term, the organizers' own stated caveat | For example 金管局 inside 金管局總裁. The reference often cannot reach 1.0 | Documented, not changed |
| Presence only, no position or alignment | Appending the targets to a source copy scores 100% | Control below. Read chrF2++ with it |
| The driver pairs submission rows with references by order and needs all 10 reports | — | Keys by chapter ID. Rejects unknown, duplicate or extra fields and empty hypotheses. Allows any subset of chapters |
| The upstream consistency script catches every exception with a bare `except` and only lists the failed files | Files can drop out silently | Not run |

The wrapper also recomputes every scored entry independently. It stops if its sum differs from the official loop by even one bit.

## Controls on all chapters

Run with `controls.py`. Results are in [controls.json](controls.json). Term success is the official micro average.

| Hypothesis | Direction | Scored pairs | Term success | chrF2++ | BLEU |
|---|---|---:|---:|---:|---:|
| Reference | en → zh | 5,865 | **96.99%** | 100.00 | 100.00 |
| Reference | zh → en | 5,291 | **95.84%** (95.67% non-overlapping) | 100.00 | 100.00 |
| Source copy | en → zh | 5,865 | **0.49%** | 2.74 | 0.24 |
| Source copy | zh → en | 5,291 | **2.24%** | 1.04 | 0.00 |
| Reference with the scored targets deleted (27.25% of characters) | en → zh | 5,865 | **0.00%** | 57.26 | 58.60 |
| Reference with the scored targets deleted (23.80% of characters) | zh → en | 5,291 | **0.00%** | 75.43 | 66.65 |
| Source copy plus every in-source target appended | en → zh | 5,865 | 100.00% | 11.23 | 15.78 |
| Source copy plus every in-source target appended | zh → en | 5,291 | 100.00% | 26.19 | 2.24 |

**Why the reference falls short of 100%.** Each entry below 1.0 is assigned the first matching cause in the order listed. The assignment is heuristic. Points are percentage points of the direction score.

| Cause | en → zh entries (points) | zh → en entries (points) |
|---|---|---|
| The reference uses the target fewer times than the source term occurs (pronouns, short forms, rewording) | 153 (1.20) | 265 (2.07) |
| The source key also matches inside a longer glossary key present in the source | 103 (0.80) | 265 (2.08) |
| An English source key matches inside longer words | 92 (0.89) | — |
| The same key in another case carries a different target | 12 (0.12) | — |
| **Total** | **360 (3.01)** | **530 (4.16)** |

**Why the source copy is not zero.** No credited entry has a target containing Han characters. Each credit is Latin-script text that appears verbatim in the source. In en → zh, 29 entries are credited, e.g. DLT, LinkedIn, EMEAP. In zh → en, 137 are credited, e.g. HKMA, CMU, Infrastructure Financing Facilitation Office, which the Chinese chapters quote in English.

**Deleting the targets** removes a quarter of the reference, yet chrF2++ stays at 57 and 75. On these documents chrF2++ is weakly sensitive to terminology. The zh → en value of 75.43 is close to the best published zh → en system, CommandA_MT at 75.53.

### Reproducing published scores

`controls.py --fetch` downloads the proper-mode submissions of `CommandA_MT` and `organizers_gpt-4.1-nano` at the pin and checks their Git blob IDs. It scores them through the hypotheses interface. All 16 values equal `ranking/metric_track2/track2_score_dict.json` exactly. These are proper and random term success, chrF2++ and BLEU, for 2 systems in 2 directions. CommandA_MT scores proper 78.94% / 88.26% and chrF2++ 43.60 / 75.53 for en → zh / zh → en. The submissions stay in the ignored `data/raw/WMT25/track2_published/`.

## Pilot

[pilot.json](pilot.json) holds the seed, the rule and the IDs only. The seed is `termline-wmt25-track2-pilot-v1`. Per direction, rank chapters by source characters, ties broken by ID. Cut the ranking into 5 contiguous strata of equal size ±1. In each stratum take the chapter with the smallest SHA-256 of `seed + "\n" + id`. References and scores are not used. `inventory.json` records each stratum's range.

| Direction | ID | Chapter | Source chars | Scored entries | Reference control |
|---|---|---|---:|---:|---:|
| en → zh | `full_data_2023.jsonl#2` | Highlights of 2023 | 6,369 | 126 | 98.58% |
| en → zh | `full_data_2019.jsonl#11` | The Exchange Fund | 11,946 | 53 | 97.79% |
| en → zh | `full_data_2021.jsonl#3` | Calendar of Events 2021 | 12,965 | 111 | 95.37% |
| en → zh | `full_data_2019.jsonl#10` | Corporate Social Responsibility | 13,380 | 101 | 97.48% |
| en → zh | `full_data_2015.jsonl#4` | Banking Stability | 13,556 | 126 | 96.56% |
| zh → en | `full_data_2022.jsonl#5` | Corporate Governance | 2,299 | 73 | 95.46% |
| zh → en | `full_data_2018.jsonl#8` | Reserves Management | 3,306 | 103 | 94.47% |
| zh → en | `full_data_2016.jsonl#4` | Economic and Financial Environment | 3,710 | 29 | 93.15% |
| zh → en | `full_data_2020.jsonl#10` | Corporate Social Responsibility | 3,795 | 119 | 97.09% |
| zh → en | `full_data_2020.jsonl#8` | Reserves Management | 3,858 | 139 | 94.82% |

Over the pilot, the reference control is 97.10% on 517 pairs (en → zh) and 95.32% on 463 pairs (zh → en). A score on any subset is not comparable to the published full-set numbers.

## Local export for termline

`export.py` writes to `data/raw/WMT25/track2_export/`, inside the ignored `data/raw/`. Pass `--pilot` for the 10 pilot chapters only. Nothing in a chapter's `inputs/` folder is derived from the reference. References sit in a separate tree so that a translation run reading `inputs/` cannot see them.

```
inputs/<direction>_<year>-<nn>/source.txt              chapter source
inputs/<direction>_<year>-<nn>/glossary.csv            whole report glossary, one row per target form
inputs/<direction>_<year>-<nn>/glossary_in_source.csv  rows whose source term occurs in the source (scorer's rule)
inputs/<direction>_<year>-<nn>/meta.json               ID, hashes, counts, import command
references/<direction>_<year>-<nn>.txt
index.jsonl, NOTICE.txt
```

Glossary columns are `source,target,source_lang,target_lang,target_rank,target_forms,source_count`. Languages are `en` and `zh`, termline's code for Chinese. The files import directly. This was checked on one chapter per direction. `zh-en_2022-05` gave 91 rows, 84 concepts and 175 terms. `en-zh_2015-04` gave 149 rows, 144 concepts and 288 terms, because keys that differ only in case merge.

```sh
termline import csv-dictionary glossary_in_source.csv --from-col source --to-col target --from-lang zh --lang en --project <project>
```

## Scoring translations

Input is JSONL with exactly `{"id": "<chapter id>", "hyp": "<translation>"}` per line, any subset of chapters, either direction. From the repository root:

```sh
uv run eval/external/wmt25_track2/score.py --hypotheses hyps.jsonl --out scores.json
```

The script declares `sacrebleu==2.4.1` as uv script metadata and refuses any other version. `--terms-only` skips chrF2++ and BLEU and needs only the standard library. `--details rows.jsonl` writes one row per scored chapter-entry pair. That file contains glossary terms, so keep it local. `--allow-empty` scores empty hypotheses as misses instead of stopping. The output has, per direction, the official term success, scored pairs, non-overlapping diagnostic, chrF2++, BLEU and metric signatures. Per chapter it has scored entries, term success and chrF2++. On any of the hazards above the script exits nonzero with a message.

## Reproduce

Run from the repository root. The reference files must be at `data/raw/WMT25/repo` (fetched by `scripts/data_checks/C_sources.py`), or set `WMT25_REPO` to another checkout of the pin.

```sh
export UV_CACHE_DIR="$PWD/.uv-cache"
uv run python eval/external/wmt25_track2/inventory.py           # writes inventory.json and pilot.json; --check compares
uv run python eval/external/wmt25_track2/export.py              # local export, never commit
uv run eval/external/wmt25_track2/controls.py --fetch           # writes controls.json
uv run --with pytest pytest -q eval/external/wmt25_track2       # skips without the download
```

| Command | Measured elapsed time, local CPU |
|---|---:|
| `inventory.py` | 6 s |
| `export.py`, all 111 chapters | 1.5 s |
| `controls.py`, download already cached | 116 s |
| `score.py`, 10 pilot chapters | 2 s |
| pytest | 0.4 s, 3.4 s with a cold file cache |

## Files

| File | Purpose |
|---|---|
| `track2lib.py` | Pins, chapter loading, official-code execution, strict checks |
| `inventory.py` | Inventory and pilot selection |
| `export.py` | Local export |
| `score.py` | `--hypotheses` scorer |
| `controls.py` | Controls and published-score reproduction |
| `test_wmt25_track2.py` | Controls on one pilot chapter per direction, plus the fail-loud checks |
| `inventory.json`, `pilot.json`, `controls.json` | Committed numbers and IDs, no text |

**License and credit.** The data, glossaries and upstream code are by the WMT25 Terminology Shared Task organizers. They are licensed [CC BY-NC 4.0](https://github.com/wmt-conference/wmt25-terminology/blob/b8aedb75b0cb37e4533ead83607367b9fb44588c/LICENSE.txt). This folder commits only scripts, IDs and aggregate numbers. Texts, glossaries, exports, fetched submissions, model outputs and `--details` files stay out of Git. The example spellings above are single glossary terms.
