# Check a pull request with termline

In a repository with a root `termline.toml`, vocabulary CSV files and a configured corpus, add the workflow with this command from the repository root.

```sh
mkdir -p .github/workflows && curl -fsSL https://raw.githubusercontent.com/junjunjunbong/termline/main/examples/github/termline-check.yml -o .github/workflows/termline-check.yml
```

The workflow checks out the proposed merge with its base history. The action installs its own copy of termline with pip, builds the PR's vocabulary, then runs `termline check --diff "$BASE_SHA" --format md` on changed Markdown lines. It reads the JSON form of that check for the comment. A newly added ID in `vocab/changes.csv` also triggers a corpus scan and a plan for that change.

The comment shows counts by finding kind, the highest-priority findings with file and line, and rename, keep, review and unrelated totals by language for each new change. A later push updates the same bot comment. Findings are advisory. The job summary contains the comment, and the action's `markdown-report` output names the complete Markdown report on the runner.

The example uses a Linux runner and requests `contents: read` and `pull-requests: write`. GitHub supplies the token to `gh`. If repository policy gives a fork or Dependabot PR a read-only token, the comment step reports the permission error and the check results are available in the job summary.

## Preview a comment locally

Render the sample report from the termline checkout.

```sh
uv run python examples/github/render_comment.py examples/github/fixture.json
```

## Connect a coding agent

Install the checkout with its agent extra and activate the environment in the shell used to launch your client.

```sh
uv sync --extra agent
. .venv/bin/activate
```

From the project that owns the store, install the shared vocabulary tools and usage guide for Claude Code in one command.

```sh
termline install-agent --client claude-code --store termline.rl --write
```

Reopen the project in Claude Code and enable the project server when prompted. The installer merges a `termline` entry into `.mcp.json` and places the [usage guide](../../skills/termline/SKILL.md) at `.claude/skills/termline/SKILL.md`. Omit `--write` to preview the JSON.

For Codex, run `termline install-agent --client codex --store termline.rl` and copy the printed table into the trusted project's `.codex/config.toml`. Open the client at the project root so relative store paths resolve there. For another stdio client, `--client print` prints the launch command.
