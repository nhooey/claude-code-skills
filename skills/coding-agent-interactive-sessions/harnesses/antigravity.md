# Antigravity CLI (`agy`) interactive sessions

## Race-free named launch

Pre-create a named conversation before spawning the multiplexer tab, then start `agy` attached to that conversation ID with its initial prompt:

1. **Create the named conversation:** send a `POST` request to `ConversationService/CreateConversation` with `{"title": "<name>"}` prefixed with the full repository name by default (`<repo>`, or `<repo>: <workstream>` when the repository has multiple sessions), since conversation lists and `agentelegraph` rosters are flat:

   ```bash
   conversation_id=$(curl --silent --show-error --request POST \
     "http://${ANTIGRAVITY_LS_ADDRESS}/product.v1.ConversationService/CreateConversation" \
     --header "Content-Type: application/json" \
     --header "Connect-Protocol-Version: 1" \
     --header "x-antigravity-csrf-token: ${ANTIGRAVITY_CSRF_TOKEN}" \
     --data '{"title": "billing-api: schema"}' \
     | jq --raw-output '.conversationId')
   ```

2. **Launch `agy` inside the repository tab:** pass the returned ID and initial prompt directly as the tab's command in the target checkout's working directory:

   ```bash
   agy --resume "${conversation_id}" -i "<initial prompt>"
   ```

This opens the interactive TUI already named, with zero boot-wait and zero paste races.

## Managing existing conversations

Load the `conversations` skill when renaming, listing, tagging, archiving, or deleting existing Antigravity conversations.

## Coordinating over `agentelegraph`

When the session should park and wait for peer messages, instruct the initial prompt to load the `agentelegraph` skill, register under its exact conversation title, and enter `agentelegraph`'s Antigravity waiting mode.
Keep the waiting-mode protocol in `agentelegraph` itself rather than hardcoding tool schemas in the launch prompt.
