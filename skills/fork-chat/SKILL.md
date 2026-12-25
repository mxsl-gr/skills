---
name: fork-chat
description: >-
  Soft-fork (handoff) the current Antigravity conversation into a new parallel
  conversation in the same project with a structured context summary, commit/file
  state, and a reference to the source conversation's transcript.jsonl. Use when
  the user invokes /fork-chat or asks to fork, split, or duplicate the current
  chat to handle a second topic in parallel.
---

# Fork Chat (Soft Handoff)

Creates a new top-level Antigravity conversation in the same project carrying a concise, high-signal handoff of the current conversation plus a pointer to the source `transcript.jsonl`.

> **Limitation to keep transparent**: `ConversationService` has no native message-tree clone API, so the forked conversation starts with one structured handoff prompt rather than editable copies of every prior turn. Never touch internal Antigravity storage files directly.

## Usage Patterns

- `/fork-chat` — Create a standby parallel conversation with current context; instruct the new conversation to briefly confirm readiness and wait for the user's next message (no code edits).
- `/fork-chat <next task or question>` — Create the parallel conversation with current context AND immediately start working on `<next task or question>`.
- Optional flags parsed from the user's request:
  - Title override (e.g. `标题: ...` or `--title "..."`)
  - Model tier (`--model flash|pro|flash_lite`, default: `pro`)

## Steps

1. **Distill the current conversation context** (concise, high-signal, no fluff):
   - **Goal & decisions**: Core objective and key architectural/product decisions reached so far.
   - **Current workspace state**: Active git branch, recent relevant commit hashes (if any), key touched/planned file paths.
   - **Open threads / next options**: Pending items or follow-up plans.
   - **Source reference**: Include the source conversation link `conversation://$ANTIGRAVITY_CONVERSATION_ID` and its transcript path `<appDataDir>/brain/<conversation-id>/.system_generated/logs/transcript.jsonl` so the new conversation can read exact historical details on demand.

2. **Compose the handoff prompt**:
   - If the user passed a specific `<next task or question>`: append a `### 本窗口任务` section with the user's request and instruct the new conversation to begin working on it directly.
   - If the user did **not** pass a specific task: end with `"请用 2～3 句话简短确认你已承接上述上下文，然后等待用户提出本窗口要处理的问题（不要主动修改代码或执行命令）。"`

3. **Create the conversation via the helper script**:
   Pipe the handoff prompt into [scripts/fork_conversation.mjs](./scripts/fork_conversation.mjs):

   ```bash
   node <skill-dir>/scripts/fork_conversation.mjs \
     --title "<short descriptive title>" \
     --model pro <<'EOF'
   <handoff prompt>
   EOF
   ```

   *(Uses `ANTIGRAVITY_LS_ADDRESS`, `ANTIGRAVITY_CSRF_TOKEN`, `ANTIGRAVITY_PROJECT_ID`, and `ANTIGRAVITY_CONVERSATION_ID` automatically from the shell environment. If `node` is unavailable, `bun` works identically.)*

4. **Verify & reply to the user**:
   - Confirm the script exited `0` and returned a new conversation `id`.
   - Reply with a clickable link `[<title>](conversation://<new-id>)` and a one-line summary of what context (and optional task) was handed off.
