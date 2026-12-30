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
# Compiled modules stay beside the environment. The plugin folder may be read-only and is left as installed.
bytecode="pycache_prefix=$CLAUDE_PLUGIN_DATA/pycache"
if [ "$mode" = hook ]; then
    # Only startup provisions dependencies. A lifecycle hook must never run an installer.
    if [ -x "$python" ]; then
        exec "$python" -Es -X "$bytecode" hook.py
    fi
    exit 0
fi

unset VIRTUAL_ENV
uv sync --quiet --frozen --no-dev --extra agent --no-install-project
if [ "$mode" = mcp ]; then
    exec "$python" -Es -X "$bytecode" -m termline.mcp_server
elif [ "$mode" = workflow ]; then
    exec "$python" -Es -X "$bytecode" workflows.py "$@"
fi
# prepare only provisions the dependencies above; it prints nothing.
