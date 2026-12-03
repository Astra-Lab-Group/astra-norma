import { expect, it } from 'vitest'

/**
 * Where the adapter finds the core it shells out to.
 *
 * The adapter does not implement scope matching; it runs `guile` against the core's
 * sources. So it has to know where those sources are, and the answer differs by how it
 * was installed.
 *
 * In a repository checkout the core sits above the adapter, and walking up until
 * `bin/norma` appears finds it. Installed as a package the core is a *sibling* under
 * `node_modules`, and no upward walk reaches it - the adapter has to ask for it by name
 * instead. Getting this wrong is silent at install time and fails on the first render,
 * which is why it is tested rather than left to the path being right.
 *
 * @module core-lookup
 */

const { resolveCoreRoot } = await import('../src/core-lookup.ts')

it('finds the core above the adapter in a repository checkout', () => {
  // The layout the tests run in: adapters/dsh, with bin/norma at the repository root.
  const root = resolveCoreRoot(new URL('../..', import.meta.url).pathname)
  expect(root).toMatch(/astra-norma$/)
})

it('prefers an explicit override', () => {
  // NORMA_ROOT is how a host points at a core it installed elsewhere - a Guix profile,
  // a system package, a checkout outside the adapter's own tree.
  const previous = process.env.NORMA_ROOT
  process.env.NORMA_ROOT = '/opt/norma'
  try {
    expect(resolveCoreRoot('/nowhere')).toBe('/opt/norma')
  } finally {
    if (previous === undefined) delete process.env.NORMA_ROOT
    else process.env.NORMA_ROOT = previous
  }
})

