/**
 * Contract tests for the DSH adapter's pure parts.
 *
 * The plugin's host wiring needs a running harness; what can be pinned without
 * one is the protocol — the declaration regex, the text extraction, and the age
 * label. INTEGRATION §8.2 and §6.1 define all three.
 *
 *   pnpm test
 */

import { existsSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { ageLabel, assistantText, declarations, repoRoot } from '../src/index.js'

describe('the declaration protocol (INTEGRATION §8.2)', () => {
  it('reads a single scope', () => {
    expect(declarations('starting [norma-scope: all/dev/git] now')).toEqual([['all/dev/git']])
  })

  it('reads several scopes from one declaration', () => {
    expect(declarations('[norma-scope: all/dev/git, all/writing/doc]')).toEqual([
      ['all/dev/git', 'all/writing/doc'],
    ])
  })

  it('keeps every declaration, in order', () => {
    expect(declarations('[norma-scope: all/dev] then [norma-scope: all/ops/network]')).toEqual([
      ['all/dev'],
      ['all/ops/network'],
    ])
  })

  it('ignores an empty declaration rather than recording a blank scope', () => {
    expect(declarations('[norma-scope: ]')).toEqual([])
  })

  it('ignores text with no declaration', () => {
    expect(declarations('no declaration here')).toEqual([])
  })

  it('tolerates whitespace around the paths', () => {
    expect(declarations('[norma-scope:   all/dev  ,   all/ops ]')).toEqual([
      ['all/dev', 'all/ops'],
    ])
  })
})

describe('extracting the model text (INTEGRATION §8.2)', () => {
  it('joins the text blocks of a message', () => {
    const event = {
      data: {
        message: {
          content: [
            { type: 'text', text: 'first ' },
            { type: 'tool-call', name: 'read' },
            { type: 'text', text: 'second' },
          ],
        },
      },
    }
    expect(assistantText(event)).toBe('first second')
  })

  it('returns nothing for a message with no text block', () => {
    const event = { data: { message: { content: [{ type: 'tool-call', name: 'read' }] } } }
    expect(assistantText(event)).toBe('')
  })

  it('returns nothing for a malformed payload', () => {
    expect(assistantText({})).toBe('')
    expect(assistantText(undefined)).toBe('')
  })
})

describe('the declaration age (INTEGRATION §6.1)', () => {
  const minutesAgo = (n: number) =>
    new Date(Date.now() - n * 60_000).toISOString().replace(/\.\d+Z$/, '+0000')

  it('reports minutes under an hour', () => {
    expect(ageLabel(minutesAgo(12))).toBe('declared 12m ago')
  })

  it('reports hours under a day', () => {
    expect(ageLabel(minutesAgo(180))).toBe('declared 3h ago')
  })

  it('reports days past a day', () => {
    expect(ageLabel(minutesAgo(60 * 24 * 2))).toBe('declared 2d ago')
  })

  it('accepts the record offset without a colon', () => {
    expect(ageLabel('2026-12-02T19:10:00+0800')).toMatch(/^declared/)
  })

  it('survives an unparseable stamp', () => {
    expect(ageLabel('not a timestamp')).toBe('declared')
    expect(ageLabel('')).toBe('declared')
    expect(ageLabel(undefined)).toBe('declared')
  })
})

describe('locating the repository (INTEGRATION §8.3)', () => {
  // The source entry sits at adapters/dsh/src/ and the built one at
  // adapters/dsh/lib/, so a fixed depth of `..` is right for exactly one of
  // them. The walk finds the CLI, which makes the result independent of where
  // the package was compiled from.
  const cli = resolve(repoRoot(), 'bin', 'norma')
  const inRepo = existsSync(cli)

  it.skipIf(!inRepo)('resolves to a directory holding the CLI', () => {
    expect(existsSync(cli)).toBe(true)
  })

  it('returns an absolute path even outside the repository', () => {
    // Built in isolation (a copied package, a cache) there is no repository to
    // find; the fallback must still be absolute rather than `/`.
    expect(repoRoot()).toMatch(/^\//)
    expect(repoRoot()).not.toBe('/')
  })
})
