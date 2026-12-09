#!/bin/sh
# termline MCP server for benchmark runs whose CLI cannot take a per-run MCP config (the native Grok build).
# The runner sets TERMLINE_BENCH_STORE to the store built from the benchmark glossary.
[ -n "$TERMLINE_BENCH_STORE" ] || { echo "TERMLINE_BENCH_STORE is not set" >&2; exit 2; }
root=$(cd "$(dirname "$0")/../.." && pwd)
exec "$root/.venv/bin/python" -m termline.mcp_server --store "$TERMLINE_BENCH_STORE"
