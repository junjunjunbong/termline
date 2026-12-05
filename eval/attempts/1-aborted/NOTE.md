# Scored attempt 1 (stopped before scoring)

- **Code:** `b56f5c7`, as recorded in `run.json`.
- **What ran:** predictions for the registered vocabulary at all 99 input revisions (`registered/predictions.jsonl.gz`).
- **Where it stopped:** in the Test 2 spelling check (`Decisions.retention`), with `Retained coordinate does not match the original parent token`. No score, rate or count of actions was computed or read.
- **Cause:** 7 of the 58 eligible retained positions are *master* written right after an underscore, inside an identifier such as `X_master=`. The answer key counts these as tokens. The scorer's spelling tracker used `(?<!\w)masters?(?!\w)`, which treats `_` as part of a word, so it recorded no spelling proof at those columns. The diagnosis compared only coordinates and spellings.
- **Fix:** the spelling tracker now uses the key's own token boundary. The methods, their predictions, the baselines and the vocabularies are unchanged. See Amendment 2 in [PROTOCOL.md](../../PROTOCOL.md).

These files are kept as a record and are not the reported result.
