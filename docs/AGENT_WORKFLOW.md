# Use termline with Claude Code and Codex

termline helps teams choose project terminology and keep it consistent across documents,
languages and AI agents. People remember three commands; agents look up, check and propose
on their own.

| Command | Claude Code | Codex | What the person does |
|---|---|---|---|
| **start** | `/termline-start` | `$termline-start` | Choose the project's first standard terms, then review and approve the resulting document updates. |
| **review** | `/termline-review` | `$termline-review` | Check the project's terminology: settle open questions on the review page, then approve the document diff. |
| **rename** | `/termline-rename` | `$termline-rename` | Rename one term across the project: decide the affected passages, then approve the document diff. |

With the Claude Code marketplace plugin the same commands are `/termline:start`,
`/termline:review` and `/termline:rename`. Every client renders them from the same steps in
[`termline/commands`](../termline/commands), so the workflow is identical. Merging, splitting,
editing a definition or writing your own wording are choices on the review page. Approval
and document-apply operations are not exposed as agent MCP tools; documents change only
after the person confirms the exact diff in the shared review flow.

## Install

Run these commands from a termline checkout with `uv` installed. The project needs no
termline setup first; start creates it.

```sh
uv sync --frozen --extra agent
export TERMLINE_PROJECT="/absolute/path/to/project"
uv run termline install-agent --client both --project "$TERMLINE_PROJECT" --write
```

Choose `--client claude-code` or `--client codex` for one client; omit `--write` to preview.
For the bundled example, set `TERMLINE_PROJECT` to the absolute path of `examples/quickstart`.

Open a new client session in the project. In Claude Code, review the project MCP
consent and inspect `/hooks`. In Codex, trust the project only after reviewing it,
then use `/hooks` to inspect and approve the installed commands when requested.
The installer does not grant trust or bypass client permissions. Hook support
must be available in the client version you use.

| Client | Project MCP configuration | Hooks | Agent Skill | Commands |
|---|---|---|---|---|
| Claude Code | `.mcp.json` | `.claude/settings.local.json` | `.claude/skills/termline/SKILL.md` | `.claude/skills/termline-{start,review,rename}/SKILL.md` |
| Codex | `.codex/config.toml` | `.codex/hooks.json` | `.agents/skills/termline/SKILL.md` | `.agents/skills/termline-{start,review,rename}/` |

The command skills only run when a person invokes them: Claude Code reads
`disable-model-invocation: true`, and each Codex skill has an `agents/openai.yaml` with
`allow_implicit_invocation: false`. termline never scans `.claude`, `.agents` or `.codex`
as documentation.

Hook, MCP and command paths contain this machine's absolute paths. Claude Code hooks go in
the personal `.claude/settings.local.json`. The installer does not edit `.gitignore`;
keep that file, `.codex/hooks.json` and `.mcp.json` out of version control, and install
separately in each checkout or worktree. A copied `.mcp.json` still serves the store of
the checkout where it was installed. The commands start Python without the working directory on its
import path, so a `termline` folder inside the documentation project is never run.

Use one termline integration in each client. If the Claude Code marketplace
plugin is already active, choose that integration or the project installation;
disable the duplicate plugin/server before enabling the other. The installer
does not disable a plugin or replace a conflicting existing termline entry.

## Upgrade an existing installation

After updating termline, rerun `uv run termline install-agent --client both --project "$TERMLINE_PROJECT" --write`
(or your selected client) to refresh the installed skill and command instructions. Reload
the client's MCP connection so it discovers the three-tool interface. For the marketplace
plugin, update it and use `/reload-plugins`.

Existing callers of the former context tool should use
`termline_lookup(text=..., lang=..., scope="text")`. The old gap, plan and explanation
operations remain available through `termline gaps`, `termline plan` and `termline why`
during a requested review. Vocabulary CSV formats are unchanged. This reload is for the
software upgrade; subsequent glossary decisions still appear on the next lookup in the
same session.

## start

The agent runs `termline start`, which initializes the project if needed, scans its
Markdown and lists the documents. The agent reads them and files competing spellings,
shared names with distinct meanings and new terms; termline validates every example
against the corpus. The review page opens with the agent's suggestions. The person chooses
the standard names, splits or keeps meanings, writes their own wording or defers a card.
Saving those choices records the glossary. The same command then continues into the
document review with `termline review continue SESSION`: inspect the affected passages,
finish the review, and confirm the exact diff in chat before it is applied. There is no
need to invoke review again just to finish start.

## review

1. `termline review scan [--path PATH]` rescans the documents and reports the open glossary items, the
   document places that do not follow the glossary, and translated passages without a
   registered local spelling. With a file or folder selected, document findings and the
   subsequent document review stay in that scope. The agent proposes spellings for those
   translations and files terminology the glossary lacks.
2. `termline review prepare [--path PATH]` (or `--add-findings -` with the agent's findings) opens the
   terms page: agent proposals, missing spellings, new findings and deferred cards. Saving
   changes the glossary only.
3. `termline review continue SESSION` prepares the linked documents page using the
   current approved glossary. It carries the reviewer and any document scope forward.
   The page includes earlier renames and the terms just chosen. Clear cases are listed
   with their evidence; uncertain passages are cards. After Finish the agent shows the
   diff and asks for confirmation in chat. Only then does it run
   `termline review apply SESSION --token TOKEN` with the document session and preview token.

Repeating `continue` returns the same linked document session instead of opening a new
review. Deferred glossary choices stay pending. `review prepare --documents [--path PATH]`
remains available when a terminal user wants to review document changes directly.

## rename

`termline rename OLD NEW --decided-by PERSON` records the new standard and who chose it,
and reports the affected passages per language. `termline review prepare --change CHANGE`
opens the passages of that rename with their translation evidence. After Finish and the
person's confirmation in chat, `termline review apply` writes the diff. Passages left for
later return in the next review.

Each step prints JSON and runs the same way from a terminal: put `--project DIR` before
the command, as in `termline --project DIR review scan`.

## What agents do on their own

The MCP server exposes three tools:

| Tool | Responsibility |
|---|---|
| `termline_lookup` | Read approved vocabulary for one concept or a passage. |
| `termline_check` | Check draft text or a saved document when hooks do not cover it. |
| `termline_propose` | File a candidate term or attested spelling for human review. |

`context` remains a CLI inspection command. `gaps`, `plan` and `why` remain CLI
diagnostics and review internals. Approval and document application stay in the human
review flow.

Claude Code (plugin or project installation) and Codex run the same lifecycle hooks, so
looking up, checking and proposing work the same way in both. Ask either agent to write
or edit a document normally, for example:

> Update docs/en/evaluation.md to explain the evaluation batch and scoring guide.

### Lookup

When a turn starts, the hook records the size and timestamps of every configured
document and keeps the original text of a bounded set. `UserPromptSubmit` starts a
fresh turn; the original text of up to two configured Markdown files the request names
is kept first. It does not read arbitrary paths mentioned in a prompt. The standing
instructions are in the Agent Skill, which the client loads once, not in each request.
When a session starts, the hook adds one line saying that its checks are active, so the
agent can tell a passing check's silence from a session without hooks.

`termline.toml` chooses whether the hooks also add vocabulary:

```toml
[agent]
context_injection = "on_demand"   # the default; or "auto"
```

With `on_demand`, `SessionStart` and `UserPromptSubmit` add no vocabulary and an ordinary
request gets no hook output at all. The agent calls `termline_lookup` with `scope: "text"`
when a task names, defines, translates or abbreviates concepts. With `auto`, both events
also add vocabulary relevant to the request and the named files, using the same retrieval
engine; with no relevant terms that is a short lookup reminder rather than the whole
glossary. Change tracking and checks are the same in both modes. Any other value, or
another key in `[agent]`, is refused: the hook reports the error at session start and
with each request, adds no vocabulary, and keeps checking edits.

Registered names and aliases take priority. Similar names are marked as candidates;
different concepts retain separate definitions. Missing translations remain missing.

One tool covers both lookup needs:

| Call | Use it for |
|---|---|
| `termline_lookup(text, lang, scope="text")` | Vocabulary relevant to a task, passage or whole document, in the target language. |
| `termline_lookup(text, lang)` | One term, concept ID or description of a meaning; compare definitions before choosing. |

By default text scope returns the compact detail: `context` holds one line per term with
the text's spelling, the form to use, allowed (`also`) and avoided forms, protected
spellings and a short definition. It reads up to 200,000 characters, so a whole document
fits one call, and `coverage` reports how much it read. For agents it also finds regular
English plurals of a term (`scoring guides`). Hooks with `auto` inject the same detail.

`detail: "full"` returns a single `matches` list and a `truncated` flag instead. It
preserves each returned concept's ID, definition, preferred spellings, protected forms and
ambiguity, and reads at most the first 20,000 input characters. Its default result budget
is 12 concepts and 6,000 characters of serialized matches; explicit `limit` and `max_chars`
are capped at 32 concepts and 20,000 characters. The character budget excludes the
response envelope. A complete concept record is either included or omitted; definitions
are not cut mid-sentence. `include_forms: true` adds registered spellings to full records
and to term scope.

Neither detail echoes the passage. If the result is truncated, retrieve the missing
portion separately. Reuse vocabulary already supplied when it answers the question;
another lookup is only needed for missing or ambiguous details.

You can inspect retrieval without a model call:

```sh
uv run termline context --project "$TERMLINE_PROJECT" \
  --text "Update the test batch and score guide." --lang en
```

`termline verify` checks translations without a model call. Each line of the JSONL file
holds an `id`, a `source` and a `translation`. It lists the terms termline finds in a source
whose preferred or allowed target form is absent from the translation. The check accepts
an inflected or compound form, so read it as a list of places to look, not as a verdict.

```sh
uv run termline verify --project "$TERMLINE_PROJECT" --lang ko translations.jsonl
```

### Checks

`termline_check` checks a draft against the registered vocabulary. Given `text`, even an
empty one, it checks that text, and `path` only says where the text belongs. Without
`text`, `path` names a saved document that `termline.toml` manages, a corpus Markdown
file or a configured draft, which termline reads from disk (up to 4 MiB) in its
configured language unless `lang` says otherwise; findings then carry line numbers.
Other paths, symbolic links and unreadable files are refused with the reason, as is a
call with neither. For a long document, `grouped=true` states each repeated finding once
with the span, and in a saved document the line, of every place it occurs. The review workflow also supplies aligned translations whose source
names a concept but whose translation has no registered local form. The passage may
omit the concept or use an unregistered spelling; read the paired text before proposing
a term. `termline gaps` remains available as a CLI diagnostic during a requested review.

`PostToolUse` checks a document named by an edit or patch tool. After a terminal
command it compares the configured corpus with the turn's baseline. A check that passes
is silent. It reports only results that are new since the previous event, so unrelated
commands stay quiet.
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
A document's result is reused only while its content, the glossary and a completed
check all match: each record keeps the document's fingerprint and digest, the store's
revision and the check's status. A changed document or glossary is checked again. A
record of a failed, timed-out, skipped or deferred check, or of a check whose original
is unknown, never counts as a pass, even with no findings. A failed check is retried at
the next event. A timed-out one is not retried until the document or the glossary
changes. A document still unchecked when a turn ends, new or existing, stays tracked in
the next turn and is checked against its text from before the change, not against that
turn's starting text, so a document the agent created is never mistaken for an
unchanged one.

A timeout, a failed check or a document that could not be read is told when it is first
found and, if it is still unresolved, once more when the work ends at `Stop`. The same
failure for the same text and glossary is not repeated after that, in this turn or a
later one; it stays recorded as unresolved, and any report the hook still gives says the
check must not be described as clean. A changed document, glossary or outcome is
handled as new. The report asks the agent to check such a document itself with
`termline_check(path=...)`.

`Stop` asks for at most one correction pass per user turn, and only for clear findings
in lines the turn changed. Findings in unchanged lines are counted for the team when
there is something else to report. Mentions
the vocabulary reserves for a person's decision are listed as "do not change". Findings
in a document whose original is unknown are listed without a correction request. Stop
honors `stop_hook_active`. Without a stable session identity, it cannot enforce the turn
budget and does not block completion. Unresolved findings, failed checks, and changed
files that were not checked remain visible in the completion report.

When every changed document passed and nothing else needs saying, `Stop` is silent, as
is `PostToolUse`; findings in unchanged lines alone do not break that silence. The agent
does not call `termline_check` to confirm a document the hooks checked; it calls it for
drafts the hooks do not see, such as unsaved text or files `termline.toml` does not
manage, and for documents a hook reports as unchecked. A whole hook that fails reports
`termline check unavailable`.

These are advisory checks of registered spellings and local structure. They do
not prove that every concept or translation is correct.

### Proposals

When no existing definition fits, the agent uses `termline_propose` with a name,
definition, language, and author, and gets back only that proposal's registration
result. A pending proposal is not a team standard. The hooks do not announce pending
proposals in either mode; the person sees them when running review, where approval
remains a human action. Nor does session start count document places that wait for
review; review lists them. A saved approval is visible to another agent on its next tool call.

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
  `review decide`, `review apply` or `apply` itself. The instructions forbid it; to enforce it, deny those commands in the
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
