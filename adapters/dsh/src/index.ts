/**
 * norma — scope-aware delivery of engineering principles, as a Cordis plugin.
 *
 * The core is the `norma` CLI, shared with the Hermes adapter; this plugin is
 * the DSH half only. It does three things and no more:
 *
 *   1. register a prompt section whose text is evaluated at every assembly
 *   2. read `[norma-scope: …]` declarations off the session event stream
 *   3. keep the declaration where the host's storage domain puts it
 *
 * INTEGRATION §8.2 states the contract, including three things this plugin must
 * not do: reimplement scope matching, cache a rendering, or fail an assembly.
 *
 * @module astra-norma-dsh
 */

import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { fileURLToPath } from 'node:url'
import { dirname, resolve } from 'node:path'
import { existsSync } from 'node:fs'

const run = promisify(execFile)

/** One assistant content block, as DSH emits it. */
interface ContentBlock {
  type: string
  text?: string
}

/** One model text payload. Only the fields this adapter reads are named. */
interface AssistantMessageEvent {
  type?: string
  data?: { message?: { content?: ContentBlock[] } }
}

/** One agent, as far as this adapter needs it. */
interface AgentLike {
  session?: { id?: string }
  ctx: {
    inject: (services: string[], factory: (scope: CordisScope) => unknown) => unknown
  }
}

/** One scope handle, carrying the registries injected above. */
interface CordisScope {
  systemPrompt: {
    section: (section: {
      name: string
      order: number
      interpolate: boolean
      text: () => Promise<string>
    }) => unknown
  }
}

/** The plugin context, as far as this adapter needs it. */
interface PluginContext {
  agents: { list: () => AgentLike[] }
  on: (event: string, handler: (...args: never[]) => void) => unknown
  inject?: unknown
}

/** Stable Cordis plugin name. */
export const name = 'astra-norma'

/**
 * The one registry this plugin contributes to.
 *
 * State does not go through `storageDomain`: the record is written by the CLI,
 * which is the only writer, and the host's storage API is not reachable from a
 * subprocess. Declaring a dependency the plugin never uses would make the host
 * wait for a service this adapter does not touch.
 */
export const inject = ['systemPrompt']

/** Section name; a duplicate registration in the same scope throws, so it is unique. */
const SECTION = 'norma:principles'

/**
 * Where the repository sits.
 *
 * Resolved by walking up until `bin/norma` is found, not by counting `..`:
 * the source entry is at `adapters/dsh/src/` and the built one at
 * `adapters/dsh/lib/`, so a fixed depth is correct for exactly one of them.
 * `NORMA_ROOT` overrides the walk when the repository is elsewhere.
 */
function findRepoRoot(): string {
  const override = process.env.NORMA_ROOT
  if (override !== undefined && override !== '') return resolve(override)

  let candidate = dirname(fileURLToPath(import.meta.url))
  for (let depth = 0; depth < 8; depth += 1) {
    if (existsSync(resolve(candidate, 'bin', 'norma'))) return candidate
    const parent = dirname(candidate)
    if (parent === candidate) break
    candidate = parent
  }
  // Nothing found: fall back to the package root so a caller still sees a
  // stable, diagnosable path rather than the filesystem root.
  return resolve(dirname(fileURLToPath(import.meta.url)), '../..')
}

const REPO_ROOT = findRepoRoot()

/** The repository root this adapter resolves its CLI against. */
export function repoRoot(): string {
  return REPO_ROOT
}

/** `[norma-scope: a, b]` — the same protocol the Hermes adapter reads. */
const DECLARATION = /\[norma-scope:\s*([^\]]*)\]/g

/** One warning per process is enough for a missing interpreter. */
let reportedMissingGuile = false

/**
 * Run the CLI. A failure is never thrown to the caller: INTEGRATION §8.3 makes a
 * degraded render the required behaviour, because a broken prompt is worse than
 * a prompt without rules.
 */
/**
 * The environment a child CLI call needs.
 *
 * DSH exposes its plugin data root as the storage domain, which a subprocess
 * cannot call. `~/.dsh/storages` is the directory that domain resolves to, so the
 * adapter passes it explicitly and the CLI never has to guess a host layout.
 */
function childEnvironment(): NodeJS.ProcessEnv {
  const env: NodeJS.ProcessEnv = { ...process.env }
  if (env.NORMA_PLUGIN_DATA === undefined && env.DSH_HOME === undefined && env.HERMES_HOME === undefined) {
    const home = process.env.HOME ?? '.'
    env.NORMA_PLUGIN_DATA = resolve(home, '.dsh', 'storages')
  }
  return env
}

async function norma(args: string[]): Promise<string | undefined> {
  const bin = process.env.NORMA_BIN
  const command = bin ?? 'guile'
  const argv = bin
    ? args
    : ['--no-auto-compile', '-L', resolve(REPO_ROOT, 'src'), resolve(REPO_ROOT, 'bin/norma'), ...args]

  try {
    const { stdout } = await run(command, argv, {
      cwd: REPO_ROOT,
      env: childEnvironment(),
      timeout: 10_000,
      maxBuffer: 4 * 1024 * 1024,
    })
    return stdout
  } catch (error) {
    const code = (error as NodeJS.ErrnoException).code
    if (code === 'ENOENT' && !reportedMissingGuile) {
      reportedMissingGuile = true
      console.warn('astra-norma: guile not found; rules are not delivered this session')
    }
    return undefined
  }
}

/** Every declaration in a piece of assistant text, in order. */
export function declarations(text: string): string[][] {
  const found = []
  for (const match of text.matchAll(DECLARATION)) {
    const scopes = match[1]
      .split(',')
      .map(part => part.trim())
      .filter(Boolean)
    if (scopes.length > 0) found.push(scopes)
  }
  return found
}

/** The model's text from an `assistant/message` payload. */
export function assistantText(event: unknown): string {
  const content = (event as AssistantMessageEvent)?.data?.message?.content
  if (!Array.isArray(content)) return ''
  return content
    .flatMap(block => (block?.type === 'text' && typeof block.text === 'string' ? [block.text] : []))
    .join('')
}

/** Elapsed time since a record's `declared-at`, in the shortest useful unit. */
export function ageLabel(declaredAt: string | undefined): string {
  const stamp = (declaredAt ?? '').trim()
  if (stamp === '') return 'declared'
  // The record writes `+0800`; Date.parse wants `+08:00`.
  const normalised = /[+-]\d{4}$/.test(stamp) ? `${stamp.slice(0, -2)}:${stamp.slice(-2)}` : stamp
  const declared = Date.parse(normalised)
  if (Number.isNaN(declared)) return 'declared'
  const minutes = Math.max(0, Math.floor((Date.now() - declared) / 60_000))
  if (minutes < 60) return `declared ${minutes}m ago`
  if (minutes < 1440) return `declared ${Math.floor(minutes / 60)}h ago`
  return `declared ${Math.floor(minutes / 1440)}d ago`
}

/**
 * Declared scopes for a session, or an empty list.
 *
 * The record lives under the host's plugin data root; DSH exposes that root as
 * `storages/`, so the adapter passes it through `NORMA_PLUGIN_DATA` rather than
 * assuming a path the host owns.
 */
async function readScopes(sessionId: string | undefined): Promise<string[]> {
  if (!sessionId) return []
  const stdout = await norma(['session', 'get', sessionId])
  if (stdout === undefined) return []
  return stdout
    .split('\n')
    .map(line => line.trim())
    .filter(Boolean)
}

async function declaredAt(sessionId: string | undefined): Promise<string> {
  if (!sessionId) return ''
  const stdout = await norma(['session', 'declared-at', sessionId])
  return (stdout ?? '').trim()
}

/** The vocabulary as rendered lines, for the undeclared shape. */
async function vocabulary(): Promise<string[]> {
  const stdout = await norma(['vocabulary'])
  return (stdout ?? '').split('\n').filter(line => line.trim() !== '')
}

/** INTEGRATION §6.1: the undeclared shape. */
function undeclaredContext(vocab: string[]): string {
  return [
    '[norma] No scope declared. Name the ones that apply, then continue:',
    '[norma-scope: <path>[, <path>...]]',
    '',
    'Vocabulary:',
    ...vocab.map(line => `  ${line}`),
  ].join('\n')
}

/** INTEGRATION §6.1: the declared shape, with a stale declaration named. */
async function declaredContext(sessionId: string, scopes: string[]): Promise<string> {
  const rendered = (await norma(['render', ...scopes])) ?? ''
  const age = ageLabel(await declaredAt(sessionId))
  const empty = await emptyScopes(scopes)

  const trailer =
    empty.length === 0
      ? `[norma] Scope: ${scopes.join(', ')} (${age}). Restate with [norma-scope: ...] if this no longer applies.`
      : `[norma] Scope: ${scopes.join(', ')} (${age}).\n` +
        `        No rules for ${empty.join(', ')}. Restate with [norma-scope: ...] to correct this.`

  return `${rendered.trimEnd()}\n\n${trailer}`.trim()
}

/**
 * Declared scopes that contributed no rules of their own.
 *
 * A declaration that changed nothing has to say so: without this the model
 * cannot tell it worked, because both shapes render the same root section.
 */
async function emptyScopes(scopes: string[]): Promise<string[]> {
  const rendered = (await norma(['render', ...scopes])) ?? ''
  const present = new Set(
    rendered
      .split('\n')
      .filter(line => line.startsWith('## Scope:'))
      .map(line => line.slice('## Scope:'.length).trim()),
  )
  return scopes.filter(scope => !present.has(scope))
}

/** The text this session should be given, or an empty string to contribute nothing. */
async function contextFor(sessionId: string | undefined): Promise<string> {
  const scopes = await readScopes(sessionId)
  if (scopes.length === 0 || sessionId === undefined) {
    return undeclaredContext(await vocabulary())
  }
  return declaredContext(sessionId, scopes)
}

/**
 * Plug the adapter in.
 *
 * A prompt section is registered per agent, so one agent's declaration cannot
 * leak into another's. The section's text is a function, evaluated at every
 * assembly, which is what makes a mid-turn declaration visible on the next step
 * with no compensation event.
 */
export function apply(ctx: PluginContext): void {
  const install = (agent: AgentLike): unknown => {
    const fiber = agent.ctx.inject(['systemPrompt'], (scope: CordisScope) => {
      scope.systemPrompt.section({
        name: SECTION,
        // A fixed high order keeps the rules after first-party guidance; the
        // host's own allocation is not ours to claim.
        order: 20_000,
        interpolate: false,
        text: () => contextFor(agent.session?.id).catch(() => ''),
      })
    })
    return fiber
  }

  for (const agent of ctx.agents.list()) install(agent)
  ctx.on('agent/created', (payload: { agent: AgentLike }) => void install(payload.agent))

  // Declarations arrive on the session event stream, once per model step.
  ctx.on('session/event', (session: { id: string }, event: AssistantMessageEvent) => {
    if (event?.type !== 'assistant/message') return
    const found = declarations(assistantText(event))
    if (found.length === 0) return
    const scopes = found[found.length - 1]
    // A refused declaration is not an adapter failure: the CLI exits non-zero,
    // names the offending path on stderr, and leaves the previous record alone.
    void norma(['session', 'set', session.id, ...scopes])
  })
}
