#!/usr/bin/env bash
# PreToolUse (Bash / run_command) hook: when UNATTENDED_COMMIT_ONLY=1 is set,
# deterministically reject `rm`, `git push`, `gh`, `secretspec`, `op`, and
# `sudo` invocations (including compound commands).
#
# Exits 0 immediately as a no-op when UNATTENDED_COMMIT_ONLY is not `1` or
# `python3` is absent on PATH.

set -u

[ "${UNATTENDED_COMMIT_ONLY-}" = "1" ] || exit 0
command -v python3 >/dev/null 2>&1 || exit 0

IFS= read -r -d '' input || true

here=${BASH_SOURCE[0]%/*}
[ "$here" != "${BASH_SOURCE[0]}" ] || here=.
exec python3 -I -S "$here/unattended_commit_only_guard.py" <<<"$input"
