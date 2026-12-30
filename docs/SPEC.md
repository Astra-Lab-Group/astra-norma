# Specification

English | [中文](SPEC.zh.md)

> How the mechanism works. Field definitions and the validation set are
> authoritative in [FORMAT.md](FORMAT.md).

---

## 1. Role

astra-norma delivers principles to an agent by scope.

| Item | Content |
|:--|:--|
| Input | A set of active scope paths |
| Output | The rules for those scopes, rendered in sections by scope |
| Not responsible for | How active scopes are determined, and how the text enters the host's context |

The third item is excluded deliberately. Determining active scopes depends on
what a host can observe — tool calls, file types, execution phase — and those
differ greatly between harnesses. Keeping it in the core would impose one
working style on every caller.

## 2. Architecture

```
      ┌─────────────────────────────────────────┐
      │  adapter (one per host)                 │
      │  detect_active_scopes() → [path…]       │
      │  deliver(text)                          │
      └───────────────┬─────────────────────────┘
                      │  set of paths
      ┌───────────────▼─────────────────────────┐
      │  core (host-independent)                │
      │  parse → validate → match → order → render │
      └─────────────────────────────────────────┘
```

| Layer | Responsibility | Varies by host |
|:--|:--|:--|
| core | Parsing rules and vocabulary, validation, scope matching, ordering, text rendering | No |
| adapter | Determining active scopes, delivering the result to the host | Yes |

Two adapters exist in scope: Hermes and Astra Harness (AH) — the distribution we
develop — and DeepSeek Harness (DSH), which it builds on. They differ only in this
layer; the core is shared.

**Portability limit.** Whether the same PRINCIPLES set produces identical output
on two hosts depends on whether both adapters compute the same active set. A
shared vocabulary guarantees shared nodes, not shared determination.

## 3. Scopes

### 3.1 Structure

Single root `all`, path-shaped nodes:

```
all
├── dev
│   ├── lang
│   │   ├── rust
│   │   └── python
│   └── git
├── writing
└── ops
```

The full path of `dev` is `all/dev`. Every node is a descendant of `all`.

### 3.2 Matching

```
Injection condition: scope ⊑ (active ∪ {all})
```

A rule is injected when its scope is one of the active scopes, or an ancestor of
one.

| Active set | Rule scope | Injected |
|:--|:--|:--:|
| `all/dev/lang/rust` | `all` | ✅ ancestor |
| `all/dev/lang/rust` | `all/dev` | ✅ ancestor |
| `all/dev/lang/rust` | `all/dev/lang/rust` | ✅ self |
| `all/dev/lang/rust` | `all/dev/lang/python` | ❌ sibling |
| `all/dev/lang/rust` | `all/dev/lang/rust/unsafe` | ❌ descendants are not pulled |
| (empty) | `all` | ✅ always |

**The root is always active**, so an empty active set yields every rule under
`all`. That is a designed floor, not error handling: there is no state in which
nothing is injected.

Descendants are not pulled automatically. A rule that should apply only when
writing `unsafe` code needs a different signal (content matching), not scope
closure.

### 3.3 Multiple scopes

A rule may declare several scopes; the semantics are **or** — any match injects
the rule.

Once matched, **everything is injected and nothing is removed**. A file matched
by two active scopes still appears once, deduplicated by file identity rather
than by scope.

Conflict handling is limited to ordering (deeper first). It performs no
content-level arbitration, because whether two rules genuinely conflict is a
judgement only the model can make. Removing one early discards compatibility it
might have recognised.

## 4. Vocabulary

`SCOPES.scm` is a nested tree defining which scope nodes exist.

- The **master copy** ships with the program and is read-only.
- A deployment layers `SCOPES.local.scm` on top.
- Merge: master ∪ local; on a shared path the local description wins.
- A deployment may **add** nodes. Removal is unsupported — a node with no rules
  under it produces no output, which is equivalent to disabling it.
- Each node SHOULD carry one sentence of description; its absence is a warning,
  not a failure.

Structure is stored as a tree; references use paths. Nesting expresses the
structure, while `scopes:` carries path strings.

## 5. Discovery

- Single path by default, scanned **recursively**.
- Default location: inside the current agent profile directory.
  - Root profile (such as Hermes) → `~/.hermes/norma/`
  - Agents with separate profile directories → `norma/` inside that profile
- **Recommended** shared location: `~/.agents/astra-norma/`, letting several
  agents share one rule set.
- An environment variable overrides the default and takes precedence.
- With multiple paths, they concatenate in declared order and deduplicate by
  `realpath`, so a symlink cannot inject the same file twice.
- A missing default path is skipped silently.

## 6. Ordering and output

```
scope depth descending → same depth by id in byte order
```

Byte order means UTF-8 code point order, **independent of locale**. `LC_COLLATE`
would break reproducibility.

Output is rendered in sections by scope, ordered by id within a section:

```
## Scope: all/dev/lang/rust
- <rule text>
- <rule text>

## Scope: all/dev
- <rule text>
```

`id` never appears in the output. It is an ordering key and an identity, not
something the model needs.

## 7. Validation timing

| Stage | Behaviour |
|:--|:--|
| At load | A hard failure on one file skips that file, logs it, and leaves the host running |
| `norma check` | Any hard failure exits non-zero and lists every problem |

Skip granularity is **per file**. Frontmatter belongs to the whole file, so one
metadata fault makes that file's placement untrustworthy; per-entry tolerance
would only create the illusion that most of it still applies.

The full validation set is in [FORMAT.md](FORMAT.md).

## 8. Boundaries

astra-norma is not a knowledge base, not memory, and not a skill system. It
handles one thing: **principles**.

It does not perform:

- Semantic retrieval (that is a knowledge base)
- Cross-session fact memory (that is the memory layer)
- Loading procedural instructions per task (that is a skill system)
- Machine-decidable enforcement (that is a hook or linter)

When a principle is machine-decidable, the correct arrangement keeps it in two
places: the content layer holds the rule with its reason, and the enforcement
point holds a predicate. The content layer is the source; the gate is an
attached lock. Replacing the content layer with a gate produces a system that
can block but cannot explain why.

## 9. Open items

| # | Item |
|:--|:--|
| 1 | The exact threshold for the `id` soft length limit (currently 64) |
| 2 | Adapter determination details (per host, outside this specification) |
| 3 | Whether audit subcommands beyond `norma check` are needed |
| 4 | A budget mechanism for injected text (a "must-only" mode would introduce discard semantics) |
