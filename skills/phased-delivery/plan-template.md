# Plan template

Prefer a **directory** under the project's plan dir (`docs/plans/` by default,
or whatever the repo already uses):

```text
<plan-dir>/<slug>/
  README.md           # master plan
  p1-<short-name>.md  # phase sub-plan
  p2-<short-name>.md
  …
  RETROSPECTIVE.md    # Phase C
  DEBT.md             # optional: partial phases / deferred work
```

Headings may be adapted; **keep the fields**. Single-file plans are acceptable
only for tiny campaigns, and must still separate master vs per-phase sections
with complete TODOs/AC.

---

## Master — `README.md`

```markdown
# Plan: <short title>

**Mode:** plan-confirm | plan-run
**Backend:** fork-cli | subagent | workflow | in-session-soft
**Worker parent session id:** <fork-cli / Cursor parent id; leave empty for native subagent backends>
**Goal:** <one sentence>
**Non-goals:** <bullets>
**Assumptions:** <bullets, if any>
**Done when:** <overall acceptance>

## Decision Register

Authoritative record of material choices. No material fork may remain `open`
before plan-confirm/execute. Direction-level "已拍板" is not enough if an
implementation-level A/B is still undecided.

| ID | Decision / fork | Options considered | Selected | Rationale | Status |
|----|-----------------|--------------------|----------|-----------|--------|
| D1 | <e.g. failure-resume entry> | A: ... / B: ... | A | <why> | locked(user) |
| D2 | <low-risk local convention> | ... | ... | <why> | decided(agent) |
| D3 | <must ask user> | ... | — | ... | open(user) |

Status values:
- `locked(user)` — explicitly confirmed by the user during plan-confirm (or an
  earlier decision in the conversation); 确认/可以 covers **only** these and
  `decided(agent)` entries listed in the confirm summary.
- `decided(agent)` — agent chose under project conventions/low risk; rationale
  recorded; no user question needed.
- `open(user)` — unresolved material fork; list it at plan-confirm with a
  recommendation and wait. **Zero `open(user)` entries before Phase B.**

Rules:
- `P1 冻结 X` is only valid when X is already selected (e.g. formatting/schema/
  test of a locked choice). It must never hide an A/B architecture, entry point,
  state machine, storage location, failure classification, resource default, or
  migration choice.
- If a phase discovers a new material fork mid-flight, stop, add it to this
  register (with user confirmation if `open(user)`), patch the plan, then resume.

## Code facts & constraints (verified)

Required when the plan touches existing behavior. Record verified code evidence
that constrained the decisions — not guesses from the request:

- `<path:line or symbol>` — <observed invariant / existing cleanup / state /
  error code / parser / default / UI action>
- ...

## Project profile

| What | Value |
|------|-------|
| Plan dir | `docs/plans/` |
| Delivery order | <the project's required order, e.g. contract → acceptance → tests → impl → verify> |
| Gates | <the commands this project actually runs, per stage> |
| Runtime | <workspace root, toolchain, model used by the CLI backend> |

## 批次总览

| 阶段 | 主题 | Stage | 依赖 | Gates | 详案 | Stop |
|------|------|-------|------|-------|------|------|
| P1 | … | contract / spec | — | `<gate cmd>` | [p1-….md](./p1-….md) | auto |
| P2 | … | acceptance | P1 | `<gate cmd>` | [p2-….md](./p2-….md) | auto |
| P3 | … | tests / behavior | P2 | `<gate cmd>` | [p3-….md](./p3-….md) | auto |
| P4 | … | implementation | P3 | `<gate cmd>` | [p4-….md](./p4-….md) | auto |

## Order
P1 → P2 → P3 → P4

## 落地顺序（回头看）
1. P1 — <why this stage comes first>
2. P2 — …

## Risks
- <risk> → <mitigation>

## First step
<exact next action after confirm — usually: seed parent session, fork for P1>

## Progress
- [ ] P1 — …  (verify: pending | pass | waived; worker: <session id or conversation link>)
- [ ] P2 — …
- [ ] Retrospective
```

When ticking `Progress` after a phase passes, record the worker reference — a
session id for fork-cli, or a link such as `conversation://<conversationId>` when
the harness supports conversation links. If the harness has a live step UI (for
example Antigravity `update_steps`), mirror `Progress` there as phases advance.

---

## Phase sub-plan — `p<n>-<short-name>.md`

Each phase file must be **executable alone**: a fresh worker with only the master
and this file can do the work and prove it.

```markdown
# P<n> — <name>

**上级:** [总计划](./README.md)
**Objective:** …
**Deliverables:** …
**Stage:** <the project's delivery stage this phase belongs to>
**Depends on:** none | P…
**Stop:** auto          # default. `human — <why>` only if the user asked or the step is irreversible/product-fork

## Non-goals
- …

## Change surface
- Touches: `<paths / spec files / contracts>` — or `none`
- Migration/contract impact: <none | …>

## Work packages / TODOs

### W1 — <name>
| ID | 工作 | 状态 |
|----|------|------|
| P<n>-W1-1 | … | pending |

### W2 — …

## Acceptance

| ID | 标准 | Verify how | 状态 |
|----|------|------------|------|
| P<n>-AC1 | … | `<gate cmd>` / artifact / inspection | pending |

## Gates

Exact commands a worker must run before claiming pass — copied from the plan's
Project profile, not invented:

```bash
<gate command 1>
<gate command 2>
```

## Notes
…

Phase-local details may be recorded here, but a phase file may not reopen a
material fork from the Decision Register or introduce a new `open` fork; patch
the master register first.
```

Avoid acceptance rows that cannot fail. "页面更顺" is not acceptance; a named
scenario passing is.

---

## Plan-review checklist (when a reviewer/agent proposes revisions)

1. Confirm which review comments are necessary vs noise.
2. Make a **decision-convergence pass**: for every new/remaining material fork,
   add options + recommendation to the Decision Register; select it or mark
   `open(user)` and ask — never leave it as "P1 冻结 X".
3. Re-check the touched code paths and update `Code facts & constraints` if the
   review revealed hidden invariants (cleanup hooks, entry points, parsers,
   error-code vocabularies, defaults, UI actions).
4. Only then patch phase files and report. A revision that only adds TODOs while
   leaving material A/B choices open is incomplete.

---

## Completeness checklist (orchestrator)

All must be true before execute, and before claiming Phase A done:

- [ ] Master has Goal / Non-goals / Done when / **Decision Register** /
      **Code facts & constraints** (when touching existing behavior) /
      Project profile / 批次总览 / Order / Progress
- [ ] Decision Register has a selected option + rationale for every material
      fork; zero `open(user)` entries before plan-confirm/execute
- [ ] No material fork hidden as "P1 冻结 X / 由 P1 决定 / A or B / TBD";
      `P1 冻结` only refers to derivable details of already-selected decisions
- [ ] Existing-system plan verified code invariants (entry points / state /
      cleanup / error codes / parsers / defaults / UI actions) and recorded
      `file:line` or symbol evidence
- [ ] Every phase in Order has a linked sub-plan file
- [ ] Each sub-plan has Objective / TODOs / checkable Acceptance / Verify how /
      **Gates** / Change surface / Stop
- [ ] No "详案 TBD"
- [ ] Order matches 落地顺序 and `Depends on`
- [ ] Stages follow the project's required delivery order
- [ ] Gate commands actually exist in this project
- [ ] Files exist under the plan dir — not just a chat table

---

## Per-phase verify log

Append to the phase file or the master Progress notes:

```markdown
### P<n> verify
- Worker: <session id or conversation link>
- Marker: pass | fail | blocked
- Gates run: `<cmd>` → ok
- Gaps found vs plan: … (none)
- Fixes applied: … (if any)
- Verdict: pass | waived(<who/why>) | split into DEBT
```

---

## Retrospective

Use the Phase C scorecard in `SKILL.md`; write `RETROSPECTIVE.md` beside the
master. Every `partial` phase needs a `DEBT.md` entry or a next-campaign P1 in
the same change.
