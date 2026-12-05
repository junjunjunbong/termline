# Frozen answer keys

Frozen on 2026-12-05: check B files before any engine code existed, check D files when that check finished. Engine development must not read the files below. The scored run reads them once, after the method is fixed and committed.

| File | sha256 | What it holds |
| --- | --- | --- |
| `data/checks/B/ko_fix_commits.csv` | `2e2e2a0c102f2753da415f10a97027810b02bdab91062ea6c3da2e8a4a97aa9b` | 108 candidate rows, 85 scored: Korean passages fixed by Korean contributors after the English change, keyed by `(eval_rev, eval_path, eval_line, family)` |
| `data/checks/B/path_lags.csv.gz` | `c718a59c3ba066912909eeaa1f813ed161b2a2f686e59b67cb9a3cbf32c044f4` | Per-path English and Korean change dates and fix commits |
| `data/checks/B/keep_audit.csv` | `644e478fdfb547425d84bc5cbc23b7f62fad620b8f4646d1dc5b5d9128f689cc` | 50 hand-checked keep positions (seed 0). The data check tuned its keep rules on this sample, so it is a development set, not a test set. A fresh keep sample is drawn for the scored run. |
| `data/checks/B/current_stale.csv` | `429974989446cf46d0c3da8219884dad16d1da83521bad15156e9f08e9b2c955` | 2 Korean passages still stale at the pinned current revision |
| `data/checks/C/selection.json` | `4cbec3867cf79c8db8986bdf5df19adc378869f953c0a38972e21076c85dd657` | Seeded selection of 200 WMT 2025 English-to-Russian rows (IDs only; the data is CC BY-NC 4.0 and is not committed) |
| `data/checks/D/local_fixes.csv.gz` | `47886bffa74209087f9275d6694b7cc4b0933a763122c93c212540610a18c428` | Passages in other localizations fixed by contributors after the English change (126 published rows in 40 files across 10 languages; see check D) |
| `data/checks/D/english_renames.csv.gz` | `eec1dde4c201ad4be5932c17c30f65be32fc81ab23d1e2b5935d73db20c8be15` | English lines renamed by contributors (110 lines in 31 files, 17 handles) |
| `data/checks/D/english_retained.csv.gz` | `218568fd6a711f36fde94dc4354f56a45d9a68d7e9b44da7bf8f87db5c9e0426` | Occurrences kept in those English files after the change |
| `data/checks/D/same_revision.csv` | `9bc26287bca93930ba7d78bbc0b1f8da9c5d37283b0d980849423887ca962d83` | Passages still stale in several languages at one shared English revision |
| `data/checks/D/stale_audit.csv.gz` | `e2231f4942fd67454f14731e116358b3917897b2383c4c8c407070663125edc1` | Reviewed stale candidates at the pinned current revision |

## Rules

- Development uses the current revision of kubernetes/website and English-side history. Historical Korean revisions named in the answer key are the test set.
- Any change to the method after the scored run is reported as a second, post-hoc result, never as a replacement.
- Verify with `shasum -a 256` on the files above before the scored run.
