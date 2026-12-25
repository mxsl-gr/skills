# agent-skills

跨工具共用的 Agent Skills 单一事实源。一份技能内容，通过软链 / manifest 被 OpenCode、Antigravity、Cursor、Claude Code 等工具共用。

## 包含技能

| 技能 | 说明 |
|---|---|
| `skills/phased-delivery/` | 中大型改动分阶段落地：总计划 + 阶段详案 → 逐阶段串行执行 + 本地门禁复核 → 回顾。平台无关核心，后端细节在 `references/backends/`。 |
| `skills/grilling/` | 在动手前对计划/设计逐题追问、压测决策。 |
| `skills/nvwa-discuss/` | 把一个待讨论点登记成独立讨论 brief，并开子会话讨论。 |
| `skills/nvwa-conclude/` | 把讨论结论写回 `nvwa-discuss` 记录。 |
| `skills/fork-chat/` | Antigravity：把当前会话软分叉成同项目并行会话。 |

## 安装

```bash
git clone git@github.com:mxsl-gr/skills.git ~/nvwa/agent-skills
cd ~/nvwa/agent-skills
./install.sh --dry-run     # 先看会改哪些路径
./install.sh --force       # 备份冲突文件后建立链接/写入配置
```

`install.sh` 做的事：

- `~/.agents/skills/<name>` → 仓库 `skills/<name>`（OpenCode / Claude 兼容工具自动加载）
- `~/.cursor/skills/<name>` → 仓库 `skills/<name>`
- `~/.claude/skills/<name>` → `~/.agents/skills/<name>`（存在 `~/.claude` 时）
- `~/.config/opencode/commands/*.md` 软链到 `adapters/opencode/commands/`；并把 `~/.config/opencode/skills/<name>` 里的旧副本备份移走，避免同名重复
- Antigravity：
  - 在 `~/.gemini/config/skills.json` 的 `entries` 加入仓库 `skills/` 目录
  - 把 `adapters/antigravity/plugins/phased-delivery/` 复制到 `~/.gemini/config/plugins/phased-delivery/`（只保留 `/phased-delivery` 提示壳，不复制技能正文）
  - 备份移走 `~/.gemini/config/skills/<name>` 里的旧副本

冲突路径会移动到 `~/.agent-skills-backup/<timestamp>/`；不加 `--force` 时遇到冲突会跳过。

## 更新

```bash
git -C ~/nvwa/agent-skills pull
```

软链和 Antigravity 的 `skills.json` 目录引用即时生效，重开一个会话即可。只有 `adapters/`（比如 Antigravity plugin 壳）变化时需要再跑一次 `./install.sh --force`。

## 新增技能

1. 新建 `skills/<name>/SKILL.md`，frontmatter 包含小写连字符的 `name`（与目录名一致）和 `description`。
2. 需要脚本/参考文档就放在同目录下，用相对链接引用。
3. 跑 `python3 scripts/validate_skills.py`。
4. 再跑一次 `./install.sh --force` 给各工具建链接。

## `phased-delivery` 平台后端

`SKILL.md` 是平台无关的核心协议；各工具的具体命令与工具调用放在：

- OpenCode：`skills/phased-delivery/references/backends/opencode.md`
- Antigravity：`skills/phased-delivery/references/backends/antigravity.md`
- Cursor：`skills/phased-delivery/references/backends/cursor.md`（配 `scripts/fork-chat.py`）

选好后端后把名字写进总计划的 `**Backend:**` 字段，只读对应的后端参考文档。

## 验证

```bash
python3 scripts/validate_skills.py
bash -n install.sh
```
