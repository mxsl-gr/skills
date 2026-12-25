# CLI orchestration

Hard phase stepper for `phased-delivery`. Worker = Cursor `agent` CLI chat. Control = current IDE chat or the shell that runs this skill.

## Auth

```bash
agent status
# or: agent whoami
```

Not logged in → user runs:

```bash
agent login
# or: export CURSOR_API_KEY=…
```

Re-check `agent status` before creating a worker chat.

## Worker chat (force + per-phase fork)

Default flags for every worker run:

```bash
agent -p --force --trust --workspace <repo> --resume <chatId> "<prompt>"
```

- `--force` / `--yolo`: unattended Shell (needed when CLI `approvalMode=allowlist` only allows `ls`). User opted in for this skill.
- `--trust`: skip workspace trust prompts in known-safe repos.
- Prefer `--output-format json` when parsing machine markers.

### Parent seed (once per campaign)

IDE composer ids are **not** in `~/.cursor/chats/…/store.db` — cannot local-fork them. Seed a **CLI parent** once:

```bash
PARENT=$(agent create-chat)   # id only; store materializes on first -p
agent -p --force --trust --workspace <repo> --resume "$PARENT" "$(cat <<'EOF'
You are the phased-delivery parent seed for this campaign.
Read and remember:
- Master: <master-readme-path>
- Goal / non-goals / Order from the master.
Do not implement phases yet. Reply with one line: SEED_OK
EOF
)"
```

Store `PARENT` on the master plan (`Worker parent chat id`).

### Per-phase fork (preferred)

Each phase (and each heal) gets a **new** chat forked from the **same parent** (not from the previous phase — avoids stacking tool noise):

```bash
# <skill-dir> is this skill's directory (the dir containing SKILL.md)
WORKER=$(python3 <skill-dir>/scripts/fork-chat.py --from "$PARENT" --workspace <repo>)
agent -p --force --trust --workspace <repo> --resume "$WORKER" "<phase prompt>"
```

`fork-chat.py` copies `store.db` blobs, keeps `blobEncryptionKey` + `latestRootBlobId`, rewrites `agentId` / name / `createdAt`, writes `meta.json`. Unsupported / best-effort (no official ownership rebind).

Fallback if fork fails: `agent create-chat` + empty worker (plan files only), and say so in the control chat.

### Legacy same-worker resume

Only if the user forbids fork or parent is missing: one `create-chat` then `--resume` the same id for all phases (context grows; avoid when possible).

## Before the loop

Control plane must pass **plan completeness** (see `SKILL.md`): master + every phase sub-plan with TODOs/AC. If incomplete → plan path, not this loop.

## Phase prompt shape

Send **one phase per run**. Point at **master + that phase sub-plan**.

```text
You are executing ONLY phase P<n> of the phased-delivery campaign.
Master plan: <master-readme-path>
Phase plan:  <pN-file-path>

Rules:
- Read master for Order/context; execute only this phase file.
- Implement all TODOs / deliverables in the phase plan.
- Run every Acceptance / "Verify how" check in the phase plan.
- Before PHASE_RESULT pass: briefly note gaps vs the phase plan (遗漏/不到位/偏移); fix if in-scope for this phase.
- Do not start other phases.
- Do not edit Progress except via your PHASE_RESULT line (orchestrator ticks the checklist).
- End your final message with exactly one marker line:

PHASE_RESULT: P<n> pass
# or
PHASE_RESULT: P<n> fail <short reason>
# or
PHASE_RESULT: P<n> blocked <short reason>
```

Heal / re-verify (fork parent again — do not resume the failed worker unless debugging):

```text
Phase P<n> failed or needs heal.
Master: <master-readme-path>
Phase:  <pN-file-path>
Previous result: <excerpt>
Fix only P<n>, re-run its verify, end with PHASE_RESULT: P<n> pass|fail|blocked …
```

Retrospective prompt (final run; may fork parent or reuse last worker):

```text
All executable phases are done or waived.
Master: <master-readme-path>
Write docs/plans/<slug>/RETROSPECTIVE.md (Phase C scorecard: plan vs landed).
End with: PHASE_RESULT: retrospective done
```

## Orchestrator loop (pseudocode)

Default is **queue-like**: after plan-confirm, drain all `auto` phases without asking again.
`Stop: human` is rare; user can waive with 忽略人闸 / 继续连跑.

```text
assert plan completeness OK
assert agent status OK
parent = plan.parent or seed_parent_cli_chat()
announce once: Parent chat + plan path
for phase in Order where not done/waived:
  if phase.stop == human and not user_waived_gates:
    wait for user in control chat
  worker = fork_chat(parent)   # or create-chat fallback
  announce: P<n> 开始 · worker <worker> · parent <parent>
  run agent -p --force --trust --resume worker with phase prompt; wait
  result = parse PHASE_RESULT or run Verify-how locally
  heals = 0
  while result == fail and heals < 3:
    announce heal k/3
    worker = fork_chat(parent)
    run heal prompt; wait; re-parse; heals++
  if result != pass and not user_waive: stop and report
  mark Progress[phase] done
  announce station report: P<n> pass · landed · 验证 · 下一步
run retrospective
announce: Progress + retrospective path
```

## Parsing

- Prefer the last line matching `^PHASE_RESULT:\s*P(\d+)\s+(pass|fail|blocked)\b`.
- If marker missing after a successful process exit: treat as **fail** (incomplete); one heal asking for the marker, then escalate.
- When **Verify how** is a local command, run it in the control environment too; local fail overrides a model `pass`.

## IDE vs CLI

| Surface | Use for |
|---------|---------|
| IDE control chat | `/phased-delivery`, one-shot plan confirm, rare human gates, **required per-phase station reports** |
| CLI parent chat | Seeded once; fork source for each phase |
| CLI worker (fork) | Per-phase implement + verify |
| IDE message queue | **Not supported** — do not claim enqueue |

`CURSOR_CONVERSATION_ID` (IDE) ≠ CLI chat id. Do not pass IDE composer ids to `fork-chat.py`.
