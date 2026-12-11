#!/usr/bin/env python3
"""Tests for heavy_command_gate.py and heavy-command-gate.sh."""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

import heavy_command_gate as gate

HERE = pathlib.Path(gate.__file__).resolve().parent


def bash_event(command: str, **extra: object) -> dict[str, object]:
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command, **extra},
    }


HEAVY_COMMANDS: tuple[tuple[str, str, str], ...] = (
    ("nix build bare", "nix build", "resource-gate run -- nix build"),
    ("nix build flake", "nix build .#hooks-plugin", "resource-gate run -- nix build .#hooks-plugin"),
    ("nix flake check", "nix flake check", "resource-gate run -- nix flake check"),
    ("nix flake check flags", "nix flake check --no-build", "resource-gate run -- nix flake check --no-build"),
    ("gradle", "gradle test", "resource-gate run -- gradle test"),
    ("./gradlew", "./gradlew check --info", "resource-gate run -- ./gradlew check --info"),
    ("pytest bare", "pytest", "resource-gate run -- pytest"),
    ("pytest with quoted expr", 'pytest -k "foo or bar" tests/', 'resource-gate run -- pytest -k "foo or bar" tests/'),
    ("go test", "go test ./...", "resource-gate run -- go test ./..."),
    ("go build", "go build ./cmd/app", "resource-gate run -- go build ./cmd/app"),
    ("npm run build", "npm run build -- --mode prod", "resource-gate run -- npm run build -- --mode prod"),
    ("pnpm build", "pnpm build --filter web", "resource-gate run -- pnpm build --filter web"),
    ("swift build", "swift build -c release", "resource-gate run -- swift build -c release"),
    ("swift test", "swift test --parallel", "resource-gate run -- swift test --parallel"),
    ("bazel", "bazel test //...", "resource-gate run -- bazel test //..."),
    ("leading whitespace", "   pytest -q", "resource-gate run -- pytest -q"),
)

COMPOUND_HEAVY_COMMANDS: tuple[tuple[str, str, str], ...] = (
    (
        "and chain",
        "nix flake check && echo ok",
        "resource-gate run -- bash -c 'nix flake check && echo ok'",
    ),
    (
        "pipe",
        "pytest -q | tee out.log",
        "resource-gate run -- bash -c 'pytest -q | tee out.log'",
    ),
    (
        "redirect",
        "go test ./... > test.log 2>&1",
        "resource-gate run -- bash -c 'go test ./... > test.log 2>&1'",
    ),
)

ALREADY_WRAPPED_COMMANDS: tuple[tuple[str, str], ...] = (
    ("resource-gate run --", "resource-gate run -- pytest -q"),
    ("resource-gate run", "resource-gate run nix flake check"),
    ("absolute path", "/usr/local/bin/resource-gate run -- cargo test"),
    ("leading space", "  resource-gate run -- go test ./..."),
)

LIGHT_COMMANDS: tuple[tuple[str, str], ...] = (
    ("git status", "git status"),
    ("ls", "ls -la"),
    ("rg", "rg pytest skills/"),
    ("echo heavy word", 'echo "nix flake check"'),
    ("pytest-watch prefix boundary", "pytest-watch"),
    ("nix flake show", "nix flake show"),
    ("nix fmt", "nix fmt"),
    ("go version", "go version"),
    ("npm run test", "npm run test"),
    ("pnpm install", "pnpm install"),
    ("swift version", "swift --version"),
    ("empty", "   "),
)


class HeavyCommandCoreTests(unittest.TestCase):
    def test_heavy_prefixes_are_wrapped(self) -> None:
        for name, command, expected in HEAVY_COMMANDS:
            with self.subTest(name):
                out = gate.decide(bash_event(command), has_resource_gate=True)
                self.assertIsNotNone(out)
                hook = out["hookSpecificOutput"]
                self.assertEqual(hook["hookEventName"], "PreToolUse")
                self.assertEqual(hook["permissionDecision"], "allow")
                self.assertEqual(hook["updatedInput"], {"command": expected})

    def test_compound_heavy_commands_use_bash_c(self) -> None:
        for name, command, expected in COMPOUND_HEAVY_COMMANDS:
            with self.subTest(name):
                out = gate.decide(bash_event(command), has_resource_gate=True)
                self.assertIsNotNone(out)
                self.assertEqual(out["hookSpecificOutput"]["updatedInput"]["command"], expected)

    def test_already_wrapped_is_idempotent(self) -> None:
        for name, command in ALREADY_WRAPPED_COMMANDS:
            with self.subTest(name):
                self.assertIsNone(gate.decide(bash_event(command), has_resource_gate=True))

    def test_wrapped_output_is_idempotent(self) -> None:
        for name, command, _ in HEAVY_COMMANDS + COMPOUND_HEAVY_COMMANDS:
            with self.subTest(name):
                first = gate.decide(bash_event(command), has_resource_gate=True)
                self.assertIsNotNone(first)
                wrapped = first["hookSpecificOutput"]["updatedInput"]["command"]
                self.assertIsNone(gate.decide(bash_event(wrapped), has_resource_gate=True))

    def test_light_commands_pass_through(self) -> None:
        for name, command in LIGHT_COMMANDS:
            with self.subTest(name):
                self.assertIsNone(gate.decide(bash_event(command), has_resource_gate=True))

    def test_missing_binary_passes_through(self) -> None:
        for name, command, _ in HEAVY_COMMANDS:
            with self.subTest(name):
                self.assertIsNone(gate.decide(bash_event(command), has_resource_gate=False))

    def test_preserves_extra_tool_input_fields(self) -> None:
        event = bash_event("pytest -q", description="Run tests", timeout=60000)
        out = gate.decide(event, has_resource_gate=True)
        self.assertIsNotNone(out)
        self.assertEqual(
            out["hookSpecificOutput"]["updatedInput"],
            {
                "command": "resource-gate run -- pytest -q",
                "description": "Run tests",
                "timeout": 60000,
            },
        )

    def test_ignores_other_events_and_tools(self) -> None:
        events = (
            {**bash_event("pytest"), "hook_event_name": "PostToolUse"},
            {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": "pytest"}},
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": None},
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": 42}},
            {},
        )
        for event in events:
            self.assertIsNone(gate.decide(event, has_resource_gate=True))


class HeavyCommandHookEndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.bin_without = self.tmp / "bin-without"
        self.bin_with = self.tmp / "bin-with"
        self.bin_without.mkdir()
        self.bin_with.mkdir()

        python_bin = pathlib.Path(sys.executable)
        bash_bin = pathlib.Path(shutil.which("bash") or "/bin/bash")
        for target_dir in (self.bin_without, self.bin_with):
            (target_dir / "python3").symlink_to(python_bin)
            (target_dir / "bash").symlink_to(bash_bin)

        fake_gate = self.bin_with / "resource-gate"
        fake_gate.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        fake_gate.chmod(stat.S_IRWXU)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp)

    def run_hook(self, event: dict[str, object], *, with_binary: bool) -> dict[str, object] | None:
        bin_dir = self.bin_with if with_binary else self.bin_without
        done = subprocess.run(
            ["bash", str(HERE / "heavy-command-gate.sh")],
            input=json.dumps(event),
            capture_output=True,
            text=True,
            env={"PATH": str(bin_dir)},
            check=False,
        )
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout)["hookSpecificOutput"] if done.stdout.strip() else None

    def test_wraps_heavy_when_binary_present(self) -> None:
        out = self.run_hook(bash_event("nix flake check"), with_binary=True)
        self.assertIsNotNone(out)
        self.assertEqual(out["updatedInput"]["command"], "resource-gate run -- nix flake check")

    def test_passes_through_light_and_wrapped_when_binary_present(self) -> None:
        self.assertIsNone(self.run_hook(bash_event("git status"), with_binary=True))
        self.assertIsNone(self.run_hook(bash_event("resource-gate run -- nix flake check"), with_binary=True))

    def test_passes_through_when_binary_missing(self) -> None:
        self.assertIsNone(self.run_hook(bash_event("nix flake check"), with_binary=False))
        self.assertIsNone(self.run_hook(bash_event("pytest -q"), with_binary=False))


if __name__ == "__main__":
    unittest.main()
