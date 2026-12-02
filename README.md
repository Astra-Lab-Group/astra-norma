# astra-norma

English | [中文](README.zh.md)

> Scope-aware delivery of engineering principles to AI agents.

<div align="center">

[![License](https://badgen.net/github/license/Astra-Lab-Group/astra-norma)](LICENSE)
[![Stars](https://badgen.net/github/stars/Astra-Lab-Group/astra-norma)](https://github.com/Astra-Lab-Group/astra-norma)
[![Last commit](https://badgen.net/github/last-commit/Astra-Lab-Group/astra-norma)](https://github.com/Astra-Lab-Group/astra-norma)
[![Star history](https://api.star-history.com/svg?repos=Astra-Lab-Group/astra-norma&type=Date)](https://star-history.com/#Astra-Lab-Group/astra-norma&Date)

</div>

---

## Overview

An agent's principles are not a flat list. Some hold only when writing Rust,
some only when writing documentation, some in every situation. astra-norma lets
you write each principle as its own Markdown fragment, declare where it applies,
and have the right subset reach the model at the right time.

Three common approaches each pay a price. Keeping every rule resident dilutes
the ones that matter with ones that do not. Relying on skill triggers makes
delivery probabilistic, and a miss leaves no signal. Splitting by directory
breaks down as soon as one repository carries more than one language.

astra-norma replaces the guesswork with an explicit scope tree. Rules declare
their own scopes, the caller reports which scopes are active, and matching is
deterministic.

## Names

| Name | What it is |
|:--|:--|
| **PRINCIPLES.md** | A rule fragment. Frontmatter declares scopes, an id and an obligation level; the body carries the rules. |
| **SCOPES.scm** | The scope vocabulary. A strict tree defining which nodes exist. |
| **astra-norma** | The project. Decides which rules go out, and when. |

Callers only ever touch the first two names.

## Architecture

```
adapter/<host>/            core (host-independent)
  detect_active_scopes() →  parse → validate → match → order → render
  deliver(text)           →
```

The core never decides what you are doing. It receives a set of active scope
paths and returns the rules whose scopes are those paths or their ancestors.

Active scopes come from a **declaration the model makes**, not from watching it.
A working directory, the files touched or the shape of a tool call cannot say
which project a session is about — each of those was measured against real
session records and each fails. The one place that knowledge exists is the
model's own understanding, so the protocol asks it to state that understanding
once, in a form the host can read:

```
[norma-scope: all/dev/lang/rust]
```

Corresponding an adapter to each host is therefore small: read the declaration,
call the core, deliver the text. `adapters/hermes/` holds the shell-hook scripts;
`docs/INTEGRATION.md` covers the host that needs a Cordis plugin instead.

## Usage

```sh
norma render all/dev/lang/rust     # rules that apply to those scopes
norma check                        # validate every principle file
```

Both read `SCOPES.scm` and `principles/` under `NORMA_DIR`, which defaults to
`~/.hermes/norma`. `NORMA_SCOPES` points at a different vocabulary file and
`NORMA_PRINCIPLES` at different rule directories, several separated by `:`.

`norma check` exits non-zero on any hard failure. `norma render` prints the
applicable rules grouped by scope, deepest first; it exits zero even when
nothing beyond the root applies, because the root is always active.

## Documentation

| Document | Answers |
|:--|:--|
| [docs/SPEC.md](docs/SPEC.md) | How the mechanism works |
| [docs/FORMAT.md](docs/FORMAT.md) | Field definitions and the validation set |
| [docs/INTEGRATION.md](docs/INTEGRATION.md) | Adapter contract, and what each host supplies |
| [docs/BOUNDARIES.md](docs/BOUNDARIES.md) | What it does not do, and why |

Each document has a Chinese counterpart at `*.zh.md`. The same pages build into
a browsable site:

```sh
make site     # both languages, strict mode
```

## Development

Documents decide tests; tests constrain implementation. Contracts are written
first, tests derive from them, and code satisfies the tests. The order does not
reverse. See [AGENTS.md](AGENTS.md).

```sh
make check    # pairing gate, gate probes, Scheme syntax, contract tests
make test     # contract tests only
```

Requires Guile 3 and Python 3 for the core and the Hermes adapter. The DSH
adapter is a TypeScript package with its own toolchain:

```sh
cd adapters/dsh && pnpm install && pnpm test
```

**The pairing gate is proven by probes, not by a green run.** `make
check-pairing-probes` mutates one side five ways — a table row, a prose
sentence, a heading depth, the language switcher, a fenced block — and requires
the gate to reject each one before restoring the file. A checker written as a
line-by-line pass typically drops table rows from the hashed blocks, so a
table-only edit passes silently; the probes exist to catch that class of bug.

## Licence

AGPL-3.0-or-later — see [LICENSE](LICENSE).
