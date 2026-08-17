请执行 AI 项目续接流程。

步骤：

1. 在当前项目根目录运行 `pro-start`。
2. 如果当前项目尚未初始化，`pro-start` 会自动创建 `.ai-memory/`、`docs/`、`screen/`、`src/`、`sql/migrations/`，并安装 Claude/Codex 项目配置。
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
5. 不要默认读取 `.ai-memory/shared/chat-history/`，除非用户明确要求或执行 `pro-reload-chat-history`。
6. 不要默认一次性读取全部 `.ai-memory/shared/workflows/`、`.ai-memory/shared/skills/` 和 `.ai-memory/shared/skill-sources/`，具体任务按 `skill-pack.md` 索引按需加载。
7. 内置来源 Skill Pack 包含 Superpowers、Karpathy-style principles、Matt Pocock-style engineering、Agent Skills、Anthropic Skills 和 Taste Skill 的统一适配说明。复杂任务优先按 Superpowers-style 生命周期推进；日常编码默认遵守 Karpathy-style 克制和 Matt Pocock-style 工程质量规则。
8. 如果用户明确指定外部 skill、Apple 风格、品牌风格或项目设计体系，优先按用户指定内容执行；内置 `ui-taste` 只做质量底线检查。
9. 用简短中文告诉用户：
   - 项目上次做到哪里
   - 当前是否同步成功
   - 下一步建议做什么
   - 本项目目录规范：文档放 `docs/`，效果图/截图/视觉稿放 `screen/`，代码放 `src/`，数据库迁移 SQL 放 `sql/migrations/`
10. 等待用户确认后再继续修改代码。
