---
name: coding-agent-wave-supervisor
description: Load when supervising concurrent agent waves against resource-gate telemetry, responding to mechanical wave-supervisor escalations (daemon-offline, thermal-critical, swap-runaway, load-runaway, sustained-critical-pressure), or adjusting live heavy-slot and jobserver-token caps.
---

# Wave supervisor

_Keep parallel agent waves bounded mechanically with `scripts/wave_supervisor.py` and escalate to an agent or human only when telemetry falls outside the fixed policy table._

## Mechanical supervision first

Run `scripts/wave_supervisor.py` (stdlib Python, zero model calls) against `resource-gate`'s `status.json` and per-run `.status.json` files:

```bash
python3 skills/coding-agent-wave-supervisor/scripts/wave_supervisor.py \
  --state-file "$XDG_STATE_HOME/resource-gate/supervisor-state.json"
```

Pass `--dry-run` to inspect planned actions without mutating caps or signaling processes, or `--watch --interval 10` to supervise continuously until an escalation occurs.
The script prints one JSON record per tick and exits `0` while readings stay inside the fixed policy table, or `10` when an escalation is emitted.

## Fixed policy table

| Severity         | Trigger (any)                                                                                               | Mechanical response                                                                              |
| ---------------- | ----------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| `nominal`        | Below elevated thresholds and daemon online                                                                 | Resume paused jobs (`SIGCONT`); after 2 calm ticks, restore caps via `resource-gate cap --reset` |
| `elevated`       | Memory pressure `>= 2`, thermal `>= 1`, compressor `>= 0.50`, swap `>= 4 GB`, load `>= 1.25x`, queue `>= 4` | **Tier 1:** shrink caps (`resource-gate cap --heavy-slots 1 --jobserver-tokens 2`)               |
| `severe`         | Memory pressure `>= 4`, thermal `>= 2`, compressor `>= 0.75`, swap `>= 8 GB`, load `>= 2.0x`                | **Tier 1 (tick 1):** shrink caps (`--heavy-slots 1 --jobserver-tokens 1`)                        |
|                  | Sustained severe (tick 2)                                                                                   | **Tier 2:** demote the **newest** running job via `taskpolicy -b -p <pid>`                       |
|                  | Sustained severe (tick 3–4)                                                                                 | **Tier 3:** pause the **newest** running job via `SIGSTOP`                                       |
|                  | Sustained severe (tick 5+)                                                                                  | Escalate (`sustained-critical-pressure` or `single-job-critical-pressure`)                       |
| `outside-policy` | Daemon offline, thermal `>= 3`, swap `>= 16 GB`, or load `>= 3.5x`                                          | Shrink caps if online and escalate immediately (exit `10`)                                       |

## Oldest-job protection invariant

Tiered load shedding **never touches the oldest running job** (ordered by `(started, label, pid)`).
When only one job is running under sustained severe pressure, the supervisor lowers caps and escalates rather than demoting or pausing the sole active job.

## Escalation protocol

Act on the structured `escalation` object only when `wave_supervisor.py` exits `10`:

- **`daemon-offline`:** verify `resource-gate` daemon health (`resource-gate status --json`) before admitting new heavy work; do not dispatch another wave while the daemon is down.
- **`thermal-critical`:** hold new wave dispatches until thermal state returns to nominal (`0`) or fair (`1`).
- **`swap-runaway` / `load-runaway`:** inspect non-gated memory or CPU consumers on the host and report the top offenders to the user before continuing.
- **`sustained-critical-pressure` / `single-job-critical-pressure`:** report the remaining running job(s), their elapsed time, and current readings so the user or coordinator can decide whether to wait out the oldest job or cancel it.

## Your preferences

!`cat "$(dirname "${CLAUDE_SKILL_DIR}")/coding-agent-wave-supervisor.preferences.md" "${CLAUDE_PROJECT_DIR}/.agents/skills/coding-agent-wave-supervisor.preferences.md" 2>/dev/null || true`

If your agent doesn't run the line above, read these files yourself if they exist: `coding-agent-wave-supervisor.preferences.md` next to this skill's folder, then `.agents/skills/coding-agent-wave-supervisor.preferences.md` in the project.
A project's file overrides the user's, and the user's overrides this skill's defaults.

## Related skills

When one of these applies and it's in your skill listing, load it without asking.
If it isn't in your listing, tell the user which skill is missing and ask whether to install it from the same collection this skill came from; don't apply it from memory.

- `coding-agent-orchestrating-multi-repo-plans`: multi-repository wave planning, worker dispatch, and merge-gate coordination.
- `coding-agent-workflows`: per-session build limits, `resource-gate` heavy-command hook, and headless checkout runs.
- `shell-hygiene`: targeting processes strictly by confirmed PID when acting on an escalation.
