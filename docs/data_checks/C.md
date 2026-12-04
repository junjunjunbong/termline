# Can a glossary lookup improve terminology adherence?

## Question

Can termline compare the same translation model with and without a glossary lookup through MCP, using required target terms and scoring rules published by someone else? English to Korean is the priority. The feasibility test below uses the reference translation as a positive control and a copy of the source as a negative control. The effect of MCP on model translations is **not measured**.

## Verdict

**PATCH.** WMT25 English to Russian is ready for a non-commercial research demo. KUEST publishes English-to-Korean references, but its release omits the per-segment glossary key and rule scorer. The authors’ paper supplies enough labels for a small Korean demonstration using a reconstruction of their rule.

| Criterion | Threshold | Measured value | Pass/fail |
|---|---|---|---|
| English-to-Korean gold | Anonymous download of a set with per-segment required terms | KUEST downloaded. Its 264 glossary rows have 0 attached pairs. The paper supplies 5 explicit glossary pairs that join to the release. `audit` | **Fail for the dataset release**. The paper examples pass at illustration scale. |
| Scoring | Official or faithful metric reaches its maximum on references, or explains a shortfall, and gives a low source-copy score | The reconstructed KUEST rule gave 5/5 on references and 0/5 on copies. The official WMT25 metric gave 205/205 and 0/205 on the full selected sample. `score` | **Pass**. The Korean scorer reconstruction triggers PATCH. |
| Research-demo rights | Non-commercial research use permitted for the selected data | WMT25 repository declares CC BY-NC 4.0. KUEST grants per-record use under the upstream licenses, with separate terms for the compilation and paper. `fetch` | **Pass** for the proposed demo. Blanket clearance for WMT23 is unverified. |

Estimated Korean patch effort is **4 person-hours once author labels are available**. Elapsed time until a public release or author response is unknown. `audit`

## Sources

The commands named in the tables are defined under **Reproduce**. The hash column contains SHA-256 of the source’s path-and-file-hash manifest, including for single-file sources. Each entry in [sources.json](../../data/checks/C/sources.json) gives the individual file hashes, the original URLs or Git paths, and the local manifest path. Dates are UTC fetch dates. All benchmark downloads succeeded without an account. The requested WMT23 Hub name `zouharvi/wmt-terminology-2023` resolves to `zouhar/wmt-terminology-2023`. Run `fetch` for this table.

| Name and URL | Revision or fetch date | License evidence | Manifest SHA-256 |
|---|---|---|---|
| [KUEST release](https://huggingface.co/datasets/JudyChoi/KUEST) | `1f944c69a0262cac7f3e4747fe55ec17979f99b6` | README.md and companion licenses/DATASET-LICENSE.md, mixed per record | `987d81b64673636cff7ca8a8797bcd4e37b427e238007bffe15325abf37c0062` |
| [KUEST companion](https://github.com/Pseudo-Lab/KUEST) | `f7647c2b8dfdb9af9bf4c4f3c6ea9380981984e1` | licenses/DATASET-LICENSE.md and both license texts | `745756c82c54abe2d7e4f2729b860767a2b1bad857d1bd320a02cdd6cf9b0821` |
| [KUEST paper](https://aclanthology.org/2026.wmt-main.86/) | `2026-12-04` | ACL Anthology footer, CC BY 4.0 for this publication | `4ab8bb10ec31c3278bfc86f6750aaf57746de8ef69b7438990dad6b2e3be996b` |
| [WMT23 release](https://huggingface.co/datasets/zouhar/wmt-terminology-2023) | `2e913e4cd5dbcf495fe97d2455e7130b374ea5c6` | README.md has only the generic cc tag, with source-specific terms | `396d272f8b85b7a2f7aa776bfd92c9c82323c65f91b6e0883082f8dc1dda5398` |
| [WMT23 scorer](https://drive.usercontent.google.com/download?id=1b_M4tHnJxYT1JHZakjq44YJJIVsOP38h&export=download&confirm=t) | `2026-12-04` | No license stated in notebook, linked by WMT25 task FAQ | `9c53931ea35f06002aa01e1aa8bd62cba56bb55800c094e658cec5174f7859a6` |
| [WMT25 task repository](https://github.com/wmt-conference/wmt25-terminology) | `b8aedb75b0cb37e4533ead83607367b9fb44588c` | LICENSE.txt and README.md, CC BY-NC 4.0 | `44c565a78efe612040206c7ec3d714d04356607afc76ed7f77c0f0510e341538` |

<details><summary>Supporting sources, licenses and scorer resources</summary>

| Name and URL | Revision or fetch date | License evidence | Manifest SHA-256 |
|---|---|---|---|
| [KUEST file list](https://huggingface.co/api/datasets/JudyChoi/KUEST/tree/1f944c69a0262cac7f3e4747fe55ec17979f99b6) | `1f944c69a0262cac7f3e4747fe55ec17979f99b6` | Hub file metadata, see README.md for data terms | `329ab069d10af0b94805073b3f8d229c9435032856aa57516c88a6ec93d06830` |
| [KUEST split listing](https://datasets-server.huggingface.co/splits?dataset=JudyChoi%2FKUEST) | `2026-12-04` | Hub viewer metadata, see README.md for data terms | `e7c636d182f4ec3c7492f183550735c787e11df666a0f4c482e16f53a8f436f1` |
| [WMT23 file list](https://huggingface.co/api/datasets/zouhar/wmt-terminology-2023/tree/2e913e4cd5dbcf495fe97d2455e7130b374ea5c6) | `2e913e4cd5dbcf495fe97d2455e7130b374ea5c6` | Hub file metadata, see README.md for data terms | `33181aec1c911557168f2a8d67729733bbe45360840e7b747fc6d8e21d39ba11` |
| [WMT23 companion](https://github.com/wmt-conference/wmt23-terminology-data) | `c8c082ba540deed476476ad0d304300e40b2de0b` | README.md lists component sources, no top-level license file | `dbdab69546bd2cd9ac12b528a023f2fbadebd1adac315ac60c8f5dfd6be8f5e1` |
| [WMT23 paper](https://aclanthology.org/2023.wmt-1.54.pdf) | `2026-12-04` | ACL Anthology footer, CC BY 4.0 for this publication | `274c1548b75ad984e987005feba4c824a3630ccd01baec27e4e48c7db2838749` |
| [WMT23 correction](https://wmt-conference.github.io/wmt23-terminology-website/) | `2026-12-04` | No explicit license in the task notice | `083418765bb8d302a99761f50d5d251bafe1c3f15a3fb7f1d3f02adfc3310555` |
| [UFAL abstracts](https://lindat.mff.cuni.cz/repository/xmlui/handle/11234/1-4922) | `2026-12-04` | Record links CC BY 4.0 for this component | `9d960a8d49103f2894751a5b5e83fcad4926501b76d293e855ff8cd3b998af9a` |
| [MuchMore project page](https://muchmore.dfki.de/resources1.htm) | `2026-12-04` | No corpus license stated in the Exa extraction | `4558263ce9dfc1c8cc484461315e836ba5075740cf2ad844861a5b3e090216ce` |
| [BWB paper](https://aclanthology.org/2023.acl-long.435/) | `2026-12-04` | ACL Anthology footer, CC BY 4.0 for this publication. Ethical Considerations discusses fair use of annotated texts. | `ce7cc3adafb98884e95388aa904b8476a52d16a0ec0acbb1c2bd55c8eaa30ce6` |
| [BWB companion](https://github.com/EleanorJiang/BlonDe) | `af187136c6451a32fba0b93d17c960d3a76e4af1` | LICENSE is MIT for software and documentation. BWB/README.md describes annotations. | `6d011404b05438ed0c4494e372a1103cf3b5378d31efbe027d62e0cf0e509f04` |
| [WMT25 task FAQ](https://www2.statmt.org/wmt25/terminology.html) | `2026-12-04` | No separate license stated on the task page | `082713eb923b8471fcbfa9a115113f1399a4361bf7d3a0bf3dfbe1bb3eb2a1df` |
| [Stanza resource index](https://github.com/stanfordnlp/stanza-resources) | `101d0edc6fc05913d7f4ba3c1ab56f25ddb525fe` | No standalone license in tree, README.md links Stanza. See model cards. | `5dfd2f399a8e786a890b8f5bbd2a371c3ec8c00239d9f086d46cdb0baeae2877` |
| [Kiwi morphology model](https://pypi.org/pypi/kiwipiepy-model/0.22.1/json) | `2026-12-04` | Package metadata and installed METADATA state LGPL v3 | `f2ff59bab2dd5c9ad30bb0f1a9fe46407b6d593639c36a9eec9a5cbadffef286` |
| [Stanza en](https://huggingface.co/stanfordnlp/stanza-en) | `3485d1dd01841c4cace1834d8078395a6f5e4520` | README.md model card, Apache-2.0 | `c9b2fe01479628d5aaa4a0630e832ded8b2d76f987f6625d75e000e440a8fe94` |
| [Stanza ru](https://huggingface.co/stanfordnlp/stanza-ru) | `50b33a3ee872de67e1e7cf1d42ade1d4b15bb9f1` | README.md model card, Apache-2.0 | `c3afd1d3fb7529f2463956e412a143291a27cfb0536b03a3d3fdec2cc23f2a93` |

</details>

**Redistribution.** WMT25 covers its reference files and scoring code under the same non-commercial license. Give credit to the WMT25 Terminology Shared Task, link the license and identify adaptations if sharing excerpts. The proposed repository contents are download and analysis scripts, row IDs, hashes and aggregate results. Full texts, mappings, models and upstream scoring code stay in the ignored download or cache directories. [WMT25 license](https://github.com/wmt-conference/wmt25-terminology/blob/b8aedb75b0cb37e4533ead83607367b9fb44588c/LICENSE.txt)

Choi et al. license KUEST’s selection and original fields under CC BY 4.0. Game texts retain their component licenses. The release has 855 Cataclysm: Dark Days Ahead rows under CC BY-SA 3.0 and 941 Battle for Wesnoth rows labeled GPL-2.0. The companion notice specifies GPL-2.0-or-later for Wesnoth. Redistributing the data or a derivative requires the component notices, both license texts and credit to both game projects, with each record retaining its terms. The paper is separately available under the ACL Anthology’s CC BY 4.0 terms. `audit`, `fetch`. [KUEST licensing notice](https://github.com/Pseudo-Lab/KUEST/blob/f7647c2b8dfdb9af9bf4c4f3c6ea9380981984e1/licenses/DATASET-LICENSE.md)

Semenov et al.’s WMT23 card labels the collection only `cc`. Neither the Hub file tree nor the companion root supplies a blanket license. Rosa and Zouhar’s ÚFAL abstracts carry CC BY 4.0. The MuchMore project page identifies Springer medical abstracts without a corpus grant in the Exa extract reviewed. Direct curl access timed out. Jiang et al. discuss fair use for BWB’s annotated test release. Their repository’s MIT file covers software and documentation. Redistribution rights for the combined benchmark and submitted translations remain unverified. Keep WMT23 as a local diagnostic. `fetch`

## Findings

A term entry is one source key and its required target value in one scoring unit. Repetition across rows counts again. The distinct-pair column deduplicates literal source/target pairs across the direction and expands target alternatives. Track 2 repeats one annual dictionary on each chapter-length record. Across 5 annual files per direction, counting each glossary once gives 7,156 en → zh entries and 6,421 zh → en entries. The larger table counts below include the repetitions and precede the scorer’s eligibility check. `audit`

| Release / scoring unit | Direction | Rows | Rows with attached proper terms | Proper entries | Distinct literal pairs | Random entries | Command |
|---|---|---:|---:|---:|---:|---:|---|
| KUEST release, segment | en → ko_KR | 1,796 | 0 | 0 | 0 | — | `audit` |
| KUEST paper, glossary examples joined to release | en → ko_KR | 5 | 5 | 5 | 5 | — | `audit` |
| KUEST paper, separate sense examples | en → ko_KR | 8 | 8 | 8 | 8 | — | `audit` |
| WMT23, segment | de → en | 2,948 | 2,948 | 11,357 | 10,328 | 11,357 | `audit` |
| WMT23, segment | en → cs | 2,898 | 2,898 | 10,626 | 8,871 | 10,626 | `audit` |
| WMT23, segment | zh → en | 1,638 | 1,638 | 2,911 | 943 | 2,901 | `audit` |
| WMT25 Track 1, sentence | en → de | 500 | 500 | 543 | 297 | 615 | `audit` |
| WMT25 Track 1, sentence | en → es | 500 | 500 | 538 | 241 | 573 | `audit` |
| WMT25 Track 1, sentence | en → ru | 500 | 500 | 514 | 225 | 552 | `audit` |
| WMT25 Track 2, chapter | en → zh | 55 | 55 | 79,324 | 5,188 | 84,043 | `audit` |
| WMT25 Track 2, chapter | zh → en | 56 | 56 | 72,542 | 5,216 | 74,300 | `audit` |

| Release | Split, fields and attachment |
|---|---|
| KUEST | One evaluation suite in `KUEST.jsonl`. The Hub viewer calls its default split `train`. Fields are `dataset_id, doc_id, src_lang, tgt_lang, prompt, src_text, ref_text, source, license`. Of 331 TA rows, 264 concern glossary compliance and 67 concern polysemy. Every TA prompt is the same generic translation instruction. Neither the Hub file listing nor the companion Git tree at the pin contains the full canonical glossary or TA evaluator. Appendix glossary IDs join by suffix. The appendix sense IDs differ from the release IDs, so the check requires a unique English-text join. `audit`, `fetch` |
| WMT23 | HF `test.json` is one JSON array, test only, 7,484 rows. Fields are `langs, src, ref, hints, systems`. `hints.term` and `hints.rand` hold lists of dictionaries keyed by language code. `systems` maps team to available `base, rand, term` predictions. There are 9 null random lists, counted as empty. `audit` |
| WMT25 | Ranked test references in JSONL. Track 1 uses one file per pair. Track 2 uses yearly files, odd years for en → zh and even years for zh → en according to the official driver. Both have source and target language-code fields plus `proper, random, noterm`. Track 1 maps source strings to target strings. Track 2 maps them to lists of alternatives. The zh → en dictionaries contain 82,648 target forms. Every `noterm` dictionary is empty. `audit`, `fetch` |

**Short example rows.** Descriptions are abbreviated or paraphrased. Only individual term spellings are shown. The command prints the original row and its dictionary locally.

| Release / ID | Source and reference context | Published requirement | Command |
|---|---|---|---|
| KUEST glossary 001 | A processor used in electronics crafting | electronics → 전자기기 | `examples` |
| KUEST glossary 003 | Name of a solar backpack | backpack → 배낭 | `examples` |
| KUEST glossary 008 | Name of a damaged blade | blade → 칼날 | `examples` |
| WMT23 zh-en 00001 | A character’s name is part of a pun | 郝仁 → Hao Ren | `examples` |
| WMT23 en-cs 01630 | Abstract compares multilingual embeddings | Separate Czech phrases for the embeddings and their complementary strengths | `examples` |
| WMT23 de-en 04528 | Clinical abstract on treating hand injuries | Versorgung → treatment, with additional injury and outcome phrases | `examples` |
| WMT25 en-de, line 1 | UI color code identifies a space | space → Space | `examples` |
| WMT25 en-es, line 2 | User chooses a processing mode for a job | parallel processing → procesamiento paralelo, job → job | `examples` |
| WMT25 en-ru, line 1 | User opens the Notes pane | pane → область | `examples` |

**Scoring controls.** Maximum term success is 100%. For this check, “low” means at most 10% on source copies. This cutoff operationalizes the qualitative criterion in the brief. The unit column gives the denominator for each score. `audit`, `score`

| Metric and sample | Scoring units | Reference | Source copy | Command |
|---|---:|---:|---:|---|
| KUEST paper glossary, reconstructed TA rule | 5 segments | 5/5 (100%) | 0/5 (0%) | `score` |
| KUEST paper polysemy, same rule, diagnostic only | 8 segments | 8/8 (100%) | 0/8 (0%) | `score` |
| KUEST full glossary category | 264 segments, gold unavailable | not measured | not measured | `audit` |
| WMT23 zh → en, corrected lemma-regex, 32 seeded rows | 43 terms | 40/43 (93.02%) | 0/43 (0%) | `score` |
| WMT23 same rows, original paper’s surface fuzzy metric | 43 terms | 41/43 (95.35%) | 0/43 (0%) | `score` |
| WMT25 en → ru, seeded sanity prefix of 32 rows | 32 eligible terms | 32/32 (100%) | 0/32 (0%) | `score` |
| WMT25 en → ru, full selected 200 rows | 205 eligible terms | 205/205 (100%) | 0/205 (0%) | `score` |
| WMT25 en → zh, all chapter records | 5,865 eligible chapter/term entries | 96.99% | 0.49% | `score` |
| WMT25 zh → en, all chapter records | 5,291 eligible chapter/term entries | 95.84% | 2.24% | `score` |

**How the scores were obtained.** KUEST §5.1 describes a binary rule. First remove whitespace and punctuation and check for a target substring. On a miss, compare nominal lemmas. Our implementation uses Kiwi common nouns, proper nouns and foreign words, requiring a nonempty contiguous sequence in the noun stream. The paper leaves the analyzer and combination rule unspecified. All reference hits above came from the surface stage. A synthetic particle-insertion check exercises the fallback. Agreement with the authors’ scorer on natural morphological variants is **not measured**. [KUEST paper, §5.1 and Appendix D.1](https://aclanthology.org/2026.wmt-main.86.pdf)

For WMT23 the harness loads the organizers’ actual notebook functions, supplies the expected NumPy namespace, and passes the frozen rows directly. The original paper used surface fuzzy matching. The organizers switched to lemma-regex in their correction. Among the positive-control misses, row 01394 omits an article from the required English phrase, 00827 supplies another rendering of a character’s name, and 00787 lacks the required name in the reference. These rows remain in the denominator. `score`, `examples`. [Organizers’ correction](https://wmt-conference.github.io/wmt23-terminology-website/stats_description.txt)

For WMT25 the harness executes the published term-counting loops with the original Stanza processing choices and pinned local models. It bypasses the fixed-size submission driver and translation-quality metrics. In Track 1 the source term must occur as a case-insensitive surface or lemma substring. Of 206 proper entries in the demo, line 304 fails that gate because its key adds a modifier absent from the source. A hypothesis earns a hit when its required target occurs under either match rule. Track 2 first requires the source term and a reference alternative to occur. It then counts target occurrences against source occurrences, caps each ratio at one and averages over eligible entries. Even a reference can repeat the target fewer times than the source. `audit`, `score`, `examples`. [Official metric drivers](https://github.com/wmt-conference/wmt25-terminology/tree/b8aedb75b0cb37e4533ead83607367b9fb44588c/ranking)

The organizers’ published English-to-Russian results give an independent reason to use this pair. Among 17 systems with both modes on the full test, 16 improved with the proper dictionary and 1 tied. The median gain was **33.01 percentage points**, scoring both modes against the same proper terms. Those systems received glossary input through their own implementations. Their results establish that the benchmark can detect a glossary effect. `audit`. [WMT25 published scores](https://github.com/wmt-conference/wmt25-terminology/blob/b8aedb75b0cb37e4533ead83607367b9fb44588c/ranking/metric_track1/track1_score_dict.json)

## Answer key design

Freeze the source revisions and file hashes, [selection.json](../../data/checks/C/selection.json), scoring code and model pins, and the adapter’s matching rules before translation. The released row fixes the source text. The authors’ term entry fixes the acceptable target. References and scoring fields stay on the evaluation side.

- **English to Korean first.** Use every glossary row labeled in the paper. Keep the 8 polysemy examples as a separate diagnostic. A 200-row Korean candidate list is also fixed from the 264 glossary rows. It can become a benchmark after an author key joins to those IDs. Inferring terms from references would change who wrote the answer key. `audit`
- **English to Russian for the main comparison.** Among Track 1 rows with a nonempty `proper` dictionary, sort by SHA-256 of UTF-8 `seed + newline + id`, ascending, and take the first 200. The seed is `termline-C-v1`. The ID is the reference filename followed by `#` and its one-based line number. Apply the same rule using the released `doc_id` for Korean. Selection uses no reference or copy scores. `audit`
- **Paired evaluation.** Freeze the model version, decoding settings, source order, translation instruction and glossary revision. In the control arm translate directly. In the lookup arm expose a single term lookup by source text and languages, log the request and returned entries, and translate. For each language pair, index the union of the selected rows’ published mappings by case-folded source term. Return all targets for matching source keys, including overlapping keys. Use the Track 1 source matcher for Russian and case-insensitive English substring matching for the Korean illustrations. Withhold row IDs, references and the evaluator’s choice among competing targets. Score both outputs against the same row-specific key. Report per-language scores, the absolute difference in percentage points and paired uncertainty by resampling segments with all their terms together. Keep missed lookups in the lookup-arm denominator.
- **WMT23 alternate.** The manifest also fixes 200 zh → en rows using the same hash rule and a one-based original JSON-array index. This is a local alternative with unresolved redistribution rights. It is outside the proposed combined run. `audit`

**Cost estimate.** Each segment uses one direct model call plus a tool-selection call and a final translation call. Each lookup-arm segment makes one additional MCP server request. Tokens are estimates using UTF-8 bytes divided by 4, rounded up per string, and reference length as a proxy for output length. The budget assumes 60 instruction tokens, 80 schema tokens, 16 tokens of argument framing plus the source, and 8 tokens of response framing plus serialized glossary pairs. The final model input includes the preceding tool context. For the conditional Korean sample, allow 24 response-content tokens for the unknown glossary. Longer candidate lists or retries would increase the estimate. No LLM was called. `audit`

| Scenario | Segments | Model calls | MCP requests | Input tokens, both arms | Output tokens, both arms | Command |
|---|---:|---:|---:|---:|---:|---|
| Published Korean glossary examples | 5 | 15 | 5 | 2,050 | 233 | `audit` |
| WMT25 en → ru | 200 | 600 | 200 | 86,452 | 17,984 | `audit` |
| **Ready combined demo** | **205** | **615** | **205** | **88,502** | **18,217** | `audit` |
| Conditional Korean sample alone | 200 | 600 | 200 | 93,836 | 17,117 | `audit` |
| WMT23 local alternate alone | 200 | 600 | 200 | 105,171 | 32,291 | `audit` |

## Intentional keep cases, confounds and risks

- Keeping an English form can be correct. The German sample explicitly requires “Space” and the Spanish sample requires “job”. WMT25 includes 106 case-insensitive same-spelling proper entries in en → de and 18 in en → es, versus 0 in en → ru. A copy can earn legitimate credit. Choosing Russian makes the negative control easier to interpret. `examples`, `audit`
- The Russian demo has 0 repeated source sentences but 16 case-folded source keys with multiple target forms across selected rows. Replacing all occurrences with one global synonym can lower adherence. The oracle remains the authors’ per-row requirement. The Korean sense examples illustrate the same issue with “bat” or “charge”. `audit`
- Term success measures presence. A fluent synonym can miss, an unrelated substring or a glossary appended to a poor translation can hit. Keep a separate translation-quality readout and inspect disagreements. WMT23’s fuzzy and corrected metrics also disagree on a reference. The Korean appendix examples are illustrative and all produce surface hits, which limits generalization.
- A source copy tests the scorer’s range. The paired model control measures what ordinary translation already gets right. Public references may be familiar to the model, so report paired gains and lookup logs. Neither real translation quality nor the size of a termline MCP effect has been measured.

## Next steps

| Action | Person-hours, estimate | Command |
|---|---:|---|
| Obtain the authors’ glossary-compliance mapping with release IDs and use terms. Check joins and duplicates against the frozen Korean candidates. | 2, after availability | `audit` |
| Compare the rebuilt Korean rule with author code or labeled scorer outputs on spacing, particles, inflections and multiple-term cases. Record unresolved differences. | 2 | `audit` |
| Connect both translation arms to the frozen benchmark and implement paired reporting. Model execution is separate from this data check. | 2 | `audit` |

## Reproduce

Run from the repository root with Git, curl, Python and Poppler’s `pdftotext` available. The sources and inventory scripts use the standard library. The scorer declares its exact direct dependencies as uv script metadata. Stanza runs locally on CPU with network downloading disabled.

```sh
export HF_HOME="$PWD/.hf" UV_CACHE_DIR="$PWD/.uv-cache" XDG_CACHE_HOME="$PWD/.cache"
fetch() { python3.12 scripts/data_checks/C_sources.py; }
audit() { python3.12 scripts/data_checks/C_audit.py; }
score() { uv run --python python3.12 scripts/data_checks/C_score.py; }
examples() { python3.12 scripts/data_checks/C_audit.py --examples; }

fetch
audit
score
examples
```

| Local command | Measured elapsed time |
|---|---:|
| `fetch`, pinned inputs already on disk | 0.5 s |
| `audit`, full inventory and selection | 0.8 s |
| `score`, local CPU with dependencies installed | 65.0 s |
| `examples`, local inspection | 0.6 s |

A fresh network install and download end to end is **not measured**. The source checker reports changes to dated landing-page HTML separately and requires matching hashes for the metric inputs. The optional MuchMore Exa extract is research provenance and can be absent on a fresh run. The individual scorer package versions, Kiwi model hashes, counters and mismatch IDs are in [scores.json](../../data/checks/C/scores.json). Counts, selection assumptions and cost components are in [inventory.json](../../data/checks/C/inventory.json).
