<!-- AI_PROJECT_MEMORY_PROJECT_START -->
# AI Project Memory

本项目使用 AI Project Memory System。

## Codex 入口

- Codex 可能不会把项目自定义命令显示在 slash command 菜单里。
- 如果 `/pro-start`、`/pro-init`、`/pro-status`、`/pro-end`、`/summary`、`/pro-env-update`、`/pro-follow-rules` 或 `/pro-recover-backup` 不能作为菜单命令输入，直接发送普通文本 `pro-start`、`pro-init`、`pro-status`、`pro-end`、`summary`、`pro-env-update`、`pro-follow-rules` 或 `pro-recover-backup`，效果等同。

## 标准目录

- 需求、设计、说明类文档生成到 `docs/`。
- 界面效果图、截图、视觉稿生成到 `screen/`。
- 项目代码生成到 `src/`，除非既有项目已有明确结构且用户要求保持。
- 数据库迁移 SQL 生成到 `sql/migrations/`，每次变更新增独立 SQL 文件，不要覆盖旧 SQL。
- `docs/`、`screen/`、`src/`、`sql/migrations/` 中的正式项目产物必须纳入 Git/SVN 版本控制。
- 项目专属 skill、agent 规则和团队约定生成到 `project/skills/`；其优先级高于 `.ai-memory/shared/` 下的通用规则。
- 安装脚本、升级脚本和一切可执行入口必须分别提供 Windows、macOS、Linux 版本，并兼容这三个操作系统。
- 可执行入口统一收纳到 `bin/windows/`、`bin/macos/`、`bin/linux/`，不要把命令矩阵散放在项目根目录。

## Skill Pack

项目初始化后会生成：

- `.ai-memory/shared/skill-pack.md`
- `.ai-memory/shared/rules/`
- `.ai-memory/shared/workflows/`
- `.ai-memory/shared/skills/`
- `.ai-memory/shared/skill-sources/`
- `project/skills/`

`pro-start` 默认只读取项目记忆、`skill-pack.md` 和核心规则：

- `.ai-memory/shared/rules/core-behavior.md`
- `.ai-memory/shared/rules/project-boundaries.md`
- `.ai-memory/shared/rules/skill-conflict-policy.md`
- `.ai-memory/shared/skill-sources/index.md`
- `project/skills/README.md`

不要默认一次性读取全部 `workflows/`、`skills/`、`skill-sources/`、`project/skills/` 或 `chat-history/`。遇到具体任务时，根据 `skill-pack.md`、`project/skills/README.md` 和任务需要按需加载对应 workflow、skill 和来源适配文件。

内置来源 Skill Pack 包含 Superpowers、Karpathy-style principles、Matt Pocock-style engineering、Agent Skills、Anthropic Skills 和 Taste Skill 的统一适配说明。复杂任务优先按 Superpowers-style 生命周期推进；日常编码默认遵守 Karpathy-style 克制和 Matt Pocock-style 工程质量规则。

如果用户明确指定外部 skill、Apple 风格、品牌风格、设计体系或项目已有 UI 规范，优先按用户指定内容执行；内置 `ui-taste` 只做质量底线检查，不抢设计方向。

## pro-start / pro-init

当用户输入 `/pro-start`、`pro-start`、`/pro-init` 或 `pro-init` 时：

1. 在当前项目根目录运行 `pro-start`。
2. 如果当前项目尚未初始化，`pro-start` 会自动创建 `.ai-memory/`、`docs/`、`screen/`、`src/`、`sql/migrations/`、`project/skills/`，并安装 Claude/Codex 项目配置。
3. 如果命令提示 Git/SVN 冲突，停止继续开发，并把冲突文件和处理建议告诉用户。
4. 读取：
   - `.ai-memory/shared/project.md`
   - `.ai-memory/shared/handoff.md`
   - `.ai-memory/shared/current.md`
   - `.ai-memory/shared/tasks.md`
   - `.ai-memory/shared/issues.md`
   - `.ai-memory/shared/decisions.md`
   - `.ai-memory/shared/skill-pack.md`
   - `.ai-memory/shared/rules/core-behavior.md`
   - `.ai-memory/shared/rules/project-boundaries.md`
   - `.ai-memory/shared/rules/skill-conflict-policy.md`
   - `.ai-memory/shared/skill-sources/index.md`
   - `project/skills/README.md`
5. 用简短中文告诉用户项目上次做到哪里、同步是否成功、下一步建议做什么。
6. 等待用户确认后再继续修改代码。

## pro-end

当用户输入 `/pro-end` 或 `pro-end` 时：

1. 根据本次会话和当前项目状态，先生成一段简洁但完整的中文工作摘要，包含本次做了什么、修改了哪些关键文件、是否还有未完成事项、遇到的问题或失败尝试、下一次继续时应先做什么、本次新增或修改的正式项目产物。
2. 将摘要保存到临时文件 `.ai-memory-end-note.tmp.md`。
3. 将本次会话中与项目相关的关键对话历史保存到 `.ai-memory-end-chat.tmp.md`。
4. 在当前项目根目录运行 `aimem end --note-file .ai-memory-end-note.tmp.md --chat-file .ai-memory-end-chat.tmp.md`。注意：`aimem end` 内部会先执行远程同步，Git 项目执行 `pull`，SVN 项目执行 `update`；同步成功后才写入 `current.md`、`handoff.md`、快照和 `state.json`，再提交 Git/SVN。
5. 如果 Git/SVN 提交或推送失败，把失败原因和下一步建议告诉用户。

## summary

当用户输入 `/summary` 或 `summary` 时：

1. 根据本次会话和当前项目状态，先生成一段简洁但完整的中文工作摘要，包含本次做了什么、修改了哪些关键文件、是否还有未完成事项、遇到的问题或失败尝试、下一次继续时应先做什么、本次新增或修改的正式项目产物。
2. 将摘要保存到临时文件 `.ai-memory-summary-note.tmp.md`。
3. 将本次会话中与项目相关的关键对话历史保存到 `.ai-memory-summary-chat.tmp.md`。
4. 在当前项目根目录运行 `aimem summary --note-file .ai-memory-summary-note.tmp.md --chat-file .ai-memory-summary-chat.tmp.md`。
5. 不要执行 Git/SVN 提交；该命令只更新项目记忆、快照和对话历史，方便用户手动提交。

## 其他命令

- `pro-status`：运行命令并汇报项目路径、Git/SVN 状态、最近一次记忆动作和未提交变更；不要修改文件。
- `pro-env-update`：运行命令升级当前项目的 AI Project Memory 项目环境；不要要求用户再去 cmd 里执行 `base-update -ProjectRoot`；不要修改业务代码。
- `pro-reload-chat-history`：按需读取最近对话历史，并说明已额外加载历史上下文。
- `pro-follow-rules`：运行命令，读取 `.ai-memory/shared/follow-rules-report.md` 后汇报结果；不要自动移动既有文件。
- `pro-recover-backup`：运行命令，汇报使用的备份、恢复前安全备份位置，并建议运行 `pro-start` 检查状态。

## 安全规则

- 不要把密码、token、API key、SSH 私钥写入 `.ai-memory/shared/`。
- Git/SVN 和数据库认证交给本机工具、环境变量或系统凭据处理。
- `/pro-start` 默认不读取 `.ai-memory/shared/chat-history/`，需要时再执行 `pro-reload-chat-history`。
<!-- AI_PROJECT_MEMORY_PROJECT_END -->
