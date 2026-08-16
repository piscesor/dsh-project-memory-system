# dsh-project-memory-system

**An AI project memory system for DeepSeek Harness** — lets any DSH agent archive and resume project context, and follow bundled coding rules.

[中文](README.md) · [English](README.en.md)

<p align="center">
  <a href="https://www.npmjs.com/package/@piscesor/dsh-project-memory-system"><img src="https://img.shields.io/npm/v/@piscesor/dsh-project-memory-system?style=flat-square&color=cb3837" alt="npm"></a>
  <a href="https://github.com/piscesor/dsh-project-memory-system"><img src="https://img.shields.io/github/stars/piscesor/dsh-project-memory-system?style=flat-square&color=yellow" alt="stars"></a>
  <a href="https://github.com/piscesor/dsh-project-memory-system/blob/main/LICENSE"><img src="https://img.shields.io/github/license/piscesor/dsh-project-memory-system?style=flat-square&color=blue" alt="license"></a>
  <a href="https://nodejs.org"><img src="https://img.shields.io/node/v/@piscesor/dsh-project-memory-system?style=flat-square" alt="Node.js"></a>
  <a href="https://github.com/piscesor/dsh-project-memory-system/issues"><img src="https://img.shields.io/github/issues/piscesor/dsh-project-memory-system?style=flat-square" alt="issues"></a>
  <a href="https://github.com/piscesor/dsh-project-memory-system"><img src="https://img.shields.io/github/last-commit/piscesor/dsh-project-memory-system?style=flat-square" alt="last commit"></a>
</p>

---

## Background

When you develop a project with AI coding tools (Codex, Claude Code, DeepSeek Harness), switching devices, agents, or people often leaves you with only the code — losing the context of "how far the project got, why, and what comes next".

This project wraps the [AI Project Memory System](https://github.com/piscesor/dsh-project-memory-system) (`aimem`) as a **native DeepSeek Harness plugin**: it bundles a self-contained `aimem` CLI (rules, skills, and workflows are embedded as templates) and exposes a set of tools so a DSH agent can:

- Initialize / resume / archive project memory;
- Load project progress, handoff, tasks, decisions, and **coding rules** inside a session;
- Sync Git/SVN automatically on archive.

## Features

- **`memory_init`** — initialize `.ai-memory/` in a project directory (with rule, skill, and workflow templates).
- **`memory_start`** — sync and load project context (progress, handoff, tasks, issues, decisions, skill-pack, core rules) so the agent can resume.
- **`memory_summary`** — archive the current session (snapshot + chat history) without committing Git/SVN.
- **`memory_end`** — archive and sync the project to Git/SVN (pull first, then write memory, then commit/push).
- **`memory_status`** / **`memory_doctor`** — show / diagnose the current project memory and repository state.
- **`memory_rules`** — read and return the project's coding rules and skill-pack so the agent follows them.
- **Zero external deps** — the bundled `aimem.py` is a single self-contained Python CLI (stdlib only).

## Usage

Install as a dsh bundle:

```sh
npx -y @deepseek-ai/dsh plugin --profile web add @piscesor/dsh-project-memory-system
```

Restart dsh, then call the tools. Typical flow:

```text
1. memory_init     # first time: initialize project memory
2. ... work ...
3. memory_summary  # or memory_end: archive this session
4. memory_start    # next time: load context and resume
```

Archiving creates `current.md`, `handoff.md`, `snapshots/`, `chat-history/`, `rules/`, `skills/`, and `workflows/` under `.ai-memory/shared/`.

### Prerequisites

- **Python 3.9+**: `aimem.py` needs Python (or set `pythonPath`).

## Configuration

The bundle registers this row (all fields have sane defaults; override in your profile's `cordis.patch.yml`):

```yaml
- id: project-memory-system
  name: '@piscesor/dsh-project-memory-system'
  config:
    enabled: true
    pythonPath: python      # Python interpreter
    aimemPath: ''           # absolute path to aimem.py; empty = bundled copy
```

## Build

Build before publishing:

```bash
npm install
npm run build      # produces lib/index.js
```

## License

[MIT](LICENSE)
