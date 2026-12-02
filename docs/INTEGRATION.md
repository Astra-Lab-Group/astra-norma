# Integration

English | [中文](INTEGRATION.zh.md)

> How to implement an adapter for a new harness. The core is host-independent;
> integration answers two questions — **what is active now**, and **how does the
> text get in**.

---

## 1. Adapter contract

```
detect_active_scopes() -> [ "all/dev/lang/rust", ... ]
deliver(text) -> void
```

One adapter implements both. They are not split across components, because in
most hosts they come from the same integration point: whatever can tell what is
happening is usually what can inject on every turn.

| Method | Responsibility |
|:--|:--|
| `detect_active_scopes()` | Return active scope paths; an empty list when nothing can be determined |
| `deliver(text)` | Place the rendered text into the host's context |

**An empty list is valid.** The core adds `all` to the active set, so the output
is never empty — there is no state in which nothing is injected.

## 2. Determining active scopes

There is no universal answer, because each host observes different things. The
following signal sources and their reliability are known:

| Signal | Reliability | What it reflects | When it fails |
|:--|:--|:--|:--|
| Working directory or repository | Certain | Which project | Session spans projects; directory unrelated to the work |
| Recently edited file types | Certain | What material is being touched | A session covering several languages leaves gaps |
| Tool call shapes | Certain | Which operation is running | Tools are generic: file access and shell commands appear in any kind of work |
| Execution phase or mode | Certain where the host has one | Which stage you are in | A wrong phase lands in the wrong place |
| Task classification (model judgement) | Probabilistic | Which kind of work | **Fails silently** |

**Rule: prefer a certain signal over a probabilistic one.**

Tool calls are the classic trap. Writing documentation, planning and debugging
all run shell commands, and all may edit Markdown. Guessing "work type" from
tools misclassifies among those three repeatedly.

### 2.1 Errors cost asymmetrically

| Direction | Consequence |
|:--|:--|
| Under-detecting (missing a scope) | Rules that should apply do not arrive, **with no signal** |
| Over-detecting (adding an extra scope) | The context grows, **visibly** |

An adapter therefore **leans towards over-detection**: when unsure, report the
ancestor node (such as `all/dev`) as well. Over-injection costs context budget;
under-injection costs silent failure.

A practical mapping:

```
Specific language unclear  → report all/dev
Editing a .rs file         → report all/dev and all/dev/lang/rust
Nothing determinable       → return empty (the core still injects all)
```

The second line keeps both the ancestor and the specific node, because rules may
hang at either level.

### 2.2 Non-programming work

| Work | Available signal |
|:--|:--|
| Writing documentation | Editing `.md` or `.tex`, with no build action |
| Operations | SSH, service management, container commands |
| Planning and thinking | **Almost no reliable signal** |

The last case cannot be distinguished from behaviour, and it comes with all
kinds of tool calls. The workable treatment is **not to subdivide it**: report
the ancestor node so the general principles are present. Do not design a
heuristic for it — that introduces a component which fails silently all the
time.

## 3. Delivery

`deliver(text)` depends on the host's injection point:

| Host | Injection point |
|:--|:--|
| Hermes | The per-turn LLM call hook (an external drop-in directory works too) |
| AH/DSH | The stable layer of prompt assembly |

Requirements:

- Re-evaluate before every turn; cache nothing stale.
- Keep the injected text stable and reproducible, or the prompt cache misses.
- A single failure must not stop the host from starting.

## 4. Default path resolution

```
environment variable (when set) > in-deployment default > recommended shared path (never automatic)
```

| Deployment shape | Default path |
|:--|:--|
| Root profile (such as Hermes) | `~/.hermes/norma/` |
| Separate profile directories | `<profile dir>/norma/` |
| Recommended (shared across agents) | `~/.agents/norma/` — **set explicitly, no fallback** |

The recommended path is not the default so sharing stays an explicit choice: by
default each agent is independent, and one edit cannot silently affect them all.

## 5. Implementation checklist

- [ ] `detect_active_scopes()` returns an empty list when nothing is determinable, never raises
- [ ] Reports the ancestor node when unsure rather than omitting
- [ ] `deliver()` re-evaluates every turn
- [ ] Output order is stable, never dependent on hash-map traversal
- [ ] A per-file validation failure does not interrupt the host
- [ ] Logs record which files loaded, which were skipped, and which descriptions were overridden
