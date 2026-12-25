# Antigravity orchestration

Hard phase stepper for `phased-delivery` in Antigravity. Control = the current
conversation. Worker = one fresh `self` subagent per phase (or a `run_workflow`
pipeline for unattended batch runs).

Antigravity spawns isolated child conversations natively, so no CLI `--fork`
parent session seed or temp JSONL log scraping is needed.

---

## 1. Preferred backend: `subagent` (`invoke_subagent`)

One phase = one fresh `invoke_subagent` call. Never reuse a previous phase's
subagent for the next phase.

### Launching a phase worker

In the same turn, update `update_steps` / `update_focus` and call
`invoke_subagent`:

- `TypeName`: `"self"`
- `Role`: `"P<n> <short-phase-title>"` (e.g. `"P1 Contract & Spec"`)
- `Workspace`: `"inherit"` (must stay `"inherit"` because phases serialize onto
  the active working tree)
- `Model`: `"inherit"` (default, unless the user explicitly requested another)
- `Prompt`:

```text
You are executing ONLY phase P<n> of a phased-delivery campaign.
Master plan: <abs-path-to-plan-dir>/<slug>/README.md
Phase plan:  <abs-path-to-plan-dir>/<slug>/p<n>-<phase-slug>.md

Rules:
1. Read the master plan for Goal, Non-goals, Project profile, and Order context; execute ONLY this phase file.
2. Implement every TODO / deliverable in the phase plan, respecting repository rules (AGENTS.md).
3. Update TODO / Acceptance status rows inside `<p<n>-file>` if appropriate, but DO NOT edit `README.md` Progress and DO NOT start any other phase.
4. Run every Acceptance / Gate command listed in the phase plan yourself and fix any in-scope failures before finishing.
5. Before claiming pass, compare your diff against the phase plan (遗漏 / 不到位 / 偏移) and close any in-scope gaps.
6. End your final reply with a concise summary of touched files, gate outputs, and EXACTLY one trailing marker line:
   PHASE_RESULT: P<n> pass
   PHASE_RESULT: P<n> fail <short reason>
   PHASE_RESULT: P<n> blocked <short reason>
```

### Reactive wakeup (do NOT poll)

`invoke_subagent` returns `conversationId` immediately and runs in the
background:

1. Output the start notice (`P<n> 开始 · [worker](conversation://<conversationId>)`)
   and **stop calling tools** to end your turn.
2. Antigravity automatically resumes your turn when the worker finishes and
   delivers its full message into your context. Never run `sleep` or poll
   `manage_subagents` in a loop.
3. Leave completed subagents idle (idle subagents cost zero tokens and remain
   inspectable via `conversation://<conversationId>`).

### Control-plane verification (mandatory)

Read the worker's trailing `PHASE_RESULT` line, then **re-run the phase's Gates
yourself** via `run_command` in the workspace (plus `git status --short` to
sanity-check the change surface):

| Worker report | Local Gate run (`run_command`) | Verdict |
|---|---|---|
| `PHASE_RESULT: P<n> pass` | All phase gates exit 0 | **pass** |
| `PHASE_RESULT: P<n> pass` | Any phase gate fails | **fail** (local truth overrides worker) |
| `PHASE_RESULT: P<n> fail …` | — | **fail** |
| `PHASE_RESULT: P<n> blocked …` | — | **blocked** |
| Missing marker / crashed | — | **fail** (incomplete) |

Never substitute a generic check for the project-specific gate command named in
the phase plan.

### Heal loop (cap = 3)

When verdict is **fail** and `heals < 3`, increment `heals` and spawn a **fresh**
`invoke_subagent` (`Role: "P<n> Heal <k>/3"`, `TypeName: "self"`,
`Workspace: "inherit"`):

```text
Phase P<n> failed verification (heal attempt <k>/3).
Master plan: <abs-path-to-master>
Phase plan:  <abs-path-to-phase-file>

Previous worker result & failing local gate output:
<paste marker line + failing gate command & key error output>

Rules:
- Inspect current workspace changes, fix ONLY what is needed for phase P<n> to satisfy its TODOs, Acceptance, and Gates.
- Do not touch other phases or edit `README.md` Progress.
- Re-run all phase Gates until green, then end your reply with EXACTLY one line:
  PHASE_RESULT: P<n> pass
  PHASE_RESULT: P<n> fail <short reason>
  PHASE_RESULT: P<n> blocked <short reason>
```

Wait for wakeup and re-verify Gates locally. If `blocked` or `heals == 3` still
fails:
- Mark the step `failed` in `update_steps`.
- Post `P<n> blocked · <reason> · 等你: waive / 改验收 / 继续修` with concrete
  evidence.
- Stop and wait for the user's decision. Never silently continue.

### Advancing to `P<n+1>`

When `P<n>` passes (or is explicitly waived by the user):
1. Append the verify note and tick `- [x] P<n> … (verify: pass; worker: [ses](conversation://<id>))`
   in `README.md`.
2. In the **same turn**, if `P<n+1>` has `Stop: auto`, call `update_steps`
   (`P<n>` → `done`, `P<n+1>` → `in_progress`), call `update_focus`, call
   `invoke_subagent` for `P<n+1>`, emit the station report (`P<n> pass … 下一步 P<n+1>`),
   and end your turn to wait for `P<n+1>`.

---

## 2. Optional backend: `workflow` (`run_workflow`)

When executing in `plan-run` mode across several `Stop: auto` phases and the
user wants hands-off orchestration without waking the main conversation on every
phase boundary, you may read the built-in `run-workflow` skill and run a serial
Python workflow script:

- Group each phase under `phase("P<n> <slug>")`.
- Run **serial** `await agent(prompt, schema={"type": "object", "properties": {"status": {"enum": ["pass", "fail", "blocked"]}, "summary": {"type": "string"}}, "required": ["status", "summary"]}, role="P<n> <slug>", type_name="self", workspace="inherit")`.
  Never use `parallel()` across phases.
- Verify gates in code between agents (or re-verify in the control session if a
  gate requires interactive permissions), run up to 3 heal `agent()` retries on
  failure, and stop immediately if a phase remains `fail` or `blocked`.
- Update `README.md` `Progress` and write `RETROSPECTIVE.md` once the workflow
  returns.

---

## 3. Fallback backend: `in-session-soft`

Use only when subagents are unavailable or the user explicitly asks to stay in
one conversation:

- State upfront: `Backend: in-session-soft（单会话软边界）`.
- Still follow the exact protocol per phase: read only `p<n>-*.md`, complete its
  TODOs, run its Gates via `run_command`, settle against the phase plan, tick
  `Progress` + `update_steps`, emit the station report, then move to `P<n+1>`.
