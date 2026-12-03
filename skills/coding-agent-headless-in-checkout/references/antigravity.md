# Antigravity CLI (`agy`) headless invocation

```bash
(cd <workdir> && agy --print \
  --mode auto \
  --output-format json \
  --print-timeout 30m \
  "$(cat prompt.md)")
```

- `--mode` accepts `accept-edits`, `auto` or `plan`; use `--dangerously-skip-permissions` only when all tool calls must be auto-approved without prompts, and `--sandbox` to keep terminal restrictions on.
- `--output-format` accepts `text`, `json` or `stream-json`; pair with `--json-schema <schema-or-file>` for structured final output.
- Set model and reasoning effort with `--model <model>` and `--effort <low|medium|high|xhigh|max>`, add extra directories with `--add-dir <dir>`, and resume with `--continue` or `--resume <id>`.
- Leave `--disable-slash-commands` unset so the target checkout's skills remain available.
