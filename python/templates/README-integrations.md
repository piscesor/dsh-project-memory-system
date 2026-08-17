# Agent 集成模板

## Claude Code

把下面几个文件复制到业务项目：

```text
.claude/commands/pro-start.md
.claude/commands/pro-end.md
.claude/commands/summary.md
```

模板来源：

```text
templates/claude/commands/pro-start.md
templates/claude/commands/pro-end.md
templates/claude/commands/summary.md
```

之后在 Claude Code 里输入：

```text
/pro-start
/pro-end
/summary
```

## Codex

将 `templates/codex/SKILL.md` 作为 Codex 项目技能或项目指令使用。

之后在 Codex 里输入：

```text
/pro-start
/pro-end
/summary
```

## Claude CLI

Claude CLI 可以直接使用命令：

```bash
pro-start
pro-end --note "本次工作摘要"
summary --note "只更新记忆，不提交"
```

如果希望由 Claude 生成摘要，再执行：

```bash
claude "请总结本次工作并运行 /pro-end"
```
