---
name: nvwa-discuss
description: >-
  把一个待讨论的点登记为独立讨论，写一份自包含的 brief，并开一个真实子会话把 brief
  交给它；推进前汇总已返回的讨论结论。当一个点需要单独开一个会话去讨论时使用。
---

# NVWA Discuss

把「需要单独讨论的点」从主会话摘出去，开一个真实会话去谈；讨论完由
`nvwa-conclude` 把结论写回。数据与 harness 无关。

**核心不对称：下行（brief）要厚，上行（结论）要少。**
子会话没有父会话的记忆，brief 不够它就只能在薄信息上瞎猜；而回传只需几行结论，
搬过程等于把污染搬回来。

## 位置

```sh
key=$(git config --get remote.origin.url 2>/dev/null || git rev-parse --show-toplevel 2>/dev/null || pwd)
proj=$(printf '%s' "$key" | (shasum -a 256 2>/dev/null || sha256sum) | cut -c1-12)
```

```
~/.nvwa/discuss/<proj>/
  <discuss_id>.json                 # 索引：只放状态，扫描用
  <discuss_id>.<node>.seed.md       # brief：子会话的正本
```

`discuss_id` 用可排序短 id：

```sh
printf '%s-%s\n' "$(date +%Y%m%d-%H%M)" "$(openssl rand -hex 3 2>/dev/null || printf '%06x' $RANDOM)"
```

## 索引结构

```json
{
  "v": 1,
  "discuss_id": "20261121-1858-c7ae8d",
  "title": "界面预览：新 page/state 模型落地与验收",
  "root_session": "ses_… 或 null",
  "created": "2026-11-21T10:58:45Z",
  "discussions": [
    {
      "id": "q1",
      "question": "需求确认回路如何迁到新 page/state 模型",
      "session": "ses_… 或 null",
      "status": "discussing",
      "conclusion": null
    }
  ]
}
```

| 字段 | 规则 |
| --- | --- |
| `id` | `q1`、`q2`；子问题用 `q1.1` |
| `question` | **≤ 40 字**，只用于状态行扫描。细节一律进 seed |
| `session` | 子会话 id；未开为 `null` |
| `status` | `open` / `discussing` / `returned` / `dropped` |
| `conclusion` | 自由文本 2–5 句；未定 `null` |

索引里**不放**上下文。放进去就会有两个真相，且扫描会被撑爆。

## 动作 1：登记并开子会话

参数：本次消息里 `nvwa-discuss` 之后的内容。

- **有内容** → 用它作为话题，登记 1 条
- **无内容** → 从上一轮 agent 消息里挑 2–4 个待定点，列给用户勾选

然后：

1. 算 `<proj>`，`mkdir -p ~/.nvwa/discuss/<proj>`
2. 第一条时新建索引；`root_session` 取 `$OPENCODE_SESSION_ID`
3. 追加条目（`status: open`）；已有索引则复用
4. **写 brief**（见下），存 `<discuss_id>.<node>.seed.md`
5. 开真实会话：

```bash
# <skill-dir> is this skill's directory (the dir containing SKILL.md)
python3 <skill-dir>/scripts/open.py \
  --title "讨论：<title> / <qid>" \
  --seed-file ~/.nvwa/discuss/<proj>/<discuss_id>.<qid>.seed.md
```

返回 `{"session": "ses_…"}` → 回填 `session`，`status` 改 `discussing`。

6. 告诉用户「会话已开好，去会话列表切过去」，**不要让他复制粘贴**。

> 脚本失败（找不到 CLI / 服务未运行）时退回：把 brief 原样贴出来，让用户自己开。

## brief 模板（必写满）

写不出来说明**这点还不该拆**——先在主会话里讨论。

```md
<!-- nvwa-discuss proj=<proj> discuss_id=<id> node=<qid> -->

# 这一条要定什么
<一个决定，不是一个话题。写「要不要 / 怎么选 / 到什么程度」，不要写「讨论一下 X」。>

# 出处
源会话：<session id 或「本会话」>
原话：
- 「<触发这一条的原文，2–4 条>」

# 相关场景
1. <谁 + 在哪个界面/接口 + 做什么 + 期望什么>
2. <…>
不涉及：<明确排除的场景>

# 现状
<现在是怎么做的。给文件 / 契约 / 字段路径。>

# 约束
- <不可动的部分：已发布、存量兼容、上下游依赖…>

# 已定（不要重开）
- <已经拍板的>

# 当前倾向（可以推翻，但要给理由）
- <尚未拍板、但已有方向的>

# 已经看过的材料
- <真实路径>

# 判定标准
以下都有明确答案，才算这条可以收口：
1. …
2. …
```

**硬要求：**

- 每个路径都必须是真查过的。不确定写 `待查：…`，**禁止编造**路径或字段名。
- `相关场景` 至少 1 条具体到「哪个界面 / 哪个接口」。写不出来就是没抽出来。
- `已定` 与 `当前倾向` 必须分开。把倾向写成已定，会让子会话不敢质疑。

## 动作 2：扫描

用户要推进、或问「还有哪些没定」时：

1. 读当前 `<proj>` 下索引
2. `returned` 渲染结论，其余标未确定
3. **≤ 5 行**，用 `question`：

```
点A（需求确认回路如何迁到新模型）：已确定 — …
点B（调整意见结构化到什么程度）：未确定
```

只有 `returned` 才合并。其余不合并、不催。

## 硬规则

1. brief 要厚，结论要薄。
2. **一次只开一个**会话。
3. 不落文档、不做树、不做 supersede。
4. 用户没说「定了」之前，不写 `returned`。
