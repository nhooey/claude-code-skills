#!/usr/bin/env python3
"""Tests for unattended_commit_only_guard.py and unattended-commit-only-guard.sh."""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import unattended_commit_only_guard as guard

HERE = pathlib.Path(guard.__file__).resolve().parent


def bash_event(command: str, *, tool_name: str = "Bash") -> dict[str, object]:
    key = "CommandLine" if tool_name == "run_command" else "command"
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": tool_name,
        "tool_input": {key: command},
    }


BLOCKED_SIMPLE: tuple[tuple[str, str, str], ...] = (
    ("rm bare", "rm foo.txt", "rm"),
    ("rm -rf", "rm -rf build/", "rm"),
    ("rm absolute path", "/bin/rm -f tmp.log", "rm"),
    ("git push bare", "git push", "git push"),
    ("git push origin", "git push -u origin feat/x", "git push"),
    ("git -C push", "git -C ../repo push origin main", "git push"),
    ("git -c push", "git -c user.name=bot push", "git push"),
    ("git --no-pager push", "/usr/bin/git --no-pager push --force-with-lease", "git push"),
    ("gh pr create", "gh pr create --fill", "gh"),
    ("gh api", "/opt/homebrew/bin/gh api repos/nhooey/coding-agent-skills", "gh"),
    ("secretspec run", "secretspec run -- cargo test", "secretspec"),
    ("secretspec get", "secretspec get GITHUB_TOKEN", "secretspec"),
    ("op read", "op read op://Vault/Item/token", "op"),
    ("op item get", "op item get my-secret", "op"),
    ("sudo", "sudo nix-collect-garbage", "sudo"),
    ("sudo absolute", "/usr/bin/sudo launchctl list", "sudo"),
)

BLOCKED_COMPOUND: tuple[tuple[str, str, str], ...] = (
    ("and chain git push", "git status && git push origin feat", "git push"),
    ("and chain rm", "nix flake check && rm -rf result", "rm"),
    ("semicolon gh", 'git commit -m "done"; gh pr create --fill', "gh"),
    ("or chain secretspec", "test -f .env || secretspec get TOKEN", "secretspec"),
    ("pipe xargs rm", "find . -name '*.tmp' | xargs -0 rm -f", "rm"),
    ("multiline sudo", "git status\nsudo make install", "sudo"),
    ("subshell op", "(cd sub && op read op://v/i/f)", "op"),
    ("command substitution op", 'TOKEN=$(op read op://v/i/f) echo "$TOKEN"', "op"),
    ("double-quoted command sub gh", 'echo "pr: $(gh pr view --json url)"', "gh"),
    ("backtick secretspec", "echo `secretspec get KEY`", "secretspec"),
    ("env assignment prefix", "FOO=1 BAR=2 rm -f out.txt", "rm"),
    ("env wrapper", "env -u FOO BAR=1 git push origin main", "git push"),
    ("bash -c payload", 'bash -c "git status && git push"', "git push"),
    ("sh -lc payload", "sh -lc 'rm -rf /tmp/scratch'", "rm"),
    ("find -exec rm", "find build -name '*.o' -exec rm -f {} +", "rm"),
    ("resource-gate wrapper", "resource-gate run -- sudo nixos-rebuild switch", "sudo"),
    ("timeout wrapper", "timeout 30 gh pr checks --watch", "gh"),
)

SAFE_LOCAL_COMMANDS: tuple[tuple[str, str], ...] = (
    ("git status", "git status"),
    ("git add", "git add skills/coding-agent-workflows/scripts/unattended_commit_only_guard.py"),
    ("git commit", 'git commit -m "feat: block rm, git push, gh, secretspec, op, sudo when unattended"'),
    ("nix flake check", "nix flake check"),
    ("cargo test", "cargo test --workspace"),
    ("nix fmt", "nix fmt"),
    ("pytest", "pytest -q"),
    ("git diff", "git diff --cached"),
    ("git restore", "git restore README.md"),
    ("git -C commit", 'git -C ../wt commit -m "avoid rm and sudo"'),
    ("rg mentioning blocked words", 'rg "git push|secretspec|sudo" skills/'),
    ("echo quoted rm", 'echo "do not run rm -rf or op read"'),
    ("comment with blocked words", "git status # do not git push or sudo"),
    ("command -v check", "command -v gh"),
    ("compound safe commands", "git status && nix flake check && cargo test"),
    ("empty", "   "),
)


class UnattendedGuardCoreTests(unittest.TestCase):
    def test_blocks_simple_commands_when_active(self) -> None:
        for name, command, expected_blocked in BLOCKED_SIMPLE:
            with self.subTest(name):
                out = guard.decide(bash_event(command), unattended_commit_only=True)
                self.assertIsNotNone(out)
                hook = out["hookSpecificOutput"]
                self.assertEqual(hook["hookEventName"], "PreToolUse")
                self.assertEqual(hook["permissionDecision"], "deny")
                reason = hook["permissionDecisionReason"]
                self.assertIn("UNATTENDED_COMMIT_ONLY=1", reason)
                self.assertIn(f"`{expected_blocked}`", reason)

    def test_blocks_compound_and_wrapped_commands_when_active(self) -> None:
        for name, command, expected_blocked in BLOCKED_COMPOUND:
            with self.subTest(name):
                out = guard.decide(bash_event(command), unattended_commit_only=True)
                self.assertIsNotNone(out)
                hook = out["hookSpecificOutput"]
                self.assertEqual(hook["permissionDecision"], "deny")
                self.assertIn(f"`{expected_blocked}`", hook["permissionDecisionReason"])

    def test_allows_safe_local_commands_when_active(self) -> None:
        for name, command in SAFE_LOCAL_COMMANDS:
            with self.subTest(name):
                self.assertIsNone(guard.decide(bash_event(command), unattended_commit_only=True))

    def test_supports_antigravity_run_command_shape(self) -> None:
        out = guard.decide(bash_event("git push origin main", tool_name="run_command"), unattended_commit_only=True)
        self.assertIsNotNone(out)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_noop_when_flag_inactive(self) -> None:
        for name, command, _ in BLOCKED_SIMPLE + BLOCKED_COMPOUND:
            with self.subTest(name):
                self.assertIsNone(guard.decide(bash_event(command), unattended_commit_only=False))

    def test_ignores_other_events_and_tools(self) -> None:
        events = (
            {**bash_event("rm -rf /"), "hook_event_name": "PostToolUse"},
            {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": "rm"}},
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": None},
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": 42}},
            {},
        )
        for event in events:
            self.assertIsNone(guard.decide(event, unattended_commit_only=True))


class UnattendedGuardHookEndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.bin_dir = self.tmp / "bin"
        self.bin_dir.mkdir()
        (self.bin_dir / "python3").symlink_to(pathlib.Path(sys.executable))
        (self.bin_dir / "bash").symlink_to(pathlib.Path(shutil.which("bash") or "/bin/bash"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp)

    def run_hook(
        self,
        event: dict[str, object],
        *,
        env_value: str | None,
    ) -> dict[str, object] | None:
        env = {"PATH": str(self.bin_dir)}
        if env_value is not None:
            env["UNATTENDED_COMMIT_ONLY"] = env_value
        done = subprocess.run(
            ["bash", str(HERE / "unattended-commit-only-guard.sh")],
            input=json.dumps(event),
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout)["hookSpecificOutput"] if done.stdout.strip() else None

    def test_noop_when_unset_or_not_one(self) -> None:
        for env_value in (None, "", "0", "true", "yes"):
            with self.subTest(env_value=env_value):
                self.assertIsNone(self.run_hook(bash_event("git push origin main"), env_value=env_value))
                self.assertIsNone(self.run_hook(bash_event("rm -rf build"), env_value=env_value))

    def test_denies_blocked_commands_when_set_to_one(self) -> None:
        for cmd in ("rm -rf build", "git status && git push", "gh pr create", "secretspec get K", "op read x", "sudo ls"):
            with self.subTest(cmd=cmd):
                out = self.run_hook(bash_event(cmd), env_value="1")
                self.assertIsNotNone(out)
                self.assertEqual(out["permissionDecision"], "deny")
                self.assertIn("UNATTENDED_COMMIT_ONLY=1", out["permissionDecisionReason"])

    def test_allows_safe_commands_when_set_to_one(self) -> None:
        for cmd in ("git status", "git add .", 'git commit -m "wip"', "nix flake check", "cargo test"):
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.run_hook(bash_event(cmd), env_value="1"))


if __name__ == "__main__":
    unittest.main()
