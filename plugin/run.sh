# Invoked by sh. Claude supplies absolute paths, including for projects with spaces.
# https://code.claude.com/docs/en/plugins
# https://code.claude.com/docs/en/plugins-reference
# https://code.claude.com/docs/en/plugin-marketplaces
# https://code.claude.com/docs/en/plugins/marketplace-reference
# https://code.claude.com/docs/en/plugins/host-marketplace
# https://code.claude.com/docs/en/plugins/loading
# https://code.claude.com/docs/en/hooks
# https://code.claude.com/docs/en/mcp#plugin-provided-mcp-servers
set -eu

mode=$1
shift
if [ "$mode" = workflow ]; then
    # Bash tool calls get these paths through substitutions in the command Markdown.
    CLAUDE_PLUGIN_ROOT=$(cd "$(dirname "$0")" && pwd)
    CLAUDE_PROJECT_DIR=$1
    CLAUDE_PLUGIN_DATA=$2
    shift 2
    export CLAUDE_PLUGIN_ROOT CLAUDE_PROJECT_DIR CLAUDE_PLUGIN_DATA
elif [ "$mode" != mcp ] && [ ! -f "${CLAUDE_PROJECT_DIR:-.}/termline.toml" ] && [ ! -f "${CLAUDE_PROJECT_DIR:-.}/.cache/termline-review/active-project" ]; then
    exit 0
fi

cd "$CLAUDE_PLUGIN_ROOT"
export UV_PROJECT_ENVIRONMENT="$CLAUDE_PLUGIN_DATA/venv"
python="$UV_PROJECT_ENVIRONMENT/bin/python"
if [ "$mode" = check ]; then
    # Only startup provisions dependencies. An edit must never run an installer.
    if [ -x "$python" ] && context=$("$python" -EsB post_edit.py 2>/dev/null) && [ -n "$context" ]; then
        printf '%s\n' "$context"
    fi
    exit 0
fi

unset VIRTUAL_ENV
uv sync --quiet --frozen --no-dev --extra agent --no-install-project
if [ "$mode" = mcp ]; then
    exec "$python" -EsB -m termline.mcp_server
elif [ "$mode" = workflow ]; then
    exec "$python" -EsB workflows.py "$@"
fi
# SessionStart systemMessage is visible in the person's transcript.
# https://code.claude.com/docs/en/hooks#json-output
if [ "$mode" = prepare ]; then
    exec "$python" -EsB notice.py
fi
