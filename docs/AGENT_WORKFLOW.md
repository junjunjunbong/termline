# Choose and use project terminology with agents

termline helps teams choose project terminology and keep those decisions consistent
across documents, languages and AI agents.

[Start](#start-a-project) once per project, then use four functions:

| Function | Use it to | Agent tools and human actions |
|---|---|---|
| **Choose terms** | Review candidates from documents or agents, choose or edit wording and definitions, and approve, reject or defer proposals. | `termline_propose` submits a proposal; a person decides in the review interface. |
| **Find terms** | Read the reviewed vocabulary for a task or a particular concept. | `termline_context` for a task or passage; `termline_lookup` for a term or concept. |
| **Check terminology** | Check a draft's wording or inspect missing registered forms in translations. | `termline_check` checks draft text; `termline_gaps` finds translation passages for review. |
| **Update documents** | Inspect a recorded term change and approve its application to documents. | `termline_plan` previews affected passages; `termline_why` explains a decision; a person approves the diff before applying it. |

Automatic Context delivery and shared access from Claude Code and Codex are ways to
find the same reviewed terms. Agents can propose and inspect changes. People choose
the standards and approve project-wide document updates; approval and document-apply
operations are not exposed as agent MCP tools.

## Start a project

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
| Claude Code | `.mcp.json` | `.claude/settings.local.json` | `.claude/skills/termline/SKILL.md` |
| Codex | `.codex/config.toml` | `.codex/hooks.json` | `.agents/skills/termline/SKILL.md` |

Hook and MCP commands contain this machine's absolute paths. Claude Code hooks go in
the personal `.claude/settings.local.json`. The installer does not edit `.gitignore`;
keep that file, `.codex/hooks.json` and `.mcp.json` out of version control, and install
separately in each checkout or worktree. A copied `.mcp.json` still serves the store of
the checkout where it was installed. The commands start Python without the working directory on its
import path, so a `termline` folder inside the documentation project is never run.

Use one termline integration in each client. If the Claude Code marketplace
plugin is already active, choose that integration or the project installation;
disable the duplicate plugin/server before enabling the other. The installer
does not disable a plugin or replace a conflicting existing termline entry.

## Find terms

For example:

> Update docs/en/evaluation.md to explain the evaluation batch and scoring guide.

When a turn starts, the hook records the size and timestamps of every configured
document and keeps the original text of a bounded set. `UserPromptSubmit`
starts a fresh turn and retrieves relevant vocabulary
from the request. It can also read up to two explicitly named configured Markdown
files. It does not read arbitrary paths mentioned in a prompt.

Registered names and aliases take priority. Similar names are marked as candidates;
different concepts retain separate definitions. Missing translations remain missing.
If a generic request provides no relevant terms, the agent gets a lookup reminder
instead of the entire glossary.

Use `termline_context` for the vocabulary relevant to a task or passage. Use
`termline_lookup` to inspect a particular term or concept and compare definitions.
Both serve **Find terms**. Reuse the vocabulary already supplied by a hook when it
answers the question; another lookup is only needed for missing or ambiguous details.

You can inspect retrieval without a model call:

```sh
uv run termline context --project "$TERMLINE_PROJECT" \
  --text "Update the test batch and score guide." --lang en --format json
```

## Check terminology

`termline_check` checks supplied draft text against the registered vocabulary. For
existing translations, `termline_gaps` finds aligned passages whose source names a
concept but whose translation has no registered local form. The passage may omit the
concept or use an unregistered spelling; review the paired text before proposing a term.
These are two inspection tasks within **Check terminology**.

`PostToolUse` checks a document named by an edit or patch tool. After a terminal
command it compares the configured corpus with the turn's baseline. It reports only
results that are new since the previous event, so unrelated commands stay quiet.
The hook never executes a terminal command from the event and never edits a document.
`PreToolUse` runs only for terminal commands and records when each one starts.

Every hook first appends one line to its session's event log, without waiting for
other hooks. A changed document belongs to this session if one of its file tools named
it, or if the document changed while one of its terminal commands was running and no
other session's file tool wrote that exact content. A command that never reported its
end, such as an interrupted one, counts as running until the next event. `Stop` lists
other changes without checking or correcting them: those another agent session explains
are left to it, and the rest are marked as changed outside this session's tool calls.

A moved document is compared with the one it replaced. The source comes from a patch's
`Move to` line, from an unchanged size and modification time, from a unique matching
file name, or from the most similar of up to 20 documents that disappeared this turn.
When the checked-out commit moves during the turn (`git pull`, `merge`, `checkout` or
`rebase`), each new commit counts as brought in only with proof that nobody wrote it
here during the turn: it predates the turn, `HEAD` held it before the turn, or a
remote-tracking branch or `FETCH_HEAD` contains it. A document that matches the newest
such commit is not treated as the agent's edit. In a document Git merged, a line counts as changed this turn only
if it appears in neither the turn's original nor the version brought in. Commits made
during the turn, including the agent's own and those a rebase rewrites, count as its edits.

A modified document is checked wherever it sits in the corpus. Its original text comes,
in order, from text kept when the turn started (documents the request names, configured
drafts, then the most recently modified); from the edit tool's replaced text, accepted
only for the first change the hook sees and only when its size matches the recorded
original; or from the Git commit checked out when the turn started, if the file had no
uncommitted change then. Otherwise the report says the original is unavailable.
A changed glossary invalidates cached checks.

`Stop` asks for at most one correction pass per user turn, and only for clear findings
in lines the turn changed. Findings in unchanged lines are counted for the team. Mentions
the vocabulary reserves for a person's decision are listed as "do not change". Findings
in a document whose original is unknown are listed without a correction request. Stop
honors `stop_hook_active`. Without a stable session identity, it cannot enforce the turn
budget and does not block completion. Unresolved findings, failed checks, and changed
files that were not checked remain visible in the completion report.

These are advisory checks of registered spellings and local structure. They do
not prove that every concept or translation is correct. The agent should still
call `termline_check` on its full draft before finishing.

## Choose terms

When no existing definition fits, the agent uses `termline_propose` with a name,
definition, language, and author. A pending proposal is not a team standard.
The startup/task message reports pending proposals; approval remains a human action.

Prepare the existing review interface:

```sh
uv run termline review --project "$TERMLINE_PROJECT" prepare
```

Use the returned session ID with
`uv run termline review --project "$TERMLINE_PROJECT" open SESSION`.
The review page brings together candidates found in documents and agent proposals.
Compare definitions and source examples, then choose the appropriate option on a card.
Where a card offers alternatives, choose one or type your own wording or definition.
Proposal cards also let you edit the term and definition before saving, and add an
appropriate spelling to an existing concept. Approve, reject or defer proposals.
Replacing an approved definition requires a separate explicit choice on the review page.
A saved approval is visible to another agent on its next tool call.

## Update documents

For a recorded term change, `termline_plan` previews which passages should change,
stay unchanged or go to a person. Use a passage's mention ID with `termline_why` to
inspect the rule and source evidence behind that decision. A person reviews the
choices and document diff before applying the update through the review workflow
or the Claude Code plugin's `/termline:apply` command. Choosing a standard term and
applying it to existing documents are separate actions.

## Connection and installation details

### Share reviewed vocabulary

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

### Inspect, disable hooks, or remove the installation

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

Per-session records live in `.cache/termline-agent/sessions`. Each session has a small
record (observed changes, findings and the correction budget) and two larger companion
files (corpus fingerprints and kept original text). When a session starts, companions
idle for a day are deleted; a resumed session fingerprints the corpus again and still
detects the changes it already observed. Records idle for 30 days, Claude Code's
default transcript retention, are removed. Cleanup uses file times only, skips any
session whose hook is running, and runs only when no other hook is active.

Project installations record absolute Python and project paths. After moving a checkout,
replacing its environment, or cloning onto another machine, install in the new location.
If settings were copied without the journal, review and remove stale termline entries
before reinstalling. The installer preserves conflicting entries rather than replacing them.

## Limits and verification

Times count from the start of the hook process; the client stops a hook after 8 seconds.
Fingerprinting stops after 3 seconds, keeping original text after 4, and no new document
is read or checked after 4.5. After 6 seconds the hook stops reviewing and saves; changed
documents it did not reach are found again at the next event. Changed documents past that point are recorded unread and
checked on later events, including the next turn if this one ends without `Stop`.
A document whose check reaches the 7-second limit is reported and not retried until it
or the vocabulary changes. On a 92,684-document corpus, a terminal command or `Stop`
with no change takes about 1.3 seconds; a file edit takes about 0.15 seconds, because
it reviews only its own document. `PreToolUse` adds about 0.08 seconds to each terminal
command. With 20,000 documents changed at once, each terminal command or `Stop` checks
a few hundred more and finishes in about 5 seconds; at that rate a backlog that size
takes about 100 events, and the rest are listed as not yet checked meanwhile. A
corpus walk that runs past 3 seconds is reported as possibly missing changes.

Change detection covers up to 100,000 configured Markdown files. Original text is kept
for up to 2,000 documents and 8 MiB per turn. Documents over 256 KiB are not checked
automatically; when one changes, the report names it. Only configured Markdown is
checked. Reports are capped at 6,000 characters; Context has explicit limits.

When a waiting writer (an approval or proposal) leaves a marker beside the store, new
readers step aside for up to a second, so frequent hook and MCP reads do not keep a
person's approval out. A writer waits up to 5 seconds for open readers to close.

### Remaining limitations

- Attribution follows hook events and file times. A file changed by a tool the hooks do
  not match, such as another MCP server or a background process, is listed as changed
  elsewhere rather than checked. A change made by a person or another session while
  this session's terminal command is running is attributed to this session unless a
  file tool of the other session wrote it. After this session's file tool names a
  document, a person's later edit to it is attributed to this session too.
- Content applied without moving `HEAD` to that commit counts as the agent's edit:
  `merge --squash`, `checkout BRANCH -- PATH`, `cherry-pick`, `revert`, `am` and
  `stash pop`. So does a local branch's commit made during the turn and never fetched.
- Text written in a linked worktree that has no termline installation is not checked.
  When such a branch is pushed and merged back, or merged in a later turn, its commits
  count as brought in. Install termline in each worktree.
- If a turn ends without `Stop`, changes of an interrupted command are not carried into
  the next turn.
- Terminal edits to a large corpus outside Git can leave the original unknown. Findings
  in those documents are listed but not sent for correction, and changes to protected
  spellings there are not compared.
- On a coarse-timestamp file system, an edit within 2 seconds of the turn's start that
  keeps the size and both timestamps unchanged can be missed for a document whose
  original is not kept.
- A tool's replaced text is trusted as the original only when its size matches the
  recorded original, so an earlier same-size change by an unmatched tool can pass.
- A very large batch is checked over several events. Until it finishes, `Stop` lists the
  documents not yet checked instead of their findings. A new proposal changes the store,
  so cached results are checked again.
- A moved document keeps decisions recorded for its old path only when they are recorded
  again for the new one.
- An agent with a terminal can still run `termline approve`, `reject`, `record-rename`,
  `review decide` or `apply` itself. The instructions forbid it; to enforce it, deny those commands in the
  client's permission settings.
- Session records keep observed changes, findings and up to 8 MiB of recovered original
  text for 30 days; after a 20,000-document batch a record can reach about 14 MB.
- When the client's working directory is outside the configured project, the hooks only
  say that checks did not run there.
- These checks cover registered spellings and local structure. They do not show that
  every concept or translation is correct, and only configured Markdown is checked.

Tests exercise real stores, hooks, concurrent HTTP clients, approval, store replacement,
and the cases above. They do not establish live LLM quality, lower token cost, or every
client version's behavior.
