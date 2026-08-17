请执行 AI 项目目录规范化流程。

步骤：

1. 在当前项目根目录运行 `pro-follow-rules`。
2. 注意：该命令会先对整个当前项目目录做备份，备份位于父目录 `.aimem-project-backups/`。
3. 该命令会创建或确认：
   - `docs/`
   - `screen/`
   - `src/`
   - `sql/migrations/`
   - `.ai-memory/shared/chat-history/`
   - `.ai-memory/shared/skill-pack.md`
   - `.ai-memory/shared/rules/`
   - `.ai-memory/shared/workflows/`
   - `.ai-memory/shared/skills/`
4. 读取 `.ai-memory/shared/follow-rules-report.md`。
5. 用简短中文告诉用户：
   - 已创建或确认哪些标准目录
   - 已刷新哪些 Agent 配置
   - 是否发现需要人工迁移的既有文件
   - 本次执行前备份在哪里
6. 不要自动移动既有文件，除非用户明确要求。
7. 后续生成文件时主动遵守目录规范：文档放 `docs/`，效果图/截图/视觉稿放 `screen/`，代码放 `src/`，数据库迁移 SQL 放 `sql/migrations/`。
