# Codex CLI (`codex`) interactive sessions

## Launching and naming

Start `codex` inside the target repository's working directory (or git worktree) so it loads that checkout's `AGENTS.md`, project skills, and environment:

```bash
cd /path/to/billing-api && codex
```

Prefix the session name with the full repository name by default (`<repo>`, or `<repo>: <workstream>` when a repository has multiple sessions) so flat session lists and `agentelegraph` rosters stay skimmable and identify the repository immediately.

## Coordinating over `agentelegraph`

Load the `agentelegraph` skill to register under the matching session name and use Codex's message-waiting mode.
