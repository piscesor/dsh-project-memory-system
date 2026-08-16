/**
 * dsh-project-memory-system — a DeepSeek Harness plugin that wraps the
 * AI Project Memory System (aimem) as native tools, so any DSH agent can
 * archive and resume project context and follow the bundled coding rules.
 *
 * The bundled `python/aimem.py` is a self-contained CLI (its rules, skills,
 * and workflows are embedded as templates), so the plugin ships everything
 * needed to `init` a project memory and keep it in sync.
 * @module dsh-project-memory-system
 */

import { dirname, isAbsolute, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { existsSync, readdirSync, readFileSync } from 'node:fs'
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

/** The memory files `memory_start` loads, mirroring the aimem `pro-start` contract. */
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

/** Read every rule file in a project's `.ai-memory/shared/rules/` directory. */
function readRules(workdir: string): string {
  const rulesDir = join(workdir, '.ai-memory', 'shared', 'rules')
  if (!existsSync(rulesDir)) return ''
  try {
    const files = readdirSync(rulesDir).filter((f) => f.endsWith('.md')).sort()
    return readFiles(workdir, files.map((f) => `.ai-memory/shared/rules/${f}`))
  } catch {
    return ''
  }
}

interface AimemRun {
  code: number | null
  stdout: string
  stderr: string
}

/** Run `python aimem.py <subcommand> [--note <note>]` in a workdir. */
async function runAimem(
  ctx: Context,
  config: ResolvedConfig,
  subcommand: string,
  note: string | undefined,
  workdir: string,
  signal?: AbortSignal,
): Promise<AimemRun> {
  const argv = [config.pythonPath, resolveAimemPath(config), subcommand]
  if (note !== undefined) argv.push('--note', note)
  const handle = ctx.subprocess.spawn({
    argv,
    cwd: workdir,
    stdio: {
      stdin: 'ignore',
      stdout: { maxBytes: 500_000 },
      stderr: { maxBytes: 100_000 },
    },
    graceMs: 180_000,
    ...(signal === undefined ? {} : { signal }),
  })
  const outcome = await handle.done
  return {
    code: outcome.exitCode,
    stdout: handle.collected.stdout?.readFrom(0).text ?? '',
    stderr: handle.collected.stderr?.readFrom(0).text ?? '',
  }
}

/** Register the aimem-wrapping tools. */
export function apply(ctx: Context, config: Config): void {
  const resolved = config as ResolvedConfig
  if (!resolved.enabled) return

  ctx.tools.register(defineTool({
    name: 'memory_init',
    description: 'Initialize the AI project memory (`.ai-memory/`) in a project directory. Run once per project.',
    parameters: {
      workdir: { type: 'string', description: 'Project directory. Defaults to the session workspace.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const r = await runAimem(ctx, resolved, 'init', undefined, workdir, exec.signal)
      return r.code === 0 ? r.stdout : `aimem init failed (exit ${r.code}): ${r.stderr || r.stdout}`
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_start',
    description: 'Sync the project memory and load its context (progress, handoff, tasks, decisions, rules) so the agent can resume work.',
    parameters: {
      workdir: { type: 'string', description: 'Project directory. Defaults to the session workspace.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const r = await runAimem(ctx, resolved, 'start', undefined, workdir, exec.signal)
      const header = r.code === 0 ? `== aimem start ==\n${r.stdout}\n` : `== aimem start failed (exit ${r.code}): ${r.stderr || r.stdout} ==\n`
      const context = readFiles(workdir, START_FILES)
      return header + (context !== '' ? `\n== 项目记忆 ==\n${context}` : '\n(暂无项目记忆，先运行 memory_init 或继续工作后用 memory_end 归档)')
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_summary',
    description: 'Archive the current session into project memory (snapshot + chat history) WITHOUT committing Git/SVN.',
    parameters: {
      note: { type: 'string', required: true, description: '中文工作摘要：本次做了什么、关键文件、未完成事项、失败尝试、下一步、产物。' },
      workdir: { type: 'string', description: 'Project directory. Defaults to the session workspace.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const r = await runAimem(ctx, resolved, 'summary', args.note, workdir, exec.signal)
      return r.code === 0 ? r.stdout : `aimem summary failed (exit ${r.code}): ${r.stderr || r.stdout}`
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_end',
    description: 'Archive the session and sync the project to Git/SVN (pull first, then write memory and commit/push).',
    parameters: {
      note: { type: 'string', required: true, description: '中文工作摘要：本次做了什么、关键文件、未完成事项、失败尝试、下一步、产物。' },
      workdir: { type: 'string', description: 'Project directory. Defaults to the session workspace.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const r = await runAimem(ctx, resolved, 'end', args.note, workdir, exec.signal)
      return r.code === 0 ? r.stdout : `aimem end failed (exit ${r.code}): ${r.stderr || r.stdout}`
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_status',
    description: 'Show the current project memory and repository status.',
    parameters: {
      workdir: { type: 'string', description: 'Project directory. Defaults to the session workspace.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const r = await runAimem(ctx, resolved, 'status', undefined, workdir, exec.signal)
      return r.code === 0 ? r.stdout : `aimem status failed (exit ${r.code}): ${r.stderr || r.stdout}`
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_doctor',
    description: 'Diagnose the project memory and repository state.',
    parameters: {
      workdir: { type: 'string', description: 'Project directory. Defaults to the session workspace.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const r = await runAimem(ctx, resolved, 'doctor', undefined, workdir, exec.signal)
      return r.code === 0 ? r.stdout : `aimem doctor failed (exit ${r.code}): ${r.stderr || r.stdout}`
    },
  }))

  ctx.tools.register(defineTool({
    name: 'memory_rules',
    description: 'Read and return the coding rules and skill pack from the project memory, so the agent follows them.',
    parameters: {
      workdir: { type: 'string', description: 'Project directory. Defaults to the session workspace.' },
    },
    output: { schema: { type: 'string' }, render: (_a, v) => [{ type: 'text', text: v }] },
    async execute(args, exec) {
      const workdir = resolveWorkdir(args.workdir, exec)
      const rules = readRules(workdir)
      const skillPack = readFiles(workdir, ['.ai-memory/shared/skill-pack.md'])
      const text = [rules, skillPack].filter((s) => s !== '').join('\n\n')
      return text !== '' ? text : '(项目里还没有规则，先运行 memory_init 生成)'
    },
  }))
}
