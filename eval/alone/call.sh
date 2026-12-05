#!/bin/sh
# Run from the repository root.
set -eu
exec uv run python -m eval.alone.calls "$@"
