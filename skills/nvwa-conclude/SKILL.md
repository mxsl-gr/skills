---
name: nvwa-conclude
description: >-
  把一次讨论的结论写回 nvwa-discuss 的记录文件。在讨论收敛、用户确认「定了」之后使用。
---

# NVWA Conclude

## 身份

本次会话的第一条 user 消息里有：

```
<!-- nvwa-discuss proj=<proj> discuss_id=<id> node=<qid> -->
```

没有这一行 → 直接说明无法确定写回目标，**不要猜**。

## 写回

文件：`~/.nvwa/discuss/<proj>/<discuss_id>.json`

1. 读文件，找到 `discussions[].id == <qid>`
2. 只改三个字段：`conclusion`、`status`、`session`
   （`session` 取 `$OPENCODE_SESSION_ID`；取不到就保留原值）
3. 其余字段与其它条目**原样保留**（读-改-写，不重排、不丢字段）
4. 写回原路径

| 情况 | status | conclusion |
| --- | --- | --- |
| 已定 | `returned` | 2–5 句结论 |
| 部分定了 | `discussing` | 已定部分 + 一句「仍待定：…」 |
| 讨论不出结果 | `discussing` | `null`，并在对话里说明卡在哪 |

`conclusion` 写结论，不写过程。不要「我觉得」「我们讨论了」。

## 何时写

- 用户明确表示「定了 / 就这样 / 按这个来」 → 立即写
- 用户**没有**明确 → 不要写，先问一句

## 嵌套

讨论里又出现子问题 → 用 `nvwa-discuss` 追加一条 `<qid>.1` 到**同一个文件**，
父级那条保持 `discussing`。等子条目全部 `returned` 后，再由本会话给父级写结论。
