# Agent Instructions

## Scope

This repository implements a scope-aware delivery layer for engineering
principles. Documents and contracts precede implementation: every code change
traces back to a rule already written in `docs/`. If implementation reveals a
fault in a contract, change the contract first, then the implementation.

## Working style

Concise, present tense, forward-looking. State rules, not history. Change
history belongs to git.

## Principles

- **Documents decide tests; tests constrain implementation.** The order never
  reverses.
- **One rule, one home.** Other locations carry a pointer, never a copy.
- **No expiring content.** Time-sensitive facts appear in the live answer only,
  never in a document.
- **Verify, do not claim.** Run it before saying it holds.
- **Public content carries no instance information.** Host names, internal
  paths and private topology stay out of this repository; a local override
  layer, when one is needed, is untracked.

## Completion discipline

Before declaring work done:

1. Check the blast radius — does this change a contract in `docs/`?
2. Update every affected document (README, this file, the relevant `docs/`).
3. If a contract changed, change it before the code that depends on it.

## Layout

```
astra-norma/
├── README.md              entry point (bilingual, paired with README.zh.md)
├── AGENTS.md              this file — public maintenance contract
├── Makefile               build and check targets
├── mkdocs.yml             documentation site: both languages, strict
├── bin/norma              command line entry: render, check, vocabulary, session
├── adapters/              one directory per host; the core is shared
│   ├── hermes/            shell-hook scripts: JSON in, JSON out, Scheme untouched
│   │   ├── norma_hook.py      the only place that knows the host's protocol
│   │   ├── norma-inject.py    pre_llm_call: rules for the declared scopes
│   │   └── norma-scope.py     mid-loop and turn-end: record a declaration
│   └── dsh/               Cordis plugin (TypeScript): one prompt section per agent
│       ├── src/index.ts
│       └── tests/
├── .github/workflows/     docs.yml: build the site, then deploy it
├── docs/                  every document paired as X.md + X.zh.md + X.i18n.yaml
│   ├── SPEC.md            mechanism
│   ├── FORMAT.md          field definitions and validation (authoritative)
│   ├── INTEGRATION.md     adapter contract
│   └── BOUNDARIES.md      what it does not do
├── examples/              a minimal usable rule set
├── scripts/               verify-pairing.py — the bilingual pairing gate
├── src/
│   ├── norma.scm          core: parse, validate, match, order, render
│   └── session.scm        the declared-scope record: reader and writer
└── tests/                 contract tests, one block per requirement
```

## Commits

- Identity and signing key: see `AGENTS.local.md`; configuration is repo-local.
- A commit message states what the change does, not which files it touched.
- The owner reviews before any push.
