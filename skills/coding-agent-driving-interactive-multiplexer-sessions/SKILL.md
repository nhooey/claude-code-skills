---
name: coding-agent-driving-interactive-multiplexer-sessions
description: Load when launching, naming, organizing, or coordinating live interactive coding-agent sessions across terminal multiplexers (cmux or tmux), multiple repositories, parallel workstreams, or multiple agent vendors. Enforces one repository per terminal tab, consistent naming across every multiplexer and harness layer, peer messaging through agentelegraph, and progressive loading of multiplexer and harness guides.
---

# Interactive sessions in terminal multiplexers

_Launch one interactive coding-agent session per repository inside a named terminal multiplexer hierarchy, apply minimum-necessary context to each layer's name, and coordinate live peers over `agentelegraph`._

## When to use interactive sessions

Pick the execution model by whether a human watches the session and whether the work crosses repositories:

| Model               | Skill                                                   | Best for                                                                             |
| ------------------- | ------------------------------------------------------- | ------------------------------------------------------------------------------------ |
| Interactive session | `coding-agent-driving-interactive-multiplexer-sessions` | Live, human-observable work across repositories, parallel workstreams, or vendors    |
| Subagent            | `coding-agent-subagent-delegation`                      | Delegated tasks inside the current checkout inheriting the parent session's skills   |
| Headless run        | `coding-agent-headless-in-checkout`                     | Unattended one-shot or fanned-out batch jobs across checkouts with structured output |

## One repository per terminal tab

Always launch each coding-agent harness inside the target repository's own working directory (`--cwd` or `cd`) rather than editing another repository from the current session's tab.
Starting inside the target checkout lets the harness automatically discover that repository's instructions (`AGENTS.md`, `CLAUDE.md`), project-installed skills (`.agents/skills/`, `.claude/skills/`), hooks, MCP servers, and dev shell.

Give parallel branches of the same repository separate git worktrees and separate terminal tabs so active edits never collide.

## Naming every layer of the hierarchy

Give every layer a short, explicit name following `writing-hygiene-concrete-context`: omit information an enclosing container already supplies, and include it in flat namespaces.

| Logical role              | `cmux` layer                      | `tmux` layer                      | Examples                                                                        |
| ------------------------- | --------------------------------- | --------------------------------- | ------------------------------------------------------------------------------- |
| Initiative or domain      | Workspace group                   | Session prefix (`<group>/<repo>`) | `Payments`, `Tools`, `Release v2`                                               |
| Repository or sub-project | Workspace                         | Session                           | `billing-api`, `web-app`, `cli-tools`                                           |
| Workstream or view        | Terminal or Browser tab (surface) | Window or pane                    | `schema`, `tests`, `Local preview`, `PR #42` (or `billing-api: schema` if flat) |
| Agent identity            | Harness session title             | Harness session title             | `billing-api`, `billing-api: schema` (flat; prefixed with full repo name)       |

- **Hierarchical surfaces (tabs, windows, and panes):** let the enclosing container carry the repository name when it already does, so tabs stay uncluttered (workspace `billing-api` holds tabs `schema` and `tests`, not `billing-api: schema`).
  Include the repository name on the tab when the workspace spans multiple repositories or names an initiative instead (workspace `Release v2` holds tabs `billing-api` and `web-app`, or `billing-api: schema`).
  Name both Terminal tabs and Browser tabs explicitly.
- **Flat namespaces (harness session titles and `agentelegraph` rosters):** harness session lists and `agentelegraph` rosters flatten the multiplexer hierarchy, so a title must identify its repository on its own.
  Prefix harness titles with the repository name (`billing-api`, or `billing-api: schema` when a repository has multiple sessions), omitting it only when the session is genuinely repository-independent (such as a general research thread).
- **Memorable, skimmable repository names:** default to the full repository name rather than terse abbreviations so a human scanning tabs or rosters recognizes it at a glance.
  Shorten a name only when it is unwieldy or has an established nickname, and add `<owner>/` only when two repositories in scope share the same name.

Concrete layouts:

- **Multi-service release:** group `Payments` holds workspaces `billing-api` (tabs `schema`, `tests`; harness titles `billing-api: schema`, `billing-api: tests`) and `web-app` (tabs `checkout`, `Local preview`; harness title `web-app: checkout`).
- **Multi-repo workspace:** workspace `Release v2` spans repositories directly, so its tabs carry repository names (`billing-api`, `web-app`, `PR #42`) matching their harness titles (`billing-api`, `web-app`).
- **Tool-suite refactor:** group `Tools` holds workspaces `cli-tools` (tabs `parser`, `docs`; harness titles `cli-tools: parser`, `cli-tools: docs`) and `sdk-core` (tab `types`; harness title `sdk-core`).

## Peer coordination with agentelegraph

Whenever two or more interactive sessions coordinate, hand off results, or park waiting for tasks, use `agentelegraph`.
It provides durable, structured peer messaging across live sessions and vendors without fragile terminal keystroke injection.

Load the `agentelegraph` skill directly for registration, discovery, message delivery, and vendor-specific receive modes rather than guessing tool parameters.
Use terminal paste or text-sending commands only as a last-resort fallback when a target session is not connected to `agentelegraph`.

## Multiplexer and harness guides

Load only the one multiplexer guide and the one harness guide needed for the current action.

### Multiplexers

| Multiplexer | Guide                                          | Covers                                                                            |
| ----------- | ---------------------------------------------- | --------------------------------------------------------------------------------- |
| `cmux`      | [`multiplexers/cmux.md`](multiplexers/cmux.md) | Workspace groups, declarative JSON layouts, terminal and browser tabs, inspection |
| `tmux`      | [`multiplexers/tmux.md`](multiplexers/tmux.md) | Prefixed sessions, detached creation, named windows and panes, pane capture       |

### Harnesses

| Harness         | Binary     | Guide                                                  | Covers                                                                    |
| --------------- | ---------- | ------------------------------------------------------ | ------------------------------------------------------------------------- |
| Antigravity CLI | `agy`      | [`harnesses/antigravity.md`](harnesses/antigravity.md) | Pre-created named conversations, race-free `agy --resume` launch, waiting |
| Claude Code     | `claude`   | [`harnesses/claude-code.md`](harnesses/claude-code.md) | Repository-CWD launch, `/rename` naming, MCP Channels push note           |
| Codex CLI       | `codex`    | [`harnesses/codex.md`](harnesses/codex.md)             | Repository-CWD launch, matching session naming, `agentelegraph` waiting   |
| OpenCode        | `opencode` | [`harnesses/opencode.md`](harnesses/opencode.md)       | Repository-CWD launch, matching session naming, `agentelegraph` waiting   |

## Related skills

When one of these applies and it's in your skill listing, load it without asking.
If it isn't in your listing, tell the user which skill is missing and ask whether to install it from the same collection this skill came from; don't apply it from memory.

- `agentelegraph`: register, discover, send, and receive durable peer messages across live interactive coding-agent sessions and vendors.
- `coding-agent-subagent-delegation`: delegate tasks inside the current checkout to subagents and forks while keeping decisions in the main session.
- `coding-agent-headless-in-checkout`: run unattended one-shot or fanned-out batch prompts across checkouts without interactive tabs.
- `writing-hygiene-concrete-context`: qualify names with only the context their setting leaves out, omitting container-provided context and prefixing flat namespaces.
- `writing-hygiene-refer-by-canonical-label`: keep one canonical name for every repository, tab, and session across tools and replies.
