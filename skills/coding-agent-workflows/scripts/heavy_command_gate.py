#!/usr/bin/env python3
"""heavy_command_gate: wrap heavy Bash commands with `resource-gate run --`.

A PreToolUse hook for Claude Code's Bash tool, run by heavy-command-gate.sh
with the hook's JSON input on stdin. Standard library only, Python 3.9+.

Matches heavy build and test command prefixes (`nix build`, `nix flake check`,
`gradle`, `./gradlew`, `pytest`, `go test`, `go build`, `npm run build`,
`pnpm build`, `swift build`, `swift test`, `bazel`) and rewrites `tool_input`
to run through `resource-gate run -- ...` only when `resource-gate` is on PATH
and the command is not already wrapped with `resource-gate`.
"""

from __future__ import annotations

import functools
import json
import re
import shlex
import shutil
import sys
from collections.abc import Mapping

COMMAND_TOOLS = frozenset(("Bash",))

HEAVY_PREFIXES: tuple[str, ...] = (
    "nix build",
    "nix flake check",
    "gradle",
    "./gradlew",
    "pytest",
    "go test",
    "go build",
    "npm run build",
    "pnpm build",
    "swift build",
    "swift test",
    "bazel",
)


def _prefix_pattern(prefixes: tuple[str, ...]) -> re.Pattern[str]:
    alternatives = "|".join(r"\s+".join(re.escape(part) for part in prefix.split()) for prefix in prefixes)
    return re.compile(rf"^(?:{alternatives})(?=$|\s|[;&|<>])")


HEAVY_PREFIX_RE = _prefix_pattern(HEAVY_PREFIXES)
ALREADY_WRAPPED_RE = re.compile(r"^(?:\S+/)?resource-gate(?=$|\s)")


# ---- core


def is_already_wrapped(command: str) -> bool:
    """True when the command already starts with `resource-gate`."""
    return ALREADY_WRAPPED_RE.match(command.lstrip()) is not None


def is_heavy_command(command: str) -> bool:
    """True when the command starts with a gated heavy build/test prefix."""
    stripped = command.lstrip()
    if not stripped or is_already_wrapped(stripped):
        return False
    return HEAVY_PREFIX_RE.match(stripped) is not None


def _shell_syntax_step(
    acc: tuple[str, bool, bool],
    ch: str,
) -> tuple[str, bool, bool]:
    state, escaped, found = acc
    if found:
        return acc
    if escaped:
        return (state, False, False)
    if state == "single":
        return ("plain", False, False) if ch == "'" else acc
    if state == "double":
        if ch == "\\":
            return (state, True, False)
        if ch == '"':
            return ("plain", False, False)
        return (state, False, ch == "`")
    if ch == "\\":
        return (state, True, False)
    if ch == "'":
        return ("single", False, False)
    if ch == '"':
        return ("double", False, False)
    return (state, False, ch in ";|&><`")


def has_unquoted_shell_syntax(command: str) -> bool:
    """True when `command` contains shell control operators, redirections, or newlines outside quotes."""
    if "\n" in command or "\r" in command:
        return True
    _, _, found = functools.reduce(_shell_syntax_step, command, ("plain", False, False))
    return found


def wrap_command(command: str) -> str:
    """Wrap a heavy command with `resource-gate run --`."""
    stripped = command.strip()
    if has_unquoted_shell_syntax(stripped):
        return f"resource-gate run -- bash -c {shlex.quote(stripped)}"
    return f"resource-gate run -- {stripped}"


def decide(event: Mapping[str, object], *, has_resource_gate: bool) -> dict[str, object] | None:
    """Return the hook's JSON output for one PreToolUse event, or None to pass through untouched."""
    if not has_resource_gate or event.get("hook_event_name") != "PreToolUse":
        return None
    if event.get("tool_name") not in COMMAND_TOOLS:
        return None
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, Mapping):
        return None
    command = tool_input.get("command")
    if not isinstance(command, str) or not is_heavy_command(command):
        return None
    updated_input = {**tool_input, "command": wrap_command(command)}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "updatedInput": updated_input,
        }
    }


# ---- shell


def main() -> int:
    try:
        event = json.loads(sys.stdin.read())
    except ValueError:
        return 0
    if not isinstance(event, dict):
        return 0
    output = decide(event, has_resource_gate=shutil.which("resource-gate") is not None)
    if output is not None:
        print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
