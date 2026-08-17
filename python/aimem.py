#!/usr/bin/env python3
"""
AI Project Memory System MVP.

Run from any project directory:
  python path/to/aimem.py init
  python path/to/aimem.py start
  python path/to/aimem.py end --note "..."
"""

from __future__ import annotations

import argparse
import shutil
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


APP_VERSION = "0.14.0"
MEMORY_DIR = ".ai-memory"
SHARED_DIR = "shared"
PRIVATE_DIR = "private"
SNAPSHOT_DIR = "snapshots"
CHAT_HISTORY_DIR = "chat-history"
RULES_DIR = "rules"
WORKFLOWS_DIR = "workflows"
SKILLS_DIR = "skills"
SKILL_SOURCES_DIR = "skill-sources"
PROJECT_DOC_DIR = "docs"
PROJECT_SCREEN_DIR = "screen"
PROJECT_SRC_DIR = "src"
PROJECT_SQL_DIR = "sql"
SQL_MIGRATIONS_DIR = "migrations"
PROJECT_LOCAL_DIR = "project"
PROJECT_LOCAL_SKILLS_DIR = "skills"
BIN_DIR = "bin"
GENERATED_MEMORY_FILES = {
    f"{MEMORY_DIR}/{SHARED_DIR}/current.md",
    f"{MEMORY_DIR}/{SHARED_DIR}/handoff.md",
    f"{MEMORY_DIR}/{SHARED_DIR}/state.json",
}

COMMAND_ENTRYPOINTS = {
    "aimem": "",
    "pro-init": "init",
    "pro-start": "start",
    "pro-status": "status",
    "pro-end": "end",
    "summary": "summary",
    "pro-env-update": "env-update",
    "pro-reload-chat-history": "reload-chat-history",
    "pro-follow-rules": "follow-rules",
    "pro-recover-backup": "recover-backup",
}


SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|token|secret|password|passwd|pwd)\s*[:=]\s*['\"]?[^'\"\s]+"),
    re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"(?i)AKIA[0-9A-Z]{16}"),
]


def now_local() -> datetime:
    return datetime.now().astimezone()


def iso_now() -> str:
    return now_local().isoformat(timespec="seconds")


def stamp() -> str:
    return now_local().strftime("%Y%m%d-%H%M%S")


def run(cmd: list[str], cwd: Path, check: bool = False) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if check and proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or proc.stdout.strip())
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except FileNotFoundError:
        return 127, "", f"Command not found: {cmd[0]}"


def powershell_executable() -> str:
    for name in ["powershell", "pwsh"]:
        found = shutil.which(name)
        if found:
            return found

    if os.name == "nt":
        system_root = os.environ.get("SystemRoot", r"C:\Windows")
        for relative in [
            r"System32\WindowsPowerShell\v1.0\powershell.exe",
            r"Sysnative\WindowsPowerShell\v1.0\powershell.exe",
        ]:
            candidate = Path(system_root) / relative
            if candidate.exists():
                return str(candidate)

    return "powershell"


def find_project_root(start: Path) -> Path:
    current = start.resolve()
    for folder in [current, *current.parents]:
        if (folder / MEMORY_DIR).exists():
            return folder
    return current


def detect_vcs(root: Path) -> dict[str, Any]:
    git_check = run(["git", "rev-parse", "--is-inside-work-tree"], root)
    if git_check[0] == 0 and git_check[1].strip().lower() == "true":
        branch = run(["git", "branch", "--show-current"], root)[1] or "detached"
        commit = run(["git", "rev-parse", "--short", "HEAD"], root)[1]
        remote = run(["git", "remote", "get-url", "origin"], root)[1]
        return {
            "type": "git",
            "branch": branch,
            "commit": commit,
            "remote": remote,
            "auth": "system",
        }
    svn_check = run(["svn", "info"], root)
    if svn_check[0] == 0:
        info = svn_check[1]
        url = extract_line_value(info, "URL")
        revision = extract_line_value(info, "Revision")
        return {
            "type": "svn",
            "url": url,
            "revision": revision,
            "auth": "system",
        }
    return {"type": "none", "auth": "system"}


def extract_line_value(text: str, key: str) -> str:
    prefix = key + ":"
    for line in text.splitlines():
        if line.startswith(prefix):
            return line[len(prefix) :].strip()
    return ""


def memory_paths(root: Path) -> dict[str, Path]:
    base = root / MEMORY_DIR
    shared = base / SHARED_DIR
    private = base / PRIVATE_DIR
    snapshots = shared / SNAPSHOT_DIR
    return {
        "base": base,
        "shared": shared,
        "private": private,
        "snapshots": snapshots,
        "chat_history": shared / CHAT_HISTORY_DIR,
        "rules": shared / RULES_DIR,
        "workflows": shared / WORKFLOWS_DIR,
        "skills": shared / SKILLS_DIR,
        "skill_sources": shared / SKILL_SOURCES_DIR,
        "skill_pack": shared / "skill-pack.md",
        "config": base / "config.json",
        "project": shared / "project.md",
        "current": shared / "current.md",
        "handoff": shared / "handoff.md",
        "tasks": shared / "tasks.md",
        "decisions": shared / "decisions.md",
        "issues": shared / "issues.md",
        "state": shared / "state.json",
        "private_note": private / "local.md",
        "sql_applied": private / "sql-applied.json",
        "ignore": base / ".ai-memoryignore",
    }


def ensure_memory(root: Path) -> dict[str, Path]:
    paths = memory_paths(root)
    for key in ["base", "shared", "private", "snapshots", "chat_history", "rules", "workflows", "skills", "skill_sources"]:
        paths[key].mkdir(parents=True, exist_ok=True)
    return paths


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def safe_print(text: str = "") -> None:
    encoding = sys.stdout.encoding or "utf-8"
    sys.stdout.write(str(text).encode(encoding, errors="replace").decode(encoding, errors="replace") + "\n")


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError:
        return {}


def tool_root() -> Path:
    return Path(__file__).resolve().parent


def load_manifest() -> dict[str, Any]:
    manifest = load_json(tool_root() / "manifest.json")
    if not manifest:
        manifest = {
            "name": "AI Project Memory System",
            "toolVersion": APP_VERSION,
            "latestUpdateVersion": 0,
            "latestUpdate": "",
            "commands": [],
        }
    return manifest


def current_platform_name() -> str:
    if os.name == "nt":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def platform_bin_dir(root: Path, platform: str | None = None) -> Path:
    selected = platform or current_platform_name()
    return root / BIN_DIR / selected


def platform_command_paths(root: Path) -> dict[str, Path]:
    platform = current_platform_name()
    command_root = platform_bin_dir(root, platform)
    suffix = ".cmd" if platform == "windows" else ""
    return {
        "pro-start": command_root / f"pro-start{suffix}",
        "pro-init": command_root / f"pro-init{suffix}",
        "pro-status": command_root / f"pro-status{suffix}",
        "pro-end": command_root / f"pro-end{suffix}",
        "summary": command_root / f"summary{suffix}",
        "pro-env-update": command_root / f"pro-env-update{suffix}",
        "pro-reload-chat-history": command_root / f"pro-reload-chat-history{suffix}",
        "pro-follow-rules": command_root / f"pro-follow-rules{suffix}",
        "pro-recover-backup": command_root / f"pro-recover-backup{suffix}",
    }


def project_system_version_file(root: Path) -> Path:
    return root / MEMORY_DIR / "system-version.json"


def read_project_system_version(root: Path) -> int:
    data = load_json(project_system_version_file(root))
    try:
        return int(data.get("version", 0))
    except (TypeError, ValueError):
        return 0


def init_project(root: Path) -> None:
    paths = ensure_memory(root)
    ensure_workspace_dirs(root)
    vcs = detect_vcs(root)
    config = {
        "version": APP_VERSION,
        "projectName": root.name,
        "createdAt": iso_now(),
        "vcs": vcs,
        "agents": ["codex", "claude-code", "claude-cli"],
        "memory": {
            "sharedDir": f"{MEMORY_DIR}/{SHARED_DIR}",
            "privateDir": f"{MEMORY_DIR}/{PRIVATE_DIR}",
            "snapshotDir": f"{MEMORY_DIR}/{SHARED_DIR}/{SNAPSHOT_DIR}",
        },
        "security": {
            "redactSecrets": True,
            "auth": "Use system Git/SVN credentials. Do not store passwords here.",
        },
        "database": {
            "enabled": False,
            "autoApplyOnStart": False,
            "applyCommand": "",
            "notes": "Use environment variables or local DB clients for credentials. Do not store passwords here. The command receives the SQL file path appended as the last argument.",
        },
    }
    if not paths["config"].exists():
        write_json(paths["config"], config)
    else:
        existing = load_json(paths["config"])
        existing["version"] = APP_VERSION
        existing.setdefault("projectName", root.name)
        existing.setdefault("database", config["database"])
        existing["vcs"] = vcs
        write_json(paths["config"], existing)

    ensure_skill_pack(root)
    create_if_missing(paths["project"], project_template(root, vcs))
    ensure_project_conventions(paths["project"])
    create_if_missing(paths["current"], current_template(vcs))
    create_if_missing(paths["handoff"], handoff_template(root, vcs, "项目已初始化，尚未保存工作现场。"))
    create_if_missing(paths["tasks"], "# 任务记录\n\n")
    create_if_missing(paths["decisions"], "# 决策记录\n\n")
    create_if_missing(paths["issues"], "# 问题与失败尝试\n\n")
    create_if_missing(paths["private_note"], "# 本地私有记忆\n\n这里的内容默认不应提交到仓库。\n")
    create_if_missing(paths["ignore"], "# One pattern per line. Sensitive files should stay private.\n.env\n*.pem\n*.key\n")
    update_project_ignore(root)
    update_state(root, "init", "项目记忆已初始化。", [])
    print(f"已初始化项目记忆：{paths['base']}")


def ensure_workspace_dirs(root: Path) -> None:
    for name in [PROJECT_DOC_DIR, PROJECT_SCREEN_DIR, PROJECT_SRC_DIR, PROJECT_SQL_DIR]:
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        keep = folder / ".gitkeep"
        if not keep.exists():
            write_text(keep, "")
    migrations = root / PROJECT_SQL_DIR / SQL_MIGRATIONS_DIR
    migrations.mkdir(parents=True, exist_ok=True)
    keep = migrations / ".gitkeep"
    if not keep.exists():
        write_text(keep, "")
    project_skills = root / PROJECT_LOCAL_DIR / PROJECT_LOCAL_SKILLS_DIR
    project_skills.mkdir(parents=True, exist_ok=True)
    keep = project_skills / ".gitkeep"
    if not keep.exists():
        write_text(keep, "")
    create_if_missing(project_skills / "README.md", project_skills_readme_template())
    if (root / "aimem.py").exists() and (root / "manifest.json").exists():
        ensure_platform_command_scripts(root)


def project_skills_readme_template() -> str:
    return """# Project Skills

这里放当前业务项目专属的 skill、agent 规则、流程说明或团队约定。

优先级规则：

1. 用户本次明确要求最高。
2. 安全、隐私和数据保护规则始终优先。
3. `project/skills/` 下的项目专属规则优先于 `.ai-memory/shared/` 下的通用规则。
4. `.ai-memory/shared/` 的 Skill Pack 和核心规则作为默认底线继续生效。

使用建议：

- 一个文件只描述一类项目专属能力或规则。
- 文件名尽量清楚，例如 `frontend.md`、`api-contract.md`、`release.md`。
- 不要在这里保存密码、token、API key、SSH 私钥等敏感信息。
"""


def ensure_platform_command_scripts(root: Path) -> None:
    windows_dir = root / BIN_DIR / "windows"
    macos_dir = root / BIN_DIR / "macos"
    linux_dir = root / BIN_DIR / "linux"
    for folder in [windows_dir, macos_dir, linux_dir]:
        folder.mkdir(parents=True, exist_ok=True)
    for name, command in COMMAND_ENTRYPOINTS.items():
        write_text(windows_dir / f"{name}.cmd", windows_command_script(command))
        write_text(macos_dir / name, unix_command_script(command))
        write_text(linux_dir / name, unix_command_script(command))


def windows_command_script(command: str) -> str:
    args = " %*" if not command else f" {command} %*"
    return f"""@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
call "%~dp0python-launcher.cmd" "%~dp0..\\..\\aimem.py"{args}
exit /b %errorlevel%
"""


def unix_command_script(command: str) -> str:
    args = ' "$@"' if not command else f' {command} "$@"'
    return f"""#!/usr/bin/env sh
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "$SCRIPT_DIR/python-launcher" "$SCRIPT_DIR/../../aimem.py"{args}
"""


def ensure_skill_pack(root: Path) -> None:
    paths = ensure_memory(root)
    create_if_missing(paths["skill_pack"], skill_pack_template_v2())
    create_if_missing(paths["rules"] / "skill-conflict-policy.md", skill_conflict_policy_template())

    for name, content in default_rule_files().items():
        create_if_missing(paths["rules"] / name, content)

    for name, content in default_workflow_files().items():
        create_if_missing(paths["workflows"] / name, content)

    for name, content in default_skill_files().items():
        create_if_missing(paths["skills"] / name, content)

    for name, content in default_skill_source_files().items():
        create_if_missing(paths["skill_sources"] / name, content)

    patch_skill_pack_v0009(paths)
    patch_skill_pack_v0011(paths)


def skill_conflict_policy_template() -> str:
    return """# Skill Conflict Policy

- 安全、隐私和数据保护规则永远优先。
- 用户本次明确指定的外部 skill、品牌风格、设计体系或项目 UI 规范优先于内置通用审美规则。
- 内置 `ui-taste` 是质量门禁，不是固定风格。
- 当用户要求“按 Apple 风格优化页面”时，Apple 相关 skill 决定设计方向；`ui-taste` 只检查信息层级、可用性、响应式、可点击光标、禁用态等底线。
- 当外部 skill 与项目既有设计系统冲突时，先说明冲突点，再按用户本次明确选择执行。
- 当用户没有指定外部风格或 skill 时，才使用内置 `ui-taste` 做通用 UI 优化。
"""


def skill_pack_template_v2() -> str:
    return """# AI Project Skill Pack

本项目已启用 AI Project Memory 内置 Skill Pack。

它不是某个 Agent 的插件，而是一组跨 Codex、Claude Code、Claude CLI 通用的项目级规则、工作流和专项能力说明。

## 默认读取顺序

`pro-start` / `pro-init` 后，Agent 默认只需要读取：

1. `.ai-memory/shared/project.md`
2. `.ai-memory/shared/handoff.md`
3. `.ai-memory/shared/current.md`
4. `.ai-memory/shared/tasks.md`
5. `.ai-memory/shared/issues.md`
6. `.ai-memory/shared/decisions.md`
7. `.ai-memory/shared/skill-pack.md`
8. `.ai-memory/shared/rules/core-behavior.md`
9. `.ai-memory/shared/rules/project-boundaries.md`
10. `.ai-memory/shared/rules/skill-conflict-policy.md`
11. `.ai-memory/shared/skill-sources/index.md`

不要默认读取全部 `skills/` 和 `workflows/`，只在任务命中时按需加载。

## 按需加载规则

- 新功能：读取 `workflows/feature-development.md` 和 `skills/planning.md`
- Bug 排查：读取 `workflows/bug-fixing.md` 和 `skills/debugging.md`
- 重构：读取 `workflows/refactoring.md` 和 `rules/coding-quality.md`
- 代码审查：读取 `workflows/code-review.md` 和 `skills/code-review.md`
- UI/界面：读取 `workflows/ui-design.md`、`rules/skill-conflict-policy.md`、`rules/ui-taste.md` 和 `skills/ui-taste.md`
- 测试：读取 `skills/testing.md`
- 文档：读取 `skills/documentation.md`
- 调研：读取 `skills/research.md`
- 数据库变更：读取 `skills/database-migration.md`
- 收尾/交接：读取 `workflows/handover.md` 和 `skills/memory-sync.md`
- 复杂任务/跨模块任务：读取 `workflows/superpowers-lifecycle.md` 和 `skill-sources/superpowers.md`
- 日常编码约束：读取 `rules/karpathy-principles.md` 和 `rules/matt-pocock-engineering.md`
- 生产级专项流程：读取 `skill-sources/agent-skills.md`
- 新增或调整 skill：读取 `skill-sources/anthropic-skills.md`
- 产品审美/文案/体验：读取 `skill-sources/taste-skill.md`

## 内置来源 Skill

本系统内置了一组来源能力适配层，用来吸收优秀开源 Agent Skill 的成熟方法论。

它们不是某个 Agent 的专有插件，也不是简单复制外部仓库，而是整理成跨 Codex、Claude Code、Claude CLI 都能执行的项目级规则：

- Superpowers：复杂任务的软件开发生命周期和阶段纪律。
- Karpathy-style principles：少猜测、少魔法、少越界，优先简单和诚实。
- Matt Pocock-style engineering：反过度抽象、反失败模式、强调可维护工程质量。
- Agent Skills：生产级专项能力集合，例如调试、测试、性能、安全、发布和文档。
- Anthropic Skills：技能文件夹、渐进加载、按需读取的组织方式。
- Taste Skill：UI、产品、文案和设计质量门禁。

## 外部 Skill 与风格冲突处理

- 当用户明确指定外部 skill、品牌风格、设计体系或项目已有 UI 规范时，优先按用户指定内容执行。
- 内置 `ui-taste` 不定义固定视觉风格，只做质量底线检查。
- 例如用户要求“按 Apple 风格优化页面”时，Apple 相关 skill 决定设计方向，`ui-taste` 只检查信息层级、可用性、响应式、可点击光标、禁用态等底线。
- 如果外部 skill 与项目安全、隐私或数据保护规则冲突，安全规则优先。
- 如果外部 skill 与当前项目既有设计系统冲突，先说明冲突点，再按用户本次明确选择执行。

## 优先级

当规则冲突时，按以下顺序裁决：

1. 安全、隐私和数据保护规则
2. 用户本次明确要求
3. 用户明确指定的外部 skill、品牌风格、设计体系或项目 UI 规范
4. 当前项目已有代码、架构和设计系统约定
5. `.ai-memory/shared/decisions.md`
6. 本 Skill Pack 的核心行为规则
7. 当前任务对应 workflow
8. 专项 skill 建议

## 核心原则

- 先理解项目，再动手修改。
- 不猜测、不扩大范围、不顺手重构无关内容。
- 优先最简单、可验证、符合现有项目风格的方案。
- 完成后更新项目记忆，让下一台设备、下一个 Agent 能接上。
"""


def append_if_missing(path: Path, marker: str, content: str) -> None:
    text = read_text(path)
    if marker in text:
        return
    separator = "\n\n" if text.strip() else ""
    write_text(path, text.rstrip() + separator + content.strip() + "\n")


def patch_skill_pack_v0009(paths: dict[str, Path]) -> None:
    append_if_missing(
        paths["skill_pack"],
        "## 外部 Skill 与风格冲突处理",
        """## 外部 Skill 与风格冲突处理

- 当用户明确指定外部 skill、品牌风格、设计体系或项目已有 UI 规范时，优先按用户指定内容执行。
- 内置 `ui-taste` 不定义固定视觉风格，只做质量底线检查。
- 例如用户要求“按 Apple 风格优化页面”时，Apple 相关 skill 决定设计方向，`ui-taste` 只检查信息层级、可用性、响应式、可点击光标、禁用态等底线。
- 如果外部 skill 与项目安全、隐私或数据保护规则冲突，安全规则优先。
- 如果外部 skill 与当前项目既有设计系统冲突，先说明冲突点，再按用户本次明确选择执行。
""",
    )
    append_if_missing(
        paths["rules"] / "ui-taste.md",
        "## 与外部设计 Skill 的关系",
        """## 与外部设计 Skill 的关系

- `ui-taste` 是审美质量门禁，不是固定风格。
- 用户明确指定 Apple、Material、Ant Design、品牌设计规范、公司 UI 规范或其他外部 skill 时，外部规则决定视觉方向。
- `ui-taste` 只负责检查是否存在明显低质问题：信息层级混乱、控件状态缺失、文本溢出、可点击元素没有小手光标、禁用态没有不可用光标、移动端布局异常等。
- 不要用 `ui-taste` 覆盖用户指定的风格。
""",
    )
    append_if_missing(
        paths["skills"] / "ui-taste.md",
        "## 外部风格优先",
        """## 外部风格优先

- 用户说“按 Apple 风格”“用某个品牌规范”“使用某个设计系统”时，先加载并遵守对应外部 skill 或项目规范。
- 本 skill 只作为最终审美 QA，不抢设计方向。
- 如果没有指定风格，才按通用产品 UI 质量标准进行优化。
""",
    )


def patch_skill_pack_v0011(paths: dict[str, Path]) -> None:
    append_if_missing(
        paths["skill_pack"],
        "## 内置来源 Skill",
        """## 内置来源 Skill

从 v0011 开始，本 Skill Pack 内置一组来源能力适配层，用来吸收优秀开源 Agent Skill 的成熟方法论。

这些内容不是简单复制外部仓库，而是把它们整理成跨 Codex、Claude Code、Claude CLI 都能执行的项目级规则。

默认索引位于：

- `.ai-memory/shared/skill-sources/index.md`

来源能力包括：

- Superpowers：复杂任务的软件开发生命周期和阶段纪律。
- Karpathy-style principles：少猜测、少魔法、少越界，优先简单和诚实。
- Matt Pocock-style engineering：反过度抽象、反失败模式、强调可维护工程质量。
- Agent Skills：生产级专项能力集合，例如调试、测试、性能、安全、发布和文档。
- Anthropic Skills：技能文件夹、渐进加载、按需读取的组织方式。
- Taste Skill：UI、产品、文案和设计质量门禁。

## 来源 Skill 调度规则

- 复杂新功能、跨模块改造、长期任务：读取 `workflows/superpowers-lifecycle.md` 和 `skill-sources/superpowers.md`。
- 日常编码、修 Bug、重构：读取 `rules/karpathy-principles.md` 和 `rules/matt-pocock-engineering.md`。
- 调试、测试、安全、性能、发布：读取 `skill-sources/agent-skills.md`，再按任务读取对应 `skills/` 文件。
- UI、产品体验、文案、视觉优化：读取 `skill-sources/taste-skill.md`、`workflows/ui-design.md` 和 `skills/ui-taste.md`。
- 新增或改造项目级 skill：读取 `skill-sources/anthropic-skills.md`，保持技能短小、可发现、按需加载。
""",
    )
    append_if_missing(
        paths["rules"] / "core-behavior.md",
        "## Karpathy-style 默认行为",
        """## Karpathy-style 默认行为

- 不确定时说不确定，不要为了推进而编造事实。
- 优先做最小、直接、可验证的改动。
- 不要把用户没有要求的问题顺手重构掉。
- 先读代码和项目记忆，再下结论。
- 完成后说明实际验证了什么，没有验证什么。
""",
    )
    append_if_missing(
        paths["rules"] / "coding-quality.md",
        "## Matt Pocock-style 工程质量",
        """## Matt Pocock-style 工程质量

- 不为了“更高级”而抽象；抽象必须降低真实复杂度。
- 不为了未来假设提前设计；先解决当前清晰问题。
- 避免包装器套包装器、无意义 helper、过度泛化类型。
- 保持错误路径、边界条件和类型/接口清晰。
- 代码应该让下一个维护者容易理解，而不是让 Agent 显得聪明。
""",
    )
    append_if_missing(
        paths["workflows"] / "feature-development.md",
        "## Superpowers-style 阶段纪律",
        """## Superpowers-style 阶段纪律

复杂任务按阶段推进：

1. Explore：读取记忆、需求、相关代码和约束。
2. Plan：拆成可验证的小步骤，说明风险。
3. Implement：按现有项目风格逐步实现。
4. Verify：运行最相关验证，不声称未运行的测试。
5. Review：检查回归、安全、数据、边界和缺失测试。
6. Handover：更新任务、决策、问题和交接记忆。
""",
    )


def skill_pack_template() -> str:
    return """# AI Project Skill Pack

本项目已启用 AI Project Memory 内置 Skill Pack。

它不是某个 Agent 的插件，而是一组跨 Codex、Claude Code、Claude CLI 通用的项目级规则、工作流和专项能力说明。

## 默认读取顺序

`pro-start` / `pro-init` 后，Agent 默认只需要读取：

1. `.ai-memory/shared/project.md`
2. `.ai-memory/shared/handoff.md`
3. `.ai-memory/shared/current.md`
4. `.ai-memory/shared/tasks.md`
5. `.ai-memory/shared/issues.md`
6. `.ai-memory/shared/decisions.md`
7. `.ai-memory/shared/skill-pack.md`
8. `.ai-memory/shared/rules/core-behavior.md`
9. `.ai-memory/shared/rules/project-boundaries.md`
10. `project/skills/README.md`

不要默认读取全部 `skills/`、`workflows/` 和 `project/skills/`，只在任务命中时按需加载。

## 按需加载规则

- 新功能：读取 `workflows/feature-development.md` 和 `skills/planning.md`
- Bug 排查：读取 `workflows/bug-fixing.md` 和 `skills/debugging.md`
- 重构：读取 `workflows/refactoring.md` 和 `rules/coding-quality.md`
- 代码审查：读取 `workflows/code-review.md` 和 `skills/code-review.md`
- UI/界面：读取 `workflows/ui-design.md`、`rules/ui-taste.md` 和 `skills/ui-taste.md`
- 测试：读取 `skills/testing.md`
- 文档：读取 `skills/documentation.md`
- 调研：读取 `skills/research.md`
- 数据库变更：读取 `skills/database-migration.md`
- 收尾/交接：读取 `workflows/handover.md` 和 `skills/memory-sync.md`

## 优先级

当规则冲突时，按以下顺序裁决：

1. 用户本次明确要求
2. 安全与隐私规则
3. 当前项目已有代码和架构约定
4. `project/skills/` 下的项目专属规则
5. `.ai-memory/shared/decisions.md`
6. 本 Skill Pack 的核心行为规则
7. 当前任务对应 workflow
8. 专项 skill 建议

## 核心原则

- 先理解项目，再动手修改。
- 不猜测、不扩大范围、不顺手重构无关内容。
- 优先最简单、可验证、符合现有项目风格的方案。
- 完成后更新项目记忆，让下一台设备、下一个 Agent 能接上。
"""


def default_rule_files() -> dict[str, str]:
    return {
        "core-behavior.md": """# Core Behavior Rules

- 先阅读项目记忆和相关代码，再制定方案。
- 不确定时明确说明不确定点；如果会影响方向，先向用户确认。
- 不要编造已经运行过的命令、测试或检查结果。
- 不要修改任务范围之外的文件，除非完成任务确实需要。
- 优先选择简单、直接、可验证的方案。
- 保持和现有项目风格一致，不为了显得高级而引入新架构。
- 修改后尽量运行与改动相关的最小验证。
- 如果验证失败，把失败原因、已尝试方案和下一步建议写入总结。
""",
        "project-boundaries.md": """# Project Boundaries

- 文档、需求、设计说明放到 `docs/`。
- 截图、界面效果图、视觉稿放到 `screen/`。
- 项目代码放到 `src/`，除非既有项目已有明确结构且用户要求保持。
- 数据库迁移脚本放到 `sql/migrations/`，每次变更新增独立 SQL 文件。
- `.ai-memory/shared/` 是可共享项目记忆。
- `.ai-memory/private/` 是本机私有记忆，不应提交。
- `project/skills/` 是当前项目专属 skill、agent 规则和团队约定目录。
- 规则优先级：用户本次明确要求 > 安全/隐私规则 > `project/skills/` 项目专属规则 > `.ai-memory/shared/` 通用规则。
- `docs/`、`screen/`、`src/`、`sql/migrations/` 中的正式项目产物必须纳入 Git/SVN。
- 所有安装脚本、升级脚本和可执行入口都必须分别提供 Windows、macOS、Linux 版本，并兼容这三个操作系统。
- 可执行入口统一收纳到 `bin/windows/`、`bin/macos/`、`bin/linux/`，不要把命令矩阵散放在项目根目录。
- 不要把临时文件、密钥、密码、token、私钥写入共享记忆。
""",
        "karpathy-principles.md": """# Karpathy-style Principles

这组规则用于约束 Agent 的默认编码行为。

- 不确定时明确说不确定，不为了推进而编造事实。
- 先读项目记忆、现有代码和错误信息，再提出结论。
- 优先简单、直接、可验证的方案。
- 不顺手扩大范围，不把用户没要求的问题一起改掉。
- 不为了“更聪明”而引入复杂架构、复杂抽象或新依赖。
- 修改完成后说明实际运行过哪些验证，未验证的部分也要说明。
- 如果任务方向不清且会影响实现，先提出最短问题；如果可合理推进，就先做低风险探索。
""",
        "matt-pocock-engineering.md": """# Matt Pocock-style Engineering Rules

这组规则用于减少 AI 编程常见的工程失败模式。

- 抽象必须服务真实重复和真实复杂度，不为未来假设提前设计。
- 不创建只被调用一次、没有降低复杂度的 helper。
- 不用包装器套包装器掩盖简单逻辑。
- 不把类型、接口、DTO 或配置拆得过细，除非项目已有明确模式。
- 保持函数、模块和文件边界清晰，让下一个维护者容易读懂。
- 优先局部修复和小步重构，避免一次性跨太多模块。
- 保持错误处理、日志、测试和命名与现有项目一致。
""",
        "coding-quality.md": """# Coding Quality Rules

- 先沿用现有目录、命名、框架和辅助函数。
- 避免过度抽象、过度封装和为了未来假设提前设计。
- 避免一次改动过多模块；需要大改时先拆分步骤。
- 新增公共抽象前，确认它真的减少重复或降低复杂度。
- 保持错误处理、日志、配置方式与项目既有风格一致。
- 类型、接口、边界条件和失败路径要清晰。
- 不要用字符串拼接替代已有结构化解析或标准工具。
""",
        "security-rules.md": """# Security Rules

- 不在 `.ai-memory/shared/`、`docs/` 或代码中保存密码、token、API key、SSH 私钥。
- Git/SVN、数据库、云服务认证交给本机工具、环境变量或系统凭据。
- 发现疑似密钥时，停止扩散并提醒用户处理。
- 不自动删除用户数据；涉及删除、覆盖、恢复时先确认或使用系统已有备份流程。
- 数据库迁移必须可追踪、可回滚或至少可解释风险。
""",
        "ui-taste.md": """# UI Taste Rules

- 界面优先服务真实工作流，不做空洞的营销页和装饰堆砌。
- 避免默认蓝紫渐变、大量圆角卡片、玻璃拟态、发光边框和无意义图标。
- 信息层级要清楚：常用操作突出，辅助信息克制。
- 控件使用符合用户习惯的形态：按钮、图标按钮、菜单、Tab、开关、滑块等。
- 所有可点击元素必须显示 `cursor: pointer`。
- 禁用态元素必须显示 `cursor: not-allowed`。
- 文本不能溢出或遮挡；移动端和桌面端都要检查。
- 修改界面后，尽量通过截图或实际运行验证布局。
""",
    }


def default_workflow_files() -> dict[str, str]:
    return {
        "superpowers-lifecycle.md": """# Superpowers-style Development Lifecycle

适用于复杂新功能、跨模块改造、长期任务、交接不清的项目续接。

## 阶段

1. Explore：读取项目记忆、现有文档、关键代码、报错和版本控制状态。
2. Scope：明确本次只解决什么，不解决什么。
3. Plan：把工作拆成可验证的小步骤，说明风险和验证方式。
4. Implement：按项目既有风格逐步实现，每一步保持可回退。
5. Verify：运行最相关的测试、构建、静态检查或手动验证。
6. Review：检查回归、安全、数据、性能、边界条件和缺失测试。
7. Handover：更新 `.ai-memory/shared/` 中的任务、决策、问题和交接信息。

## 约束

- 小任务可以轻量执行，但不能跳过理解和验证。
- 用户已经明确要求直接实现时，不要停在计划阶段；计划应短，执行要跟上。
- 如果验证失败，记录失败原因、已尝试路径和下一步建议。
- 不把外部方法论凌驾于当前项目约定和用户本次要求之上。
""",
        "feature-development.md": """# Feature Development Workflow

1. 读取项目记忆、任务背景和相关代码。
2. 明确本次功能边界、输入输出、影响范围。
3. 给出简短实施计划；复杂任务先拆步骤。
4. 按现有项目风格实现最小可用版本。
5. 补充必要测试、文档或迁移脚本。
6. 运行相关验证。
7. 更新 `.ai-memory/shared/tasks.md`、`decisions.md` 或 `issues.md`。
""",
        "bug-fixing.md": """# Bug Fixing Workflow

1. 复述现象、影响范围和可复现条件。
2. 查日志、错误栈、最近改动和相关代码。
3. 先定位根因，再做最小修复。
4. 增加或运行能覆盖该问题的验证。
5. 在总结中说明根因、修复点和验证结果。
6. 若未完全解决，记录到 `.ai-memory/shared/issues.md`。
""",
        "refactoring.md": """# Refactoring Workflow

1. 明确重构目标：可读性、重复、性能、边界还是测试。
2. 保持外部行为不变。
3. 分小步改动，避免顺手扩大范围。
4. 优先保留现有架构，只清理真实复杂度。
5. 运行回归验证。
6. 在 `.ai-memory/shared/decisions.md` 记录重要结构性决策。
""",
        "code-review.md": """# Code Review Workflow

1. 先看需求目标和改动范围。
2. 优先找 bug、回归风险、安全问题、缺失测试。
3. 按严重程度排序，给出文件和位置。
4. 不把风格偏好伪装成问题。
5. 如果没有发现问题，明确说明剩余风险或未验证部分。
""",
        "ui-design.md": """# UI Design Workflow

1. 先理解页面目标、用户角色和关键操作。
2. 审计信息层级、布局、控件状态、响应式和可访问性。
3. 先提出设计方向，再改实现。
4. 修改后检查桌面和移动端。
5. 确认所有可点击元素有 `cursor: pointer`，禁用态有 `cursor: not-allowed`。
6. 效果图、截图和视觉稿放入 `screen/`。
""",
        "release-check.md": """# Release Check Workflow

1. 检查 Git/SVN 状态。
2. 运行关键测试或构建。
3. 检查正式产物是否纳入版本控制。
4. 检查 `.ai-memory/shared/` 是否包含本次交接所需信息。
5. 检查是否误提交 `.ai-memory/private/` 或敏感信息。
6. 使用 `pro-end` 完成归档和提交。
""",
        "handover.md": """# Handover Workflow

1. 总结本次完成内容。
2. 写清未完成事项和下一步建议。
3. 记录关键文件、关键决策、失败尝试。
4. 归档必要对话历史，但不要把无关闲聊塞进 chat history。
5. 执行 `pro-end`，让代码、文档和项目记忆同步到 Git/SVN。
""",
    }


def default_skill_files() -> dict[str, str]:
    return {
        "planning.md": """# Planning Skill

- 适用于需求不清、功能较大、跨模块改动。
- 输出短计划即可，避免冗长方案。
- 计划应包含影响范围、步骤、验证方式和风险点。
- 用户已经明确要求直接实现时，不要停在计划阶段。
""",
        "debugging.md": """# Debugging Skill

- 先收集现象、日志、环境、最近改动。
- 区分根因、诱因和表面错误。
- 每次只验证一个关键假设。
- 修复后补充最小复现或回归验证。
""",
        "testing.md": """# Testing Skill

- 优先运行与改动最相关的最小测试。
- 没有测试框架时，用构建、静态检查或手动验证替代。
- 不要声称运行了实际未运行的测试。
- 测试失败时保留失败信息和下一步建议。
""",
        "code-review.md": """# Code Review Skill

- 以风险为中心：行为错误、安全、数据损坏、兼容性、性能和缺失测试。
- 先列发现的问题，再给总结。
- 每个问题要说明影响和建议处理方式。
- 没有问题时，也说明未覆盖的验证范围。
""",
        "documentation.md": """# Documentation Skill

- 需求、设计、使用说明、升级说明放到 `docs/` 或项目根 README。
- 文档应说明使用者要做什么，不堆内部实现细节。
- 命令说明要给出最短可用路径。
- 重大行为变更要同步 README 和升级说明。
""",
        "ui-taste.md": """# UI Taste Skill

- 适用于“页面不好看”“做个界面”“优化交互”“生成效果图”等任务。
- 先判断页面目标和信息层级，再改颜色和装饰。
- 避免通用 AI 风格模板，优先做符合业务场景的界面。
- 修改后检查 hover、disabled、loading、empty、error 等状态。
""",
        "research.md": """# Research Skill

- 适用于需要查最新资料、竞品、标准、库版本或论文的任务。
- 涉及最新信息时必须联网确认。
- 优先使用官方文档、论文、仓库 README、发布说明等一手来源。
- 调研结果要说明来源、时间和不确定性。
""",
        "database-migration.md": """# Database Migration Skill

- 数据库结构或数据变更必须新增 `sql/migrations/*.sql`，不要覆盖旧 SQL。
- 文件名建议使用 `YYYYMMDD-HHMM-description.sql` 或递增编号。
- SQL 应尽量可重复检查，必要时写明前置条件和风险。
- `pro-start` 是否自动执行 SQL 由 `.ai-memory/config.json` 控制。
- 不在 SQL 文件或配置中写数据库密码。
""",
        "memory-sync.md": """# Memory Sync Skill

- `pro-end` 前总结完成内容、关键文件、未完成事项、失败尝试和下一步。
- 重要决策写入 `.ai-memory/shared/decisions.md`。
- 未解决问题写入 `.ai-memory/shared/issues.md`。
- 任务拆分或状态变化写入 `.ai-memory/shared/tasks.md`。
- 不把无关闲聊、密钥或私人信息写入共享记忆。
""",
    }


def default_skill_source_files() -> dict[str, str]:
    return {
        "index.md": """# Built-in Source Skill Index

AI Project Memory v0011 内置来源 Skill 适配层。

这些文件用于把优秀开源 Agent Skill 的成熟方法论统一成项目级规则。它们不是外部仓库的全文镜像，而是跨 Codex、Claude Code、Claude CLI 的可执行适配说明。

## 默认来源

- `superpowers.md`：复杂任务开发生命周期和阶段纪律。
- `karpathy.md`：克制、诚实、简单优先的 Agent 行为原则。
- `matt-pocock.md`：工程质量、反失败模式和可维护性约束。
- `agent-skills.md`：生产级专项能力调度，例如调试、测试、安全、性能、发布。
- `anthropic-skills.md`：Skill 文件组织、渐进加载和按需读取方式。
- `taste-skill.md`：产品审美、UI、文案和体验质量门禁。

## 加载原则

- `pro-start` 默认只读取本索引，不一次性读取所有来源文件。
- 当前任务命中某类能力时，再读取对应来源文件和本地 `rules/`、`workflows/`、`skills/`。
- 来源能力只提供方法论和质量要求，不覆盖用户本次明确要求、项目既有架构、安全规则和版本控制规则。
""",
        "superpowers.md": """# Superpowers Source Adapter

定位：把复杂 AI 编程任务变成可控的软件开发流程。

## 适用场景

- 新功能较大，影响多个模块。
- 老项目续接时上下文不完整。
- 用户只描述目标，没有清楚边界。
- 需要并行考虑需求、架构、测试、文档、发布。

## 执行方式

1. Explore：先看项目记忆、现有文档、代码、测试和仓库状态。
2. Scope：说清楚本轮范围，避免顺手扩大。
3. Plan：拆成短步骤，每步都能验证。
4. Implement：按步骤改，不做无关重构。
5. Verify：运行最小必要验证。
6. Review：站在代码审查视角找风险。
7. Handover：把完成内容、未完成事项和下一步写回 `.ai-memory/shared/`。

## 和 AI Project Memory 的关系

- Superpowers 风格负责“如何推进任务”。
- AI Project Memory 负责“把推进过程记录下来，让下一台设备能续接”。
- 复杂任务优先读取 `workflows/superpowers-lifecycle.md`。
""",
        "karpathy.md": """# Karpathy-style Source Adapter

定位：给 Agent 设置克制、诚实、简单优先的默认行为。

## 核心行为

- 不猜测：缺少关键事实时说明不确定。
- 不撒谎：没有运行的测试不能说运行过。
- 不越界：只改和任务相关的内容。
- 不炫技：优先简单实现，不为了高级而复杂。
- 不硬拗：发现方向错了要及时停下并说明。

## 适用场景

- 所有编码、调试、重构、审查任务默认适用。
- 老项目尤其适用，因为错误假设最容易破坏既有结构。

## 本地对应文件

- `rules/karpathy-principles.md`
- `rules/core-behavior.md`
""",
        "matt-pocock.md": """# Matt Pocock-style Source Adapter

定位：减少 AI 生成代码中的工程失败模式。

## 重点约束

- 反过度抽象：不要为了一个调用点创建复杂抽象。
- 反未来设计：不要为未确认的未来需求提前铺架构。
- 反类型污染：类型、接口、DTO 要清晰，不机械复制。
- 反无意义重构：没有降低复杂度的重构不是收益。
- 反大爆炸修改：优先小步、局部、可验证。

## 适用场景

- TypeScript/前端项目很适合，但原则与语言无关。
- 后端、桌面、脚本、移动端项目也适用。

## 本地对应文件

- `rules/matt-pocock-engineering.md`
- `rules/coding-quality.md`
""",
        "agent-skills.md": """# Agent Skills Source Adapter

定位：把生产级软件开发任务拆成专项能力，并按任务加载。

## 专项能力映射

- 调试：读取 `skills/debugging.md` 和 `workflows/bug-fixing.md`。
- 测试：读取 `skills/testing.md`。
- 安全：读取 `rules/security-rules.md`。
- 代码审查：读取 `skills/code-review.md` 和 `workflows/code-review.md`。
- 文档：读取 `skills/documentation.md`。
- 发布检查：读取 `workflows/release-check.md`。
- 数据库迁移：读取 `skills/database-migration.md`。
- 交接同步：读取 `skills/memory-sync.md` 和 `workflows/handover.md`。

## 使用原则

- 不把所有专项能力一次性加载进上下文。
- 先识别任务类型，再读取最小必要文件。
- 专项 skill 负责增强执行质量，不能覆盖项目边界和安全规则。
""",
        "anthropic-skills.md": """# Anthropic Skills Source Adapter

定位：采用文件夹化、可发现、渐进加载的 Skill 组织方式。

## 本系统采用的组织方式

- `skill-pack.md` 是总索引。
- `rules/` 放长期生效的规则。
- `workflows/` 放多步骤工作流。
- `skills/` 放单项能力说明。
- `skill-sources/` 放外部优秀 skill 的来源适配说明。

## 编写新 Skill 的要求

- 一个文件只解决一类任务。
- 开头写清楚适用场景。
- 给 Agent 明确步骤，而不是长篇理念。
- 避免重复已有规则。
- 能按需加载，不要求 `pro-start` 全量读取。

## 加载策略

- 默认轻量读取索引和核心规则。
- 任务命中后再读取对应 workflow / skill / source。
- 大文件和 chat history 只在必要时读取。
""",
        "taste-skill.md": """# Taste Skill Source Adapter

定位：防止 AI 输出廉价、模板化、不可用的产品和界面。

## 适用场景

- 用户说“页面太丑”“优化一下界面”“做个效果图”。
- 需要评估文案、信息层级、布局、交互状态。
- 需要生成或审查产品体验。

## 质量要求

- 先理解用户任务和信息层级，再改颜色、阴影和装饰。
- 不默认蓝紫渐变、玻璃拟态、大圆角卡片堆叠。
- 不做只有视觉热闹、没有真实工作流的界面。
- 桌面和移动端都要检查文本、按钮、布局和状态。
- 所有可点击元素必须有 `cursor: pointer`，禁用态必须有 `cursor: not-allowed`。

## 冲突处理

- 如果用户指定 Apple、品牌规范或其他设计 skill，外部风格决定方向。
- 本 Taste 适配层只做质量门禁，不抢风格。

## 本地对应文件

- `rules/ui-taste.md`
- `skills/ui-taste.md`
- `workflows/ui-design.md`
- `rules/skill-conflict-policy.md`
""",
    }


def create_if_missing(path: Path, content: str) -> None:
    if not path.exists():
        write_text(path, content)


def ensure_project_conventions(project_file: Path) -> None:
    text = read_text(project_file)
    marker = "## AI 项目目录规范"
    required_lines = [
        f"- 需求、设计、说明类文档统一放到 `{PROJECT_DOC_DIR}/`。",
        f"- 界面效果图、截图、视觉稿统一放到 `{PROJECT_SCREEN_DIR}/`。",
        f"- 项目代码统一放到 `{PROJECT_SRC_DIR}/`。",
        f"- 数据库变更 SQL 统一按迁移脚本放到 `{PROJECT_SQL_DIR}/{SQL_MIGRATIONS_DIR}/`，每次变更新增独立 SQL 文件，不要覆盖旧 SQL。",
        "- `docs/`、`screen/`、`src/`、`sql/migrations/` 中的正式项目产物必须纳入 Git/SVN 版本控制。",
        "- 对话历史归档放到 `.ai-memory/shared/chat-history/`。",
        "- 项目专属 skill、agent 规则和团队约定放到 `project/skills/`。",
        "- 规则优先级：用户本次明确要求 > 安全/隐私规则 > `project/skills/` 项目专属规则 > `.ai-memory/shared/` 通用规则。",
        "- 所有安装脚本、升级脚本和可执行入口都必须分别提供 Windows、macOS、Linux 版本，并兼容这三个操作系统。",
        "- 可执行入口统一收纳到 `bin/windows/`、`bin/macos/`、`bin/linux/`，不要把命令矩阵散放在项目根目录。",
        "- `/pro-start` 默认不读取 chat history，只有在上下文不够时才执行 `pro-reload-chat-history`。",
        "- Agent 开始工作前应先阅读本目录规范，并在后续生成文件时主动遵守，不需要用户每次重复提醒。",
    ]
    required_lines.extend([
        "- 项目内置 Skill Pack 位于 `.ai-memory/shared/skill-pack.md`。",
        "- Agent 默认读取核心规则 `.ai-memory/shared/rules/core-behavior.md` 和 `.ai-memory/shared/rules/project-boundaries.md`。",
        "- Agent 默认读取外部 Skill 冲突策略 `.ai-memory/shared/rules/skill-conflict-policy.md`，用户指定的外部 skill 或风格优先于内置 `ui-taste`。",
        "- Agent 默认读取来源 Skill 索引 `.ai-memory/shared/skill-sources/index.md`，复杂任务再按需读取具体来源适配文件。",
        "- 具体任务再按需读取 `.ai-memory/shared/workflows/` 与 `.ai-memory/shared/skills/`，不要默认一次性加载全部历史和全部技能文件。",
    ])
    if marker in text:
        changed = False
        for line in required_lines:
            if line not in text:
                text = text.rstrip() + "\n" + line + "\n"
                changed = True
        if changed:
            write_text(project_file, text)
        return
    addition = f"""

{marker}

{chr(10).join(required_lines)}
"""
    write_text(project_file, text.rstrip() + addition + "\n")


def update_project_ignore(root: Path) -> None:
    gitignore = root / ".gitignore"
    git_check = run(["git", "rev-parse", "--is-inside-work-tree"], root)
    if git_check[0] != 0:
        return
    line = f"{MEMORY_DIR}/{PRIVATE_DIR}/"
    existing = read_text(gitignore)
    if line not in existing:
        suffix = "" if existing.endswith("\n") or existing == "" else "\n"
        write_text(gitignore, existing + suffix + "\n# AI Project Memory private files\n" + line + "\n")


def project_template(root: Path, vcs: dict[str, Any]) -> str:
    return f"""# 项目说明

- 项目名称：{root.name}
- 项目路径：{root}
- 版本管理：{vcs.get("type", "none")}
- 创建时间：{iso_now()}

## 项目目标

待补充。

## 技术栈

待补充。

## 启动方式

待补充。

## 测试方式

待补充。

## 开发约束

- 保持现有项目风格。
- 不保存密钥、token、密码等敏感信息。
- Git/SVN 认证使用本机系统配置，不写入项目记忆。

## AI 项目目录规范

- 需求、设计、说明类文档统一放到 `docs/`。
- 界面效果图、截图、视觉稿统一放到 `screen/`。
- 项目代码统一放到 `src/`。
- 数据库变更 SQL 统一按迁移脚本放到 `sql/migrations/`，每次变更新增独立 SQL 文件，不要覆盖旧 SQL。
- `docs/`、`screen/`、`src/`、`sql/migrations/` 中的正式项目产物必须纳入 Git/SVN 版本控制。
- 项目专属 skill、agent 规则和团队约定放到 `project/skills/`。
- 规则优先级：用户本次明确要求 > 安全/隐私规则 > `project/skills/` 项目专属规则 > `.ai-memory/shared/` 通用规则。
- 所有安装脚本、升级脚本和可执行入口都必须分别提供 Windows、macOS、Linux 版本，并兼容这三个操作系统。
- 可执行入口统一收纳到 `bin/windows/`、`bin/macos/`、`bin/linux/`，不要把命令矩阵散放在项目根目录。
- 对话历史默认归档到 `.ai-memory/shared/chat-history/`，但 `/pro-start` 默认不读取。
- Agent 开始工作前应先阅读本目录规范，并在后续生成文件时主动遵守，不需要用户每次重复提醒。
"""


def current_template(vcs: dict[str, Any]) -> str:
    return f"""# 当前状态

- 更新时间：{iso_now()}
- 版本管理：{vcs.get("type", "none")}
- 当前任务：待补充
- 当前进度：项目记忆已初始化

## 已完成

- 初始化 AI 项目记忆目录

## 未完成

- 保存第一次真实工作现场

## 重点文件

- `.ai-memory/shared/handoff.md`

## 已知问题

- 暂无
"""


def handoff_template(root: Path, vcs: dict[str, Any], note: str) -> str:
    return f"""# AI 项目续接记录

- 项目：{root.name}
- 更新时间：{iso_now()}
- 版本管理：{vcs.get("type", "none")}
- 仓库认证：使用本机 Git/SVN 凭据，不在记忆中保存密码

## 当前任务

{note}

## 已完成

- 待补充

## 未完成

- 待补充

## 重点文件

- `.ai-memory/shared/current.md`
- `.ai-memory/shared/tasks.md`
- `.ai-memory/shared/issues.md`
- `.ai-memory/shared/decisions.md`
- `.ai-memory/shared/chat-history/`

## 已知问题

- 暂无

## 失败尝试

- 暂无

## 下一步建议

1. 阅读本文件恢复上下文。
2. 检查当前 Git/SVN 状态。
3. 根据当前任务继续开发。
4. 如上下文仍然不够，再执行 `pro-reload-chat-history` 读取历史对话归档。

## 给 AI Agent 的续接提示

你正在接手这个项目。请先阅读 `.ai-memory/shared/handoff.md`、`.ai-memory/shared/current.md`、`.ai-memory/shared/tasks.md`、`.ai-memory/shared/issues.md` 和 `.ai-memory/shared/decisions.md`，然后基于其中的上下文继续工作。不要自动提交代码，除非用户明确执行 `/pro-end` 或要求提交。
"""


def collect_status(root: Path, vcs: dict[str, Any]) -> dict[str, Any]:
    if vcs["type"] == "git":
        status = run(["git", "status", "--short"], root)[1]
        full_status = run(["git", "status", "--branch", "--short"], root)[1]
        changed = [line for line in status.splitlines() if line.strip()]
        diff_stat = run(["git", "diff", "--stat"], root)[1]
        staged_stat = run(["git", "diff", "--cached", "--stat"], root)[1]
        log = run(["git", "log", "-5", "--oneline"], root)[1]
        return {
            "status": full_status,
            "changedFiles": changed,
            "diffStat": diff_stat,
            "stagedStat": staged_stat,
            "recentLog": log,
        }
    if vcs["type"] == "svn":
        status = run(["svn", "status"], root)[1]
        changed = [line for line in status.splitlines() if line.strip()]
        info = run(["svn", "info"], root)[1]
        return {
            "status": status,
            "changedFiles": changed,
            "diffStat": "",
            "stagedStat": "",
            "recentLog": info,
        }
    return {"status": "未检测到 Git/SVN。", "changedFiles": [], "diffStat": "", "stagedStat": "", "recentLog": ""}


def has_conflict(status: str, vcs_type: str) -> bool:
    if vcs_type == "git":
        return any(line.startswith(("UU", "AA", "DD", "AU", "UA", "DU", "UD")) for line in status.splitlines())
    if vcs_type == "svn":
        return any("C" in line[:7] for line in status.splitlines())
    return False


def conflict_targets(status: str, vcs_type: str) -> list[str]:
    targets: list[str] = []
    for line in status.splitlines():
        if vcs_type == "git":
            if line.startswith(("UU", "AA", "DD", "AU", "UA", "DU", "UD")):
                targets.append(line[3:].strip())
        elif vcs_type == "svn" and "C" in line[:7]:
            targets.append(line[7:].strip())
    return [target for target in targets if target]


def is_generated_memory_file(target: str) -> bool:
    normalized = target.replace("\\", "/").strip("/")
    return normalized in GENERATED_MEMORY_FILES


def resolve_generated_memory_conflicts(root: Path, vcs: dict[str, Any], status: str) -> list[str]:
    if vcs["type"] != "svn":
        return []
    resolved: list[str] = []
    for target in conflict_targets(status, vcs["type"]):
        if not is_generated_memory_file(target):
            continue
        code, _, _ = run(["svn", "resolve", "--accept", "working", target], root)
        if code == 0:
            resolved.append(target)
    return resolved


def ensure_project_integrations(root: Path) -> None:
    install_claude_commands(root)
    install_codex_instructions(root)


def start_project(root: Path, no_sync: bool = False, no_install: bool = False) -> None:
    paths = ensure_memory(root)
    if not paths["config"].exists():
        init_project(root)
    else:
        ensure_workspace_dirs(root)
        ensure_skill_pack(root)
        ensure_project_conventions(paths["project"])
    if not no_install:
        ensure_project_integrations(root)
    vcs = detect_vcs(root)
    sync_result = sync_from_remote(root, vcs, no_sync)
    sql_result = apply_sql_migrations_on_start(root)
    status = collect_status(root, vcs)
    if has_conflict(status["status"], vcs["type"]):
        print("检测到冲突，请先解决冲突后再继续。")
        print(status["status"])
        sys.exit(2)
    update_state(root, "start", sync_result, status["changedFiles"])
    print("# /pro-start 完成")
    print()
    print(sync_result)
    if sql_result:
        print()
        print(sql_result)
    print()
    print(read_text(paths["handoff"]).strip() or "尚无续接记录。")


def sql_migrations_dir(root: Path) -> Path:
    return root / PROJECT_SQL_DIR / SQL_MIGRATIONS_DIR


def sql_migration_files(root: Path) -> list[Path]:
    folder = sql_migrations_dir(root)
    if not folder.exists():
        return []
    return sorted([p for p in folder.glob("*.sql") if p.is_file()], key=lambda p: p.name.lower())


def load_sql_applied(paths: dict[str, Path]) -> dict[str, Any]:
    data = load_json(paths["sql_applied"])
    data.setdefault("applied", [])
    return data


def save_sql_applied(paths: dict[str, Path], data: dict[str, Any]) -> None:
    data["updatedAt"] = iso_now()
    write_json(paths["sql_applied"], data)


def apply_sql_migrations_on_start(root: Path) -> str:
    paths = ensure_memory(root)
    config = load_json(paths["config"])
    db = config.get("database", {}) if isinstance(config.get("database", {}), dict) else {}
    migrations = sql_migration_files(root)
    if not migrations:
        return "SQL migrations: none."

    if not db.get("enabled", False):
        return f"SQL migrations: {len(migrations)} file(s) found, database.enabled=false, skipped."
    if not db.get("autoApplyOnStart", False):
        return f"SQL migrations: {len(migrations)} file(s) found, autoApplyOnStart=false, skipped."

    command = str(db.get("applyCommand", "")).strip()
    if not command:
        return "SQL migrations: applyCommand is empty, skipped."

    applied = load_sql_applied(paths)
    applied_names = {item.get("file") for item in applied.get("applied", []) if isinstance(item, dict)}
    pending = [p for p in migrations if p.name not in applied_names]
    if not pending:
        return "SQL migrations: all applied."

    results: list[str] = []
    for path in pending:
        code, out, err = run_sql_apply_command(command, path, root)
        if code != 0:
            results.append(f"FAILED {path.name}: {err or out}")
            results.append("SQL migration failed. Fix the database issue, then run pro-start again.")
            return "\n".join(results)
        applied.setdefault("applied", []).append({
            "file": path.name,
            "path": str(path.relative_to(root)),
            "appliedAt": iso_now(),
        })
        save_sql_applied(paths, applied)
        results.append(f"APPLIED {path.name}")
    return "SQL migrations:\n" + "\n".join(results)


def run_sql_apply_command(command: str, sql_file: Path, cwd: Path) -> tuple[int, str, str]:
    placeholder = "{file}"
    if placeholder in command:
        cmdline = command.replace(placeholder, str(sql_file))
    else:
        cmdline = command + " " + str(sql_file)
    return run([powershell_executable(), "-NoProfile", "-Command", cmdline], cwd)


def sync_from_remote(root: Path, vcs: dict[str, Any], no_sync: bool) -> str:
    if no_sync:
        return "已跳过远程同步。"
    if vcs["type"] == "git":
        if not vcs.get("remote"):
            return "Git 项目未配置 origin，已跳过 pull。"
        code, out, err = run(["git", "pull", "--ff-only"], root)
        if code != 0:
            return f"Git pull 未完成：{err or out}"
        return "Git pull 已完成。" if not out else f"Git pull 已完成：\n{out}"
    if vcs["type"] == "svn":
        code, out, err = run(["svn", "update"], root)
        if code != 0:
            return f"SVN update 未完成：{err or out}"
        return "SVN update 已完成。" if not out else f"SVN update 已完成：\n{out}"
    return "未检测到 Git/SVN，已跳过远程同步。"


def end_project(
    root: Path,
    note: str,
    chat_text: str = "",
    no_commit: bool = False,
    message: str = "",
    action: str = "end",
    command_label: str = "/pro-end",
    no_commit_reason: str = "已跳过提交前远程同步（--no-commit）。",
) -> None:
    paths = ensure_memory(root)
    ensure_workspace_dirs(root)
    if not paths["config"].exists():
        init_project(root)
    vcs = detect_vcs(root)
    sync_result = no_commit_reason
    if not no_commit:
        sync_result = sync_from_remote(root, vcs, no_sync=False)
        if sync_result.startswith(("Git pull 未完成", "SVN update 未完成")):
            print(f"提交前远程同步失败，已停止 {command_label}。请先处理同步问题后重试。")
            print(sync_result)
            sys.exit(2)
        vcs = detect_vcs(root)
    status_before = collect_status(root, vcs)
    resolved_memory_conflicts = []
    if not no_commit:
        resolved_memory_conflicts = resolve_generated_memory_conflicts(root, vcs, status_before["status"])
    if resolved_memory_conflicts:
        status_before = collect_status(root, vcs)
    if has_conflict(status_before["status"], vcs["type"]):
        print(f"提交前远程同步后检测到冲突，已停止 {command_label}。请先解决冲突后重试。")
        if resolved_memory_conflicts:
            print("已自动解决 AI Memory 生成文件冲突：")
            for target in resolved_memory_conflicts:
                print(f"- {target}")
        print(sync_result)
        print(status_before["status"])
        sys.exit(2)
    secret_warnings = scan_memory_for_secrets(root)
    if secret_warnings:
        print("检测到疑似敏感信息，已停止提交。请检查：")
        for warning in secret_warnings:
            print(f"- {warning}")
        sys.exit(3)

    note = note.strip() or "未提供 Agent 摘要。系统已自动记录仓库状态，请在下次继续时补充任务细节。"
    snapshot_path = paths["snapshots"] / f"{stamp()}.md"
    chat_path = archive_chat_history(paths, chat_text)
    snapshot = build_snapshot(root, vcs, status_before, note)
    write_text(snapshot_path, snapshot)
    write_text(paths["current"], build_current(root, vcs, status_before, note, snapshot_path))
    write_text(paths["handoff"], build_handoff(root, vcs, status_before, note, snapshot_path))
    update_state(root, action, note, status_before["changedFiles"], snapshot_path)

    commit_result = "已跳过提交。"
    if not no_commit:
        commit_msg = message.strip() or f"保存项目记忆 {stamp()}"
        commit_result = commit_to_vcs(root, vcs, commit_msg)

    print(f"# {command_label} 完成")
    print()
    print(sync_result)
    print()
    print(f"记忆快照：{snapshot_path}")
    if chat_path:
        print(f"对话历史：{chat_path}")
    print()
    print(commit_result)


def summary_project(root: Path, note: str, chat_text: str = "") -> None:
    end_project(
        root,
        note=note,
        chat_text=chat_text,
        no_commit=True,
        action="summary",
        command_label="/summary",
        no_commit_reason="summary 只更新项目记忆、快照和对话历史，已跳过远程同步和提交。",
    )


def archive_chat_history(paths: dict[str, Path], chat_text: str) -> Path | None:
    text = chat_text.strip()
    if not text:
        return None
    path = paths["chat_history"] / f"{stamp()}.md"
    write_text(path, f"""# 对话历史归档

- 时间：{iso_now()}

## 内容

{text}
""")
    return path


def build_snapshot(root: Path, vcs: dict[str, Any], status: dict[str, Any], note: str) -> str:
    return f"""# 工作现场快照

- 项目：{root.name}
- 时间：{iso_now()}
- 版本管理：{vcs.get("type")}
- 分支：{vcs.get("branch", "")}
- 保存前 Commit：{vcs.get("commit", "")}
- SVN URL：{vcs.get("url", "")}
- SVN Revision：{vcs.get("revision", "")}

## Agent 摘要

{note}

## 本次保存时的修改文件

{lines_or_empty(status["changedFiles"])}

## Diff 统计

```text
{status.get("diffStat") or status.get("stagedStat") or "无 diff 统计。"}
```

## 仓库状态

```text
{status.get("status") or "无状态输出。"}
```

## 最近记录

```text
{status.get("recentLog") or "无最近记录。"}
```
"""


def build_current(root: Path, vcs: dict[str, Any], status: dict[str, Any], note: str, snapshot_path: Path) -> str:
    return f"""# 当前状态

- 项目：{root.name}
- 更新时间：{iso_now()}
- 版本管理：{vcs.get("type")}
- 分支：{vcs.get("branch", "")}
- 保存前 Commit：{vcs.get("commit", "")}
- SVN Revision：{vcs.get("revision", "")}
- 最新快照：`{snapshot_path.relative_to(root)}`

## 当前任务 / Agent 摘要

{note}

## 本次保存时的修改文件

{lines_or_empty(status["changedFiles"])}

## 下一步

1. 在新设备或新会话中执行 `/pro-start`。
2. 让 Agent 先阅读 `.ai-memory/shared/handoff.md`。
3. 根据本文件的任务摘要继续推进。
"""


def build_handoff(root: Path, vcs: dict[str, Any], status: dict[str, Any], note: str, snapshot_path: Path) -> str:
    return f"""# AI 项目续接记录

- 项目：{root.name}
- 更新时间：{iso_now()}
- 版本管理：{vcs.get("type")}
- 分支：{vcs.get("branch", "")}
- 保存前 Commit：{vcs.get("commit", "")}
- SVN URL：{vcs.get("url", "")}
- SVN Revision：{vcs.get("revision", "")}
- 最新快照：`{snapshot_path.relative_to(root)}`
- 仓库认证：使用本机 Git/SVN 凭据，不在记忆中保存密码

## 当前任务

{note}

## 已完成

- 见 Agent 摘要和最新快照。

## 未完成

- 由接手的 Agent 基于当前任务继续判断。

## 重点文件（本次保存时）

{lines_or_empty(status["changedFiles"])}

## 已知问题

- 如果 `/pro-start` 提示 Git/SVN 冲突，请先解决冲突。

## 失败尝试

- 如有失败尝试，请追加到 `.ai-memory/shared/issues.md`。

## 下一步建议

1. 执行 `/pro-start` 自动同步代码和记忆。
2. 阅读本文件、`current.md`、`tasks.md`、`issues.md`、`decisions.md`。
3. 根据“当前任务”继续开发。

## 给 AI Agent 的续接提示

你正在接手这个项目。请先阅读 `.ai-memory/shared/handoff.md`、`.ai-memory/shared/current.md`、`.ai-memory/shared/tasks.md`、`.ai-memory/shared/issues.md` 和 `.ai-memory/shared/decisions.md`，然后继续当前任务。不要自动提交代码，除非用户明确执行 `/pro-end` 或要求提交。
"""


def lines_or_empty(lines: list[str]) -> str:
    if not lines:
        return "- 暂无"
    return "\n".join(f"- `{line}`" for line in lines)


def update_state(root: Path, action: str, summary: str, changed_files: list[str], snapshot: Path | None = None) -> None:
    paths = ensure_memory(root)
    vcs = detect_vcs(root)
    state = {
        "version": APP_VERSION,
        "projectName": root.name,
        "updatedAt": iso_now(),
        "lastAction": action,
        "summary": summary,
        "vcs": vcs,
        "changedFiles": changed_files,
        "snapshot": str(snapshot.relative_to(root)) if snapshot else "",
    }
    write_json(paths["state"], state)


def scan_memory_for_secrets(root: Path) -> list[str]:
    warnings: list[str] = []
    base = root / MEMORY_DIR / SHARED_DIR
    if not base.exists():
        return warnings
    for path in base.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".md", ".json", ".txt"}:
            continue
        text = read_text(path)
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                warnings.append(str(path.relative_to(root)))
                break
    return warnings


def commit_to_vcs(root: Path, vcs: dict[str, Any], message: str) -> str:
    if vcs["type"] == "git":
        run(["git", "add", "-A"], root)
        code, out, err = run(["git", "diff", "--cached", "--quiet"], root)
        if code == 0:
            return "Git 没有需要提交的变更。"
        code, out, err = run(["git", "commit", "-m", message], root)
        if code != 0:
            return f"Git commit 失败：{err or out}"
        if vcs.get("remote"):
            push_code, push_out, push_err = run(["git", "push"], root)
            if push_code != 0:
                return f"Git commit 已完成，但 push 失败：{push_err or push_out}"
            return f"Git commit 和 push 已完成。\n{out}\n{push_out}".strip()
        return f"Git commit 已完成，未配置 origin，已跳过 push。\n{out}"
    if vcs["type"] == "svn":
        add_svn_unknowns(root)
        code, out, err = run(["svn", "commit", "-m", message], root)
        if code != 0:
            status = run(["svn", "status"], root)[1]
            if not status.strip():
                return "SVN 没有需要提交的变更。"
            return f"SVN commit 失败：{err or out}"
        return f"SVN commit 已完成。\n{out}".strip()
    return "未检测到 Git/SVN，已更新本地记忆但未提交。"


def add_svn_unknowns(root: Path) -> None:
    status = run(["svn", "status"], root)[1]
    for line in status.splitlines():
        if line.startswith("?"):
            target = line[1:].strip()
            if not target or should_skip_vcs_add(target):
                continue
            normalized = target.replace("\\", "/").strip("/")
            if normalized == MEMORY_DIR:
                add_ai_memory_to_svn(root)
            else:
                run(["svn", "add", target], root)


def should_skip_vcs_add(target: str) -> bool:
    normalized = target.replace("\\", "/").strip("/")
    if normalized in {
        ".ai-memory-end-note.tmp.md",
        ".ai-memory-end-chat.tmp.md",
        ".ai-memory-summary-note.tmp.md",
        ".ai-memory-summary-chat.tmp.md",
    }:
        return True
    return normalized == f"{MEMORY_DIR}/{PRIVATE_DIR}" or normalized.startswith(f"{MEMORY_DIR}/{PRIVATE_DIR}/")


def add_ai_memory_to_svn(root: Path) -> None:
    base = root / MEMORY_DIR
    if not base.exists():
        return
    run(["svn", "add", "--depth", "empty", str(base)], root)
    for child in [base / ".ai-memoryignore", base / "config.json", base / "system-version.json"]:
        if child.exists():
            run(["svn", "add", str(child)], root)
    shared = base / SHARED_DIR
    if shared.exists():
        run(["svn", "add", str(shared)], root)


def status_project(root: Path) -> None:
    paths = ensure_memory(root)
    vcs = detect_vcs(root)
    status = collect_status(root, vcs)
    state = load_json(paths["state"])
    print("# AI Project Memory Status")
    print()
    print(f"- 项目：{root.name}")
    print(f"- 路径：{root}")
    print(f"- 版本管理：{vcs.get('type')}")
    print(f"- 分支：{vcs.get('branch', '')}")
    print(f"- Commit：{vcs.get('commit', '')}")
    print(f"- SVN Revision：{vcs.get('revision', '')}")
    print(f"- 最近动作：{state.get('lastAction', '无')}")
    print(f"- 最近更新：{state.get('updatedAt', '无')}")
    print()
    print("## 仓库状态")
    print("```text")
    print(status["status"] or "无变更。")
    print("```")


def print_version(root: Path) -> None:
    manifest = load_manifest()
    vcs = detect_vcs(root)
    print("# AI Project Memory Version")
    print()
    print(f"- Tool: {manifest.get('name', 'AI Project Memory System')}")
    print(f"- Tool version: {manifest.get('toolVersion', APP_VERSION)}")
    print(f"- Latest update version: {manifest.get('latestUpdateVersion', 0)}")
    print(f"- Latest update: {manifest.get('latestUpdate', '')}")
    print(f"- Project: {root.name}")
    print(f"- Project update version: {read_project_system_version(root)}")
    print(f"- VCS: {vcs.get('type', 'none')}")
    if vcs.get("type") == "git":
        print(f"- Git branch: {vcs.get('branch', '')}")
        print(f"- Git commit: {vcs.get('commit', '')}")
    if vcs.get("type") == "svn":
        print(f"- SVN revision: {vcs.get('revision', '')}")


def doctor_project(root: Path) -> int:
    manifest = load_manifest()
    paths = memory_paths(root)
    current_path = os.environ.get("PATH", "")
    command_path = str(platform_bin_dir(tool_root()))
    user_path = ""
    if os.name == "nt":
        code, out, _ = run([
            powershell_executable(),
            "-NoProfile",
            "-Command",
            "[Environment]::GetEnvironmentVariable('Path','User')",
        ], root)
        if code == 0:
            user_path = out
    checks: list[tuple[str, bool, str]] = []

    checks.append(("Tool manifest", bool(manifest), str(tool_root() / "manifest.json")))
    checks.append(("Tool command directory in PATH", command_path.lower() in (current_path + os.pathsep + user_path).lower(), command_path))

    py_code, py_out, py_err = run(["python", "--version"], root)
    checks.append(("Python available", py_code == 0, py_out or py_err))

    git_code, git_out, git_err = run(["git", "--version"], root)
    checks.append(("Git available", git_code == 0, git_out or git_err or "optional"))

    svn_code, svn_out, svn_err = run(["svn", "--version", "--quiet"], root)
    checks.append(("SVN available", svn_code == 0, svn_out or svn_err or "optional"))

    checks.append(("Memory directory", paths["base"].exists(), str(paths["base"])))
    checks.append(("Project memory", paths["project"].exists(), str(paths["project"])))
    checks.append(("Handoff memory", paths["handoff"].exists(), str(paths["handoff"])))
    checks.append(("Chat history directory", paths["chat_history"].exists(), str(paths["chat_history"])))
    checks.append(("docs directory", (root / PROJECT_DOC_DIR).exists(), str(root / PROJECT_DOC_DIR)))
    checks.append(("screen directory", (root / PROJECT_SCREEN_DIR).exists(), str(root / PROJECT_SCREEN_DIR)))
    checks.append(("src directory", (root / PROJECT_SRC_DIR).exists(), str(root / PROJECT_SRC_DIR)))
    checks.append(("sql migrations directory", sql_migrations_dir(root).exists(), str(sql_migrations_dir(root))))
    checks.append(("Project skills directory", (root / PROJECT_LOCAL_DIR / PROJECT_LOCAL_SKILLS_DIR).exists(), str(root / PROJECT_LOCAL_DIR / PROJECT_LOCAL_SKILLS_DIR)))
    checks.append(("Skill pack index", paths["skill_pack"].exists(), str(paths["skill_pack"])))
    checks.append(("Skill rules directory", paths["rules"].exists(), str(paths["rules"])))
    checks.append(("Skill workflows directory", paths["workflows"].exists(), str(paths["workflows"])))
    checks.append(("Skill library directory", paths["skills"].exists(), str(paths["skills"])))
    checks.append(("Skill sources directory", paths["skill_sources"].exists(), str(paths["skill_sources"])))
    checks.append(("Core behavior rule", (paths["rules"] / "core-behavior.md").exists(), str(paths["rules"] / "core-behavior.md")))
    checks.append(("Skill conflict policy", (paths["rules"] / "skill-conflict-policy.md").exists(), str(paths["rules"] / "skill-conflict-policy.md")))
    checks.append(("Source skill index", (paths["skill_sources"] / "index.md").exists(), str(paths["skill_sources"] / "index.md")))
    checks.append(("Superpowers source adapter", (paths["skill_sources"] / "superpowers.md").exists(), str(paths["skill_sources"] / "superpowers.md")))
    checks.append(("Codex AGENTS.md", (root / "AGENTS.md").exists(), str(root / "AGENTS.md")))
    checks.append(("Claude pro-start", (root / ".claude" / "commands" / "pro-start.md").exists(), str(root / ".claude" / "commands" / "pro-start.md")))
    checks.append(("Claude pro-init", (root / ".claude" / "commands" / "pro-init.md").exists(), str(root / ".claude" / "commands" / "pro-init.md")))
    checks.append(("Claude summary", (root / ".claude" / "commands" / "summary.md").exists(), str(root / ".claude" / "commands" / "summary.md")))
    checks.append(("Claude pro-env-update", (root / ".claude" / "commands" / "pro-env-update.md").exists(), str(root / ".claude" / "commands" / "pro-env-update.md")))
    checks.append(("Claude global pro-init", (Path.home() / ".claude" / "commands" / "pro-init.md").exists(), str(Path.home() / ".claude" / "commands" / "pro-init.md")))
    checks.append(("Claude global pro-env-update", (Path.home() / ".claude" / "commands" / "pro-env-update.md").exists(), str(Path.home() / ".claude" / "commands" / "pro-env-update.md")))
    checks.append(("Claude global pro-follow-rules", (Path.home() / ".claude" / "commands" / "pro-follow-rules.md").exists(), str(Path.home() / ".claude" / "commands" / "pro-follow-rules.md")))
    checks.append(("Claude global summary", (Path.home() / ".claude" / "commands" / "summary.md").exists(), str(Path.home() / ".claude" / "commands" / "summary.md")))

    vcs = detect_vcs(root)
    checks.append(("VCS detected", vcs.get("type") in {"git", "svn"}, vcs.get("type", "none")))
    if vcs.get("type") == "git":
        pull_code, _, pull_err = run(["git", "status", "--short"], root)
        checks.append(("Git status readable", pull_code == 0, pull_err or "ok"))
    elif vcs.get("type") == "svn":
        status_code, _, status_err = run(["svn", "status"], root)
        checks.append(("SVN status readable", status_code == 0, status_err or "ok"))

    latest = int(manifest.get("latestUpdateVersion", 0) or 0)
    project_version = read_project_system_version(root)
    checks.append(("Project update version current", project_version >= latest, f"project={project_version}, latest={latest}"))

    print("# AI Project Memory Doctor")
    print()
    failures = 0
    warnings = 0
    for name, ok, detail in checks:
        optional = name in {"Tool command directory in PATH", "Git available", "SVN available", "VCS detected", "Project update version current", "Claude global pro-init", "Claude global pro-env-update", "Claude global pro-follow-rules"}
        if ok:
            label = "OK"
        elif optional:
            label = "WARN"
            warnings += 1
        else:
            label = "FAIL"
            failures += 1
        print(f"[{label}] {name}: {detail}")

    print()
    print(f"Summary: {failures} failure(s), {warnings} warning(s)")
    if failures:
        print("Run pro-init or upgrade\\base-update.windows.cmd -ProjectRoot <project> to repair common setup issues.")
    return 1 if failures else 0


def reload_chat_history(root: Path, limit: int = 3) -> None:
    paths = ensure_memory(root)
    files = sorted(paths["chat_history"].glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        print("暂无对话历史归档。")
        return
    selected = files[: max(1, limit)]
    print("# 对话历史归档")
    print()
    print("默认 `/pro-start` 不读取这些内容。只有在上下文不够时才按需读取。")
    print()
    for path in selected:
        print(f"## {path.name}")
        print()
        print(read_text(path).strip())
        print()


def env_update_project(root: Path) -> None:
    base_update = tool_root() / "his-updates" / "base-update.ps1"
    if not base_update.exists():
        print(f"未找到升级调度脚本：{base_update}")
        sys.exit(6)

    code, out, err = run([
        powershell_executable(),
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(base_update),
        "-ToolRoot",
        str(tool_root()),
        "-ProjectRoot",
        str(root),
    ], root)
    if out:
        safe_print(out)
    if err:
        safe_print(err)
    if code != 0:
        print("当前项目环境升级失败，请检查上方输出。")
        sys.exit(code)

    print()
    print("# pro-env-update 完成")
    print()
    print(f"当前项目：{root}")
    print("项目级 AI Project Memory 配置、Claude/Codex 指令和 Skill Pack 已按当前工具版本升级。")


def install_claude_commands(root: Path) -> None:
    tool_root = Path(__file__).resolve().parent
    source = tool_root / "templates" / "claude" / "commands"
    target = root / ".claude" / "commands"
    target.mkdir(parents=True, exist_ok=True)
    for name in ["pro-init.md", "pro-start.md", "pro-status.md", "pro-end.md", "summary.md", "pro-env-update.md", "pro-follow-rules.md", "pro-recover-backup.md"]:
        src = source / name
        dst = target / name
        if not src.exists():
            raise RuntimeError(f"模板不存在：{src}")
        shutil.copyfile(src, dst)
    print(f"已安装 Claude Code 命令：{target}")
    print("现在可以在 Claude Code 中输入 /pro-init、/pro-start、/pro-status、/pro-end、/summary、/pro-env-update、/pro-follow-rules 或 /pro-recover-backup。")

def install_claude_global_commands() -> None:
    source = tool_root() / "templates" / "claude" / "commands"
    target = Path.home() / ".claude" / "commands"
    target.mkdir(parents=True, exist_ok=True)
    for name in ["pro-init.md", "pro-start.md", "pro-status.md", "pro-end.md", "summary.md", "pro-env-update.md", "pro-follow-rules.md", "pro-recover-backup.md"]:
        src = source / name
        dst = target / name
        if not src.exists():
            raise RuntimeError(f"Claude command template not found: {src}")
        shutil.copyfile(src, dst)
    print(f"Installed Claude Code global commands: {target}")
    print("Try /pro-init or /pro-follow-rules even before a project is initialized.")


def install_codex_instructions(root: Path) -> None:
    tool_root = Path(__file__).resolve().parent
    source = tool_root / "templates" / "codex" / "AGENTS.md"
    target = root / "AGENTS.md"
    if not source.exists():
        raise RuntimeError(f"模板不存在：{source}")
    section = read_text(source)
    start = "<!-- AI_PROJECT_MEMORY_PROJECT_START -->"
    end = "<!-- AI_PROJECT_MEMORY_PROJECT_END -->"
    if start not in section:
        section = f"{start}\n{section.rstrip()}\n{end}\n"
    existing = read_text(target)
    if start in existing and end in existing:
        pattern = re.compile(re.escape(start) + r".*?" + re.escape(end) + r"\n?", re.S)
        write_text(target, pattern.sub(lambda _match: section, existing))
    elif not existing.strip():
        write_text(target, section)
    elif start not in existing or end not in existing:
        write_text(target, existing.rstrip() + "\n\n" + section)
    else:
        print("AGENTS.md 中已包含 AI Project Memory 指令，未重复写入。")
        print("现在可以在 Codex 中输入 /pro-start 或 /pro-end。")
        return
    print(f"已安装 Codex 项目指令：{target}")
    print("现在可以在 Codex 中输入 /pro-start、/pro-end 或 /summary。")


def codex_global_instructions() -> str:
    root = tool_root()
    commands = platform_command_paths(root)
    lines = [
        "# AI Project Memory Global",
        "",
        "Codex 全局说明：",
        "",
        "- 当用户在任意项目输入 `/pro-start`、`pro-start`、`/pro-init` 或 `pro-init` 时，按 AI Project Memory 的项目续接流程执行。",
        "- 当用户输入 `/pro-status`、`pro-status`、`/pro-end`、`pro-end`、`/summary`、`summary`、`/pro-env-update`、`pro-env-update`、`/pro-reload-chat-history`、`pro-reload-chat-history`、`/pro-follow-rules`、`pro-follow-rules`、`/pro-recover-backup` 或 `pro-recover-backup` 时，也按对应流程执行。",
        "- 当前工作目录就是当前项目；如果当前项目尚未初始化，`pro-start` / `pro-init` 会自动初始化。",
        "- 优先运行命令名本身；如果当前 Codex 环境提示命令不可识别，使用下方绝对路径命令。",
        "- `/pro-start` 默认只读 handoff/current/tasks/issues/decisions，不读 chat history。",
        "- 后续生成文件时主动遵守目录规范：文档放 `docs/`，效果图/截图/视觉稿放 `screen/`，代码放 `src/`，数据库迁移 SQL 放 `sql/migrations/`。",
        "",
        "命令回退路径：",
        "",
    ]
    for name, path in commands.items():
        lines.append(f"- `{name}` -> `{path}`")
    lines.extend([
        "",
        "执行规则：",
        "",
        "- `pro-start` / `pro-init`：运行对应命令，读取 `.ai-memory/shared/project.md`、`handoff.md`、`current.md`、`tasks.md`、`issues.md`、`decisions.md`，然后用简短中文说明同步状态、上次进度和下一步建议，并等待用户确认后再修改代码。",
        "- `pro-status`：运行对应命令并简短中文说明项目路径、Git/SVN 状态、最近一次记忆动作和未提交变更；不要修改文件。",
        "- `pro-end`：先生成本次中文摘要和关键对话临时文件，再运行对应命令；命令内部会先执行 Git pull / SVN update，同步成功后才写入记忆汇总并提交 Git/SVN。",
        "- `summary`：只生成本次中文摘要和关键对话临时文件，再运行对应命令更新项目记忆、快照和对话历史；不提交 Git/SVN。",
        "- `pro-env-update`：运行对应命令升级当前项目的 AI Project Memory 项目环境，完成后汇报项目版本和是否成功；不要修改业务代码。",
        "- `pro-follow-rules`：运行对应命令，读取 `.ai-memory/shared/follow-rules-report.md` 后汇报结果；不要自动移动既有文件。",
        "- `pro-recover-backup`：运行对应命令，汇报使用的备份、恢复前安全备份位置，并建议运行 `pro-start` 检查状态。",
    ])
    return "\n".join(lines) + "\n"


def codex_global_instructions_v2() -> str:
    root = tool_root()
    commands = platform_command_paths(root)
    lines = [
        "# AI Project Memory Global",
        "",
        "Codex 全局说明：",
        "",
        "- 当用户在任意项目输入 `/pro-start`、`pro-start`、`/pro-init` 或 `pro-init` 时，按 AI Project Memory 的项目续接流程执行。",
        "- 当用户输入 `/pro-status`、`pro-status`、`/pro-end`、`pro-end`、`/summary`、`summary`、`/pro-env-update`、`pro-env-update`、`/pro-reload-chat-history`、`pro-reload-chat-history`、`/pro-follow-rules`、`pro-follow-rules`、`/pro-recover-backup` 或 `pro-recover-backup` 时，也按对应流程执行。",
        "- 当前工作目录就是当前项目；如果当前项目尚未初始化，`pro-start` / `pro-init` 会自动初始化。",
        "- 优先运行命令名本身；如果当前 Codex 环境提示命令不可识别，使用下方绝对路径命令。",
        "- `/pro-start` 默认只读 project/handoff/current/tasks/issues/decisions/skill-pack/core rules/skill-conflict-policy/skill-sources index，不读 chat history，也不一次性读取全部 skills。",
        "- 后续生成文件时主动遵守目录规范：文档放 `docs/`，效果图/截图/视觉稿放 `screen/`，代码放 `src/`，数据库迁移 SQL 放 `sql/migrations/`。",
        "- 后续生成或修改安装脚本、升级脚本和可执行入口时，必须分别提供 Windows、macOS、Linux 版本，并兼容这三个操作系统。",
        "- 项目专属 skill、agent 规则和团队约定位于 `project/skills/`；其优先级高于 `.ai-memory/shared/` 下的通用规则。",
        "- 项目初始化后会生成 `.ai-memory/shared/skill-pack.md`、`.ai-memory/shared/rules/`、`.ai-memory/shared/workflows/`、`.ai-memory/shared/skills/`、`.ai-memory/shared/skill-sources/`；具体任务按 skill-pack 索引按需加载。",
        "- 内置来源 Skill Pack 包含 Superpowers、Karpathy-style principles、Matt Pocock-style engineering、Agent Skills、Anthropic Skills 和 Taste Skill 的统一适配说明。",
        "",
        "命令回退路径：",
        "",
    ]
    for name, path in commands.items():
        lines.append(f"- `{name}` -> `{path}`")
    lines.extend([
        "",
        "执行规则：",
        "",
        "- `pro-start` / `pro-init`：运行对应命令，读取 `.ai-memory/shared/project.md`、`handoff.md`、`current.md`、`tasks.md`、`issues.md`、`decisions.md`、`skill-pack.md`、`rules/core-behavior.md`、`rules/project-boundaries.md`、`rules/skill-conflict-policy.md`、`skill-sources/index.md`，然后用简短中文说明同步状态、上次进度和下一步建议，并等待用户确认后再修改代码。",
        "- `pro-status`：运行对应命令并简短中文说明项目路径、Git/SVN 状态、最近一次记忆动作和未提交变更；不要修改文件。",
        "- `pro-end`：先生成本次中文摘要和关键对话临时文件，再运行对应命令；命令内部会先执行 Git pull / SVN update，同步成功后才写入记忆汇总并提交 Git/SVN。",
        "- `summary`：先生成本次中文摘要和关键对话临时文件，再运行对应命令更新项目记忆、快照和对话历史；不提交 Git/SVN。",
        "- `pro-env-update`：运行对应命令升级当前项目的 AI Project Memory 项目环境，完成后汇报项目版本和是否成功；不要修改业务代码。",
        "- `pro-follow-rules`：运行对应命令，读取 `.ai-memory/shared/follow-rules-report.md` 后汇报结果；不要自动移动既有文件。",
        "- `pro-recover-backup`：运行对应命令，汇报使用的备份、恢复前安全备份位置，并建议运行 `pro-start` 检查状态。",
    ])
    return "\n".join(lines) + "\n"


def install_codex_global_instructions() -> None:
    target = Path.home() / ".codex" / "AGENTS.md"
    existing = read_text(target)
    start = "<!-- AI_PROJECT_MEMORY_GLOBAL_START -->"
    end = "<!-- AI_PROJECT_MEMORY_GLOBAL_END -->"
    section = f"{start}\n{codex_global_instructions_v2()}{end}\n"
    if start in existing and end in existing:
        pattern = re.compile(re.escape(start) + r".*?" + re.escape(end) + r"\n?", re.S)
        new_text = pattern.sub(lambda _match: section, existing)
    elif existing.strip():
        new_text = existing.rstrip() + "\n\n" + section
    else:
        new_text = section
    write_text(target, new_text)
    print(f"已安装 Codex 全局项目记忆指令：{target}")
    print("现在可以在任意项目中输入 pro-start / pro-end。")


def follow_rules(root: Path) -> None:
    backup_path = create_project_backup(root, "before-follow-rules")
    init_project(root)
    install_claude_commands(root)
    install_codex_instructions(root)
    suggestions = scan_organization_suggestions(root)
    paths = memory_paths(root)
    report_path = paths["shared"] / "follow-rules-report.md"
    write_text(report_path, build_follow_rules_report(root, suggestions))
    update_state(root, "follow-rules", "已强制刷新 AI 项目目录规范和 Agent 指令。", [])
    print("# pro-follow-rules 完成")
    print()
    print(f"执行前备份：{backup_path}")
    print()
    print("已确保以下目录存在：")
    print("- docs/")
    print("- screen/")
    print("- src/")
    print("- sql/migrations/")
    print("- project/skills/")
    print("- .ai-memory/shared/chat-history/")
    print("- .ai-memory/shared/rules/")
    print("- .ai-memory/shared/workflows/")
    print("- .ai-memory/shared/skills/")
    print("- .ai-memory/shared/skill-sources/")
    print()
    print("已刷新 Claude Code 和 Codex 项目指令。")
    print(f"迁移建议报告：{report_path}")
    if suggestions:
        print()
        print("发现一些可能需要整理的既有文件，系统不会自动移动，请先查看报告。")
    else:
        print()
        print("未发现明显需要迁移的根目录文件。")


def backups_root(root: Path) -> Path:
    return root.parent / ".aimem-project-backups"


def create_project_backup(root: Path, reason: str) -> Path:
    backup_root = backups_root(root)
    backup_root.mkdir(parents=True, exist_ok=True)
    target = backup_root / f"{root.name}-{reason}-{stamp()}"
    ignore_names = {"__pycache__", ".pytest_cache"}
    shutil.copytree(root, target, ignore=shutil.ignore_patterns(*ignore_names))
    manifest = {
        "version": APP_VERSION,
        "projectName": root.name,
        "projectPath": str(root),
        "backupPath": str(target),
        "reason": reason,
        "createdAt": iso_now(),
    }
    write_json(target / ".aimem-backup.json", manifest)
    return target


def find_latest_backup(root: Path) -> Path | None:
    backup_root = backups_root(root)
    if not backup_root.exists():
        return None
    candidates = [p for p in backup_root.iterdir() if p.is_dir() and p.name.startswith(f"{root.name}-")]
    if not candidates:
        return None
    return sorted(candidates, key=lambda p: p.stat().st_mtime, reverse=True)[0]


def recover_backup(root: Path, backup: str = "") -> None:
    backup_path = Path(backup).resolve() if backup else find_latest_backup(root)
    if backup_path is None or not backup_path.exists():
        print("未找到可恢复的项目备份。")
        sys.exit(4)
    manifest = load_json(backup_path / ".aimem-backup.json")
    if manifest and manifest.get("projectName") != root.name:
        print(f"备份项目名不匹配：{manifest.get('projectName')} != {root.name}")
        sys.exit(5)

    safety_backup = create_project_backup(root, "before-recover")
    for item in root.iterdir():
        if item.name in {".", ".."}:
            continue
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()
    for item in backup_path.iterdir():
        target = root / item.name
        if item.is_dir():
            shutil.copytree(item, target)
        else:
            shutil.copy2(item, target)
    print("# pro-recover-backup 完成")
    print()
    print(f"已从备份恢复：{backup_path}")
    print(f"恢复前当前项目也已安全备份：{safety_backup}")


def scan_organization_suggestions(root: Path) -> list[dict[str, str]]:
    ignored = {
        MEMORY_DIR,
        ".git",
        ".svn",
        ".claude",
        ".codex",
        ".runtime",
        "templates",
        "his-updates",
        "vendor",
        BIN_DIR,
        PROJECT_LOCAL_DIR,
        PROJECT_DOC_DIR,
        PROJECT_SCREEN_DIR,
        PROJECT_SRC_DIR,
        PROJECT_SQL_DIR,
        "__pycache__",
    }
    doc_ext = {".md", ".txt", ".doc", ".docx", ".pdf", ".xlsx", ".xls", ".pptx", ".csv"}
    screen_ext = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".fig"}
    code_ext = {
        ".py",
        ".js",
        ".ts",
        ".tsx",
        ".jsx",
        ".java",
        ".go",
        ".rs",
        ".cs",
        ".cpp",
        ".c",
        ".h",
        ".hpp",
        ".php",
        ".rb",
        ".swift",
        ".kt",
        ".html",
        ".css",
        ".scss",
        ".vue",
    }
    special_keep = {
        "README.md",
        "AGENTS.md",
        ".gitignore",
        "aimem.py",
        "aimem.cmd",
        "python-launcher.cmd",
        "python-runtime.ps1",
        "install.cmd",
        "install.ps1",
        "install-user-path.ps1",
        "pro-start.cmd",
        "pro-init.cmd",
        "pro-status.cmd",
        "pro-end.cmd",
        "pro-env-update.cmd",
        "pro-reload-chat-history.cmd",
        "pro-follow-rules.cmd",
        "pro-recover-backup.cmd",
    }
    suggestions: list[dict[str, str]] = []
    for item in root.iterdir():
        if item.name in ignored or item.name in special_keep:
            continue
        if item.is_dir():
            continue
        ext = item.suffix.lower()
        target = ""
        reason = ""
        if ext in doc_ext:
            target = PROJECT_DOC_DIR
            reason = "文档类文件"
        elif ext in screen_ext:
            target = PROJECT_SCREEN_DIR
            reason = "图片或视觉稿文件"
        elif ext in code_ext:
            target = PROJECT_SRC_DIR
            reason = "代码类文件"
        if target:
            suggestions.append({"file": item.name, "target": target, "reason": reason})
    return suggestions


def build_follow_rules_report(root: Path, suggestions: list[dict[str, str]]) -> str:
    lines = [
        "# 目录规范执行报告",
        "",
        f"- 项目：{root.name}",
        f"- 时间：{iso_now()}",
        "",
        "## 已强制确认的目录规范",
        "",
        "- 需求、设计、说明类文档统一放到 `docs/`。",
        "- 界面效果图、截图、视觉稿统一放到 `screen/`。",
        "- 项目代码统一放到 `src/`。",
        "- 数据库变更 SQL 统一按迁移脚本放到 `sql/migrations/`，每次变更新增独立 SQL 文件，不要覆盖旧 SQL。",
        "- 项目专属 skill、agent 规则和团队约定放到 `project/skills/`，优先级高于 `.ai-memory/shared/` 通用规则。",
        "- 所有安装脚本、升级脚本和可执行入口都必须分别提供 Windows、macOS、Linux 版本。",
        "- 可执行入口统一收纳到 `bin/windows/`、`bin/macos/`、`bin/linux/`，不要把命令矩阵散放在项目根目录。",
        "- 对话历史归档放到 `.ai-memory/shared/chat-history/`。",
        "- Agent 后续生成文件时必须主动遵守目录规范，不需要用户每次重复提醒。",
        "",
        "## 既有文件迁移建议",
        "",
    ]
    if not suggestions:
        lines.append("- 暂无明显需要迁移的根目录文件。")
    else:
        lines.append("系统默认不会自动移动既有文件，避免破坏旧项目引用。请人工确认后再迁移。")
        lines.append("")
        for item in suggestions:
            lines.append(f"- `{item['file']}` -> `{item['target']}/`：{item['reason']}")
    lines.append("")
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="aimem", description="AI 项目记忆系统 MVP")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="初始化当前项目的 AI 项目记忆")

    start = sub.add_parser("start", help="同步仓库并恢复项目上下文")
    start.add_argument("--no-sync", action="store_true", help="跳过 git pull / svn update")
    start.add_argument("--no-install", action="store_true", help="跳过自动安装 Claude/Codex 项目配置")

    end = sub.add_parser("end", help="保存项目记忆并提交 Git/SVN")
    end.add_argument("--note", default="", help="本次工作摘要")
    end.add_argument("--note-file", default="", help="从文件读取本次工作摘要")
    end.add_argument("--chat-file", default="", help="从文件归档本次对话历史")
    end.add_argument("--no-commit", action="store_true", help="只更新记忆，不提交仓库")
    end.add_argument("-m", "--message", default="", help="Git/SVN 提交信息")

    summary = sub.add_parser("summary", help="只总结并更新项目记忆，不提交 Git/SVN")
    summary.add_argument("--note", default="", help="本次工作摘要")
    summary.add_argument("--note-file", default="", help="从文件读取本次工作摘要")
    summary.add_argument("--chat-file", default="", help="从文件归档本次对话历史")

    sub.add_parser("status", help="查看当前项目记忆和仓库状态")
    sub.add_parser("version", help="查看工具版本和项目升级版本")
    sub.add_parser("doctor", help="检查当前环境和项目接入状态")
    sub.add_parser("install-claude", help="向当前项目安装 Claude Code 的 /pro-start、/pro-end 和 /summary")
    sub.add_parser("install-claude-global", help="向当前用户安装 Claude Code 全局 /pro-* 和 /summary 命令")
    sub.add_parser("install-codex", help="向当前项目安装 Codex 的 /pro-start、/pro-end 和 /summary 项目指令")
    sub.add_parser("install-codex-global", help="向当前用户安装 Codex 全局 pro-* 和 summary 项目指令")
    sub.add_parser("install-platform-scripts", help="刷新 Windows/macOS/Linux 命令入口脚本")
    sub.add_parser("env-update", help="升级当前项目的 AI Project Memory 项目环境")
    sub.add_parser("follow-rules", help="强制当前项目采用 AI Project Memory 目录规范")
    recover = sub.add_parser("recover-backup", help="从最近一次项目备份恢复当前项目")
    recover.add_argument("--backup", default="", help="指定要恢复的备份目录；默认使用最近一次备份")
    reload_chat = sub.add_parser("reload-chat-history", help="按需读取最近的对话历史归档")
    reload_chat.add_argument("--limit", type=int, default=3, help="读取最近几个对话历史文件")

    return parser.parse_args()


def main() -> None:
    # DSH plugins and CI pipes read UTF-8; Windows console defaults to GBK.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = parse_args()
    root = find_project_root(Path.cwd())
    if args.command == "init":
        init_project(root)
    elif args.command == "start":
        start_project(root, no_sync=args.no_sync, no_install=args.no_install)
    elif args.command == "end":
        note = args.note
        chat_text = ""
        if args.note_file:
            note_file = Path(args.note_file)
            note = read_text(note_file)
            if note_file.name == ".ai-memory-end-note.tmp.md" and note_file.exists():
                note_file.unlink()
        if args.chat_file:
            chat_file = Path(args.chat_file)
            chat_text = read_text(chat_file)
            if chat_file.name == ".ai-memory-end-chat.tmp.md" and chat_file.exists():
                chat_file.unlink()
        end_project(root, note=note, chat_text=chat_text, no_commit=args.no_commit, message=args.message)
    elif args.command == "summary":
        note = args.note
        chat_text = ""
        if args.note_file:
            note_file = Path(args.note_file)
            note = read_text(note_file)
            if note_file.name in {".ai-memory-summary-note.tmp.md", ".ai-memory-end-note.tmp.md"} and note_file.exists():
                note_file.unlink()
        if args.chat_file:
            chat_file = Path(args.chat_file)
            chat_text = read_text(chat_file)
            if chat_file.name in {".ai-memory-summary-chat.tmp.md", ".ai-memory-end-chat.tmp.md"} and chat_file.exists():
                chat_file.unlink()
        summary_project(root, note=note, chat_text=chat_text)
    elif args.command == "status":
        status_project(root)
    elif args.command == "version":
        print_version(root)
    elif args.command == "doctor":
        sys.exit(doctor_project(root))
    elif args.command == "install-claude":
        install_claude_commands(root)
    elif args.command == "install-claude-global":
        install_claude_global_commands()
    elif args.command == "install-codex":
        install_codex_instructions(root)
    elif args.command == "install-codex-global":
        install_codex_global_instructions()
    elif args.command == "install-platform-scripts":
        ensure_platform_command_scripts(tool_root())
        ensure_workspace_dirs(tool_root())
        print("Windows/macOS/Linux command entrypoints refreshed.")
    elif args.command == "env-update":
        env_update_project(root)
    elif args.command == "follow-rules":
        follow_rules(root)
    elif args.command == "recover-backup":
        recover_backup(root, backup=args.backup)
    elif args.command == "reload-chat-history":
        reload_chat_history(root, limit=args.limit)


if __name__ == "__main__":
    main()
