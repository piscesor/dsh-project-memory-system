# dsh-project-memory-system

**面向 DeepSeek Harness 的 AI 项目记忆系统** —— 让任何 DSH Agent 都能归档、续接项目上下文，并遵守内置的编码规则。

[中文](README.md) · [English](README.en.md)

<p align="center">
  <a href="https://www.npmjs.com/package/@piscesor/dsh-project-memory-system"><img src="https://img.shields.io/npm/v/@piscesor/dsh-project-memory-system?style=flat-square&color=cb3837" alt="npm"></a>
  <a href="https://github.com/piscesor/dsh-project-memory-system"><img src="https://img.shields.io/github/stars/piscesor/dsh-project-memory-system?style=flat-square&color=yellow" alt="stars"></a>
  <a href="https://github.com/piscesor/dsh-project-memory-system/blob/main/LICENSE"><img src="https://img.shields.io/github/license/piscesor/dsh-project-memory-system?style=flat-square&color=blue" alt="license"></a>
  <a href="https://nodejs.org"><img src="https://img.shields.io/node/v/@piscesor/dsh-project-memory-system?style=flat-square" alt="Node.js"></a>
  <a href="https://github.com/piscesor/dsh-project-memory-system/issues"><img src="https://img.shields.io/github/issues/piscesor/dsh-project-memory-system?style=flat-square" alt="issues"></a>
  <a href="https://github.com/piscesor/dsh-project-memory-system"><img src="https://img.shields.io/github/last-commit/piscesor/dsh-project-memory-system?style=flat-square" alt="最近提交"></a>
</p>

---

## 背景

当你在 Codex、Claude Code、DeepSeek Harness 等 AI 编程工具里开发项目时，换设备、换 Agent 或换人接手后，往往只同步了代码，却丢掉了"项目做到哪里、为什么这么做、接下来怎么做"这类上下文。

本项目源自 [AI Project Memory System](https://github.com/piscesor/dsh-project-memory-system)（`aimem`），把它包装成 DeepSeek Harness 的**原生插件**：内置一个自包含的 `aimem` CLI（规则、技能、工作流都以模板内嵌），并提供一组工具，让 DSH Agent 能：

- 初始化 / 续接 / 归档项目记忆；
- 在会话里直接加载项目进度、交接信息、任务、决策和**编码规则**；
- 归档时自动同步 Git/SVN。

## 特性

- **`pro-init`** —— 在项目目录初始化 `.ai-memory/`（含规则、技能、工作流模板）。
- **`pro-start`** —— 同步并加载项目上下文（进度、handoff、tasks、issues、decisions、skill-pack、核心规则），让 Agent 能"接着上次继续"。
- **`summary`** —— 只归档本次会话（快照 + 对话历史），不提交 Git/SVN。
- **`pro-end`** —— 归档并同步项目到 Git/SVN（先 pull，再写记忆，再 commit/push）。
- **`pro-status`** / **`doctor`** —— 查看 / 诊断当前项目记忆与仓库状态。
- **`pro-env-update`** —— 升级当前项目的 AI Project Memory 项目环境。
- **`pro-follow-rules`** —— 强制当前项目采用 AI Project Memory 目录规范（会先备份）。
- **`pro-recover-backup`** —— 从最近一次备份恢复项目。
- **`pro-reload-chat-history`** —— 按需读取最近的对话历史归档。
- **零外部依赖** —— 内置的 `aimem.py` 是单文件自包含的 Python CLI（仅标准库），无需额外安装。

## 用法

以 dsh bundle 形式安装：

```sh
npx -y @deepseek-ai/dsh plugin --profile web add @piscesor/dsh-project-memory-system
```

重启 dsh 后，即可在会话中调用这些工具。典型流程：

```text
1. pro-init        # 首次：初始化项目记忆
2. ... 正常工作 ...
3. summary         # 或 pro-end：归档本次会话
4. pro-start       # 下次：加载上下文续接
```

归档时会生成 `.ai-memory/shared/` 下的 `current.md`、`handoff.md`、`snapshots/`、`chat-history/`、`rules/`、`skills/`、`workflows/` 等。

### 前置条件

- **Python 3.9+**：`aimem.py` 需要 Python（或用 `pythonPath` 指定解释器）。

## 配置

bundle 会注册下面这行（所有字段都有合理默认值，可在你 profile 的 `cordis.patch.yml` 里覆盖）：

```yaml
- id: project-memory-system
  name: '@piscesor/dsh-project-memory-system'
  config:
    enabled: true
    pythonPath: python      # Python 解释器
    aimemPath: ''           # aimem.py 的绝对路径；留空用内置副本
```

## 构建

发布前需要构建产物：

```bash
npm install
npm run build      # 生成 lib/index.js
```

## License

[MIT](LICENSE)
