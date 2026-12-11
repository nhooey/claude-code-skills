#!/usr/bin/env bash
# PreToolUse (Bash) hook: wrap heavy build and test commands with
# `resource-gate run -- ...` when `resource-gate` is on PATH.
#
# Exits 0 silently when `resource-gate` or `python3` is absent on PATH.

set -u

command -v resource-gate >/dev/null 2>&1 || exit 0
command -v python3 >/dev/null 2>&1 || exit 0

IFS= read -r -d '' input || true

here=${BASH_SOURCE[0]%/*}
[ "$here" != "${BASH_SOURCE[0]}" ] || here=.
exec python3 -I -S "$here/heavy_command_gate.py" <<<"$input"
