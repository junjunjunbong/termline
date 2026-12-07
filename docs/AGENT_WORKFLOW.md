# Use termline during ordinary agent work

Connect Claude Code and Codex to the same reviewed project vocabulary.
Ask either agent to write or edit a document. The integration supplies relevant terms,
checks configured Markdown changes, and leaves new terminology decisions to a person.

## 1. Prepare and connect the project

Run these commands from a termline checkout with `uv` installed. The target needs
`termline.toml`, reviewed vocabulary, and a built store. For a new project, run
`uv run termline init --project /absolute/path/to/project`, then configure its corpora
and import/review vocabulary; see [the engine guide](ENGINE.md#project-files).

```sh
uv sync --frozen --extra agent
export TERMLINE_PROJECT="/absolute/path/to/project"
uv run termline build --project "$TERMLINE_PROJECT"
uv run termline scan --project "$TERMLINE_PROJECT"
uv run termline install-agent --client both --project "$TERMLINE_PROJECT" --write
```

For the bundled example, set `TERMLINE_PROJECT` to the absolute path of `examples/quickstart`.
Choose `--client claude-code` or `--client codex` for one client; omit `--write` to preview.

Open a new client session in the project. In Claude Code, review the project MCP
consent and inspect `/hooks`. In Codex, trust the project only after reviewing it,
then use `/hooks` to inspect and approve the installed commands when requested.
The installer does not grant trust or bypass client permissions. Hook support
must be available in the client version you use.

| Client | Project MCP configuration | Hooks | Agent Skill |
|---|---|---|---|
| Claude Code | `.mcp.json` | `.claude/settings.json` | `.claude/skills/termline/SKILL.md` |
| Codex | `.codex/config.toml` | `.codex/hooks.json` | `.agents/skills/termline/SKILL.md` |

Use one termline integration in each client. If the Claude Code marketplace
plugin is already active, choose that integration or the project installation;
disable the duplicate plugin/server before enabling the other. The installer
does not disable a plugin or replace a conflicting existing termline entry.

## 2. Request normal document work

For example:

> Update docs/en/evaluation.md to explain the evaluation batch and scoring guide.

At `SessionStart`, the hook records the size and timestamps of every configured
document and keeps the original text of a bounded set.
At `UserPromptSubmit`, it starts a fresh turn and retrieves relevant vocabulary
from the request. It can also read up to two explicitly named configured Markdown
files. It does not read arbitrary paths mentioned in a prompt.

Registered names and aliases take priority. Similar names are marked as candidates;
different concepts retain separate definitions. Missing translations remain missing.
If a generic request provides no relevant terms, the agent gets a lookup reminder
instead of the entire glossary.

The seven MCP tools are `termline_context`, `termline_lookup`, `termline_gaps`,
`termline_propose`, `termline_check`, `termline_plan`, and `termline_why`.
Only `termline_propose` writes a proposal. No approval, rename, or document-apply
operation is exposed as an agent MCP tool.

You can inspect retrieval without a model call:

```sh
uv run termline context --project "$TERMLINE_PROJECT" \
  --text "Update the test batch and score guide." --lang en --format json
```

## 3. Let edits trigger checks

`PostToolUse` compares the configured corpus and draft files with the turn's
baseline. It reports relevant Markdown changes made through supported edit,
patch, and terminal tools. It reports only results that are new since the
previous event, so unrelated commands stay quiet. The hook never executes a
terminal command from the event and never edits a document itself.

`Stop` checks changed configured Markdown even when an earlier edit event did
not identify a target file. Previous text helps detect changes to protected flags,
code spellings, and occurrences that need a person's decision. A changed glossary
invalidates cached checks for the changed draft.

A modified document is checked wherever it sits in the corpus. Original text is kept
first for documents the request names, then configured drafts, then the most recently
modified documents. For others, the hook uses the edit event's original or the Git
commit checked out when the turn started; if neither exists, the report says that
protected spellings in that document were not compared.

For a clear fixable finding, `Stop` can ask the agent for one correction pass per
user turn. It honors `stop_hook_active` and does not repeat that request indefinitely.
Without a stable session identity, it cannot enforce that turn budget and does
not block completion. Unresolved findings, failed checks, and changed files that
were not checked must remain visible in the completion report. Large or unreadable
documents that the turn did not change are not reported.

These are advisory checks of registered spellings and local structure. They do
not prove that every concept or translation is correct. The agent should still
call `termline_check` on its full draft before finishing.

## 4. Propose, review, and continue

When no existing definition fits, the agent uses `termline_propose` with a name,
definition, language, and author. A pending proposal is not a team standard.
The startup/task message reports pending proposals; approval remains a human action.

Prepare the existing review interface:

```sh
uv run termline review --project "$TERMLINE_PROJECT" prepare
```

Use the returned session ID with
`uv run termline review --project "$TERMLINE_PROJECT" open SESSION`.
Compare definitions and source evidence, then approve, edit, merge, reject, or
defer the proposal. A saved approval is visible to another agent on its next tool
call. Updating existing documents is a separate preview-and-apply workflow.

The default installation uses stdio MCP processes. Both stdio and HTTP operations
open and close the store for each call. Writes retain the existing transaction
and publication locks. Human review can rebuild and atomically replace the store
while MCP sessions remain open; the next call reads the replacement.

An optional shared service:

```sh
uv run termline mcp --project "$TERMLINE_PROJECT" --http 127.0.0.1:8765
```

Other clients can connect to `http://127.0.0.1:8765/mcp`. The legacy installer
`--url` option configures HTTP MCP from the client project directory; it cannot
be combined with `--project` and does not install lifecycle hooks by default.

## 5. Inspect, disable hooks, or remove the installation

```sh
uv run termline install-agent --client both --project "$TERMLINE_PROJECT" --status
uv run termline install-agent --client both --project "$TERMLINE_PROJECT" --write --no-hooks
uv run termline install-agent --client both --project "$TERMLINE_PROJECT" --uninstall
```

Run the command for the action you want. `--no-hooks` keeps MCP and the Skill;
the agent must request context and checks through tools. Installation is repeatable.
The local ownership journal records installed entries and their original configuration.
Uninstall restores unchanged owned entries, preserves unrelated or subsequently edited
configuration, and reports entries it cannot safely remove. Keep the ignored
`.cache/termline-agent` journal if you want that restoration.

Per-session records live in `.cache/termline-agent/sessions`. When a session starts,
records idle for a day drop their stored original text but keep fingerprints, findings
and the correction budget, so a resumed session still detects its changes. Records idle
for 30 days, Claude Code's default transcript retention, are removed. Cleanup skips any
record in use and runs only when no other hook is active.

Project installations record absolute Python and project paths. After moving a checkout,
replacing its environment, or cloning onto another machine, install in the new location.
If settings were copied without the journal, review and remove stale termline entries
before reinstalling. The installer preserves conflicting entries rather than replacing them.

## Limits and verification

Hooks have a 7-second runtime budget. New checks stop after 4.5 seconds; remaining changed
documents are checked on the next event, and any still unchecked at `Stop` are listed.
Change detection covers up to 100,000 configured Markdown files; beyond that, edits made
with file tools are still checked, and shell edits are reported as undetectable. Original
text is kept for up to 2,000 documents and 8 MiB per turn. Documents over 256 KiB are not
checked automatically; when one changes, the report names it. Only configured Markdown is
checked. Reports are capped at 6,000 characters; Context has explicit limits.

Tests exercise real stores, hooks, concurrent HTTP clients, approval, and store replacement.
They do not establish live LLM quality, lower token cost, or every client version's behavior.
