# Kubernetes localization and English rename evidence

## 1. Question

When Kubernetes contributors changed the cluster node-role term *master* to *control plane*, which translations kept the old wording, which later edits supply an independent answer, and can a single source revision support a multilingual demo? The English comparison asks whether the same upstream history offers readable rename and keep decisions.

## 2. Verdict

**GO for the multilingual demo and the English answer key.** Later fixes occur in 10 of the 15 newly examined localizations, and 8 meet every demo criterion. The published English changes yield 110 rename lines in 31 files and 58 inherited keep positions in those files. `python3 scripts/data_checks/D_results.py`, `python3 scripts/data_checks/D_english.py` and `python3 scripts/data_checks/D_report.py`.

| Criterion | Threshold | Measured | Pass/fail |
| --- | --- | --- | --- |
| Passage evidence | ≥10 later lines in ≥5 files, or ≥5 confirmed stale lines | 9/15 localizations | 9 pass / 6 fail |
| Local wording | Team glossary entry or ≥80% for one form | 13/15 localizations | 13 pass / 2 fail |
| License | CC BY 4.0 | Website LICENSE, checked at scored revisions | Pass |
| Multilingual demo | ≥2 non-Korean localizations pass all three | 8 — de, fr, id, it, ja, pl, ru, zh-cn | Pass |
| English contributor renames | ≥30 lines in ≥10 files | 110 lines in 31 files | Pass |
| English retained controls | ≥10 inherited occurrences in those files | 58 | Pass |

## 3. Sources

| Source | URL | Revision | License read | SHA-256 |
| --- | --- | --- | --- | --- |
| Kubernetes documentation and its localization teams | [Git tree](https://github.com/kubernetes/website/tree/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f) | `d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f` | [CC BY 4.0](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/LICENSE) | Object manifest `18fe9ef2975d7330538a193b5728e3e215253b4c26bdd45c9fe0a9d94d10dbdf` |
| Analyzed path list | [Compressed manifest](../../data/checks/D/manifest_paths.csv.gz) | Same pin and ancestors | Website LICENSE | `f95b184bba464b1c78f0bc8a63c295ade5a90e753f7026401893d2a40389b20e` |
| Website license | [LICENSE](https://github.com/kubernetes/website/blob/d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f/LICENSE) | d1d4cc6b9a60eb78e6943a64cea4b2da99ae0f4f | Attribution 4.0 International | `9ba9550ad48438d0836ddab3da480b3b69ffa0aac7b7878b5a0039e7ab429411` |
| GitHub commit authors and associated PRs | [Exact public URLs and individual hashes](../../data/checks/D/author_sources.csv) | One pinned commit per lookup | Public attribution facts only | Per response in source table |
| Korean comparison | [Check B](B.md) | B report for the same pin | Project report citing website LICENSE | `1ad91550b662cdaee9dec6ffbeaf5f70141a185b157670d836cf077e1d1fa2ab` |

Git evidence comes from a shallow, blob-filtered clone. The complete path and blob-ID manifest is `data/raw/kubernetes-D/analyzed.tsv`. The manifest script also reads the repository license at 308 distinct source, input and publication revisions. Exa located the Polish guide. All glossary entries and measurements below use the pinned Git files. `python3 scripts/data_checks/D_manifest.py`.

## 4. Findings

**All localization directories.** Pages are Markdown or HTML. Docs and blog count their named subtrees. Other includes top-level, training, community and release pages. Paired text also includes examples and other recognized text assets at identical English-relative paths. The side column counts literal whitelist-family spellings in paired local text outside HTML comments, including code and links. `python3 scripts/data_checks/D_current.py`.

| Directory | Docs pages | Blog pages | Other pages | Paired pages | Paired text paths | Aligned / English control-plane lines | Whitelist |
| --- | --- | --- | --- | --- | --- | --- | --- |
| bn | 106 | 3 | 24 | 115 | 463 | 10/69 | 0 |
| de | 142 | 2 | 15 | 128 | 129 | 13/126 | 0 |
| en | 1735 | 785 | 24 | 2544 | 2987 | source | source |
| es | 270 | 3 | 19 | 249 | 291 | 21/207 | 1 |
| fa | 164 | 0 | 21 | 184 | 186 | 14/82 | 0 |
| fr | 375 | 1 | 15 | 362 | 447 | 52/357 | 0 |
| hi | 115 | 0 | 7 | 112 | 377 | 7/40 | 0 |
| id | 294 | 2 | 10 | 254 | 352 | 17/304 | 2 |
| it | 61 | 1 | 14 | 65 | 72 | 11/69 | 0 |
| ja | 605 | 47 | 19 | 633 | 873 | 71/628 | 0 |
| ko | not measured | not measured | not measured | not measured | 800 non-blog + 9 blog (B) | not measured | not measured |
| pl | 81 | 0 | 7 | 86 | 89 | 22/65 | 0 |
| pt-br | 366 | 8 | 12 | 306 | 384 | 32/225 | 0 |
| ru | 162 | 1 | 16 | 151 | 241 | 22/104 | 1 |
| uk | 595 | 100 | 19 | 711 | 756 | 70/474 | 1 |
| vi | 227 | 1 | 15 | 230 | 234 | 26/164 | 0 |
| zh-cn | 1703 | 364 | 79 | 1981 | 2415 | 129/1177 | 2 |

**Language ranking.** Sorted by eligibility, then the number of verified later files and confirmed current passages. The rate counts aligned English control-plane lines containing the most frequent local form. The glossary column requires a team translation entry or an explicit team rule adopting its reference glossary. Lag is the difference between UTC integration days, summarized across later lines. `python3 scripts/data_checks/D_results.py`, `python3 scripts/data_checks/D_english.py` and `python3 scripts/data_checks/D_report.py`.

| Language | Old role forms | Control-plane forms | Top form / aligned | Team glossary | Stale now | Later lines | Files | Median days | Max days | Demo |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ja · Japanese | マスター / master | コントロールプレーン | 71/71 (100.0%) | yes | 18 | 22 | 9 | 247.5 | 869 | Yes |
| zh-cn · Simplified Chinese | master / 主节点 / 主控节点 | 控制平面 / 控制面 / control plane | 74/129 (57.4%) | yes | 2 | 12 | 7 | 830.0 | 2268 | Yes |
| pl · Polish | master / master (declined) / węzeł główny | warstwa sterowania / control plane | 21/22 (95.5%) | yes | 1 | 15 | 7 | 143 | 554 | Yes |
| id · Indonesian | master | control plane / bidang kontrol | 16/17 (94.1%) | no | 36 | 13 | 4 | 74 | 368 | Yes |
| fr · French | master / maître | plan de contrôle / control plane | 44/52 (84.6%) | no | 23 | 27 | 4 | 2450 | 2541 | Yes |
| de · German | master | control plane / Steuerebene / Steuerungsebene | 13/13 (100.0%) | no | 11 | 15 | 4 | 1356 | 1558 | Yes |
| it · Italian | master / nodo principale | control plane / piano di controllo | 11/11 (100.0%) | no | 14 | 6 | 1 | 160.0 | 160 | Yes |
| ru · Russian | мастер / ведущий узел / главный узел / master | управляющий слой / control plane / плоскость управления | 22/22 (100.0%) | no | 10 | 2 | 1 | 773.0 | 773 | Yes |
| pt-br · Brazilian Portuguese | master / mestre | Camada de Gerenciamento / control plane / plano de controle | 27/32 (84.4%) | yes | 2 | 10 | 2 | 367.0 | 845 | No |
| es · Spanish | máster / maestro / master | Plano de Control / nodo controlador | 12/21 (57.1%) | no | 21 | 4 | 1 | 1497.0 | 1497 | No |
| bn · Bengali | master | কন্ট্রোল প্লেন / control plane / নিয়ন্ত্রণ প্যানেল | 9/10 (90.0%) | no | 0 | 0 | 0 | — | — | No |
| fa · Persian | master | control plane | 14/14 (100.0%) | no | 0 | 0 | 0 | — | — | No |
| hi · Hindi | मास्टर | कंट्रोल प्लेन / कण्ट्रोल प्लेन / control plane | 5/7 (71.4%) | no | 0 | 0 | 0 | — | — | No |
| uk · Ukrainian | майстер / master | панель управління / control plane | 68/70 (97.1%) | yes | 0 | 0 | 0 | — | — | No |
| vi · Vietnamese | master | control plane / tầng điểu khiển / Tầng điều khiển | 26/26 (100.0%) | no | 0 | 0 | 0 | — | — | No |
| ko (B) | 마스터 | 컨트롤 플레인 | not measured | yes | 2 | 76 | 26 | 29.0 (path) | 567 (path) | comparison |

Korean figures are transcribed from B. Its 85 lines in 28 files pool both families. The master-only key has 76 lines in 26 files. B's median of 29.0 and maximum of 567 days describe terminal **file removals**. The other languages' lag columns describe matched **line edits**. A dash means no verified later line on which to measure lag. `python3 scripts/data_checks/D_report.py`.

The aligned-line denominator is independent of the chosen local spelling. Pairs use unique shared glossary IDs, links, heading IDs or title fields, plus short equal-length intervals between identical nonblank lines with matching line types. Hidden English source comments and link destinations do not vote. A bilingual line can support two forms. The sample favors structured sections and glossaries. Spanish uses *plano de control* for the cluster concept and *nodo controlador* in node instructions, so a single spelling misses the threshold. `python3 scripts/data_checks/D_current.py` and `python3 scripts/data_checks/D_results.py`. [Aligned line coordinates](../../data/checks/D/aligned_lines.csv.gz).

**Which wording is authorized?** The exact entries below come from contributor guides. The Indonesian cell contains a placeholder. The Japanese guide directs writers to its localized reference glossary. Other localized reference glossaries provide named examples, and their titles alone do not count as team translation policy here. `python3 scripts/data_checks/D_results.py`.

| Team | Pinned path and line | Exact source entry |
| --- | --- | --- |
| id | `content/id/docs/contribute/localization_id.md` L185 | \| Control Plane \| ... \| ... \| ... \| |
| id | `content/id/docs/contribute/localization_id.md` L239 | \| Master \| Master \| Tetap, Master juga adalah Master dalam Bahasa \| https://kbbi.kemdikbud.go.id/entri/master \| |
| pl | `content/pl/docs/contribute/localization-pl.md` L47 | control plane \| warstwa sterowania |
| pt-br | `content/pt-br/docs/contribute/localization_pt-br.md` L80 | \| control plane                                \| camada de gerenciamento                     \| |
| uk | `content/uk/docs/contribute/localization_uk.md` L76 | control plane \| панель управління \| |
| uk | `content/uk/docs/contribute/localization_uk.md` L77 | control-plane node \| вузол панелі управління \| |
| uk | `content/uk/docs/contribute/localization_uk.md` L107 | master \| master \| |
| zh-cn | `content/zh-cn/docs/contribute/localization_zh.md` L390 | - control plane，控制平面，或控制面 |
| zh-cn | `content/zh-cn/docs/contribute/localization_zh.md` L440 | - master node，主控节点 |
| ja | `content/ja/docs/contribute/localization.md` L114 | 1. \[APIリソースの一覧](/docs/reference/kubernetes-api/)または\[標準化用語集](/docs/reference/glossary/?all=true)に対象の用語が掲載されている場合は、掲載されている用語で表記します。 |
| ja | `content/ja/docs/reference/glossary/control-plane.md` L2 | title: コントロールプレーン |

Translated reference glossary titles are also recorded. The columns give the exact front-matter title under each language’s `docs/reference/glossary/control-plane.md` and `master.md`. Blank entries mean that the same-path file was absent at the pin. `python3 scripts/data_checks/D_results.py`. [Paths, exact entries and line numbers](../../data/checks/D/guide_entries.csv).

| Language | Control plane title | Master title |
| --- | --- | --- |
| bn | কন্ট্রোল প্লেন | — |
| de | Control Plane | Master |
| es | — | — |
| fa | Control Plane | Master |
| fr | Plan de Contrôle | Master |
| hi | कंट्रोल प्लेन (Control Plane) | — |
| id | Control Plane | — |
| it | Control Plane | Master |
| ja | コントロールプレーン | — |
| pl | — | — |
| pt-br | Camada de gerenciamento | — |
| ru | Управляющий слой (Control Plane) | — |
| uk | Панель управління | Master |
| vi | Control Plane | Master |
| zh-cn | 控制平面（Control Plane） | Master |

For each attested form the evidence table gives its source revision, path, line, observed spelling, and separate numerator and denominator for aligned usage and verified local edits. Old-role usage is often measurable only in historical fixes or in an explicit historical definition. Every counted edit has a recoverable before and after line. [Form-level evidence and rate](../../data/checks/D/form_evidence.csv). [Reviewed local history](../../data/checks/D/local_fixes.csv.gz).

**Stale today.** The rule screen found 201 local lines in exact-path files whose English counterpart had no plain node-role *master*. Context review confirmed 138. The English condition applies to the whole file, so an older local paragraph can qualify even when English rewrote or removed that paragraph. On the uniform seed-zero draw the screen's precision was **11/20 (55.0%)**. The gate uses the reviewed census. This is a development audit because vocabulary and keep rules were refined during the check. `python3 scripts/data_checks/D_current.py` and `python3 scripts/data_checks/D_results.py`. [Every decision, draw order and paired context](../../data/checks/D/stale_audit.csv.gz).

**Did English always change first?** Complete English/local hunk pairs and published revisions support a later edit in 10 languages. The following checks illustrate why this result cannot be generalized to every passage or every translation. `python3 scripts/data_checks/D_local.py`.

| Language | Local input | English landed | Local landed | Signed days | Local edit |
| --- | --- | --- | --- | --- | --- |
| id | explore-intro.html L81 | 2021-07-04 | 2020-09-09 | -298 | [68396d46](https://github.com/kubernetes/website/commit/68396d46e279bdb59e773bdb476f7960ebfc10b3) |
| id | deploy-intro.html L33 | 2021-02-27 | 2020-09-12 | -168 | [f85e732a](https://github.com/kubernetes/website/commit/f85e732ad6501c6c9512fb75e6e5f3552145e507) |
| zh-cn | persistent-volumes.md L181 | 2023-07-19 | 2023-07-19 | 0 | [e05fbf72](https://github.com/kubernetes/website/commit/e05fbf72687d6e539351529b93410311a9e0edbc) |
| ja | pod-lifecycle.md L218 | 2019-11-05 | 2019-11-10 | 5 | [69964e85](https://github.com/kubernetes/website/commit/69964e85291defe717f48273db59b374db0f9212) |
| fr | create-cluster-kubeadm.md L88 | 2019-06-19 | 2026-06-03 | 2541 | [e0afa419](https://github.com/kubernetes/website/commit/e0afa4198752fb172a0e17107ac62b4c0527f9a9) |

The English tutorial still used *Master* on the day its Indonesian counterpart changed. The Chinese PVC-binding edit reached the default branch on the same UTC day as English. The ranking excludes both earlier and same-day edits. For languages with zero verified rows, the existence and size of an unobserved lag are **not measured**.

**One rename at one revision.** `python3 scripts/data_checks/D_results.py` checks that the eventual before-line was already present when the English edit landed. Each row in the shared-revision file gives that exact path and line and the later contributor edit. [Replay inputs](../../data/checks/D/same_revision.csv).

Across all 16 English landings represented by a later local fix, the largest verified simultaneous set is **5 of the 8 qualifying languages**. This test requires the exact old local line to exist at the English landing. The table shows landings with multiple qualifying languages. `python3 scripts/data_checks/D_results.py` and `python3 scripts/data_checks/D_report.py`.

| English landing | Qualifying languages with live old inputs | Their lines | All verified live lines |
| --- | --- | --- | --- |
| [`d6df57a88d`](https://github.com/kubernetes/website/commit/d6df57a88d725b6b19f52f1f7fa88312329f4c7f) | de, fr, id, it, ja | 33 | 37 |
| [`99ca9c0397`](https://github.com/kubernetes/website/commit/99ca9c0397b108f623e089d2ff41a35a08016231) | de, fr, id, ja, pl | 21 | 21 |
| [`09fb71126c`](https://github.com/kubernetes/website/commit/09fb71126cbf100ba8717305cc5bc7b772435f03) | pl, ru | 4 | 4 |
| [`2da45fa3a6`](https://github.com/kubernetes/website/commit/2da45fa3a67e63a61de818524f78e0c76c331534) | fr, ja | 4 | 4 |

For a live demo that also includes Korean, use the PVC-binding passage at the pin. B identifies the Korean line. The independently reviewed French, Indonesian and Japanese pages all still use the old term for the control loop. For a historical replay with an upstream answer, the node-communication page gives the same English trigger and the same original title across several qualified languages. `python3 scripts/data_checks/D_results.py` and `python3 scripts/data_checks/D_report.py`.

Live PVC-binding passage, `content/<lang>/docs/concepts/storage/persistent-volumes.md`. `python3 scripts/data_checks/D_report.py`.

| Language | Source line at pin | Wording |
| --- | --- | --- |
| English | 97 | control plane |
| Korean (B) | 66 | old node-role wording, as reported in B |
| French | 73 | maître |
| Indonesian | 61 | master |
| Japanese | 57 | マスター |
| Brazilian Portuguese | 51 | master |

**English contributor commits.** The table includes staged edits, repeated patches, one generated reference and an edited interview quotation in the observed column. The published column requires an eligible source line in the first parent and the contributor's replacement at integration. Full SHAs, both file paths and line numbers, text and per-line dispositions are in the ledger. A star marks a handle inferred from the associated PR opener where GitHub returned no linked commit account. PR numbers in this table come only from the source commit subject. `python3 scripts/data_checks/D_authors.py` and `python3 scripts/data_checks/D_english.py`. [English line ledger](../../data/checks/D/english_renames.csv.gz).

| UTC date | GitHub handle | Subject PR | English files under content/en | Observed lines | Published lines | Commit |
| --- | --- | --- | --- | --- | --- | --- |
| 2020-01-16 | Fale | 18438 | `docs/concepts/overview/components.md`, `docs/reference/glossary/cluster.md`, `docs/reference/glossary/kube-controller-manager.md`, `docs/reference/glossary/kube-scheduler.md` | 9 | 9 | [99ca9c0397](https://github.com/kubernetes/website/commit/99ca9c0397b108f623e089d2ff41a35a08016231) |
| 2020-03-16 | sftim ★ | 19007 | `docs/tutorials/services/source-ip.md` | 1 | 1 | [be7d845c41](https://github.com/kubernetes/website/commit/be7d845c410333ed1dfe348660f13fdfe67c25fc) |
| 2020-04-17 | Fale | — | `docs/concepts/architecture/control-plane-node-communication.md` | 12 | 12 | [fb2dc4f218](https://github.com/kubernetes/website/commit/fb2dc4f21803ab903928a7ac9e2b808cd5dcd323) |
| 2020-04-23 | prasadkatti | — | `docs/reference/setup-tools/kubeadm/implementation-details.md` | 2 | 2 | [eaf6b76f5b](https://github.com/kubernetes/website/commit/eaf6b76f5bd63f512557856b0e6633dfbc878a04) |
| 2020-04-26 | Fale | — | `docs/concepts/architecture/control-plane-node-communication.md` | 12 | 0 | [0a9d5836c7](https://github.com/kubernetes/website/commit/0a9d5836c7b01cb172805a3ffdc15e85dbef162f) |
| 2020-04-26 | prasadkatti | — | `docs/reference/setup-tools/kubeadm/implementation-details.md` | 2 | 0 | [6f90730d64](https://github.com/kubernetes/website/commit/6f90730d64776afa4267c042788c6aa3f27b0406) |
| 2020-04-28 | sftim ★ | — | `docs/concepts/architecture/nodes.md` | 2 | 2 | [c5abd7704a](https://github.com/kubernetes/website/commit/c5abd7704a218ffc096015d2c4ee65d4f5819bf4) |
| 2020-06-08 | tnqn | — | `docs/concepts/architecture/control-plane-node-communication.md` | 1 | 1 | [c1693b5293](https://github.com/kubernetes/website/commit/c1693b52936f70fc9012cac3e9603ada64064278) |
| 2020-06-10 | kbhawkey | — | `docs/concepts/security/overview.md` | 4 | 4 | [6820d60f04](https://github.com/kubernetes/website/commit/6820d60f046d56db4d31022ab4bcfdb4113e3c1a) |
| 2020-06-30 | kaslin | — | `blog/_posts/2020-06-30-SIG-Windows-Spotlight/index.md` | 1 | 0 | [690f1ade89](https://github.com/kubernetes/website/commit/690f1ade89efbf128e59d0060831339295d8b330) |
| 2020-07-26 | oke-py | — | `docs/concepts/cluster-administration/_index.md` | 1 | 1 | [7e10eb67da](https://github.com/kubernetes/website/commit/7e10eb67da7b817a84eabd6629d11c932a1d287c) |
| 2020-09-14 | devurandom | — | `docs/setup/production-environment/tools/kubeadm/high-availability.md` | 1 | 1 | [239bae60fb](https://github.com/kubernetes/website/commit/239bae60fb3ab3d6acc943d619474be35bd99468) |
| 2020-10-26 | kbhawkey | — | `docs/concepts/storage/volumes.md` | 1 | 1 | [3f5d599921](https://github.com/kubernetes/website/commit/3f5d5999217b0eafb8fb9aeaca749e9d8dc30e13) |
| 2020-11-05 | sftim ★ | — | `docs/setup/best-practices/cluster-large.md` | 2 | 2 | [0600eaedde](https://github.com/kubernetes/website/commit/0600eaedde6ee14b833374e201c0c19e85a3d913) |
| 2020-11-17 | Cweiping ★ | — | `docs/setup/best-practices/node-conformance.md` | 1 | 1 | [e245787641](https://github.com/kubernetes/website/commit/e2457876419a4cbb792350b1faaa9849d5f7000b) |
| 2020-11-30 | sftim ★ | 24990 | `docs/reference/setup-tools/kubeadm/implementation-details.md` | 3 | 3 | [84fbb5db42](https://github.com/kubernetes/website/commit/84fbb5db42c1937550e57ea348b7d74168768196) |
| 2020-12-11 | timosmit | — | `docs/setup/production-environment/tools/kubeadm/troubleshooting-kubeadm.md` | 1 | 1 | [6340f8758f](https://github.com/kubernetes/website/commit/6340f8758f64c1e3155e27f967ff6c0298be06f7) |
| 2021-01-15 | kbhawkey | — | `docs/tasks/debug-application-cluster/monitor-node-health.md` | 1 | 1 | [d3f374c0d8](https://github.com/kubernetes/website/commit/d3f374c0d814bb3cfb60b0bd9aaabe8bc2302332) |
| 2021-02-16 | tengqm | — | `docs/tasks/administer-cluster/configure-upgrade-etcd.md` | 1 | 0 | [9cac41b0a8](https://github.com/kubernetes/website/commit/9cac41b0a84f67144b9bf74e0052c197eb6f68b6) |
| 2021-02-20 | jailton | — | `docs/tutorials/kubernetes-basics/create-cluster/cluster-intro.html` | 5 | 5 | [25a21cb87a](https://github.com/kubernetes/website/commit/25a21cb87abd250e2f832ef6f5619ac7f270f1cb) |
| 2021-02-24 | MichaelWasher | — | `docs/concepts/containers/container-environment.md` | 1 | 0 | [4875e21a48](https://github.com/kubernetes/website/commit/4875e21a48f94ffa5dc50e9eaf788702bfdad388) |
| 2021-02-26 | cristiklein ★ | — | `docs/concepts/overview/components.md` | 1 | 0 | [79113f3f68](https://github.com/kubernetes/website/commit/79113f3f6843489498dfcbf2fd65e87376c2a585) |
| 2021-02-27 | jailton | — | `docs/tutorials/kubernetes-basics/deploy-app/deploy-intro.html` | 1 | 1 | [e78c03800a](https://github.com/kubernetes/website/commit/e78c03800ac5588b7610ead3268b0dbd4ba11ce4) |
| 2021-03-17 | kbhawkey | — | `docs/tasks/administer-cluster/guaranteed-scheduling-critical-addon-pods.md` | 1 | 1 | [3ff5ec1eff](https://github.com/kubernetes/website/commit/3ff5ec1effb3d204a3c77e74b2a2dc39c88eb901) |
| 2021-04-20 | Kartik494 ★ | — | `docs/tasks/tools/install-kubectl-linux.md`, `docs/tasks/tools/install-kubectl-macos.md`, `docs/tasks/tools/install-kubectl-windows.md` | 3 | 3 | [59b166ed89](https://github.com/kubernetes/website/commit/59b166ed89a38082e6bcbe7859dac43180f0716f) |
| 2021-06-05 | marians | 28225 | `docs/tasks/administer-cluster/highly-available-control-plane.md` | 34 | 34 | [56dbcd6731](https://github.com/kubernetes/website/commit/56dbcd673119f26e5420f562f56a5367e7c92fff) |
| 2021-06-25 | jihoon-seo | — | `docs/tasks/administer-cluster/highly-available-control-plane.md` | 2 | 2 | [d5feed3ed7](https://github.com/kubernetes/website/commit/d5feed3ed7600ca40338862b12f40b52e24ea6b9) |
| 2021-06-29 | uhziel | — | `docs/tutorials/kubernetes-basics/explore/explore-intro.html` | 1 | 0 | [8af5744ea3](https://github.com/kubernetes/website/commit/8af5744ea3f3c45e69a9bf545a1b9819f1df8e7a) |
| 2021-07-03 | uhziel | — | `docs/tutorials/kubernetes-basics/explore/explore-intro.html` | 2 | 0 | [84fea74349](https://github.com/kubernetes/website/commit/84fea74349cb0c9243a4c2c612bba4485c1abcdb) |
| 2021-07-28 | niteshseram | — | `docs/reference/command-line-tools-reference/kubelet-tls-bootstrapping.md` | 6 | 6 | [83be6d3193](https://github.com/kubernetes/website/commit/83be6d319381b9fe454fb844c380e3a21d79fac8) |
| 2021-07-29 | jihoon-seo | 28379 | `docs/setup/production-environment/windows/user-guide-windows-containers.md` | 5 | 5 | [3b7a5610ca](https://github.com/kubernetes/website/commit/3b7a5610cabed7446d1258b9e9d1668514b23880) |
| 2021-08-05 | tengqm | — | `docs/reference/config-api/kubelet-config.v1beta1.md` | 1 | 0 | [f51ed0569d](https://github.com/kubernetes/website/commit/f51ed0569dd6b9d971088b819edd3eaf179500b2) |
| 2021-08-11 | sftim ★ | — | `docs/concepts/architecture/nodes.md` | 1 | 1 | [1b8eeb500a](https://github.com/kubernetes/website/commit/1b8eeb500add215fa0e3540dd34a9fb97d95e7e5) |
| 2022-02-10 | tengqm | — | `docs/tasks/administer-cluster/encrypt-data.md` | 1 | 1 | [3e58334b07](https://github.com/kubernetes/website/commit/3e58334b075d3d0703ee19d142318da3d740acfb) |
| 2022-02-23 | JayBeale | 31846 | `docs/concepts/architecture/nodes.md` | 1 | 1 | [5be3b2de8e](https://github.com/kubernetes/website/commit/5be3b2de8e4211e572323d58e448d1096e16c117) |
| 2022-02-23 | neolit123 | — | `examples/admin/cloud/ccm-example.yaml`, `examples/controllers/daemonset.yaml`, `examples/controllers/fluentd-daemonset-update.yaml`, `examples/controllers/fluentd-daemonset.yaml` | 7 | 7 | [806518df13](https://github.com/kubernetes/website/commit/806518df130f7fa1daa0a82dd51499daa94e9591) |
| 2022-05-29 | tengqm | — | `docs/tasks/administer-cluster/kms-provider.md` | 1 | 1 | [614fcc0fd8](https://github.com/kubernetes/website/commit/614fcc0fd8c3be5485ab3ab2a5166336a90cf45f) |

The scored subset spans 17 credited contributor handles and 28 source commits. The availability guide rewrites the two-replica consensus explanation. The kubeadm reference changes a node-role description while preserving a label key in the same edit. Together with separate contributor histories, this supports human editorial ownership. Whether an individual contributor used search-and-replace is **not measured**. `python3 scripts/data_checks/D_english.py`.

## 5. Answer key design

The proposed freeze takes the 126 local records marked `use=published` and the 110 English records with that status. The local key covers 10 languages and 40 language-specific paths. Use the 58 English rows marked `eligible=1` as negative controls. The 138 current stale lines were labeled by this check and serve as demonstration inputs. The independent positive labels and replacement text come from upstream contributor edits. `python3 scripts/data_checks/D_local.py`, `python3 scripts/data_checks/D_english.py` and `python3 scripts/data_checks/D_results.py`.

For rename recall, score a predicted rename at the old `(eval_rev, eval_path, eval_line, family)`. Review, keep, unrelated or no prediction misses that positive. For keep accuracy, score the protected token at its input line and column and verify its original spelling survives the applied patch. Report both scores by language and macro-averaged by file, alongside micro totals. Score wording agreement separately against the contributor’s replacement or an accepted glossary variant. Hold out whole page families including path moves. Withhold later diffs, target text and future commits from the predictor. Full-corpus precision is **not measured**.

## 6. Intentional keep cases, confounds and risks

The post-edit inventory lists **every remaining matched master or masters spelling** in the English files of the observed commits, including fresh aliases and unfinished prose. Of 133 post-edit positions, 58 are verified inherited controls on a scored file. Deduplicating the same path, identical line text and column across revisions leaves 47 controls. `python3 scripts/data_checks/D_english.py`. [Full post-edit inventory and input coordinates](../../data/checks/D/english_retained.csv.gz).

| Rule | All retained positions | Scored keep positions |
| --- | --- | --- |
| api key | 23 | 18 |
| branch/url | 45 | 26 |
| code | 13 | 10 |
| history | 2 | 2 |
| identifier | 7 | 2 |
| plain | 43 | 0 |

A source URL can still require the literal Git branch. A historical kubeadm toleration still needs its original label key. A shell command can still need its original variable. Surviving plain prose is unresolved. In the availability guide, a follow-up contributor actually renamed terms left by the first edit. The check preserves the first edit’s post-revision and the follow-up as separate evidence.

The historical search covers the shallow boundary through the pin, including deleted files. It pairs changed lines within a diff block, searches across blocks for reflowed text in the English answer window and local histories, then checks exact source and result text at publication. The counts are lower bounds. Exact-path matching misses separately created translations, different blog slugs, heavily rewritten paragraphs and unrecognized path moves. English and local pages can change formats at different times. A date records default-branch publication and includes review or release batching. Author effort, the exact decision date and unobserved edits are **not measured**.

Sparse alignment favors glossaries, short structured blocks and passages with stable links. Some old pages use different wrapping or an entirely different outline. An old example comment translated from English into Chinese qualifies under B's comment rule. In a live graph, broad search also finds the elected etcd leader, Spark roles, Git branches in translated prose and old role names inside historical explanations. Use the recorded context to resolve them.

## 7. Next steps

- **1 hour, estimate.** Package the shared-revision node-communication replay and the current multilingual PVC example.
- **1 hour, estimate.** Have language reviewers check weaker alignments and whole-page rewrites, especially Spanish node-specific wording and Chinese example comments.
- **1 hour, estimate.** Freeze the eligible IDs, split by page family, hide later evidence and run both the rename and literal-preservation scores.

## 8. Reproduce

From the repository root run `python3 scripts/data_checks/D_run.py`. It uses Git with `clone --revision`, Python's standard library and public curl requests without credentials. Raw inputs stay in `data/raw/kubernetes-D/`. The sparse checkout contains selected text under content only. Its shallow boundary is `a467484456` (2019-01-02). The observations include editable example comments. Korean source content and the frozen files are excluded.

Measured warm-cache replay through artifact generation took **51.4 seconds**. Cold acquisition and manual review time were **not measured**. `python3 scripts/data_checks/D_run.py`.

To inspect a single stage use `python3 scripts/data_checks/D_current.py` for inventory and the seed-zero draw, `python3 scripts/data_checks/D_history.py en` and `python3 scripts/data_checks/D_history.py extended` for English history, `python3 scripts/data_checks/D_history.py local` and `python3 scripts/data_checks/D_history.py land` for contributor and publication candidates, `python3 scripts/data_checks/D_local.py` for bilingual verification, and `python3 scripts/data_checks/D_results.py` for eligibility. `python3 scripts/data_checks/D_manifest.py` regenerates the source receipt. Read a compressed CSV with `gzip -dc`. Lines and columns are one-based. Upstream path segments with excluded substrings are percent-encoded in public tables. Excerpts elide those substrings.
