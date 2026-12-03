# OpenCode (`opencode`) headless invocation

```bash
(cd <workdir> && opencode run \
  --auto \
  --format json \
  --archived \
  --title "headless <job>" \
  --file prompt.md \
  "Follow the instructions in the attached file.")
```

- `--auto` auto-approves permissions that are not explicitly denied, and `--format json` emits structured JSON output.
- `--worktree [name]` starts the run in a new git worktree, and `--archived` keeps scripted runs out of interactive session lists.
- Select model or agent with `--model <provider/model#variant>` and `--agent <name>`, and resume or fork with `--continue` or `--session <id>` plus `--fork`.
