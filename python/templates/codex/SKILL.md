# AI Project Memory Skill

Use this skill when the user types `/pro-start`, `pro-start`, `/pro-init`, `pro-init`, `/pro-status`, `pro-status`, `/pro-end`, `pro-end`, `/summary`, `summary`, `/pro-reload-chat-history`, `pro-reload-chat-history`, `/pro-follow-rules`, `pro-follow-rules`, `/pro-recover-backup`, or `pro-recover-backup` in a project that uses AI Project Memory System.

Codex may not show project-defined commands in its slash command menu. If custom slash commands are not available, treat plain text `pro-start`, `pro-init`, `pro-status`, `pro-end`, and `summary` as the same triggers.

Project output rules:

- Put requirement, design, and explanation documents in `docs/`.
- Put UI screenshots, mockups, and generated screen images in `screen/`.
- Put project source code in `src/`.
- Put database migration SQL in `sql/migrations/`. Each database change must be a new SQL migration file. Do not overwrite old SQL migrations.
- Formal project deliverables in `docs/`, `screen/`, `src/`, and `sql/migrations/` must be included in Git/SVN version control.
- Put project-specific skills, agent rules, and team conventions in `project/skills/`; these rules outrank the generic `.ai-memory/shared/` rules.
- Every install script, update script, and executable entrypoint must have separate Windows, macOS, and Linux versions and remain compatible with all three operating systems.
- Keep executable entrypoints under `bin/windows/`, `bin/macos/`, and `bin/linux/`; do not scatter the command matrix across the project root.
- Store chat history archives in `.ai-memory/shared/chat-history/`.
- Do not read chat history during start unless explicitly requested.
- Follow these directories proactively for future generated files. The user should not need to repeat this rule.

## /pro-start

When the user types `/pro-start`, `pro-start`, `/pro-init`, or `pro-init`:

1. Run `pro-start` in the current project root.
2. If the current project is not initialized yet, `pro-start` automatically creates `.ai-memory/`, `docs/`, `screen/`, `src/`, `sql/migrations/`, `project/skills/`, and installs Claude/Codex project integration.
3. If Git/SVN reports conflicts, stop and explain the conflict files.
4. Read:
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
5. Do not read `.ai-memory/shared/chat-history/` by default.
6. Do not read every workflow, skill, source adapter, project-specific skill, or chat history by default. Use `skill-pack.md` and `project/skills/README.md` to load only what the task needs.
7. The built-in source Skill Pack includes Superpowers, Karpathy-style principles, Matt Pocock-style engineering, Agent Skills, Anthropic Skills, and Taste Skill adapters. Use the Superpowers-style lifecycle for complex work, and apply Karpathy-style restraint plus Matt Pocock-style engineering quality to everyday coding.
8. Tell the user the project directory convention: documents in `docs/`, UI images/screens in `screen/`, code in `src/`, database migration SQL in `sql/migrations/`.
9. Follow the directory convention proactively for future generated files.
10. Summarize in Chinese:
   - where the project stopped last time
   - whether sync succeeded
   - what should happen next
11. Wait for the user before making code changes.

## /pro-end

When the user types `/pro-end` or `pro-end`:

1. Summarize the current session in Chinese, including:
   - what changed
   - important files
   - unfinished items
   - known issues
   - next recommended step
   - formal project deliverables added or modified under `docs/`, `screen/`, `src/`, or `sql/migrations/`
2. Write that summary to `.ai-memory-end-note.tmp.md`.
3. Write project-relevant chat history to `.ai-memory-end-chat.tmp.md`. It does not need unrelated small talk, but must preserve requirement changes, decisions, failed attempts, user confirmations, and important context.
4. Run `aimem end --note-file .ai-memory-end-note.tmp.md --chat-file .ai-memory-end-chat.tmp.md` in the current project root. `aimem end` first syncs from the remote repository (`git pull` for Git, `svn update` for SVN); only after that sync succeeds does it write `current.md`, `handoff.md`, the snapshot, and `state.json`, then commit Git/SVN changes.
5. Confirm both temporary files are deleted.
6. If Git/SVN commit or push fails, explain the reason and next step.
7. If successful, tell the user the project memory, chat history archive, and repository have been synchronized.
8. `pro-end` must include formal project deliverables in version control, not only `.ai-memory`. If files under `docs/`, `screen/`, `src/`, or `sql/migrations/` are unversioned, point that out and include them in the commit flow.

## /summary

When the user types `/summary` or `summary`:

1. Summarize the current session in Chinese, including:
   - what changed
   - important files
   - unfinished items
   - known issues
   - next recommended step
   - formal project deliverables added or modified under `docs/`, `screen/`, `src/`, or `sql/migrations/`
2. Write that summary to `.ai-memory-summary-note.tmp.md`.
3. Write project-relevant chat history to `.ai-memory-summary-chat.tmp.md`. It does not need unrelated small talk, but must preserve requirement changes, decisions, failed attempts, user confirmations, and important context.
4. Run `aimem summary --note-file .ai-memory-summary-note.tmp.md --chat-file .ai-memory-summary-chat.tmp.md` in the current project root.
5. Confirm both temporary files are deleted.
6. Do not commit or push Git/SVN. This command only updates project memory, snapshots, and chat history so the user can commit manually.

## /pro-status

When the user types `/pro-status` or `pro-status`:

1. Run `pro-status` in the current project root.
2. Read the command output.
3. Summarize in Chinese:
   - current project path
   - Git/SVN status
   - last memory action
   - whether there are uncommitted changes
4. Do not modify files unless the user explicitly asks.

## /pro-reload-chat-history

When the user types `/pro-reload-chat-history` or `pro-reload-chat-history`:

1. Run `pro-reload-chat-history` in the current project root.
2. Read the recent chat history archive output.
3. Summarize the added context in Chinese.
4. Tell the user that chat history was loaded on demand.

## /pro-follow-rules

When the user types `/pro-follow-rules` or `pro-follow-rules`:

1. Run `pro-follow-rules` in the current project root.
2. Note that this command creates a full project backup first under the parent directory `.aimem-project-backups/`.
3. Read `.ai-memory/shared/follow-rules-report.md`.
4. Summarize in Chinese:
   - which standard directories were created or confirmed
   - which Agent integrations were refreshed
   - whether existing files need manual migration
   - where the pre-run backup is located
5. Do not move existing files automatically unless the user explicitly asks.
6. Follow the directory convention proactively for future generated files.

## /pro-recover-backup

When the user types `/pro-recover-backup` or `pro-recover-backup`:

1. Run `pro-recover-backup` in the current project root.
2. If the user specified a backup directory, run `pro-recover-backup --backup "backup path"`.
3. Tell the user:
   - which backup was restored
   - where the pre-recovery safety backup was saved
   - that they should run `pro-start` next to inspect project state
4. Do not keep modifying project files after recovery unless the user explicitly asks.

## Rules

- Do not store passwords, tokens, API keys, SSH keys, or private credentials in `.ai-memory/shared`.
- Git/SVN authentication is handled by the local system Git/SVN tools.
- Do not manually edit unrelated user code during `/pro-start` or `/pro-end`.
- Treat the current working directory as the active project.
