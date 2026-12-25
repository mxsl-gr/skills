# Phased Delivery (`/phased-delivery`)

将跨层、跨模块的中大型改动按项目真实生产顺序拆解为**落盘总纲 + 可独立执行的阶段详案（TODOs / Acceptance / 真实 Gate 命令）**，再以每阶段独立子 Agent 串行落地、控制面本地重跑门禁复核，并在收尾产出 `RETROSPECTIVE.md`（及必要的 `DEBT.md`）。

## 用法

- `/phased-delivery <需求描述>`：自动判断（已有完整计划则继续执行，否则先落盘计划并在 `plan-confirm` 闸停下等确认）。
- `/phased-delivery plan <需求描述>`：只生成或补全总计划与阶段详案，不进入执行。
- `/phased-delivery run [计划目录路径]`：检查计划完整性后逐阶段连续执行，并在控制面复核每阶段 Gate。
- 自然语言触发：`分阶段`、`阶段计划`、`总任务计划`、`先计划再落地`、`步进执行`、`plan-confirm`、`plan-run`。

## 落盘结构（默认 `docs/plans/<slug>/`）

```text
<plan-dir>/<slug>/
  README.md           # 总计划（目标、边界、项目画像、批次总览、进度与子会话链接）
  p1-<short-name>.md  # 阶段详案（TODOs、可验证 AC、真实 Gates、变更面）
  p2-<short-name>.md
  …
  RETROSPECTIVE.md    # Phase C 计划 vs 现实回顾
  DEBT.md             # 若存在 partial 阶段，必须同步落盘债务项
```

## Antigravity 执行后端

1. **`subagent`（默认首选）**：每阶段通过 `invoke_subagent` 启动一个全新上下文的 `self` 子会话串行执行，杜绝跨阶段上下文膨胀；每个阶段记录 `conversation://<id>` 链接供一键回溯，控制面亲自调用 `run_command` 复核本地 Gate，并通过 `update_steps` 同步 UI 进度。
2. **`workflow`（可选无人值守）**：在 `plan-run` 连续跑多阶段时，可通过 `run_workflow` 脚本串行编排阶段 Agent 与门禁校验。
3. **`in-session-soft`（兜底）**：在当前会话内按相同协议逐步执行并声明软边界。
