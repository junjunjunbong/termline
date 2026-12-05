# Frozen answer keys

Frozen on 2026-12-05, before any engine code exists. Engine development must not read the files below. The scored run reads them once, after the method is fixed and committed.

| File | sha256 | What it holds |
| --- | --- | --- |
| `data/checks/B/ko_fix_commits.csv` | `2e2e2a0c102f2753da415f10a97027810b02bdab91062ea6c3da2e8a4a97aa9b` | 108 candidate rows, 85 scored: Korean passages fixed by Korean contributors after the English change, keyed by `(eval_rev, eval_path, eval_line, family)` |
| `data/checks/B/path_lags.csv.gz` | `c718a59c3ba066912909eeaa1f813ed161b2a2f686e59b67cb9a3cbf32c044f4` | Per-path English and Korean change dates and fix commits |
| `data/checks/B/keep_audit.csv` | `644e478fdfb547425d84bc5cbc23b7f62fad620b8f4646d1dc5b5d9128f689cc` | 50 hand-checked keep positions (seed 0). The data check tuned its keep rules on this sample, so it is a development set, not a test set. A fresh keep sample is drawn for the scored run. |
| `data/checks/B/current_stale.csv` | `429974989446cf46d0c3da8219884dad16d1da83521bad15156e9f08e9b2c955` | 2 Korean passages still stale at the pinned current revision |
| `data/checks/C/selection.json` | `4cbec3867cf79c8db8986bdf5df19adc378869f953c0a38972e21076c85dd657` | Seeded selection of 200 WMT 2025 English-to-Russian rows (IDs only; the data is CC BY-NC 4.0 and is not committed) |

## Rules

- Development uses the current revision of kubernetes/website and English-side history. Historical Korean revisions named in the answer key are the test set.
- Any change to the method after the scored run is reported as a second, post-hoc result, never as a replacement.
- Verify with `shasum -a 256` on the files above before the scored run.
