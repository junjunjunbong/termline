# P1 release validation — 2026-12-10

## Scope and dependency

This branch (`fix/review-ui-release-readiness`) is rebased onto `main` after [PR #16](https://github.com/junjunjunbong/termline/pull/16) merged at `a3226ee`. Original P1 implementation: [5da9c33](https://github.com/junjunjunbong/termline/commit/5da9c33a3b5c5927fed75c1cf3ae205b0d17b577), followed by review fixes after rebase.

## Review UI

- A missing language choice, an empty custom name, or whitespace-only custom wording produces an inline error before any save request. Focus moves to the first invalid field. Existing entries remain intact.
- Standard-name, definition, split-name, spelling-edit, proposal-edit, and document-review custom wording forms all validate required fields inline before submitting.
- Existing-name notices display the definition as written, without adding another quote or period. Separate notices have their own line and spacing.
- While a request is pending, the page displays `Saving…` or `Finishing review…` and disables editing and Finish. An error restores the previous control states and entered values for retry.
- A completed save renders the new server state, preserving the correct disabled buttons. A completed Finish locks editing inputs and action buttons (including lazy-rendered disclosure rows) while keeping only the read-only translation-link comparison available.

The DOM regression uses the real ReviewPage handler. It covers invalid inputs (including split names and spelling edits), delayed responses, an ignored click on a visibly disabled Finish, server errors, retry, successful completion, locked controls, and comparison after Finish.

## Viewer refresh

Quickstart was rebuilt in a temporary copy. Kubernetes was exported from the committed store with the current exporter. The original project documents, pinned store, evaluation scores and agent transcripts were not rewritten.

| Dataset | Verification |
|---|---|
| Quickstart | All 10 plan decisions and 11 other aligned mentions retain their verdicts. The export includes current builtin rules and metadata. |
| Kubernetes | All 2,572 action/rule/concept/replacement decisions retain their values. The applied edit for sentence-initial `Master` is now `Control plane`, and Korean particle-agreed renames pair `edit.surface` with `edit.replacement` (`마스터와 → 컨트롤 플레인과`). |
| Viewer rendering | Plan, overview and evidence use both `edit.surface` and `edit.replacement` for an actual rename. Keep/review entries and legacy or malformed edit metadata retain the dictionary-form fallback. |
| Live Relate | Saved and computed results match with and without translation links; removing and restoring the Korean example links changes and restores the expected verdict. |

The Kubernetes store SHA-256 is unchanged:

```text
d8bfdeafb9d3a191d6d932fc5e280482a33604e2dcaf4ce973278eb20ce45203
```

## Verification results

| Check | Result |
|---|---|
| Full local suite with jsdom enabled | 534 passed, 0 skipped |
| UI suite after the final Finish/comparison adjustment | 20 passed |
| Evaluation and agent-demo tests | 65 passed |
| Both recorded agent scenarios | Replayed successfully without a new model request |
| `examples/judge_check.py` | PASS |
| Pinned Kubernetes comparison | 2,572 compared; no added/removed mentions or action/rule changes |
| `web/tools/check_live.mjs` | PASS |
| `web/tools/check_viewer.cjs` | PASS, including saved/live capitalization and fallback cases |
| `web/tools/check_subpath.cjs` | PASS under `/termline/` |
| GitHub public-main installation | 4 passed at `d829f2769ad4d48b40510d4dcc6c6683a736a8fb` |
| Exact implementation-SHA GitHub installation | 4 passed at `5da9c33a3b5c5927fed75c1cf3ae205b0d17b577` |

[Implementation CI run](https://github.com/junjunjunbong/termline/actions/runs/48505978567).

## Clean GitHub installation

Claude Code 2.1.341 installed `termline@termline` 0.2.1 in a fresh `CLAUDE_CONFIG_DIR`, first using the public repository name and then the exact implementation SHA. It found three commands (`start`, `review`, `rename`), five hook events and one MCP server. Real stdio initialization exposed `termline_lookup`, `termline_check` and `termline_propose`.

The installed runtime completed start, term review, document review, exact-preview application, a later rename and its application on temporary documents. The three existing global plugin configuration files had identical hashes before and after the checks.

Exact source and downloaded HEAD:

```text
junjunjunbong/termline#5da9c33a3b5c5927fed75c1cf3ae205b0d17b577
5da9c33a3b5c5927fed75c1cf3ae205b0d17b577
```

The installed `termline/review.html` is byte-identical to that commit. Its SHA-256 is:

```text
ec0a752d5e3a3994867973965d82eade09fc0c508583fdb36b248c67033721f7
```

The new opt-in test setting makes the GitHub path reproducible. Normal tests keep installing the local checkout. An explicitly requested external source fails if the Claude CLI is unavailable, instead of substituting a local file copy.

```sh
TERMLINE_TEST_MARKETPLACE_SOURCE='junjunjunbong/termline#5da9c33a3b5c5927fed75c1cf3ae205b0d17b577' \
uv run --with pytest python -m pytest -q \
  tests/test_plugin.py::test_package \
  tests/test_plugin.py::test_workflow_commands \
  tests/test_plugin.py::test_installed_server \
  tests/test_plugin.py::test_plugin_start_review_rename_end_to_end
```

The fresh Claude configuration had no login. These checks exercised installation and the installed command/runtime stages directly, including the real MCP transport. They did not perform a model-driven interactive rehearsal. No credentials were copied and no new Claude login was requested.

## Integration

Rebased onto `main` after PR #16 merged (`a3226ee`) and re-verified with full local and CI checks. The Pages workflow publishes `web/` once this PR merges into `main`.
