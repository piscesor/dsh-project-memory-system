请执行 AI 项目初始化 / 续接流程。

`/pro-init` 与 `/pro-start` 效果相同，适合首次接入项目时使用。

步骤：

1. 在当前项目根目录运行 `pro-init`。
2. 如果当前项目尚未初始化，`pro-init` 会自动创建 `.ai-memory/`、`docs/`、`screen/`、`src/`、`sql/migrations/`，并安装 Claude/Codex 项目配置。
3. 初始化会同时创建内置 Skill Pack：
   - `.ai-memory/shared/skill-pack.md`
   - `.ai-memory/shared/rules/`
   - `.ai-memory/shared/workflows/`
   - `.ai-memory/shared/skills/`
   - `.ai-memory/shared/skill-sources/`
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
5. 不要默认读取 `.ai-memory/shared/chat-history/`，也不要一次性读取全部 workflows/skills/skill-sources。
6. 内置来源 Skill Pack 包含 Superpowers、Karpathy-style principles、Matt Pocock-style engineering、Agent Skills、Anthropic Skills 和 Taste Skill 的统一适配说明。复杂任务优先按 Superpowers-style 生命周期推进；日常编码默认遵守 Karpathy-style 克制和 Matt Pocock-style 工程质量规则。
7. 如果用户明确指定外部 skill、Apple 风格、品牌风格或项目设计体系，优先按用户指定内容执行；内置 `ui-taste` 只做质量底线检查。
8. 用简短中文告诉用户同步状态、项目目录规范和下一步建议。
9. 等待用户确认后再继续修改代码。
