---
name: phased-delivery
description: >-
  Split mid-to-large changes into a durable master plan plus per-phase sub-plans
  (TODOs + checkable acceptance + the project's real gate commands), then land
  them one phase at a time with a hard boundary per phase, verify/fix loops,
  station reports, and a closing plan-vs-reality retrospective. Use for work that
  crosses layers or modules, spans multiple days, or where a single giant diff
  would be unreviewable.
  Triggers: 分阶段, 阶段计划, 总任务计划, 战役, plan-confirm, plan-run, 步进执行, 先计划再落地.
---

# Phased delivery

Land mid-to-large work as:

**（可选）切片 → 总计划 + 阶段详案落盘 →（可选确认）→ 逐阶段执行 → 每阶段 verify/fix → 收拢回顾**

This skill is project- and harness-agnostic. It discovers each project's plan
directory, gate commands, and delivery order in Phase 0; never assume a specific
stack. The execution backend is chosen from the tools available in the current
environment (see [Execution backends](#execution-backends)).

## When to use / not use

Use when **any two** hold:

- The change crosses layers, packages, or modules
- It touches more than one stage of the project's own delivery order
  (spec/story → acceptance → tests/behavior → implementation → verification)
- Multi-day, or likely to be interrupted between sittings
- Needs reviewable / rollback-able phase boundaries
- Resuming an existing plan directory

Do **not** use for: single-package edits, < 5 files, pure research, or anything
explainable in one PR description. The overhead here is a plan directory plus
one worker run per phase.

## Invoke intent

| Intent | Meaning | Trigger |
|--------|---------|---------|
| **plan** | Build/refresh the plan only; no execution | `plan` / `计划` / `--plan`, 先出计划, 只要计划 |
| **run** | Execute an existing plan; repair it first if incomplete | `run` / `exec` / `执行` / `落地` / `--run` |
| **auto** (default) | Inspect for a usable plan; complete → run, else plan then (per gate) run | bare invoke, ambiguous ask |

Token beats natural language when they conflict. State the resolved intent, mode,
and backend in one line before acting.

## Modes (confirm gate)

| Mode | When | Gate |
|------|------|------|
| **plan-confirm** (default) | Default; risky or large work | After a new or materially revised plan lands on disk: **stop once**. On confirm, drain all remaining `auto` phases without re-asking. |
| **plan-run** | "直接执行" / skip confirm / plan already agreed | Execute immediately once the plan is complete |

`plan` intent always stops after the plan, even under plan-run wording.

## Stop policy

| Stop | Default | Behavior |
|------|---------|----------|
| **auto** | yes | After a phase passes, immediately start the next phase. No "继续?" between phases. |
| **human** | rare | Only for irreversible or product-fork steps (prod deploy, data destruction, a decision the plan cannot make) — or when the user explicitly asked for a gate. |

Do not habit-mark "P1 规格定稿 / 边界拍板" as `human`; plan-confirm already covers
approving the campaign once **only for decisions explicitly listed in the
master's Decision Register**. If a material fork (architecture, entry/state
machine, storage, failure classification, resource defaults, migration) is still
open, it is not covered by a blanket 确认/可以 — resolve it with the user first.
If an older plan says `human` but the user says 忽略人闸 / 连续跑, treat the rest
as `auto`.

## Execution backends

Pick a backend once per campaign (usually at the start of Phase B) and record it
in the master's `Backend` field. Read only the matching reference for exact
commands, prompts, and wakeup handling:

| Backend | Environment / mechanism | Reference |
|---------|-------------------------|-----------|
| **fork CLI** | OpenCode with `opencode run --session <parent> --fork` — one process per phase, hard boundary | [references/backends/opencode.md](references/backends/opencode.md) |
| **subagent** | Harness provides isolated child conversations. OpenCode: `subagent`; Antigravity: `invoke_subagent`; Cursor: `agent` CLI or native child sessions | [references/backends/opencode.md](references/backends/opencode.md), [references/backends/antigravity.md](references/backends/antigravity.md), [references/backends/cursor.md](references/backends/cursor.md) |
| **workflow** | Antigravity `run_workflow` serial orchestrator for unattended `plan-run` multi-phase drain | [references/backends/antigravity.md](references/backends/antigravity.md) |
| **in-session soft** | No isolated worker available (or user explicitly asks to stay in one conversation) | Protocol in this file; state that boundaries are soft |

Selection preference:

1. **OpenCode**: fork CLI preferred; `subagent` if the CLI cannot reach a model or
   the user forbids shell; in-session soft last.
2. **Antigravity**: `subagent` (`invoke_subagent`) preferred; `workflow`
   optional for unattended multi-phase `plan-run`; in-session soft fallback.
3. **Cursor / other harnesses**: use the equivalent of "new session forked from a
   parent", or a native child session per phase (see backend reference). If the
   tool has neither, run phases in-session and state that boundaries are soft.

Rules for every backend:

- **One worker at a time.** Never fan out phases in parallel — the boundary *is*
  the serialization.
- **Fresh worker per phase.** Never reuse one worker session/subagent across
  phases; every phase (and every heal) starts from a fresh isolated context
  (fork from a seeded parent, or a new child conversation).
- **The plan directory stays the SSOT.** Only the orchestrator ticks `Progress`
  in `README.md`. Workers read the master and their own phase file; they never
  edit the master Progress list or start other phases.
- **Worker completion ≠ phase pass.** A phase passes on: a `PHASE_RESULT: P<n>
  pass` marker **and** the phase's gate commands actually passing locally in the
  control environment. A local gate failure overrides any model/worker-reported
  `pass`.
- If the harness exposes a live step/checklist UI (for example Antigravity
  `update_steps` / `update_focus`), keep it in sync with `Progress`; see the
  backend reference.

## Phase 0 — project profile + preconditions

Discover, and write into the master's **Project profile** block:

1. **Plan directory** — existing convention (`docs/plans/`, `plans/`,
   `docs/rfcs/`, …) or `docs/plans/` as default. Match what the repo already does.
2. **Gate commands** — the real commands CI and maintainers run, read from
   `AGENTS.md` / `GEMINI.md` / `CLAUDE.md` / `.nvwa/agent/` / `.agents/rules/` /
   `.cursor/rules/` / `package.json` / `Makefile` / `justfile` /
   `pyproject.toml` / CI workflows / `CONTRIBUTING.md`. See
   [references/gates-discovery.md](references/gates-discovery.md).
3. **Delivery order** — the project's required production order. If documented
   (agent docs, contributor guide, ADRs), follow it. If not, default to:
   contract/spec → acceptance → failing tests → implementation → verification.
4. **Runtime** — workspace root, package manager/test runner, and selected
   execution backend. Verify the backend is usable before starting the loop:
   - OpenCode CLI: `opencode --version`, `opencode models`,
     `opencode session list -n 3`; pass `-m <provider/model>` explicitly when the
     global default is unverified.
   - Antigravity: confirm `invoke_subagent` / `run_command` / `update_steps` are
     available in this session.
   - Cursor: `agent status`; see the backend reference.
5. **Permissions** — unattended/auto-approve flags (`--auto`, `--force`, etc.)
   only with explicit user consent; otherwise expect approval stalls on unknown
   commands.

Never invent a gate command. If a phase's acceptance cannot cite one that exists,
the plan is under-specified.

## Plan completeness (gate before execute)

Locate the plan: path the user named → the profile's plan dir → recent matching
directory.

Complete enough means **all** of:

1. Master has: Goal / Non-goals / Done when / **Decision Register** /
   **Code facts & constraints** (when touching existing behavior) / 批次总览 /
   Order / Progress / Project profile (plan dir + gate commands + delivery order).
2. Every phase in Order has a sub-plan file (`p<n>-*.md`) with Objective,
   Deliverables, **TODOs**, **Acceptance** (checkable), **Verify how**,
   **Gates** (exact commands), Depends on, **Stop**, Change surface.
3. Order and Progress are parseable; no "详案 TBD".
4. **No unresolved material decisions**: every material fork has a selected
   option in the Decision Register. `A or B`, `P1 冻结 X`, `由 P1 决定`,
   `待定/TBD` are not a decision when X is an architectural/entry/state/storage/
   failure/resource choice. A phase (even `P1 contract/spec`) may freeze formats
   or implement tests only for choices already selected; it must not defer the
   choice itself.
5. Scope still matches the current goal (not a stale campaign).

Incomplete → say what is missing in one short list, then run Phase A. Do **not**
start phase runs on a chat-only outline, and do not ask for confirmation while
material decisions are still open — present the open decisions with options and
a recommendation instead.

When resuming a plan authored under another backend (e.g. `Backend: fork-cli`
with a `Worker parent session id`), switch to the available backend smoothly
without rewriting completed phases; note the backend switch in the master.

## Phase A — plan

Definition of done: durable master + every phase sub-plan on disk, passing the
completeness checklist. A chat-only phase table is **not** done.

### A0 — slice (usually skipped)

Ask the spirit of "整体落地要分几个阶段、几个计划任务?" only when the cut is a real
product fork. Otherwise state assumptions and go straight to A1 in the same turn.
When skipping, still show a one-screen slice summary (phase count + one-liners +
v1 non-goals) above the files you write.

### A1 — master + sub-plans

Use [plan-template.md](plan-template.md). Default layout:

```text
<plan-dir>/<slug>/README.md
<plan-dir>/<slug>/p1-<slug>.md
<plan-dir>/<slug>/p2-<slug>.md
<plan-dir>/<slug>/RETROSPECTIVE.md   # Phase C
```

Requirements:

1. **Cut phases by the project's delivery stages**, not by file/module. A phase
   that says "改完所有代码" is wrong; a phase that says "P3 — behavior + e2e for
   the new flow" is right.
2. **Every phase names its gates** with commands that exist in this project.
   "测试通过" is not acceptance; the actual script is.
3. **Every phase states its change surface** — the areas/files it will touch, or
   `none`. If the project has a spec/contract tree, name the files.
4. Acceptance must be verifiable by a command, an artifact, or a concrete
   inspection — never "improve X" / "clean up".
5. Write the master and sub-plans in parallel where possible, then re-read Order
   and fix dependency mismatches. Link generated plan files from the master and
   replies when the harness supports file links.
6. **Decision Register before phase files** — fill the template's
   `## Decision Register`: for each material fork list options, selected option,
   rationale, and status (`locked(user)` / `decided(agent)` / `open(user)`).
   Agent may decide low-risk choices under project conventions, but must record
   why. Any `open(user)` item is a confirmation question, not a plan detail.
7. **Code reality check** — when touching an existing system, verify the plan's
   assumptions against real code before locking decisions: entry points, state
   machines, cleanup/ref lifecycles, error-code vocabularies, parsers/schemas,
   defaults, and UI actions. Record `file:line`/symbol evidence in
   `## Code facts & constraints` in the master. Do not write architecture from
   the user's description alone.
8. **No hidden forks** — if a sentence says "P1 冻结 X", state exactly which part
   is already decided and what P1 merely formats/tests. If X still has A/B
   options, either decide it now (with rationale) or put it in `open(user)` and
   stop for confirmation.

### Plan review / revision protocol

When a plan is revised after an agent/user review ("看看有没有遗漏/是否合适"):

1. Fix only the confirmed gaps/comments.
2. Then run the **decision convergence pass**: list every material decision the
   revision introduced or left open, with options + recommendation; resolve it
   into the Decision Register or mark `open(user)`.
3. A review that only adds requirements without reducing open forks is not a
   complete plan revision. Do not describe the plan as "已拍板" unless every
   material fork has a selected option.

### Confirm gate

- plan-confirm: stop once after A1 lands. The confirm summary must show:
  Decision Register (locked/agent-decided; **open list must be empty or explicitly
  listed for the user to choose**) + plan path. Only listed decisions are covered
  by 确认/LGTM/按这个执行 → Phase B.
- plan intent: stop after A1 regardless.
- plan-run: enter Phase B immediately; if `open(user)` decisions exist, stop once
  to resolve them (risk gate overrides plan-run).

## Phase B — stepwise execute

1. **Initialize progress**: if the backend has a live step/checklist UI, set one
   step per phase plus `Retrospective` and mark already-completed phases done;
   otherwise rely on the master `Progress`. If using fork CLI, seed the parent
   session once and record its id in the master (see backend reference).
2. For each phase in Order (skip done/waived):
   1. `Stop: human` and not waived → pause and wait.
   2. Else launch **one** fresh worker from the parent/native spawn mechanism
      (see the backend reference for exact command/tool calls and prompt).
   3. Announce before the run: `P<n> 开始 · worker <session/worker ref> · parent
      <id if any>`; on harnesses with reactive wakeup, end your turn and wait to
      be resumed — never poll, sleep, or launch `P<n+1>` early.
   4. Wait for completion (process exit, worker idle/wakeup, or child return).
      Never enqueue the next phase first.
   5. Read `PHASE_RESULT: P<n> pass|fail|blocked`.
   6. **Run the phase's Gates yourself** in the control environment. A local
      failure overrides a model-reported `pass`.
   7. `fail` → heal: launch a fresh worker from the parent (cap 3), wait,
      re-verify locally. `blocked` or cap hit → mark step failed if the harness
      has step UI, stop, report evidence, ask: waive / change acceptance / keep
      fixing.
   8. On pass or explicit waive: perform per-phase settle, tick Progress in
      `README.md` (include worker link/session id where available), advance any
      step UI, post a station report, and immediately start `P<n+1>` in the same
      turn if `Stop: auto`.
3. Never reuse one worker session across phases; always fork from the parent or
   start a fresh isolated worker.
4. Scope changes mid-flight: patch the plan files first, note the delta, update
   step UI if present, and resume from the affected phase.

### Per-phase settle

Before ticking Progress:

1. Compare what landed against the phase sub-plan (`git status` / `git diff
   --stat` or touched files): anything missed, shallow, or drifted?
2. Confirm the phase's Acceptance / Gates were actually executed and green
   locally.

### Station reports (required)

```text
Campaign · plan: <master path/link> · backend: <backend>
P<n> 开始 · worker <session id or link>
P<n> pass · <1-line what landed> · 验证: <gates run + result> · 下一步 P<n+1>
P<n> fail → heal <k>/3 · <reason> · <worker ref>
P<n> blocked · <reason> · 等你: waive / 改验收 / 继续修
```

At campaign start once: `Parent session: <id> · plan: <path>` (or equivalent
backend identifier).
At the end: final `Progress` summary + clickable retrospective path; on harnesses
with step UI, mark all steps done before delivering the closing summary.

## Phase C — retrospective

Write `RETROSPECTIVE.md` beside the master:

```markdown
# Retrospective — <plan title>

## Outcome
<shipped / partial / stopped, one paragraph>

## Phase scorecard
| Phase | Plan intent | Landed? | Worker | Notes |
|-------|-------------|---------|--------|-------|

## Gaps vs original plan
- <planned but not done>

## Done but drifted
- <landed but not as planned>

## Fixes applied mid-flight
- <verify→fix corrections worth remembering>

## Remaining debt / follow-ups
- <must become DEBT entries or the next campaign's P1>

## Overall acceptance
Met / not met — relative to the plan's Done when
```

**Rule:** a phase that lands `partial` must produce a `DEBT.md` entry (or the
next campaign's P1) in the same change. `partial` without a follow-up owner is
not a close-out.

Do not claim full success if the scorecard shows partial/skipped without an
explicit user waive.

## Resume

- Run the completeness check; repair via Phase A if it fails (including Decision
  Register / Code facts / open-decision gate).
- Detect the last incomplete phase and whether it was mid-verify/heal. Inspect
  `git status` for uncommitted work from an interrupted worker, and run that
  phase's Gates before deciding whether to heal or run fresh.
- Restate in one compact block: intent, mode, backend, current phase, remaining
  phases, parent/worker ids if any, plan path. Sync step UI if present.
- Continue through remaining `auto` phases; do not regenerate the plan or
  completed phases.
- If a phase worker reports `blocked` due to a decision the plan left open, stop,
  patch the Decision Register first (with user confirmation for `open(user)`),
  then resume from the affected phase.
- If everything is done but the retrospective is missing, run Phase C only.

## Anti-patterns

- Ending a plan turn with a chat-only phase table
- Master outline with no per-phase TODOs/AC ("详案稍后")
- Starting execution while completeness fails
- Calling a plan "已拍板" when the Decision Register still has `open` or `A or B`
- Hiding a material fork as "P1 冻结 X / 由 P1 决定" instead of choosing it now
- Confirming a plan while a material fork is unspecified; "可以" only covers
  decisions explicitly listed in the Decision Register
- Reviewing/revising a plan only for omissions without a decision-convergence pass
- Writing decisions from the user's description without checking existing code
  invariants (entry points, state machine, cleanup, error codes, defaults)
- One giant "implement everything" phase
- Phases cut by file/module instead of delivery stage
- Acceptance without a real gate command ("测试通过", "体验更好")
- Inventing a gate command that does not exist in the project
- `Stop: human` on every phase, or pausing after each phase when Stop is auto
- Running two workers in parallel, or launching `P<n+1>` before `P<n>` exits /
  passes local verification
- Marking a phase done on process exit / worker return alone (missing or failed
  `PHASE_RESULT`, or skipped local gate re-run)
- Skipping a failing local gate because the model/worker said `pass`
- Reusing one worker session across phases (context bloat)
- Closing without a retrospective, or leaving `partial` with no debt entry
- Silently expanding scope without patching the plan
