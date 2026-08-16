/**
 * dsh-project-memory-system — the AI Project Memory System (aimem) wrapped as
 * native DeepSeek Harness tools. Tool names mirror the Codex/Claude command
 * family exactly: pro-init / pro-start / pro-status / pro-end / summary /
 * pro-env-update / pro-follow-rules / pro-recover-backup / pro-reload-chat-history.
 *
 * The bundled `python/aimem.py` is a self-contained CLI (rules, skills, and
 * workflows are embedded as templates), so the plugin ships everything needed.
 * @module dsh-project-memory-system
 */

import { dirname, isAbsolute, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { existsSync, readFileSync } from 'node:fs'
import type { Context } from '@deepseek-ai/cordis'
import z from '@deepseek-ai/schemastery'
import type {} from '@deepseek-ai/dsh-subprocess'
import { defineTool } from '@deepseek-ai/dsh-tools'

/** Cordis plugin name used by loader diagnostics. */
export const name = 'dsh-project-memory-system'

/** Services required: the tool registry and a subprocess runner for aimem. */
export const inject = ['tools', 'subprocess']

/** Plugin config. */
export interface Config {
  /** Register the memory tools. Defaults to true. */
  enabled?: boolean
  /** Python interpreter used to run aimem. Defaults to `python` on PATH. */
  pythonPath?: string
  /** Absolute path to aimem.py. Empty resolves to the bundled copy. */
  aimemPath?: string
}

export const Config: z<Config> = z.object({
  enabled: z.boolean().default(true),
  pythonPath: z.string().default('python'),
  aimemPath: z.string().default(''),
})

/** Complete config after schemastery fills every field default. */
type ResolvedConfig = Required<Config>

/** Resolve the aimem.py path: explicit config wins, else the bundled copy. */
function resolveAimemPath(config: ResolvedConfig): string {
  if (config.aimemPath.trim() !== '') return config.aimemPath
  return join(dirname(fileURLToPath(import.meta.url)), '..', 'python', 'aimem.py')
}

/** Resolve a tool workdir: explicit path first, else the session workspace. */
function resolveWorkdir(
  modelWorkdir: string | undefined,
  exec: { agent?: { session?: { header?: { cwd?: string } } } },
): string {
  const headerCwd = exec.agent?.session?.header?.cwd
  if (modelWorkdir === undefined) return headerCwd ?? process.cwd()
  if (headerCwd !== undefined && !isAbsolute(modelWorkdir)) return resolve(headerCwd, modelWorkdir)
  return modelWorkdir
}

/** The memory files `pro-start` loads, mirroring the aimem `pro-start` contract. */
const START_FILES = [
  '.ai-memory/shared/project.md',
  '.ai-memory/shared/handoff.md',
  '.ai-memory/shared/current.md',
  '.ai-memory/shared/tasks.md',
  '.ai-memory/shared/issues.md',
  '.ai-memory/shared/decisions.md',
  '.ai-memory/shared/skill-pack.md',
  '.ai-memory/shared/rules/core-behavior.md',
  '.ai-memory/shared/rules/project-boundaries.md',
  '.ai-memory/shared/rules/skill-conflict-policy.md',
  '.ai-memory/shared/skill-sources/index.md',
]

/** Read a list of relative files from a project dir into one text block. */
function readFiles(workdir: string, relativePaths: readonly string[]): string {
  const parts: string[] = []
  for (const rel of relativePaths) {
    const abs = join(workdir, rel)
    if (!existsSync(abs)) continue
    try {
      const text = readFileSync(abs, 'utf8').trim()
      if (text !== '') parts.push(`## ${rel}\n\n${text}`)
    } catch {
      // skip unreadable files
    }
  }
  return parts.join('\n\n')
}

/** Run `python aimem.py <subcommand> [extra...]` in a workdir. */
async function runAimem(
  ctx: Context,
  config: ResolvedConfig,
  subcommand: string,
  extra: readonly string[],
  workdir: string,
  signal: AbortSignal,
): Promise<{ code: number | null; stdout: string; stderr: string }> {
  const handle = ctx.subprocess.spawn({
    argv: [config.pythonPath, resolveAimemPath(config), subcommand, ...extra],
    cwd: workdir,
    stdio: {
      stdin: 'ignore',
      stdout: { maxBytes: 500_000 },
      stderr: { maxBytes: 100_000 },
    },
    graceMs: 180_000,
    signal,
  })
  const outcome = await handle.done
  return {
    code: outcome.exitCode,
    stdout: handle.collected.stdout?.readFrom(0).text ?? '',
    stderr: handle.collected.stderr?.readFrom(0).text ?? '',
  }
}

/** Format a plain `aimem <subcommand>` result into a single model-facing string. */
function report(subcommand: string, r: { code: number | null; stdout: string; stderr: string }): string {
  return r.code === 0 ? r.stdout : `${subcommand} failed (exit ${r.code}): ${r.stderr || r.stdout}`
}

/** Shared `workdir` parameter used by every tool. */
const WORKDIR_PARAM = {
  type: 'string',
  description: 'Project directory. Defaults to the session workspace.',
} as const

/** Register an aimem subcommand with no extra arguments (workdir only). */
function registerSimple(ctx: Context, config: ResolvedConfig, name: string, subcommand: string, description: string): void {
  ctx.tools.register(defineTool({
    name,
    description,
    parameters: { workdir: WORKDIR_PARAM },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const r = await runAimem(ctx, config, subcommand, [], workdir, exec.signal)
      return report(subcommand, r)
    },
  }))
}

export function apply(ctx: Context, config: Config): void {
  const resolved = config as ResolvedConfig
  if (!resolved.enabled) return

  registerSimple(ctx, resolved, 'pro-init', 'init', 'Initialize the AI project memory (`.ai-memory/`) in a project directory. Run once per project.')

  ctx.tools.register(defineTool({
    name: 'pro-start',
    description: 'Sync the project memory and load its context (progress, handoff, tasks, decisions, rules) so the agent can resume work.',
    parameters: {
      workdir: WORKDIR_PARAM,
      noSync: { type: 'boolean', description: 'Skip git pull / svn update.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const extra = args.noSync === true ? ['--no-sync'] : []
      const r = await runAimem(ctx, resolved, 'start', extra, workdir, exec.signal)
      const header = r.code === 0 ? `== aimem start ==\n${r.stdout}\n` : `== aimem start failed (exit ${r.code}): ${r.stderr || r.stdout} ==\n`
      const context = readFiles(workdir, START_FILES)
      return header + (context !== '' ? `\n== 项目记忆 ==\n${context}` : '\n(暂无项目记忆，先运行 pro-init 或继续工作后用 pro-end / summary 归档)')
    },
  }))

  ctx.tools.register(defineTool({
    name: 'summary',
    description: 'Archive the current session into project memory (snapshot + chat history) WITHOUT committing Git/SVN.',
    parameters: {
      workdir: WORKDIR_PARAM,
      note: { type: 'string', required: true, description: '中文工作摘要：本次做了什么、关键文件、未完成事项、失败尝试、下一步、产物。' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const r = await runAimem(ctx, resolved, 'summary', ['--note', args.note], workdir, exec.signal)
      return report('summary', r)
    },
  }))

  ctx.tools.register(defineTool({
    name: 'pro-end',
    description: 'Archive the session and sync the project to Git/SVN (pull first, then write memory and commit/push).',
    parameters: {
      workdir: WORKDIR_PARAM,
      note: { type: 'string', required: true, description: '中文工作摘要：本次做了什么、关键文件、未完成事项、失败尝试、下一步、产物。' },
      noCommit: { type: 'boolean', description: 'Write memory but skip the Git/SVN commit/push.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const extra = args.noCommit === true ? ['--note', args.note, '--no-commit'] : ['--note', args.note]
      const r = await runAimem(ctx, resolved, 'end', extra, workdir, exec.signal)
      return report('end', r)
    },
  }))

  registerSimple(ctx, resolved, 'pro-status', 'status', 'Show the current project memory and repository status.')

  registerSimple(ctx, resolved, 'pro-env-update', 'env-update', 'Update the current project environment for the AI Project Memory system.')

  registerSimple(ctx, resolved, 'pro-follow-rules', 'follow-rules', 'Force the current project to adopt the standard directory conventions (backs up the project first).')

  ctx.tools.register(defineTool({
    name: 'pro-recover-backup',
    description: 'Recover the project from its most recent backup.',
    parameters: {
      workdir: WORKDIR_PARAM,
      backup: { type: 'string', description: 'Backup directory to restore from; defaults to the latest backup.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const extra = args.backup !== undefined && args.backup !== '' ? ['--backup', args.backup] : []
      const r = await runAimem(ctx, resolved, 'recover-backup', extra, workdir, exec.signal)
      return report('recover-backup', r)
    },
  }))

  ctx.tools.register(defineTool({
    name: 'pro-reload-chat-history',
    description: 'Reload and read archived chat history.',
    parameters: {
      workdir: WORKDIR_PARAM,
      limit: { type: 'number', description: 'Max number of chat-history files to read.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const extra = args.limit !== undefined ? ['--limit', String(args.limit)] : []
      const r = await runAimem(ctx, resolved, 'reload-chat-history', extra, workdir, exec.signal)
      return report('reload-chat-history', r)
    },
  }))

  ctx.tools.register(defineTool({
    name: 'doctor',
    description: 'Diagnose the project memory and repository state, reporting each check as OK/WARN/FAIL.',
    parameters: { workdir: WORKDIR_PARAM },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      // `doctor` reports failures via its exit code (1 = "issues found"), so always return stdout.
      const r = await runAimem(ctx, resolved, 'doctor', [], workdir, exec.signal)
      return r.stdout !== '' ? r.stdout : (r.stderr || `doctor exited ${r.code} with no output`)
    },
  }))
}
