# CLI orchestration (OpenCode)

Hard phase stepper for `phased-delivery`. Worker = an `opencode run` session forked
from a single seeded parent. Control = the current session.

OpenCode has native fork, so no helper script is needed.

## Preconditions

```bash
opencode --version
opencode models            # confirm the model you intend to use exists
opencode session list -n 3 # confirm the service is reachable
```

Always pass `-m <provider/model>` explicitly if the global default is unverified.
Unattended runs need `--auto`; get explicit user consent first, because it
auto-approves non-denied permissions.

## Parent seed (once per campaign)

```bash
LOG="${TMPDIR:-/tmp}/pd/<slug>/parent.jsonl"
mkdir -p "$(dirname "$LOG")"

opencode run \
  --title "PD parent: <slug>" \
  --format json \
  -m <provider/model> \
  "You are the phased-delivery parent seed for this campaign.
   Master plan: <plan-dir>/<slug>/README.md
   Goal / non-goals / Order: read from the master.
   Do not implement anything. Reply with one line: SEED_OK" \
  | tee "$LOG"

PARENT=$(head -1 "$LOG" | sed -n 's/.*"sessionID":"\([^"]*\)".*/\1/p')
echo "$PARENT"                          # record in master as Worker parent session id
```

`--format json` emits newline-delimited events. Even a failing run emits
`"sessionID"` in its first event, so id capture is reliable. Keep the seed to
**one short message** — every fork copies this history.

Sanity check: `opencode session list --format json -n 3` shows the parent title.

## Per-phase fork + run

One phase = one process. Fork from the **parent**, never from the previous worker.

```bash
P=3; SLUG=<phase-slug>
LOG="${TMPDIR:-/tmp}/pd/<slug>/p$P.jsonl"

opencode run \
  --session "$PARENT" --fork \
  --title "P$P $SLUG" \
  --format json \
  -m <provider/model> \
  --auto \
  --dir "$(pwd)" \
  "You are executing ONLY phase P$P of the phased-delivery campaign.
   Master plan: <plan-dir>/<slug>/README.md
   Phase plan:  <plan-dir>/<slug>/p$P-$SLUG.md

   Rules:
   - Read the master for Order/context; execute only this phase file.
   - Implement every TODO / deliverable in the phase plan.
   - Run every Acceptance / Gate command listed in the phase plan.
   - Do not start other phases. Do not edit the master Progress list.
   - Before claiming pass, note gaps vs the phase plan (遗漏 / 不到位 / 偏移)
     and fix anything in scope for this phase.
   - End your final message with exactly one marker line:
     PHASE_RESULT: P$P pass
     PHASE_RESULT: P$P fail <short reason>
     PHASE_RESULT: P$P blocked <short reason>" \
  | tee "$LOG"

WORKER=$(head -1 "$LOG" | sed -n 's/.*"sessionID":"\([^"]*\)".*/\1/p')
```

The fork inherits the parent title plus a suffix (`… (fork #1)`), so
`opencode session list --format json` is a fallback way to find it.

## Parsing a result

```bash
grep -o 'PHASE_RESULT: P[0-9]\+ \(pass\|fail\|blocked\)[^"\\]*' "$LOG" | tail -1
```

| Observation | Verdict |
|---|---|
| marker `pass` and every Gate command passes locally | pass |
| marker `pass` but a local Gate fails | **fail** (local overrides model) |
| marker `fail` / `blocked` | fail / blocked |
| no marker, or process exited nonzero | **fail** (incomplete) |
| process still running | not finished — wait, do not start the next phase |

Run the phase's Gates yourself in the control environment — use the commands
recorded in the plan's Project profile. Never substitute a generic command for a
project-specific gate the plan named.

## Heal loop

Cap = 3. Heal also forks the parent (do not resume the failed worker unless you
are debugging its history).

```bash
opencode run \
  --session "$PARENT" --fork \
  --title "P$P heal $K" \
  --format json -m <provider/model> --auto \
  "Phase P$P failed. Master: <master>. Phase: <p$P file>.
   Previous result: <marker line + first failing gate output>.
   Fix only P$P, re-run its Gates, end with PHASE_RESULT: P$P pass|fail|blocked …"
```

On cap exhaustion or `blocked`: stop and report evidence. Ask the user to choose
waive / change acceptance / keep fixing. Never silently continue.

## Orchestrator loop

```text
assert plan completeness
assert model reachable
parent = master.parent or seed_parent()
announce once: Parent session <parent> · plan <path>
for phase in Order where not done/waived:
  if phase.stop == human and not waived: wait for user
  worker = fork(parent, title="P<n> <slug>")
  announce: P<n> 开始 · worker <worker> · parent <parent>
  run opencode run --session parent --fork … ; wait for exit
  result = parse PHASE_RESULT
  heals = 0
  while result != pass and heals < 3:
    announce heal k/3
    result = fork(parent, heal prompt); wait; re-parse; re-run gates
  if result != pass and not waived: stop and report
  tick Progress
  announce station report
run retrospective (Phase C) — may fork parent or run in control session
```

Hard rules:

- **Serial only.** One `opencode run` at a time. Parallel workers destroy the
  phase boundary and make station reports lie.
- Do not `--resume` a worker for the next phase; context grows without bound.
- Do not pass the control session id as the parent. The control session is the
  conversation you are in; forking it copies the whole campaign discussion.

## Subagent fallback (no CLI)

When `opencode run` cannot reach a model but the `subagent` tool works:

- One `subagent` per phase, with the phase prompt above (same rules, same marker).
- Subagents start with fresh context: include master path, phase path, and the
  gate commands in the prompt.
- Subagents run in the background. **Launch exactly one** and wait for its idle
  message before launching the next. Never batch them.
- Boundaries are softer (no process exit), so station reports and local gate
  re-runs matter more, not less.

## In-session soft fallback

Same protocol, executed by the control agent itself: read the phase file, do the
work, run the gates, tick Progress, post a station report, continue. State
explicitly that boundaries are soft.

## Housekeeping

- Run logs go to a temp dir, not the repo: a JSONL event stream is not source.
  Reconstruct a worker later with `opencode export <sessionID> > …`.
- Worker sessions accumulate. Optional cleanup after a campaign:
  `opencode session delete <id>` for phase workers, keeping the parent and the
  control session. Record worker ids in the master first.
- Never delete the parent mid-campaign; forks depend on it.
