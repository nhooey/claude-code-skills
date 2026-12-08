---
name: coding-agent-orchestrating-multi-repo-plans
description: Load when executing a multi-repository declarative plan graph across target checkouts with cross-repo dependencies, live peer handoffs, or human merge gates. Covers Kickoff/Orchestrator/Worker roles, cmux layout and cohort naming, broker preflight, wave planning, merge-gate watching, and exit teardown.
---

# Orchestrating multi-repo plans

_Drive a declarative plan graph across multiple repositories by running a dedicated Orchestrator and one live Worker per target checkout, coordinating waves over `agentelegraph`, watching merge gates automatically, and tearing down sessions cleanly._

## Choosing an execution model

| Execution model               | Skill or reference                                              | Best for                                                                                                            |
| ----------------------------- | --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| Multi-repo plan orchestration | `coding-agent-orchestrating-multi-repo-plans` (this skill)      | Multi-repo declarative plan DAGs with cross-repo dependencies, live handoffs, or interactive review and merge gates |
| Headless checkout batch       | `coding-agent-workflows` (`references/headless-in-checkout.md`) | Uniform, unattended one-shot sweeps across many repositories with no cross-repo handoffs                            |
| Subagent delegation           | `coding-agent-workflows` (`references/subagent-delegation.md`)  | Delegated work inside the current repository inheriting this session's skills and working directory                 |

## Roles

Split multi-repo plan execution strictly across three roles (`Kickoff` → `Orchestrator` → `Worker`):

- **Kickoff (top-level session):** verifies broker health (`agentelegraph launch --check-broker ...` or `/healthz`), creates the plan's dedicated `cmux` Workspace Group at the end of the Workspace Groups list, spawns ONLY the `Orchestrator` in a terminal tab named `Orchestrator` inside that Workspace Group's own anchor workspace (`--cwd` at the plan-owning repository's already-trusted main checkout), sends the plan brief to the `Orchestrator` over `agentelegraph`, waits for the `Orchestrator` to confirm takeover, and steps out.
  Kickoff must never spawn `Worker` workspaces or dispatch leaf work itself; `Orchestrator` exclusively owns spawning and managing every `Worker` workspace inside that same Workspace Group.
- **Orchestrator (runs inside the group's anchor workspace):** confirms takeover to `Kickoff` over `agentelegraph`, then drives Steps 0–5: target-repo readiness, `plans ready` wave planning, live peer discovery, spawning and managing all `Worker` workspaces inside the plan's Workspace Group, reactive dispatch, wave-merge watching (or overnight commit-only collection), exit handshakes, and end-of-plan teardown.
  The Orchestrator coordinates only and must never perform repo-specific code or config implementation itself; delegate every target repository's work to a dedicated child `Worker` workspace inside the plan's Workspace Group (keeping only plan-graph bookkeeping and plan-close updates on the Orchestrator).
- **Worker (runs inside a child workspace of the same Workspace Group, one per target repository):** creates and works inside its own fresh git worktree off `origin/<default>` (never modifying the main checkout), communicates only with the `Orchestrator` and fellow workers in the same plan cohort, never self-merges, and obeys the `"ready for exit"` handshake.

## Layout and naming

Every `cmux` workspace and terminal tab belonging to a plan — both its `Orchestrator` anchor workspace and every `Worker` child workspace — must live inside that plan's dedicated `cmux` Workspace Group (`<plan emoji><phase emoji> <Plan name>`), placed at the end of the Workspace Groups list.
Never spawn the `Orchestrator` or any `Worker` as a top-level workspace outside the plan's Workspace Group or inside an unrelated Workspace Group.

| Entity          | `cmux` placement                                              | Workspace & tab name                                                                                                                   | Session name & `agentelegraph` `session_id`                                                                                   | Working directory (`--cwd`)                                                                  |
| --------------- | ------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| Workspace Group | End of the `cmux` Workspace Groups list                       | `<plan emoji><phase emoji> <Plan name>` (sentence-case plan name; swap planning emoji e.g. `📝` in place for implementation e.g. `🛠️`) | —                                                                                                                             | —                                                                                            |
| Orchestrator    | Workspace Group's own anchor workspace (not a separate child) | Terminal tab: `Orchestrator`                                                                                                           | `Plan: <Plan name>: Orchestrator`                                                                                             | Plan-owning repository's already-trusted main checkout                                       |
| Worker          | Child workspace inside the Workspace Group                    | Workspace & terminal tab: `<repo>`                                                                                                     | `Plan: <Plan name>: <repo>` (or `Plan: <Plan name>: <repo>: <role>` only when multiple separate agents run for the same repo) | Target repository's already-trusted main checkout (never `.worktrees/`, which prompts trust) |

With the `Plan: <Plan name>: ` prefix, the Orchestrator discovers or broadcasts to the entire plan cohort via `agentelegraph` `list_sessions` or `send_message` using `filter: { session_id: "Plan: <Plan name>: *" }` (setting `max_recipients` on `send_message`).
Follow the naming and layout conventions in `coding-agent-workflows` (`references/multiplexer-sessions.md` and `references/multiplexer-cmux.md`).
Never launch `agy` directly with `--cwd` set to a brand-new git worktree path because Antigravity CLI blocks on an interactive folder-trust prompt for every new worktree path.
Instead, launch `agy` in the target repository's already-trusted main checkout (loading that repository's `AGENTS.md`, project skills, hooks, MCP servers, and dev shell) and have the worker create and operate on its isolated worktree under `../<repo>.worktrees/<branch>`.

## Core loop

Report a running ETA (`coding-agent-usage-line-report-eta`) before starting a multi-wave run expected to take more than a minute.

### Step 0 — Target-repo readiness check

Before dispatching a wave, verify every repository the wave touches:

- **Clean checkout or dedicated worktree:** confirm each target repository is clean on its default branch or has an isolated git worktree ready for the wave so edits never collide with uncommitted local work.
- **Current project skills:** check that each target repository's `skills-devshell` or project skills are up to date so target sessions do not run against stale rules or hooks.
- **Synced default branch:** fetch `origin` and confirm the target checkout's default branch matches upstream before branching new worktrees.

### Step 1 — Wave planning

Run `plans ready` from the plan graph (`software-design-declarative-plan-graph`) to compute the unblocked leaf nodes.
Group ready nodes by their target repository (`touches:`) so each repository receives one coherent unit of work per branch or worktree.
Keep machine-wide concurrency bounded so heavy builds do not thrash the host (for example, at most two heavy Nix or Rust checks running in parallel across all repositories).

### Step 2 — Discover live peers first

Call `agentelegraph`'s `list_sessions` (filtering by `session_id: "Plan: <Plan name>: *"` for the active cohort, plus checking other live sessions in the same workspace) before spawning any new terminal or harness.
Inspect active sessions and their workspaces to keep plan ownership clean and avoid collisions:

- **Dedicated plan workers, no unrelated session reuse:** reuse only an already-spawned worker in the **same plan cohort** (`Plan: <Plan name>: *`) or a **singleton system coordinator** (such as `MyNixOS: Release + Switch`) that owns serialized machine-wide releases and switches.
  Never dispatch repo-specific work to an unrelated live session in another Workspace Group, and never have the `Orchestrator` do repo-specific implementation itself; always spawn a dedicated child `Worker` workspace (`Plan: <Plan name>: <repo>`) inside the plan's Workspace Group.
- **Never share a branch or worktree:** two sessions must never edit the same branch or working tree concurrently; each plan worker isolates its work in a fresh git worktree off `origin/<default>`.

### Step 3 — Broker preflight and spawning missing workers

Run this step from the `Orchestrator` only (never from `Kickoff`).
Always verify broker health (`agentelegraph launch --check-broker ...` or `/healthz`) before spawning workspaces so harnesses never boot without MCP tools.
For each target repository without a dedicated `Plan: <Plan name>: <repo>` worker in the cohort (excluding singleton system coordinators such as `MyNixOS: Release + Switch`), create a child `cmux` workspace inside the plan's dedicated Workspace Group following the Layout and naming table and launch the harness via `agentelegraph launch`.
Explicitly name every spawned `cmux` terminal tab to match the table (for example via `--layout` tab title or `cmux rename-tab`), never leaving a generic or unnamed shell tab title.
If a spawned worker fails to register, inspect its terminal with `cmux read-screen`, revoke any queued message via `revoke_message`, and exit and relaunch once the broker is healthy — never inject task briefs with `cmux send`.

### Step 4 — Dispatch over `agentelegraph`

Send each worker a concise, self-contained leaf brief via `agentelegraph` `send_message`, never via terminal keystroke injection.
Each brief names:

- **Plan node:** the node ID and its desired end state.
- **Scope and isolation:** the fresh git worktree off `origin/<default>` to create and use under `../<repo>.worktrees/<branch>` (without modifying the main checkout), plus the files or area owned.
- **Verification command:** the exact check command to run before reporting done (for example `nix flake check` or `cargo test`).
- **PR and push mode:** whether to open a single-commit pull request, push a branch, or run in overnight commit-only mode (local verified commits without pushing or opening pull requests), plus an explicit reminder never to self-merge.
- **Peer messaging boundary:** restrict peer messaging strictly to the plan cohort (`Plan: <Plan name>: *`) so the worker messages only the Orchestrator and fellow workers in the same plan, never unrelated sessions outside the plan.
- **Skill-trigger hygiene:** state task goals, scope, constraints, and starting pointers without `"read these skills"` lists, explicit `SKILL.md` paths, closed `"First, read:"` lists, or inlined skill procedures so each worker triggers and loads its own checkout's skills normally.

Wait reactively for peer replies with `wait_for_message` instead of polling terminals or sleeping in a loop.

### Step 5 — Watch merge gates, advance waves, and tear down

As replies arrive from workers, record each pull request URL, commit SHA, and verification outcome against its plan node.
Stop at human merge and approval gates and present open pull requests cleanly to the user — never self-merge or bypass review rules.
Arm `git-marshal watch --exit-on-event --pr <owner/repo#num> ...` for each wave's open pull requests (per `github-pull-requests`) so the Orchestrator wakes automatically when upstream pull requests merge and advances to the next wave without manual nudges.
Once upstream pull requests merge, sync downstream default branches, trigger any required flake-lock or dependency bumps, update closed plan node states (`software-design-declarative-plan-graph`), and re-run `plans ready` to launch the next wave.

Once a worker's pull requests have merged and it has no remaining waves in the plan, run an explicit exit handshake to reclaim resources:

1. Send the worker a wrap-up message over `agentelegraph` asking it to cancel any active `wait_for_message` listener, not re-park, and reply `"ready for exit"`.
2. Receive the `"ready for exit"` reply over `agentelegraph`.
3. Exit only the agent harness session in that `cmux` terminal tab to free memory and CPU right away, leaving the terminal tab, workspace, and Workspace Group open at the shell prompt so the user can inspect output or run `--continue` to review the transcript or ask follow-up questions.

Do not close the plan's `cmux` Workspace Group, child workspaces, or terminal tabs when individual workers finish or when the plan completes.
When the entire plan completes, delete the finished plan in git (`software-design-declarative-plan-graph`), complete exit handshakes for all remaining workers so their tabs return cleanly to the shell prompt, and mark the Orchestrator ready for exit.
Close the plan's Workspace Group, workspaces, and terminal tabs only when the user explicitly asks to clean everything up for the plan.

## Overnight and commit-only mode

When a plan is instructed to run unattended overnight (or whenever SSH signing or push credentials may lock while the user is away), run the cohort in commit-only mode:

- **Isolated worktrees off upstream:** each `Worker` fetches `origin` and creates a fresh git worktree off `origin/<default>` under `../<repo>.worktrees/<branch>`, leaving the main checkout untouched.
- **Full local verification:** each `Worker` runs the repository's required checks (such as `nix fmt`, `nix flake check`, or the repo's test suite) until all checks pass.
- **Commit locally, never push or open PRs:** each `Worker` commits its verified changes locally on the worktree branch and stops without running `git push` or opening pull requests, avoiding unattended 1Password SSH lock hangs.
- **Orchestrator collection and morning handoff:** instead of arming `git-marshal watch` on open pull requests, the `Orchestrator` records each worker's worktree path, branch name, commit SHA, and verification summary, completes worker exit handshakes once their assigned waves finish, and leaves verified local branches ready for morning push and pull-request creation.

## Your preferences

!`cat "$(dirname "${CLAUDE_SKILL_DIR}")/coding-agent-orchestrating-multi-repo-plans.preferences.md" "${CLAUDE_PROJECT_DIR}/.agents/skills/coding-agent-orchestrating-multi-repo-plans.preferences.md" 2>/dev/null || true`

If your agent doesn't run the line above, read these files yourself if they exist: `coding-agent-orchestrating-multi-repo-plans.preferences.md` next to this skill's folder, then `.agents/skills/coding-agent-orchestrating-multi-repo-plans.preferences.md` in the project.
A project's file overrides the user's, and the user's overrides this skill's defaults.

## Related skills

When one of these applies and it's in your skill listing, load it without asking.
If it isn't in your listing, tell the user which skill is missing and ask whether to install it from the same collection this skill came from; don't apply it from memory.

- `agentelegraph`: register, discover, send, and receive durable peer messages across live interactive coding-agent sessions.
- `coding-agent-usage-line-report-eta`: running ETA reports for tasks longer than a minute.
- `coding-agent-workflows`: interactive multiplexer session management (`cmux`/`tmux`), headless checkout runs, and subagent delegation.
- `github-pull-requests`: pull request status, watching merge events (`git-marshal watch`), and public-text privacy.
- `software-design-declarative-plan-graph`: authoring, validating, querying (`plans ready`), and closing declarative Markdown plan graphs.
