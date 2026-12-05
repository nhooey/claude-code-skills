# Claude Code (`claude`) interactive sessions

## Launching and naming

Start `claude` inside the target repository's working directory (or git worktree) so it loads that checkout's `CLAUDE.md`, project skills, hooks, settings, and MCP servers:

```bash
cd /path/to/billing-api && claude
```

Prefix the Claude Code session name with the full repository name by default (`<repo>`, or `<repo>: <workstream>` when a repository has multiple sessions), since session lists and `agentelegraph` rosters are flat:

- **At startup (when supported):** pass `--name "billing-api: schema"` if the installed `claude` CLI supports it.
- **In an active session:** run `/rename billing-api: schema` before registering with peer messaging.

Never pass `--bare` for interactive repository work, since it skips `CLAUDE.md`, hooks, plugins, and subscription auth.

## Coordinating over `agentelegraph`

Claude Code supports native MCP Channels push notifications for `agentelegraph`, so messages arrive without blocking a tool call in a polling loop.
Load the `agentelegraph` skill for registration, channel push handling, and draining missed messages after reconnects.
