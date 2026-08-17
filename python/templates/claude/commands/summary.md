请执行 AI 项目摘要归档流程，只更新项目记忆，不提交 Git/SVN。

步骤：

1. 根据本次会话和当前项目状态，先生成一段简洁但完整的中文工作摘要，必须包含：
   - 本次做了什么
   - 修改了哪些关键文件
   - 当前是否还有未完成事项
   - 遇到过哪些问题或失败尝试
   - 下一次继续时应该先做什么
   - 本次新增或修改的 `docs/`、`screen/`、`src/`、`sql/migrations/` 正式项目产物
2. 将摘要保存到临时文件 `.ai-memory-summary-note.tmp.md`。
3. 将本次会话中与项目相关的关键对话历史保存到临时文件 `.ai-memory-summary-chat.tmp.md`。不需要逐字保存无关寒暄，但要保留需求变化、关键判断、失败尝试、用户确认和重要上下文。
4. 在当前项目根目录运行 `aimem summary --note-file .ai-memory-summary-note.tmp.md --chat-file .ai-memory-summary-chat.tmp.md`。
5. 命令完成后确认 `.ai-memory-summary-note.tmp.md` 和 `.ai-memory-summary-chat.tmp.md` 已删除。
6. 如果记忆归档失败，把失败原因和下一步处理建议告诉用户。
7. 如果成功，告诉用户项目记忆、快照和对话历史已经更新；不要自动提交 Git/SVN。
