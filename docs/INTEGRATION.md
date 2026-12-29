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

`AH` names Astra Harness, the distribution we develop; `DSH` names DeepSeek Harness,
which it builds on. They share one prompt layer, so this table treats them as a single
host.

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

## 5. Directory layout

norma keeps three kinds of data, and each has one standard home. A host's
plugin data root is the only writable location the host guarantees survives its
own updates, so everything norma owns lives under it, named after norma and
divided by purpose:

```
<plugin data root>/norma/
├── scope/         the vocabulary
├── principle/     rule files, searched recursively
└── sessions/      one declaration record per session
```

| Host | Plugin data root |
|:--|:--|
| Hermes | `<hermes home>/plugin-data/` — the `plugin_data_dir()` root |
| AH/DSH | `~/.dsh/storages/`, reached through `ctx.storageDomain` |

A host may expose the root as an API rather than a path; the directory shape
still holds, because the API resolves to that shape.

### 5.1 Rules are shared; state is not

`scope/` and `principle/` hold user assets: they are written by hand, reviewed
and versioned. `sessions/` holds a host's runtime state and means nothing
outside the session that produced it.

A machine running several agents benefits from one rule set, so the recommended
location for the first two is a shared directory outside any one deployment:

```
~/.agents/astra-norma/
├── scope/
└── principle/
```

The default is the plugin data root, so a deployment works without configuring
anything. Pointing `NORMA_DIR` at `~/.agents/astra-norma` is an explicit choice
to share, and that choice is never made implicitly — one agent's edit must not
silently change another's rules.

`sessions/` is never shared: it is bound to one host and one session id.

### 5.2 Inside `principle/`

The directory is searched **recursively**, and every `.md` file is a candidate
rule file. Nothing depends on the directory structure: a rule's identity is its
`scope` plus its `id`, so a user may organise files by topic, by team, by
author, or flat.

Two names are deliberately outside that convention:

| Name | Role |
|:--|:--|
| `PRINCIPLES.md` | The external interface: a fixed name other tools read |
| `PRINCIPLES.local.md` | The private half of that interface |

They live beside `principle/`, not inside it. When one appears **inside**
`principle/` it is still loaded — refusing it would break a user who meant it as
a rule file — and a warning names the overlap:

```
warning: principle/PRINCIPLES.md is loaded as a rule file; this name is the
external interface and normally sits beside principle/, not inside it.
```

A `.md` file with no frontmatter is skipped with an info line rather than
rejected. A directory may legitimately hold a `README.md` explaining how it is
organised.

## 6. Session state

Declared scopes live in one file per session:

```
<plugin data root>/norma/sessions/<session-id>.scm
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

### 6.1 What gets injected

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

## 7. Requirements

- Re-evaluate before every turn; cache nothing stale.
- Keep the injected text stable and reproducible, or the prompt cache misses.
- A single failure must not stop the host from starting.
- Output order follows §6 of the specification, never hash-map traversal.

## 8. Host adapters

Two adapters exist. They share the core and differ in three places: how often the
prompt is assembled, which event carries the model's text, and where runtime
state is written.

| | Hermes | AH/DSH |
|:--|:--|:--|
| Injection | `pre_llm_call` returns `{"context": ...}` | `systemPrompt.section({text: fn})` |
| Assembly frequency | once per turn | **once per model step** |
| Declaration source | `on_interim_message`, `post_llm_call` | `session/event` → `assistant/message` |
| Runtime state | `plugin_data_dir("norma")` | `ctx.storageDomain` |
| Isolation | `session_id` | `agent` plus its `scope` |
| Language | Python shell hook | TypeScript Cordis plugin |

The frequency difference matters. Hermes assembles once per turn, so a
declaration made mid-turn needs a second event — `on_interim_message` — to land
before the turn ends. DSH assembles once per step and appends an
`assistant/message` event on every step, so a declaration is visible on the next
step with no compensation.

### 8.1 Hermes

Two shell-hook scripts, declared in the profile's `config.yaml`:

```yaml
hooks:
  pre_llm_call:
    - command: "<astra-norma>/adapters/hermes/norma-inject.py"
      timeout: 10
  on_interim_message:
    - command: "<astra-norma>/adapters/hermes/norma-scope.py"
      timeout: 10
  post_llm_call:
    - command: "<astra-norma>/adapters/hermes/norma-scope.py"
      timeout: 10
```

Shell hooks are configuration, not a plugin install: `hermes hooks list` shows
them, and the first run of each command asks for consent once.

State is written under `plugin_data_dir("norma")`. A shell hook runs as a
subprocess and cannot call that function, so it resolves the same path from
`HERMES_HOME`; the two must agree, and the CLI owns every read and write.

### 8.2 AH/DSH

One Cordis plugin registers a prompt section per agent:

```ts
agent.ctx.inject(['systemPrompt'], (scope) => {
  scope.systemPrompt.section({
    name: 'norma:principles',
    order: scope.systemPrompt.getSectionOrder('NORMA_PRINCIPLES'),
    interpolate: false,
    text: () => renderFor(agent),
  })
})
```

`text` is a function, so it runs at every assembly with no cache to invalidate.
`interpolate: false` keeps `{{…}}` in a rule from being read as a prompt
variable.

Declarations arrive through the session event stream:

```ts
ctx.on('session/event', (session, event) => {
  if (event.type !== 'assistant/message') return
  const text = event.data.message.content
    .flatMap(block => (block.type === 'text' ? [block.text] : []))
    .join('')
  // the same `[norma-scope: …]` protocol the Hermes adapter reads
})
```

Every step appends an `assistant/message` event before its tool calls run, so a
declaration lands before the next assembly.

State lives under the host's plugin data root, and **the CLI is its only
writer**: the adapter passes `NORMA_PLUGIN_DATA` and never touches the record
itself. `storageDomain` is not a dependency of this plugin — a value it declared
but never read would make the host wait for a service the adapter does not use,
and a subprocess cannot reach that API anyway.

The root is the host's, so its path, profile binding and backend remain the
host's decision; norma only names a subdirectory inside it.

### 8.3 The adapter package

The DSH adapter is a package in this repository, at `adapters/dsh/`, because it
is one component of one project rather than a separate product:

```
adapters/
├── hermes/          shell-hook scripts (Python)
└── dsh/             Cordis plugin (TypeScript)
    ├── package.json
    ├── tsconfig.json
    └── src/index.ts
```

Installing it into a profile:

```sh
dsh plugin --profile <name> add file:<astra-norma>/adapters/dsh
```

Three things the plugin must not do:

| Must not | Because |
|:--|:--|
| Reimplement scope matching | The core is the only implementation; two would diverge |
| Hold a cached rendering | The host assembles per step; a stale buffer defeats the point |
| Fail the assembly | A missing vocabulary or an unreadable rule must degrade to the root rules, not break the prompt |

The adapter shells out to the CLI with the same command surface the Hermes
adapter uses. A missing `guile` is reported once per process and treated as no
declaration — the session then receives the root rules, which is the same
outcome as a session that never declared anything.

## 9. Implementation checklist

- [ ] Reads the declaration from both the mid-loop text and the final text
- [ ] Rejects a declaration naming a path outside the vocabulary, keeping the previous value
- [ ] Injects the vocabulary tree when no declaration exists
- [ ] Prompts to declare once per session, not every turn
- [ ] Names the current scopes in the injected text
- [ ] Writes session state through Guile, never by parsing Scheme in the adapter
- [ ] A per-file validation failure does not interrupt the host
- [ ] Logs record declarations, rejections, and vocabulary description overrides
