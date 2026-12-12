#!/usr/bin/env bash
# PreToolUse (Write|Edit|write_file|edit_file) hook: invoke
# `git-worktree-manager guard --mode <remind|block> --repository <dir>` to warn
# (default `remind`) or refuse (`block`) edits targeting a main checkout instead
# of an isolated linked worktree.
#
# Exits 0 silently when DIRTY_MAIN_CHECKOUT_GUARD_MODE=off or when
# `git-worktree-manager` or `python3` is absent on PATH.

set -u

case "${DIRTY_MAIN_CHECKOUT_GUARD_MODE:-remind}" in
off | OFF) exit 0 ;;
esac

command -v git-worktree-manager >/dev/null 2>&1 || exit 0
command -v python3 >/dev/null 2>&1 || exit 0

IFS= read -r -d '' input || true

here=${BASH_SOURCE[0]%/*}
[ "$here" != "${BASH_SOURCE[0]}" ] || here=.
exec python3 -I -S "$here/dirty_main_checkout_guard.py" <<<"$input"
