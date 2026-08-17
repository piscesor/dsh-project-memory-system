请执行 AI Project Memory 当前项目环境升级流程。

这个命令用于别人拿到新版 AI-Project-Memory-System 并执行过全局 `upgrade\base-update.windows.cmd` 或 `sh upgrade/unix.sh` 之后，在每一个业务项目里快速升级当前项目。

步骤：

1. 在当前项目根目录运行 `pro-env-update`。
2. 该命令会自动对当前项目执行项目级升级，相当于：

```cmd
upgrade\base-update.windows.cmd -ProjectRoot "<当前项目目录>"
```

3. 不要要求用户再手动打开 cmd 执行 `base-update -ProjectRoot`。
4. 升级完成后，用简短中文告诉用户：
   - 当前项目路径
   - 是否升级成功
   - 是否刷新了 `.ai-memory/`、Claude Code 命令、Codex 项目指令和 Skill Pack
5. 不要修改业务代码，除非用户后续明确提出开发需求。

