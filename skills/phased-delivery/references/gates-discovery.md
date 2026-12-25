# Finding a project's real gates

Goal: every phase's `Gates` field names commands that **exist** and that
maintainers already trust. Invented commands are the main way this skill rots.

## Where to look, in order

1. **Agent docs in the repo** — `AGENTS.md`, `GEMINI.md`, `CLAUDE.md`,
   `.nvwa/agent/`, `.agents/rules/`, `.cursor/rules/`,
   `.github/copilot-instructions.md`. These usually state the canonical "run
   this before claiming done" command.
2. **Task runner** — `package.json` scripts, `Makefile`, `justfile`,
   `Taskfile.yml`, `pyproject.toml` (`[tool.poe]`, `[tool.pytest]`),
   `Cargo.toml`, `go.mod` + `Makefile`, `build.gradle`, `pom.xml`.
3. **CI** — `.github/workflows/*.yml`, `.gitlab-ci.yml`, `Jenkinsfile`. CI is the
   ground truth for "what must pass".
4. **Contributor docs** — `CONTRIBUTING.md`, `docs/contributing*`, `README` dev
   section.
5. **Config** — `tsconfig.json` (typecheck), `.eslintrc*` / `eslint.config.*`,
   `ruff.toml`, `.prettierrc`, `playwright.config.*`, `vitest.config.*`,
   `jest.config.*`.

## Per-ecosystem shortlist

| Ecosystem | Typical gates |
|---|---|
| Node / Bun | `npm test` / `bun test`, `tsc --noEmit`, `eslint`, `prettier --check`, build |
| Python | `pytest`, `ruff check`, `mypy`, `python -m build` |
| Go | `go test ./...`, `go vet ./...`, `golangci-lint run` |
| Rust | `cargo test`, `cargo clippy -- -D warnings`, `cargo fmt --check` |
| JVM | `./gradlew test`, `./mvnw verify` |
| E2E | `playwright test`, project-specific behavior/gherkin checkers |

Keep the **narrowest** gate per phase; use the full sweep only for close-out.
Narrow gates fail faster and give better heal prompts.

## Rules

1. **Copy, don't invent.** If you cannot find a command for a phase's acceptance,
   the acceptance is not verifiable — rewrite the acceptance, do not invent a gate.
2. **Quote the exact invocation**, including flags that matter
   (`--noEmit`, `--frozen-lockfile`, `--check`, `-D warnings`).
3. **Distinguish targeted vs full.** Targeted gates go in the phase; the full
   sweep goes in the last phase or a pre-close-out step.
4. **Record them once** in the master's Project profile, then reference that list
   from phase files, so a change has one place to update.
5. **Local truth beats model claims.** The orchestrator re-runs the gate in the
   control environment; a worker-reported `pass` never overrides a local failure.

## Worked example (illustration only)

A repo whose agent docs say "run `bun run check`; layout hygiene is
`bun run check:hygiene`; spec edits need `bun run check:spec-normative`; behavior
edits need `bun run check:behaviors`" should produce phase gates like:

| Stage | Gate |
|---|---|
| spec/contract change | `bun run check:spec-normative` |
| behavior / e2e change | `bun run check:behaviors` |
| implementation | `bun run check` |
| close-out | `bun run check:all` |

That table is the shape to produce for any project — the commands come from the
repo, not from this skill.
