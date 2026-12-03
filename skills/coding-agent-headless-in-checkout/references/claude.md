# Claude Code (`claude`) headless invocation

## Direct invocation

```bash
(cd <workdir> && claude --print \
  --permission-mode auto \
  --permission-prompts none \
  --output-format stream-json \
  < prompt.md)
```

- Never pass `--bare`: it skips `CLAUDE.md` auto-discovery, hooks, plugins and subscription/keychain auth.
- Cap spend with `--max-budget-usd <amount>`, select model/effort with `--model <model>` and `--effort <low|medium|high|xhigh|max>`, or enforce output shape with `--json-schema <schema>`.
- Use `--worktree [name]` for a managed worktree, or `--continue` / `--resume <id>` with `--fork-session` to fork an existing session without mutating it.
- `claude --print` bills `ANTHROPIC_API_KEY` whenever it is set; unset it to use subscription auth (`claude auth status`).

## Bundled Claude Code runner (`scripts/run_headless.py`)

For Claude Code, the bundled `scripts/run_headless.py` automates the full single-checkout lifecycle:

```bash
run_headless.py --dry-run --job <name> --prompt '<prompt>' <checkout>
run_headless.py --job <name> --prompt-file prompt.md <checkout>
```

`scripts/run_headless.py --help` lists every option; the main ones:

| Option                       | Default                 | What it does                                                                                                                                       |
| ---------------------------- | ----------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `--job`                      | a timestamp             | names the worktree branch `headless/<job>`, the session and the log folder                                                                         |
| `--label`                    | the checkout's name     | names the log files and progress lines; set it when two checkouts share one                                                                        |
| `--where worktree\|checkout` | `worktree`              | where the session works                                                                                                                            |
| `--session new\|continue`    | `new`                   | start fresh, or fork the checkout's newest session (`--dirty tell\|new\|skip` handles uncommitted edits; `--live-within` warns on active sessions) |
| `--model`, `--effort`        | the user's own settings | passed to `claude`                                                                                                                                 |
| `--permission-mode`          | `auto`                  | passed to `claude`, always with `--permission-prompts none`                                                                                        |
| `--max-turns`, `--timeout`   | none                    | caps; set them on a first or experimental run                                                                                                      |
| `--claude-arg`               | none                    | one more `claude` argument, repeatable                                                                                                             |
| `--no-admission`             | off                     | start at once, ignoring memory pressure and disk floor                                                                                             |
| `--admission-timeout`        | none                    | minutes to wait for memory pressure or disk space before exiting 3 (`skipped`)                                                                     |
| `--keep-worktree`            | off                     | leave the run's worktree as it ends, and skip pre-run sweep                                                                                        |
| `--dry-run`                  | off                     | print workdir, resumed session, command, priority prefix, memory pressure, build floor and `git-worktree-manager` path                             |

Key behaviours of `scripts/run_headless.py`:

- **Priority and admission control:** on macOS, runs under `taskpolicy -c utility` (`taskpolicy -G <pid>` checks it) and waits while `kern.memorystatus_vm_pressure_level` is 2 (warning) or 4 (critical), or while free space on the checkout's volume or `/nix` is below the build floor from `git-worktree-manager disk --format json` (falling back to `WORKTREE_MANAGER_FLOOR_BUILD_GB`, else 70 GB).
- **Nix and direnv:** in a worktree with `.envrc`, calls `git-worktree-manager provision --format json <worktree>` and wraps the session in `direnv exec <workdir>` only when the `direnv` step is `done`.
- **Progress, outcome and live status:** progress lines go to stderr every `--progress-every` seconds (default 60); the final JSON outcome goes to stdout and `$XDG_STATE_HOME/coding-agent-headless/<job>/<label>.outcome.json` (exit 0 ok, 1 failed/timed out, 2 bad arguments, 3 skipped, 255 usage limit); atomic `<label>.status.json` updates every `--status-every` seconds (default 10) for the `coding-agent-headless-runs` pane.
- **Subscription and limits:** refuses to start when `ANTHROPIC_API_KEY` is set unless `--allow-api-key` is passed; exits 255 on usage limits so `xargs` stops launching more checkouts.
- **Worktree locking and cleanup:** locks the worktree with `headless <job> pid <pid> since <UTC ISO time>` while running, unlocks it on exit, sweeps landed worktrees before starting (unless `--keep-worktree`), and calls `git-worktree-manager finish` (or `clean` when commits or `not-landed` keep the worktree) when done.

### Summarising a job's outcomes

Count a job's outcome files with the bundled `scripts/job_summary.jq`:

```bash
folder="${XDG_STATE_HOME:-$HOME/.local/state}/coding-agent-headless/<job>"
find "$folder" -maxdepth 1 -name '*.outcome.json' -exec cat {} + |
  jq --slurp --raw-input --arg job <job> --arg folder "$folder" --from-file scripts/job_summary.jq
```

Add `--raw-output --arg format table` for a table; set `folder` to the `--log-dir` path when overridden.
Run it when writing the report, and name it beside the figures it gave.
