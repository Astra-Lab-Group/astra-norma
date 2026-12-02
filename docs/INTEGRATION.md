# Integration

English | [中文](INTEGRATION.zh.md)

> How to attach norma to a host. The core is host-independent: it takes active
> scopes and returns rules. Everything in this document is about where those
> scopes come from and how the text reaches the model.

---

## 1. Two halves

```
detect_active_scopes() -> [ "all/dev/lang/rust", ... ]
deliver(text) -> void
```

| Half | Question it answers | Who can supply it |
|:--|:--|:--|
| `detect_active_scopes()` | What is active now | The model, through an explicit declaration |
| `deliver(text)` | How the text enters the context | A host hook; a tool call when no hook exists |

The first half is the hard one, and §2 states why.

## 2. Active scopes come from a declaration, not from observation

Whether an agent is working on `astra-norma` or on a bare knowledge question
cannot be derived from the working directory, from file types, or from the shape
of its tool calls. Each of those signals was measured against real session
records and each fails:

| Signal | Why it fails |
|:--|:--|
| Working directory | The process directory survives across tasks and is often unrelated to the current one |
| Files read | A session may write into a repository it never read, and read many it never touches |
| Files written | Seen only after the write that the rules were supposed to constrain |
| Tool call shapes | Shell commands and file edits appear in every kind of work |
| Task classification by a model | A second inference for a decision the working model already holds |

The one place that knowledge exists is the model's own understanding of what it
is doing. So the protocol asks it to state that understanding, once, in a form
the host can read:

```
[norma-scope: all/dev/lang/rust]
[norma-scope: all/dev/lang/rust, all/dev/git]
```

An adapter therefore never guesses. It reads a declaration, validates it against
the vocabulary, and records it.

### 2.1 Where the vocabulary comes from

The model can only name scopes it can see, so the adapter injects the
vocabulary tree on every turn where no declaration is known. The tree is small
by construction — a scope path per line — and it disappears from injection once
a declaration exists.

## 3. Failure behaviour

Three states, each with a defined result. None of them is an error the host must
handle.

| State | Injection | Log |
|:--|:--|:--|
| No declaration yet | Every rule under `all`, plus one prompt to declare | Info, once per session |
| Declaration with a path outside the vocabulary | **The whole declaration is rejected**; previous value kept | Error, naming the path |
| Declaration accepted | Rules for the declared scopes | Info, naming the scopes |

Rejecting a declaration whole rather than in part is deliberate: a partial
acceptance looks like success to the model, and the rules it silently lost are
the ones nobody notices missing.

The prompt to declare appears once. A declaration that repeats the current value
is a no-op and writes nothing.

### 3.1 Declaration replaces, never merges

A later declaration in the same session **replaces** the previous one. The model
restating its scopes is usually correcting itself, and a merge would leave the
old value behind with no way to remove it.

Within one turn, a declaration seen mid-loop takes effect for that turn's
remaining iterations; a declaration in the final text is recorded for the next
turn.

## 4. Delivery

| Host | Mechanism | Automatic |
|:--|:--|:--:|
| Hermes | Shell hook on `pre_llm_call` returning `{"context": ...}` | yes |
| AH/DSH | Its stable prompt layer | yes |
| Any host with tool calling | A `norma` tool whose description advertises the vocabulary | no — the model calls it |

The third row is the portable one: it needs nothing from the host beyond tool
calling, and it fails visibly, because a missing call is visible rather than a
silent absence of rules.

Shell hooks are configuration, not a plugin: the `hooks:` block in a profile's
`config.yaml` runs a script as a subprocess and reads JSON from its stdout. A
deployment that prefers no hook at all falls back to the tool.

## 5. Session state

Declared scopes live in one file per session:

```
~/.local/state/norma/sessions/<session-id>.scm
```

```scheme
(session
  (schema 1)
  (session-id "20261202_115958_b27fbbbb")
  (scopes ("all/dev/lang/rust" "all/dev/git"))
  (declared-at "2026-12-02T19:10:00+08:00"))
```

The file is small and rewritten whole on each declaration, so Scheme is the
storage format and Guile owns both reading and writing. An adapter passes a
session id and a scope list to `norma session set`; it does not parse Scheme.

The injected text names the current scopes, so the model can notice when they no
longer match:

```
Scope: all/dev/lang/rust, all/dev/git (declared 12m ago)
```

The age is measured from `declared-at`, which the record already holds. It is
deliberately elapsed time rather than a turn count: a host's turn identifier is
opaque to norma, so counting turns would mean keeping a second counter that can
drift from the record.

That line is what lets the model correct itself. Without it the model has no way
to see that a declaration has gone stale, because nothing else reports the
current value.

### 5.1 What gets injected

Two shapes, chosen by whether a declaration exists.

No declaration:

```
[norma] No scope declared. Name the ones that apply, then continue:
[norma-scope: <path>[, <path>...]]

Vocabulary:
  all                 Principles that hold in every context
  all/dev             All development work
  all/dev/lang/rust   Rust projects
  ...
```

With a declaration:

```
## Scope: all/dev/lang/rust
<rules for that scope>

## Scope: all/dev
<rules for that scope>

[norma] Scope: all/dev/lang/rust (declared 12m ago). Restate with
[norma-scope: ...] if this no longer applies.
```

The vocabulary is listed only in the undeclared shape. Once a declaration
exists the model has named its scopes, so repeating the whole tree every turn
would spend context on a list it just used.

The trailing line always names the current scopes and their age. It is the only
place a stale declaration is visible.

A declared scope that contributed no rules is named in that trailer:

```
[norma] Scope: all/writing, all/dev/git (declared 4m ago).
        No rules for all/writing. Restate with [norma-scope: ...] to correct this.
```

Without that sentence the two cases look identical to the model — declaring a
scope that has rules, and declaring one that has none — because both produce the
same `## Scope: all` section. A declaration that changes nothing must say so,
or the model keeps believing it took effect.

This matters most for a parent node. Descendants are never pulled, so declaring
`all/writing` when every rule lives under `all/writing/doc` yields nothing but
the root rules. Naming the empty scope is what tells the model its declaration
was too coarse.

## 6. Requirements

- Re-evaluate before every turn; cache nothing stale.
- Keep the injected text stable and reproducible, or the prompt cache misses.
- A single failure must not stop the host from starting.
- Output order follows §6 of the specification, never hash-map traversal.

## 7. Path resolution

```
environment variable (when set) > in-deployment default > recommended shared path (never automatic)
```

| Deployment shape | Default path |
|:--|:--|
| Root profile (such as Hermes) | `~/.hermes/norma/` |
| Separate profile directories | `<profile dir>/norma/` |
| Recommended (shared across agents) | `~/.agents/norma/` — **set explicitly, no fallback** |

The recommended path is not the default, so sharing stays an explicit choice: by
default each agent is independent, and one edit cannot silently affect them all.

## 8. Implementation checklist

- [ ] Reads the declaration from both the mid-loop text and the final text
- [ ] Rejects a declaration naming a path outside the vocabulary, keeping the previous value
- [ ] Injects the vocabulary tree when no declaration exists
- [ ] Prompts to declare once per session, not every turn
- [ ] Names the current scopes in the injected text
- [ ] Writes session state through Guile, never by parsing Scheme in the adapter
- [ ] A per-file validation failure does not interrupt the host
- [ ] Logs record declarations, rejections, and vocabulary description overrides
