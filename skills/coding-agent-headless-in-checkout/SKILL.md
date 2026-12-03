---
name: coding-agent-headless-in-checkout
description: Load when a job should run inside another repository's own context, or the same job across several, as in "run this in all my repos", "do X across these projects" or "use up my weekly limit on my recent repos". Runs a headless coding-agent session per checkout (Claude Code, Antigravity, Codex or OpenCode) instead of subagents, which all start in this session's directory with its skills.
---

# Headless sessions in other checkouts, and fanning them out

_Start one headless CLI session per target checkout so each run loads that repository's own instructions, skills, settings and dev shell; fan out across repositories from the caller, one invocation per checkout._

## Why headless sessions, not subagents

A subagent starts in the parent session's working directory and inherits the parent's `AGENTS.md` or `CLAUDE.md`, skills, settings and hooks.
It cannot become a session of another repository.
A headless CLI session started with the target checkout as its working directory loads everything a manual session there would: the checkout's `AGENTS.md` or `CLAUDE.md`, project skills, settings, hooks, MCP servers and dev shell.

A subagent that only shells out to a headless CLI spends tokens supervising a process that needs none.
Launch the headless command directly from a shell call instead: in the background from an agent session, which is notified when it finishes, or from a terminal.

## Core workflow

1. **Isolate in a git worktree by default.**
   Create `<checkout>.worktrees/headless-<job>` on branch `headless/<job>` from the checkout's `HEAD` (or use the harness's built-in `--worktree` flag) so the run never collides with uncommitted edits or an open interactive session.
   Run inside the checkout itself only when it is clean and idle.
2. **Load the checkout's environment.**
   For a checkout with an `.envrc`, run under `direnv exec <workdir>`.
   Because direnv trusts `.envrc` by path, allow a new worktree's copy only when it is byte-for-byte identical to the checkout's own (for example with `git-worktree-manager provision`).
   Dev shells injected by project plugins load automatically when the harness loads plugins.
3. **Pass a self-contained brief and collect structured output.**
   Put the prompt in a file (or pipe it on stdin), ask for JSON or JSONL output so exit codes and final results are machine-readable, and write logs outside the worktree (such as `$XDG_STATE_HOME/coding-agent-headless/<job>/`).
   Use a fresh session by default for batch runs; resume or fork an existing session only to follow up on work that checkout's session already started.
4. **Bound concurrency, cost and trust.**
   Test the prompt on one checkout first with tight turn, timeout or budget limits before running a batch.
   Show the target checkout list and prompt to the user before a real run: headless auto-approval runs project hooks, tools and MCP servers without a trust dialog.
   Run only in checkouts the user owns, named explicitly.
   Keep fan-out parallelism small (`-P 4` or lower) so parallel builds do not oversubscribe CPU or memory, and stop the batch on usage limits.
   A run takes minutes to an hour, so report a running ETA with `coding-agent-usage-line-report-eta`.
5. **Clean up by named path.**
   Once a run's branch is merged or dropped, remove each worktree by its path and delete its `headless/<job>` branch (`git-worktree-manager finish` / `sweep`, or `git worktree remove` followed by `git branch -d`), never by glob.

### Choosing checkouts and fanning out

To list checkouts under `~/git`, newest commit by the user first:

```bash
find ~/git -maxdepth 4 -name .git -type d -prune | sed 's|/.git$||' | while read -r d; do
  t=$(git -C "$d" log -1 --format=%ct --author="$(git config user.email)" 2>/dev/null) && [ -n "$t" ] && echo "$t $d"
done | sort -rn | head -20 | cut -d' ' -f2-
```

Fan out from one shell call with `xargs -P` so concurrency is capped (and an exit code of 255 stops further launches):

```bash
xargs -P 4 -I{} <headless-command> {} < checkouts.txt
```

Report each checkout's outcome to the user by name, including the branch of any worktree that holds changes.

## Harness invocations

Load only the reference file for the harness you are invoking.
Start every command with the target worktree or checkout as its working directory (`cd <workdir>` or `--cd <workdir>`).

| Harness         | Binary     | Headless mode    | Reference                                                                           |
| --------------- | ---------- | ---------------- | ----------------------------------------------------------------------------------- |
| Claude Code     | `claude`   | `claude --print` | [`references/claude.md`](references/claude.md) (includes `scripts/run_headless.py`) |
| Antigravity CLI | `agy`      | `agy --print`    | [`references/antigravity.md`](references/antigravity.md)                            |
| Codex CLI       | `codex`    | `codex exec`     | [`references/codex.md`](references/codex.md)                                        |
| OpenCode        | `opencode` | `opencode run`   | [`references/opencode.md`](references/opencode.md)                                  |

## Your preferences

!`cat "$(dirname "${CLAUDE_SKILL_DIR}")/coding-agent-headless-in-checkout.preferences.md" "${CLAUDE_PROJECT_DIR}/.agents/skills/coding-agent-headless-in-checkout.preferences.md" 2>/dev/null || true`

If your agent doesn't run the line above, read these files yourself if they exist: `coding-agent-headless-in-checkout.preferences.md` next to this skill's folder, then `.agents/skills/coding-agent-headless-in-checkout.preferences.md` in the project.
A project's file overrides the user's, and the user's overrides this skill's defaults.

## Related skills

When one of these applies and it's in your skill listing, load it without asking.
If it isn't in your listing, tell the user which skill is missing and ask whether to install it from the same collection this skill came from; don't apply it from memory.

- `coding-agent-usage-line-report-eta`: report a running ETA while a run or a fan-out goes, since either takes minutes to an hour.
- `coding-agent-kanban-turn-responses`: where a figure in a status item comes from, and how one that can't be queried is given.
- `shell-hygiene-delete-named-paths`: remove each finished worktree by its own path, never by glob.
- `git-workflow-tidy-branches`: delete the `headless/<job>` branches once their work is merged or dropped.
