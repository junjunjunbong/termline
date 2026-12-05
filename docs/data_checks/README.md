# Data checks (2026-12-04/05)

Three feasibility checks for answer keys written by others. Each report states its pre-decided criteria, the measured values, sources with revisions and hashes, and a verdict. Measurements were run by a delegated agent; the verdicts below are after review (reruns reproduced every headline number; spot checks against GitHub patches are listed in each report).

| Check | Verdict | Why | Report |
| --- | --- | --- | --- |
| A. Azure AD to Microsoft Entra ID | PATCH | Guidance (28 rules, 167-entry dictionary) is pinned, the license allows reuse, and 95.27% of old-name occurrences in a 60-file pilot align to the later text. But the September 2023 wave was applied by a script, so most "renamed" labels record that script; kept strings concentrate in one licensing table; and the keep criterion passes only with a matcher added after inspection (43.59% without it, threshold 50%). The human judgment lives in later correction commits, which need mining. | [A.md](A.md) |
| B. Kubernetes English vs Korean | GO | 85 scored Korean passages in 28 files, each fixed later by a Korean contributor after the English change (median lag 29 days for master, 2,287 days for one whitelist page). Hundreds of URL, flag and label-key uses must stay. CC BY 4.0. | [B.md](B.md) |
| C. Terminology adherence benchmarks | PATCH | The 2025 shared task (English to Russian, 200 seeded rows) is ready: the official scorer gives 205/205 on references and 0/205 on source copies. The Korean set (KUEST) has 264 glossary rows but no term pairs in the release; only 5 paper examples are usable. 2025 data is CC BY-NC 4.0, so only scripts, row IDs and aggregates are committed. | [C.md](C.md) |
| D. Every Kubernetes localization | GO | Contributors fixed 126 passages in 40 files across 10 of 15 other localizations after the English change; 8 languages besides Korean meet the demo criteria. English contributor renames give a second answer key judges can read: 110 renamed lines in 31 files by 17 handles, with 58 verified keeps. The stale-passage screen had 55% precision on its seeded sample, so all 201 candidates were reviewed. | [D.md](D.md) |

## Proposed patches (not yet measured)

- A: mine correction and undo commits in azure-docs and entra-docs (September 2023 to mid-2024) where writers reverted or fixed a scripted replacement, freeze the matcher before looking, and sample outside SaaS tutorials. Estimate 3 to 4 hours.
- C, Korean: the Kubernetes Korean localization guide (`content/ko/docs/contribute/localization_ko.md`) holds a glossary of about 257 English-to-Korean entries plus an API object naming rule, written by the Korean localization team under CC BY 4.0. Paired with English sources from content/en, it could give an English-to-Korean adherence set written by others, on the same corpus as check B. Needs a check that the published Korean pages follow the glossary. Estimate 2 to 3 hours.
