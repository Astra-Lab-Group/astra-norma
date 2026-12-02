# Format

English | [中文](FORMAT.zh.md)

> Two files: `PRINCIPLES.md` for rules and `SCOPES.scm` for the vocabulary.
> This document defines them authoritatively; the mechanism is in
> [SPEC.md](SPEC.md).

---

## 1. PRINCIPLES.md

### 1.1 Structure

YAML frontmatter plus a Markdown body.

```markdown
---
scopes:
  - all/dev/git
id: git.commit-identity
level: must
---

[MUST] Verify the repository's user.name, user.email and signingkey before committing.
[MUST] Never commit under an agent identity.

[SHOULD] Write the commit message as what the change does, not which files it touched.
```

### 1.2 Fields

| Field | Required | Values | Change kind |
|:--|:--:|:--|:--|
| `scopes` | ✅ | One or more vocabulary paths | Scope change |
| `id` | ✅ | `<scope leaf>.<topic>` | Identity and ordering change |
| `level` | ✅ | `must` / `should` / `may` / `unspecified` | Obligation change |

#### `scopes`

- Every value must exist in `SCOPES.scm`.
- Multiple values mean **or**: any match injects the rule.
- A repeated value in one file is a warning.

#### `id`

Shape: `<scope leaf>.<topic>`, for example `git.commit-identity` or
`rust.unsafe-policy`.

The character set follows Linux path convention:

```
^[a-z0-9]+(-[a-z0-9]+)*(\.[a-z0-9]+(-[a-z0-9]+)*)*$
```

- Lowercase `a-z`, digits `0-9` and `-` only; `.` separates segments.
- Uppercase, spaces, underscores, non-ASCII and leading or trailing `-` are
  rejected.
- It exists in frontmatter only and **never appears in the body**.

**First-segment rule.** The first segment of `id` must be one of the leaf
segments of this file's `scopes`.

| scopes | id | Result |
|:--|:--|:--|
| `[all/dev/git]` | `git.commit-identity` | ✅ |
| `[all/dev/lang/rust]` | `rust.unsafe-policy` | ✅ |
| `[all/dev/lang/rust]` | `git.commit-identity` | ❌ first segment not in scopes |
| `[all/dev/git, all/dev/lang/rust]` | `git.commit-identity` | ✅ matches one |

On a multi-scope file the id can only name one of them. That is deliberate: id
carries ordering and identity, not placement — `scopes` expresses placement in
full.

**Uniqueness.** The load identity is `(scope, id)`. The same `id` may appear
under different scopes.

**Changing an `id` is a behaviour change.** It moves the rule in the ordering and
appears in an audit record as one rule disappearing and another appearing.
Changing an id therefore requires a deliberate decision by the owner, an audit
or an RSI process — never a side effect of editing.

#### `level`

Describes the obligation of **the file as a whole**. It does not constrain the
wording of individual entries.

| Value | Meaning | Author's position |
|:--|:--|:--|
| `must` | Obligatory throughout | I am certain it must be followed |
| `should` | Recommended throughout | I am certain it ought to be followed |
| `may` | Optional throughout | I am certain it is optional |
| `unspecified` | Unspecified | I cannot judge how important it is |

**`unspecified` is an extension.** The keywords defined by RFC 2119 are `MUST`,
`MUST NOT`, `REQUIRED`, `SHALL`, `SHALL NOT`, `SHOULD`, `SHOULD NOT`,
`RECOMMENDED`, `MAY` and `OPTIONAL`; all of them impose an obligation. The RFC
expresses "no requirement" by not using a keyword at all. This project makes
that state explicit at file level so a forgotten field is caught by validation
instead of being read as "unimportant".

**`level` need not agree with the entry keywords.** A `must` file may contain
entries that apply under different conditions, including `[MAY]` entries: one
specification can carry different entries for our own projects and for upstream
projects while remaining obligatory as a whole. That is legitimate, so no
consistency check runs.

### 1.3 Body

Mark each entry or section with an RFC 2119 keyword in capitals, placed **before**
the entry:

```markdown
[MUST] Verify the repository's user.name, user.email and signingkey.

### Upstream projects

[MAY] When contributing upstream, follow the commit conventions declared in the upstream CONTRIBUTING file.
```

| Keywords | Strength |
|:--|:--|
| `MUST` / `MUST NOT` / `REQUIRED` / `SHALL` / `SHALL NOT` | Absolute |
| `SHOULD` / `SHOULD NOT` / `RECOMMENDED` | Deviation needs a reason and a weighing of consequences |
| `MAY` / `OPTIONAL` | Optional |

- Only **capitals** carry the normative meaning (RFC 8174: lowercase forms read
  as ordinary English).
- A mark may cover a single entry or a whole section beneath a `###` heading.
- Chinese bodies use the same English keywords rather than a parallel set.

Body writing requirements:

| Requirement | Why |
|:--|:--|
| Imperative plus reason | The reader learns what to do and why |
| Criteria first | The reader can judge applicability on the spot |
| A counter-example | Positive examples are misread; counter-examples mark the boundary |
| State where it does not apply | Prevents over-generalisation |
| Remove anything that changes no action | History and commentary drown the rule |

Test: **after reading this passage, would the next execution differ?** If not,
delete it.

## 2. SCOPES.scm

### 2.1 Shape

A nested s-expression tree. Each node is `(segment "description")` with children
nested inside.

```scheme
;; SCOPES.scm — scope master copy
(all "Principles that hold in every context"
  (dev "All development work"
    (lang "Programming languages"
      (rust "Rust projects")
      (python "Python projects")
      (csharp "C# projects"))
    (git "Version control")
    (container "Containers and images"))
  (writing "Documents and writing"
    (doc "Technical documentation")
    (presentation "Presentations"))
  (ops "Operations and infrastructure"
    (network "Networking")
    (credential "Credential management")))
```

- Single root `all`.
- A path follows from nesting position rather than from a string repeated inside
  the node.
- References use dot-separated paths: `all/dev/lang/rust`.

### 2.2 Master and local

| File | Owner | Writable |
|:--|:--|:--|
| `SCOPES.scm` | Ships with the program | ❌ read-only |
| `SCOPES.local.scm` | The deployment | ✅ |

Merge: master ∪ local.

| Case | Behaviour |
|:--|:--|
| Local adds a node | Takes effect |
| Local declares an existing path | The local description wins; an **info** log line |
| Local wants to remove a node | Unsupported; with no rules beneath it, the node produces no output |

Overriding a description is allowed because descriptions serve reading only;
what determines behaviour is whether the path exists.

### 2.3 Descriptions

Each node SHOULD carry one sentence. Its absence produces a warning and does not
block.

The description is a node's only self-documentation. There is no date field and
no rationale field; change history lives in git, matching the rule that
documents carry no changelog.

### 2.4 Structural guarantees

- Nesting makes a **cycle** impossible by construction, so no cycle detection is
  needed.
- A repeated path still needs checking.

## 3. Validation

### 3.1 Hard failures

A hard failure on one file skips that file and logs it while the host keeps
running; under `norma check` it exits non-zero.

| # | Check |
|:--:|:--|
| 1 | Frontmatter parses |
| 2 | `scopes` exists and is non-empty |
| 3 | `id` exists |
| 4 | `level` exists and holds one of the four values |
| 5 | Every scope exists in the vocabulary |
| 6 | `id` matches the naming pattern |
| 7 | `id` first segment is one of this file's scope leaves |
| 8 | No duplicate `id` within one scope |
| 9 | The body is non-empty |
| 10 | No repeated path in the vocabulary |
| 11 | Both directions hold: first segment in scopes, and every scope in the vocabulary |

### 3.2 Warnings

| Item | Output |
|:--|:--|
| `scopes` repeats a value in one file | Warning |
| A vocabulary node lacks a description | Warning |
| `id` longer than 64 characters | Warning — id carries identity; topic description belongs in the body |
| File reachability or a symlink cycle | Warning — prepares for multi-path deployments |
| Local overrides a master description | **Info** |

### 3.3 Deliberately not checked

| Item | Reason |
|:--|:--|
| Agreement between `level` and entry keywords | Upstream exceptions are legitimate; a machine cannot judge |
| Rule quality or wording | Belongs to review |
| Whether scope assignment makes sense | A design judgement |
| Semantic duplication or conflict between rules | Not decidable from format |

## 4. Session record

The adapter stores the scopes an agent has declared for one session. The record
is small and rewritten whole on each declaration, so Scheme is its storage
format and Guile owns both reading and writing. An adapter never parses it.

Location:

```
<plugin data root>/norma/sessions/<session-id>.scm
```

The plugin data root is the host's own writable directory for plugin state —
`plugin_data_dir()` on Hermes, `ctx.storageDomain` on AH/DSH. INTEGRATION §5
defines the full layout; this record is the only part of it a host owns.

Shape:

```scheme
(session
  (schema 1)
  (session-id "20261202_115958_b27fbbbb")
  (scopes ("all/dev/lang/rust" "all/dev/git"))
  (declared-at "2026-12-02T19:10:00+08:00"))
```

| Field | Required | Meaning |
|:--|:--:|:--|
| `schema` | ✅ | Record format version; `1` for this document |
| `session-id` | ✅ | The host's session identifier, opaque to norma |
| `scopes` | ✅ | Declared scope paths, in declaration order; may be empty |
| `declared-at` | ✅ | ISO 8601 timestamp of the last accepted declaration |

Rules:

- **The document head shares no name with its fields.** `session` is the
  document, `scopes` is a field; a one-scope record must still read as a
  collection rather than as a single value. A reader that keys on list arity
  reads a one-element collection as empty.
- **`scopes` is ordered.** Declaration order is preserved; the renderer sorts by
  depth, so the record itself does not need to.
- **An empty `scopes` list is valid** and means no declaration exists yet.
- **A write is atomic.** Serialise, read the result back through the reader, then
  replace the file. A writer that can emit a document its own reader rejects
  turns a bad write into a failure on the next run, when nobody is watching.
- **A rejected declaration writes nothing.** The previous record stays as it was.

## 5. Complete example

```markdown
---
scopes:
  - all/dev/git
id: git.commit-identity
level: must
---

[MUST] Verify the repository's `user.name`, `user.email` and `signingkey`.

The three must agree. A signature shown as `Unverified` usually means
`user.email` does not match the GPG key's uid — check those two before
suspecting the key.

[MUST] Never commit under a tool or automation identity.

Commit identity is attribution evidence. A non-human identity makes the history
untraceable to a responsible person, and once pushed it is hard to correct
cleanly.

### Upstream projects

[MAY] Follow the commit conventions declared in the upstream `CONTRIBUTING`
file when contributing upstream.
```
