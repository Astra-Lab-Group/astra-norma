/**
 * Where the core's sources live.
 *
 * The adapter does not implement scope matching; it runs `guile` against the core. So it
 * has to know where the core is, and the answer depends on how it was installed:
 *
 *   - `NORMA_ROOT` always wins. It is how a host points at a core installed elsewhere -
 *     a Guix profile, a system package, a checkout outside this tree.
 *   - In a repository checkout the core sits above the adapter, so walking up until
 *     `bin/norma` appears finds it.
 *   - Installed as a package the core is a *sibling* under `node_modules`, and no
 *     upward walk reaches it. It is asked for by name instead.
 *
 * The third case is the one that fails silently if it is left to chance: a wrong
 * fallback still returns a path, the command is built, and guile reports a missing file
 * far from the cause. So a lookup that finds nothing says so.
 *
 * @module core-lookup
 */
import { createRequire } from 'node:module'
import { existsSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

/** The package the adapter depends on for the core. */
export const CORE_PACKAGE = '@astra-lab-group/astra-norma-core'

/**
 * Locate the directory holding `bin/norma` and `src/`.
 *
 * @param from - the directory to start an upward search from; defaults to this module's.
 * @returns the core's root directory.
 * @throws when no core can be found, naming the package and the override, because a
 *         path that merely looks plausible fails later with guile's own error.
 */
export function resolveCoreRoot(from?: string): string {
  const override = process.env.NORMA_ROOT
  if (override !== undefined && override !== '') return override

  const start = from ?? dirname(fileURLToPath(import.meta.url))

  // A repository checkout: the core is above the adapter.
  let candidate = start
  for (let depth = 0; depth < 8; depth += 1) {
    if (existsSync(resolve(candidate, 'bin', 'norma'))) return candidate
    const parent = dirname(candidate)
    if (parent === candidate) break
    candidate = parent
  }

  // Installed as a package: the core is a dependency, addressed by name.
  try {
    const entry = createRequire(resolve(start, 'index.js')).resolve(`${CORE_PACKAGE}/bin/norma`)
    return dirname(dirname(entry))
  } catch {
    // Not a dependency, or not installed. Fall through to the message below rather than
    // returning a directory that has no `bin/` in it.
  }

  throw new Error(
    `astra-norma: the core was not found. Set NORMA_ROOT to a directory containing `
    + `bin/norma, or install ${CORE_PACKAGE} beside this package.`,
  )
}
