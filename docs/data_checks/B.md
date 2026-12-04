# Kubernetes terminology in English and Korean

## 1. Question

Did Korean pages retain old cluster or access-control terminology after the English source changed? Can a later contributor edit identify the exact Korean passage that needed updating, while literal names and historical references remain useful controls?

## 2. Verdict

**GO.** The published Korean docs lagged English in both rename families. The reviewed subset contains 85 passages in 28 Korean files, and the independent upstream edits supply the target wording. The blog contributed no scored pairs. `python3 scripts/data_checks/B_report.py`

The review threshold uses confirmed non-blog literals in the sample. The larger rule count is an inventory.

Reviewer note (2026-12-05): GO stands, with four limits to carry into the design. (1) Concentration: 28 of the 85 scored rows come from one page (`highly-available-master.md`, later `highly-available-control-plane.md`), so report file-macro scores next to row counts. (2) The live demo is thin: only 2 Korean passages are stale at HEAD; the strength is the 85 historical fixes, replayed at their recorded revisions. (3) The whitelist family has 9 rows from 2 files, all paraphrases, so exact-term matching cannot score it. (4) Eligibility and cross-language pairing were decided by this check, and the keep rules were corrected on the same audit sample; the Korean replacement text itself comes from upstream contributors. Spot checks: rerunning `B_key.py` and `B_audit.py` reproduced `ko_fix_commits.csv` and `keep_audit.csv` byte for byte; two randomly drawn scored rows (commits `e93092524a`, `f604a4b60a`) match the published GitHub patches. Counting distinct `eval_path` values gives 29 scored files; the 28 above counts the Korean path after renames.

| Criterion | Threshold | Measured | Pass/fail | Command |
|---|---|---|---|---|
| Korean answer key | ≥30 rows and ≥15 files | 85 rows, 28 files | Pass | `python3 scripts/data_checks/B_key.py` |
| Non-blog keeps a blind edit would damage | ≥10 occurrences | 13 checked, 510 classified as branch/URL, flag or key | Pass | `python3 scripts/data_checks/B_audit.py` and `python3 scripts/data_checks/B_counts.py` |
| Reuse | Attribution permitted | CC BY 4.0 | Pass | `python3 scripts/data_checks/B_report.py` |

## 3. Sources

The observed upstream HEAD was `d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f` on 2026-12-04 UTC. Full download URLs and individual SHA-256 digests, including license texts and author lookups, are in [source_files.csv](../../data/checks/B/source_files.csv). `python3 scripts/data_checks/B_report.py`

| Name and URL | Revision | License read | SHA-256 or manifest |
|---|---|---|---|
| [Website](https://github.com/kubernetes/website/tree/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f) | `d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f` | [CC BY 4.0](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/LICENSE) | `d4485548712ee5625f4468f96fb02a8b13c3bc55518e605dee1103abcc18b9ef` |
| [Korean localization glossary](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/content/ko/docs/contribute/localization_ko.md) | Website HEAD | Website LICENSE | `47a0ccaf5ab0afc751963a8bbc4bf6ecd809174915d326e0424aedeabe3120a6` |
| [Kubeadm removal announcement](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/content/en/blog/_posts/2022/kubernetes-1-24-removals-and-deprecations.md) | Website HEAD | Website LICENSE | `ba1f885a3445e5e76c8551119b18b57b0ce008a744de4133de724a08046eeff1` |
| [WG Naming recommendations](https://github.com/kubernetes/community/tree/66c4e8d5510591da8a44b1c30b4e8aa140607891/sig-architecture/naming/recommendations) | `66c4e8d5510591da8a44b1c30b4e8aa140607891` | Apache-2.0, community/LICENSE | `fe70052a9c1252f82943b995eb4bbdecbd5cc30f1b3c283711746a13515a10cb` |
| [KEP-2067](https://raw.githubusercontent.com/kubernetes/enhancements/a08f18b475dbb440bbd38ff85f6be89a273fbfe1/keps/sig-cluster-lifecycle/kubeadm/2067-rename-master-label-taint/README.md) | `a08f18b475dbb440bbd38ff85f6be89a273fbfe1` | Apache-2.0, enhancements/LICENSE | `548e6e2bb0855481b668c91a039609a492901521ed3f0198cdd4e11666fe9fd6` |
| [Website issue](https://github.com/kubernetes/website/issues/21621) | fetched 2026-12-04 UTC | No separate issue license stated, facts only | `c6491a98ad1e17b0e755a544beaec297223fc6642e43a5164dfa8dfba1ebc8cf` |
| [GitHub commit author metadata](https://api.github.com/repos/kubernetes/website/commits?sha=20b88e92c0d4f1e010aec481027a99fd0935b577&per_page=1) | 11 pinned commit lookups | Facts only | Individual hashes in source_files.csv |

The website manifest in `data/raw/kubernetes/manifest.tsv` lists path and Git blob ID. The smaller [path list](../../data/checks/B/manifest_paths.csv.gz) travels with the results. The community and enhancements manifests list each pinned file and its SHA-256. Both sides of every quoted Korean edit had a CC BY 4.0 repository license. Exa located the primary material. The measurements use Git objects and the downloaded primary records.

Policy chronology and observed usage. `python3 scripts/data_checks/B_sources.py` and `python3 scripts/data_checks/B_report.py`

| Source | What changed | What survives |
|---|---|---|
| Issue opened 2020-06-10 | Requested whitelist → allowlist and explicitly permitted an allowed/denied rewrite. Its master/slave suggestion was tentative. | API compatibility and historical names need separate evidence. |
| WG Naming, 2020-10-16 | Use control plane for the whole and the specific component or role when appropriate. | Direct references to actual fields, flags, commands and Git branches may retain their spelling. |
| WG Naming, 2020-12-01 | Recommends allowlist/denylist or an allowed/denied prefix. | A grammatical paraphrase can satisfy the guidance. |
| KEP-2067, stages 1.20 / 1.24 / 1.25 / 1.26 | Stage 1 added the parallel control-plane label and CoreDNS toleration. Stage 2 retired the master label on new nodes and added the new taint. Stages 3 and 4 targeted removal of the old taint and CoreDNS toleration. | The KEP records implementable milestones. The 1.24 blog independently confirms the label change on new clusters. Old keys still identify earlier releases and migration instructions. |
| Korean localization guide | The table includes control plane → 컨트롤 플레인 and master → 마스터. Neither allowlist nor whitelist has a glossary entry. | The system-metrics page uses 허용 목록, including the English gloss allow-list. The historical fixes also use 목록 with a qualifying phrase. |

## 4. Findings

**Yearly snapshots.** Each cell gives distinct files / occurrences of any old spelling. Midnight UTC on January 1 uses the last default-branch first-parent revision by that instant. The CSV also gives each SHA, corpus denominator and every individual term for every snapshot. `python3 scripts/data_checks/B_counts.py`

| Snapshot | EN docs | KO docs | EN blog | KO blog |
|---|---|---|---|---|
| 2020-01-01 | 217 / 869 | 76 / 327 | 189 / 854 | 0 / 0 |
| 2021-01-01 | 197 / 690 | 123 / 461 | 232 / 1025 | 0 / 0 |
| 2022-01-01 | 202 / 538 | 116 / 329 | 266 / 1140 | 2 / 4 |
| 2023-01-01 | 194 / 485 | 116 / 294 | 314 / 1294 | 2 / 4 |
| 2024-01-01 | 198 / 459 | 121 / 319 | 351 / 1434 | 2 / 4 |
| 2025-01-01 | 200 / 449 | 123 / 324 | 384 / 1600 | 2 / 4 |
| 2026-01-01 | 196 / 431 | 126 / 318 | 435 / 1752 | 3 / 10 |
| HEAD | 170 / 358 | 119 / 303 | 468 / 1838 | 8 / 29 |

**HEAD by spelling.** Files / occurrences in raw text, including examples, metadata and links. The 마스터 노드 count is nested within 마스터. `python3 scripts/data_checks/B_counts.py`

| Spelling | EN docs | KO docs | EN blog | KO blog |
|---|---|---|---|---|
| master | 169 / 354 | 110 / 278 | 468 / 1836 | 8 / 29 |
| whitelist | 4 / 4 | 0 / 0 | 2 / 2 | 0 / 0 |
| 마스터 | 0 / 0 | 20 / 25 | 0 / 0 | 0 / 0 |
| 마스터 노드 | 0 / 0 | 1 / 3 | 0 / 0 | 0 / 0 |
| 화이트리스트 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| control plane | 324 / 1405 | 56 / 109 | 144 / 452 | 0 / 0 |
| 컨트롤 플레인 | 0 / 0 | 143 / 528 | 0 / 0 | 6 / 20 |
| allowlist | 15 / 77 | 1 / 1 | 7 / 21 | 0 / 0 |
| 허용 목록 | 0 / 0 | 1 / 2 | 0 / 0 | 1 / 1 |
| 허용리스트 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

Docs denotes all text under the language root outside its top-level blog directory. Counts include Markdown, HTML, YAML and other text assets. Binary media are outside the text denominator. English literals use case-insensitive ASCII word boundaries so Hangul particles can follow them. Korean forms allow horizontal space. The English successor columns pool space and hyphen spellings, with allowlist also accepting the joined form. Case variants are pooled. [All snapshot counts](../../data/checks/B/snapshots.csv)

**When the last plain use disappeared.** Each lag is the Korean default-branch integration day minus the English integration day in UTC. `python3 scripts/data_checks/B_history.py` and `python3 scripts/data_checks/B_report.py`

| Area / family | Matched text paths | Both removals dated | KO later / same / earlier | Median days | Min–max days | KO present, EN clean |
|---|---|---|---|---|---|---|
| docs / master | 800 | 28 | 28 / 0 / 0 | 29.0 | 10–567 | 2 |
| docs / whitelist | 800 | 1 | 1 / 0 / 0 | 2287 | 2287–2287 | 0 |
| blog / master | 9 | 0 | 0 / 0 / 0 | n/a | n/a | 0 |
| blog / whitelist | 9 | 0 | 0 / 0 / 0 | n/a | n/a | 0 |

The [paired-path table](../../data/checks/B/path_lags.csv.gz) records both integration SHAs and dates, and the matching contributor edit SHA where uniquely identifiable. A clean page at creation has no removal date. The current exact-path lifetime starts again after deletion and recreation. The path calculation includes English plurals and whitelist inflections, applies the context rules, and counts editable example comments. Blog location alone does not suppress a plain mention for this calculation. A rewrite or deletion of a paragraph can end a file’s exposure without supplying a passage-level rename. Each classified path family has its own row, including unobserved, still-present and media states.

**Current Korean passages.** Each line was checked against its same-path English page. `python3 scripts/data_checks/B_report.py`

| Area | Korean path and line | English line | Interpretation |
|---|---|---|---|
| docs | `content/ko/docs/concepts/storage/persistent-volumes.md` L66 | 97 | Korean still assigns PVC binding to the master. |
| docs | `content/ko/docs/reference/glossary/control-plane.md` L24 | 24 | English marks masters as historical. Korean says the hosts are called 마스터 today. Preserve the shortcode target. |

The glossary divergence has no measured English removal event. English introduced that explanation in the past tense. No blog path passed the stale screen.

**Examples of published fixes.** Both change dates are default-branch integration days. `python3 scripts/data_checks/B_key.py` and `python3 scripts/data_checks/B_report.py`

| Area | Family | Korean page | English landed | Korean landed | Days | Changed passage |
|---|---|---|---|---|---|---|
| docs | master | nodes.md | 2022-02-23 | 2022-07-08 | 135 | 마스터로부터 분할 → 컨트롤 플레인으로부터 분할 in the zone-partition explanation. |
| docs | whitelist | pod-security-policy.md | 2020-06-10 | 2020-06-27 | 17 | The list of allowed volume types became 허용되는 볼륨 유형의 목록. |
| docs | whitelist | network-policies.md | 2020-06-10 | 2026-09-14 | 2287 | The ingress bullet now describes rules that are allowed. |

The Pod Security Policy page supplies historical evidence even though it no longer exists at HEAD. Only NetworkPolicy contributes to the whitelist lag table for surviving paired paths.

## 5. Answer key design

Freeze `use=score` in [ko_fix_commits.csv](../../data/checks/B/ko_fix_commits.csv). These are old Korean-side lines that existed at `eval_rev`, the default-branch revision immediately before the Korean integration. The reviewed English edit had already landed. The old line disappeared and the new line was present when the Korean change reached the default branch. `python3 scripts/data_checks/B_key.py`

| Area / family | Recorded rows | Scored rows | Distinct scored files | Distinct scored KO commits |
|---|---|---|---|---|
| docs / master | 99 | 76 | 26 | 22 |
| docs / whitelist | 9 | 9 | 2 | 2 |
| blog / master | 0 | 0 | 0 | 0 |
| blog / whitelist | 0 | 0 | 0 | 0 |

The full CSV has 108 candidate rows with paired source evidence across 30 paths. Restricting to master wording outside example comments still gives 71 rows in 23 files. The largest page supplies 30 scored lines. The context rows include literal migrations, a repeated patch, a replacement page published alongside its predecessor, and wording edited again in staging. All 9 whitelist rows are permitted-wording paraphrases. The literal-pair scan found zero Korean edits to an exact allowlist spelling. `python3 scripts/data_checks/B_key.py`

The extractor compares changed lines inside each Git edit block, requires fewer old and more new mentions, then pairs by normalized text similarity. Inspection of both language diffs removed coincidental co-edits and recovered reflow, a separately created replacement page, and whitelist paraphrases. Git rename detection handled simultaneous moves. The broader pass checked same-path edits outside the block and novel merge-result blobs. Upstream contributors supplied the text changes. This check supplied the cross-language alignment, eligibility decisions and keep labels. The handle identifies the primary Git author. Squashed translations can have additional co-authors.

Score a prediction on `(eval_rev, eval_path, eval_line, family)`. A rename on that exact input is a true positive. Keep, unrelated, review or no result on a scored positive is a miss. Report positive recall overall, per family and macro-averaged by file. Score literal preservation separately on reviewed controls. Full-corpus precision is **not measured** because unlabelled passages have no negative judgment. Keep entire pages, renamed predecessors and copied examples in the same split. Hide future Korean diffs, the after lines and their SHAs at inference.

## 6. Intentional keep cases, confounds and risks

**HEAD rule inventory.** The keep ratio is branch/URL + flag + API key + code + identifier + history divided by all old matches. Unrelated is its own graph decision. `python3 scripts/data_checks/B_counts.py` and `python3 scripts/data_checks/B_report.py`

| Rule | EN docs | KO docs | EN blog | KO blog |
|---|---|---|---|---|
| branch/url | 245 | 233 | 1488 | 29 |
| flag/option | 4 | 2 | 7 | 0 |
| api key | 17 | 9 | 11 | 0 |
| code | 37 | 32 | 111 | 0 |
| identifier | 8 | 3 | 16 | 0 |
| history | 2 | 2 | 195 | 0 |
| unrelated | 10 | 4 | 10 | 0 |
| plain | 35 | 18 | 0 | 0 |
| Keep / all | 313/358 (87.4%) | 281/303 (92.7%) | 1828/1838 (99.5%) | 29/29 (100.0%) |

Rules use the exact match position within the line. A label key inside a shell snippet keeps its API classification, and a branch inside a link keeps its URL classification. Code includes fenced or inline literals and text assets such as manifests. Plain explanatory comments can still qualify as wording. The blog/history fallback labels otherwise unclassified blog prose as historical, which inflates the broad blog keep count.

The broad keep ratios were docs **594/661 (89.9%)**, blog **1857/1867 (99.5%)**, all **2451/2528 (97.0%)**. `python3 scripts/data_checks/B_report.py`

**Seed-zero context audit.** Uniform draw from sorted path, line and column. I inspected the marked occurrence and neighboring lines. The first-pass predictions were retained. Corrections to the flag and identifier rules reused this sample, so the final-rule figures are in-sample checks. `python3 scripts/data_checks/B_audit.py`

| Area | First exact category | Final exact category | First keep precision | Final keep precision |
|---|---|---|---|---|
| docs | 15/16 (93.8%) | 16/16 (100.0%) | 14/14 (100.0%) | 15/15 (100.0%) |
| blog | 30/34 (88.2%) | 33/34 (97.1%) | 32/33 (97.0%) | 32/33 (97.0%) |
| all | 45/50 (90.0%) | 49/50 (98.0%) | 46/47 (97.9%) | 47/48 (97.9%) |

Exact category agreement is micro-precision across all assigned categories. Keep precision uses only predicted keeps as the denominator. Source links dominate this draw. The first pass mistook hyphenated names for flags. The final error is present-tense “multi-master” guidance in a blog classified as history. The [annotated draw](../../data/checks/B/keep_audit.csv) includes both predictions, the reference class and a reason for every position.

Replacing `/blob/master/` changes a Git ref in a URL. Replacing `--master` changes the argument passed to a binary. Replacing `node-role.kubernetes.io/master` in a historical toleration changes which nodes it matches. Rule counts describe the text at the pinned revision. URL reachability, flag support in each binary version and private author intent were **not measured**. A code example can contain a comment worth translating. An old blog post can contain current advice. [All positions and rules](../../data/checks/B/head_occurrences.csv.gz)

Exact path pairing misses translations with different filenames, especially dated blog posts. The scan starts before the Korean tree appears at the shallow boundaries. Unmerged work, unrecognized copy histories, misspellings such as 컨트롤 플래인, and continuity across heavily rewritten pages can escape matching. Elapsed publication days include review queues, release batching and merged maintenance branches. Time spent translating is **not measured**.

## 7. Next steps

- **1 hour, estimate.** Package the scored inputs at their recorded revisions and reserve whole page families for evaluation.
- **1 hour, estimate.** Have a second bilingual reviewer inspect paraphrases and repeated templates before using them in the public demo.
- **2 hours, estimate.** Add a fresh, stratified keep sample covering flags, keys, IDs and dated prose, then score the baseline and graph query.

## 8. Reproduce

From the project root, run `python3 scripts/data_checks/B_run.py`. It makes the shallow, blob-filtered sparse clone, fetches only required text history and public source records, then runs inventory, snapshots, both history screens, author lookup, key verification, the audit and this report. The analysis uses the pinned SHA even if the upstream branch advances.

Measured warm-cache replay through the audit took **204.0 seconds**. History took 73.4 seconds and passage verification 85.5 seconds. Cold network time for the initial acquisition was **not measured**. Measured with `python3 scripts/data_checks/B_run.py`.

For the annual per-term detail use `data/checks/B/snapshots.csv`. Decompress a `.csv.gz` with `gzip -dc`. Decode percent escapes in public path fields before Git lookup. Source lines are one-based. All dates use UTC. The hashes, upstream text attribution and licensing are recorded alongside the data.
