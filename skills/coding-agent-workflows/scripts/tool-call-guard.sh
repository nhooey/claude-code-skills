#!/usr/bin/env bash
# PreToolUse (Bash|run_command|Read|read_file) hook: block prefix-breaking
# `cd ... &&` chains for allowlisted tools and reads of protected
# `~/.gemini/antigravity-cli/*.json` config files.
#
# Exits at once, printing nothing, when the hook's input contains neither `&&`
# nor `.gemini/antigravity-cli/`. Anything else goes to tool_call_guard.py
# beside this script, which decides. Does nothing when python3 isn't on PATH.

set -u

# The whole input, read without starting a process; read stops at end of input.
IFS= read -r -d '' input || true

case "$input" in
*'&&'* | *'.gemini/antigravity-cli/'*) ;;
*) exit 0 ;;
esac

here=${BASH_SOURCE[0]%/*}
[ "$here" != "${BASH_SOURCE[0]}" ] || here=.
command -v python3 >/dev/null 2>&1 || exit 0
exec python3 -I -S "$here/tool_call_guard.py" <<<"$input"
