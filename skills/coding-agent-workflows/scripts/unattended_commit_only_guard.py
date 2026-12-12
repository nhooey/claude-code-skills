#!/usr/bin/env python3
"""unattended_commit_only_guard: block prompt- or push-triggering commands when unattended.

A PreToolUse hook for Bash / run_command, run by unattended-commit-only-guard.sh
with the hook's JSON input on stdin. Standard library only, Python 3.9+.

Activates exclusively when `UNATTENDED_COMMIT_ONLY=1` is set in the environment.
When active, deterministically rejects `rm`, `git push`, `gh`, `secretspec`,
`op`, and `sudo` invocations (including inside compound commands, subshells,
command substitutions, wrapper commands, and `bash -c` / `sh -c` strings) with
an actionable error suggesting safe local alternatives.
When `UNATTENDED_COMMIT_ONLY` is unset or not `1`, returns no output as a no-op.
"""

from __future__ import annotations

import json
import os
import posixpath
import re
import sys
from collections.abc import Mapping, Sequence

SKILL = "coding-agent-workflows"
ENV_VAR = "UNATTENDED_COMMIT_ONLY"

COMMAND_TOOLS = frozenset(("Bash", "run_command"))
BLOCKED_BINARIES = frozenset(("rm", "gh", "secretspec", "op", "sudo"))
SHELL_WRAPPERS = frozenset(("sh", "bash", "zsh", "dash", "ksh"))
LEADING_KEYWORDS = frozenset(("if", "then", "elif", "else", "do", "while", "until", "!", "time", "coproc"))

ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

GIT_FLAGS_WITH_VALUE = frozenset(
    (
        "-C",
        "-c",
        "--git-dir",
        "--work-tree",
        "--namespace",
        "--super-prefix",
        "--config-env",
    )
)

ALTERNATIVES: Mapping[str, str] = {
    "rm": (
        "Leave files in place or revert tracked edits with `git restore <path>`, "
        "and note any cleanup for an interactive session."
    ),
    "git push": (
        "Keep commits local on the current branch (`git status`, `git add`, `git commit`); "
        "push and open PRs interactively after the unattended run."
    ),
    "gh": (
        "Skip GitHub CLI operations during the unattended run; "
        "commit locally and run `gh` interactively afterward."
    ),
    "secretspec": (
        "Avoid secret lookups during unattended runs; "
        "run local checks (`nix flake check`, `cargo test`) that need no credentials."
    ),
    "op": (
        "Avoid 1Password CLI prompts during unattended runs; "
        "defer credentialed operations to an interactive session."
    ),
    "sudo": (
        "Avoid privileged machine-wide changes during unattended runs; "
        "stay within project-local tools and commits (`nix flake check`, `git commit`)."
    ),
}


# ---- core


def command_from(tool_input: Mapping[str, object]) -> str | None:
    """Extract the shell command string from Claude Code or Antigravity tool_input."""
    for key in ("command", "CommandLine"):
        value = tool_input.get(key)
        if isinstance(value, str):
            return value
    return None


def _read_command_sub(text: str, start: int) -> tuple[str, int]:
    """Read a `$(...)` body starting after `$(` and return `(body, next_index)`."""
    depth = 1
    i = start
    n = len(text)
    quote: str | None = None
    while i < n and depth > 0:
        ch = text[i]
        if quote == "'":
            if ch == "'":
                quote = None
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if quote == '"':
            if ch == '"':
                quote = None
            elif ch == "$" and i + 1 < n and text[i + 1] == "(":
                depth += 1
                i += 2
                continue
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
        elif ch == "$" and i + 1 < n and text[i + 1] == "(":
            depth += 1
            i += 2
            continue
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return text[start:i], i + 1
        i += 1
    return text[start:i], i


def _read_backtick(text: str, start: int) -> tuple[str, int]:
    """Read a backtick command substitution starting after `` ` ``."""
    i = start
    n = len(text)
    chars: list[str] = []
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            chars.append(text[i + 1])
            i += 2
            continue
        if ch == "`":
            return "".join(chars), i + 1
        chars.append(ch)
        i += 1
    return "".join(chars), i


def _tokenize_and_extract_subs(command: str) -> tuple[tuple[tuple[str, str], ...], tuple[str, ...]]:
    """Split `command` into `(kind, value)` tokens plus any nested command substitution bodies."""
    tokens: list[tuple[str, str]] = []
    subs: list[str] = []
    current: list[str] = []
    has_word = False
    i = 0
    n = len(command)

    def flush() -> None:
        nonlocal has_word
        if has_word:
            tokens.append(("word", "".join(current)))
            current.clear()
            has_word = False

    while i < n:
        ch = command[i]
        if ch in (" ", "\t", "\r"):
            flush()
            i += 1
            continue
        if ch == "#" and not has_word:
            newline = command.find("\n", i)
            i = n if newline == -1 else newline
            continue
        if ch == "\n":
            flush()
            tokens.append(("op", "\n"))
            i += 1
            continue
        if ch in (";", "(", ")", "{", "}"):
            flush()
            tokens.append(("op", ch))
            i += 1
            continue
        if ch in ("&", "|"):
            flush()
            if i + 1 < n and command[i + 1] in ("&", "|"):
                tokens.append(("op", command[i : i + 2]))
                i += 2
            else:
                tokens.append(("op", ch))
                i += 1
            continue
        if ch == "'":
            has_word = True
            end = command.find("'", i + 1)
            if end == -1:
                current.append(command[i + 1 :])
                i = n
            else:
                current.append(command[i + 1 : end])
                i = end + 1
            continue
        if ch == '"':
            has_word = True
            i += 1
            while i < n and command[i] != '"':
                c = command[i]
                if c == "\\" and i + 1 < n:
                    nxt = command[i + 1]
                    current.append(nxt if nxt in ('"', "\\", "$", "`", "\n") else c + nxt)
                    i += 2
                    continue
                if c == "$" and i + 1 < n and command[i + 1] == "(":
                    body, i = _read_command_sub(command, i + 2)
                    subs.append(body)
                    current.append("$()")
                    continue
                if c == "`":
                    body, i = _read_backtick(command, i + 1)
                    subs.append(body)
                    current.append("``")
                    continue
                current.append(c)
                i += 1
            if i < n and command[i] == '"':
                i += 1
            continue
        if ch == "\\" and i + 1 < n:
            has_word = True
            nxt = command[i + 1]
            if nxt != "\n":
                current.append(nxt)
            i += 2
            continue
        if ch == "$" and i + 1 < n and command[i + 1] == "(":
            has_word = True
            body, i = _read_command_sub(command, i + 2)
            subs.append(body)
            current.append("$()")
            continue
        if ch == "`":
            has_word = True
            body, i = _read_backtick(command, i + 1)
            subs.append(body)
            current.append("``")
            continue
        has_word = True
        current.append(ch)
        i += 1

    flush()
    return tuple(tokens), tuple(subs)


def _split_segments(tokens: Sequence[tuple[str, str]]) -> tuple[tuple[str, ...], ...]:
    """Group word tokens into simple command segments separated by control operators."""
    segments: list[tuple[str, ...]] = []
    buf: list[str] = []
    for kind, value in tokens:
        if kind == "op":
            if buf:
                segments.append(tuple(buf))
                buf.clear()
        else:
            buf.append(value)
    if buf:
        segments.append(tuple(buf))
    return tuple(segments)


def _strip_leading_wrappers(words: Sequence[str]) -> tuple[str, ...]:
    """Drop leading shell keywords, env assignments, and transparent command wrappers."""
    items = list(words)
    while items:
        head = items[0]
        if head in LEADING_KEYWORDS or ENV_ASSIGN_RE.match(head):
            items.pop(0)
            continue
        base = posixpath.basename(head)
        if base == "env":
            items.pop(0)
            while items:
                arg = items[0]
                if arg == "--":
                    items.pop(0)
                    break
                if arg in ("-u", "-C", "-S", "--unset", "--chdir", "--split-string"):
                    items.pop(0)
                    if items:
                        items.pop(0)
                    continue
                if arg.startswith("-") or ENV_ASSIGN_RE.match(arg):
                    items.pop(0)
                    continue
                break
            continue
        if base == "command":
            idx = 1
            query_only = False
            while idx < len(items) and items[idx].startswith("-") and items[idx] != "--":
                if "v" in items[idx] or "V" in items[idx]:
                    query_only = True
                idx += 1
            if query_only:
                return tuple(items)
            if idx < len(items) and items[idx] == "--":
                idx += 1
            items = items[idx:]
            continue
        if base in ("exec", "nohup"):
            items.pop(0)
            while items and items[0].startswith("-"):
                flag = items.pop(0)
                if flag == "--":
                    break
                if base == "exec" and flag == "-a" and items:
                    items.pop(0)
            continue
        if base == "nice":
            items.pop(0)
            while items and items[0].startswith("-"):
                flag = items.pop(0)
                if flag == "--":
                    break
                if flag == "-n" and items:
                    items.pop(0)
            continue
        if base == "timeout":
            items.pop(0)
            while items and items[0].startswith("-"):
                flag = items.pop(0)
                if flag == "--":
                    break
                if flag in ("-k", "-s", "--kill-after", "--signal") and items:
                    items.pop(0)
            if items:
                items.pop(0)  # duration
            continue
        if base == "xargs":
            items.pop(0)
            while items and items[0].startswith("-"):
                flag = items.pop(0)
                if flag == "--":
                    break
                if flag in ("-I", "-L", "-n", "-P", "-s", "-d", "-E", "-a", "-J", "-R") and items:
                    items.pop(0)
            continue
        if base == "resource-gate" and len(items) >= 2 and items[1] == "run":
            items = items[2:]
            while items and items[0].startswith("-"):
                flag = items.pop(0)
                if flag == "--":
                    break
            continue
        break
    return tuple(items)


def _git_subcommand(args: Sequence[str]) -> str | None:
    """Return the git subcommand name after skipping git global options."""
    i = 0
    n = len(args)
    while i < n:
        arg = args[i]
        if arg == "--":
            return args[i + 1] if i + 1 < n else None
        if arg in GIT_FLAGS_WITH_VALUE:
            i += 2
            continue
        if arg.startswith("-"):
            i += 1
            continue
        return arg
    return None


def _shell_c_payload(words: Sequence[str]) -> str | None:
    """If `words` invokes `sh -c <payload>` (or bash/zsh -lc ...), return `<payload>`."""
    if not words:
        return None
    if posixpath.basename(words[0]) not in SHELL_WRAPPERS:
        return None
    i = 1
    n = len(words)
    while i < n:
        arg = words[i]
        if arg == "--":
            return None
        if arg == "-o" and i + 1 < n:
            i += 2
            continue
        if arg.startswith("-") and not arg.startswith("--") and "c" in arg[1:]:
            return words[i + 1] if i + 1 < n else None
        if not arg.startswith("-"):
            return None
        i += 1
    return None


def _find_exec_subcommands(words: Sequence[str]) -> tuple[tuple[str, ...], ...]:
    """Extract subcommands passed to `find ... -exec <cmd> ... ;/+`."""
    if not words or posixpath.basename(words[0]) != "find":
        return ()
    found: list[tuple[str, ...]] = []
    i = 1
    n = len(words)
    while i < n:
        if words[i] in ("-exec", "-execdir", "-ok", "-okdir"):
            i += 1
            buf: list[str] = []
            while i < n and words[i] not in (";", "+"):
                buf.append(words[i])
                i += 1
            if buf:
                found.append(tuple(buf))
        i += 1
    return tuple(found)


def _blocked_in_segment(segment: Sequence[str], depth: int) -> str | None:
    words = _strip_leading_wrappers(segment)
    if not words:
        return None
    base = posixpath.basename(words[0])
    if base in BLOCKED_BINARIES:
        return base
    if base == "git" and _git_subcommand(words[1:]) == "push":
        return "git push"
    if depth < 4:
        payload = _shell_c_payload(words)
        if payload is not None:
            nested = find_blocked_command(payload, _depth=depth + 1)
            if nested is not None:
                return nested
        for sub_words in _find_exec_subcommands(words):
            nested = _blocked_in_segment(sub_words, depth + 1)
            if nested is not None:
                return nested
    return None


def find_blocked_command(command: str, *, _depth: int = 0) -> str | None:
    """Return the first blocked command name (`rm`, `git push`, `gh`, `secretspec`, `op`, `sudo`) or None."""
    if not command.strip():
        return None
    tokens, subs = _tokenize_and_extract_subs(command)
    for segment in _split_segments(tokens):
        blocked = _blocked_in_segment(segment, _depth)
        if blocked is not None:
            return blocked
    if _depth < 4:
        for sub in subs:
            blocked = find_blocked_command(sub, _depth=_depth + 1)
            if blocked is not None:
                return blocked
    return None


def block_reason(blocked: str) -> str:
    """Build a clear, actionable denial message for a blocked unattended command."""
    alternative = ALTERNATIVES[blocked]
    return (
        f"Unattended commit-only guard (`{SKILL}`): `{blocked}` is blocked because "
        f"`{ENV_VAR}=1` restricts this session to local commit-only operations. "
        f"{alternative}"
    )


def decide(event: Mapping[str, object], *, unattended_commit_only: bool) -> dict[str, object] | None:
    """Return the hook's JSON output for one PreToolUse event, or None to pass through untouched."""
    if not unattended_commit_only or event.get("hook_event_name") != "PreToolUse":
        return None
    if event.get("tool_name") not in COMMAND_TOOLS:
        return None
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, Mapping):
        return None
    command = command_from(tool_input)
    if command is None:
        return None
    blocked = find_blocked_command(command)
    if blocked is None:
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": block_reason(blocked),
        }
    }


# ---- shell


def main() -> int:
    if os.environ.get(ENV_VAR) != "1":
        return 0
    try:
        event = json.loads(sys.stdin.read())
    except ValueError:
        return 0
    if not isinstance(event, dict):
        return 0
    output = decide(event, unattended_commit_only=True)
    if output is not None:
        print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
