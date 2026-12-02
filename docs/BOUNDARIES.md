# Boundaries

English | [中文](BOUNDARIES.zh.md)

> This document exists to prevent misuse. astra-norma handles one thing:
> **principles**. Treating it as a general resident layer makes it slow and hard
> to maintain, and then it gets replaced.

---

## 1. What it does not do

| Not this | Use instead |
|:--|:--|
| Semantic retrieval | A knowledge base or RAG |
| Cross-session fact memory | The memory layer (memory files or a memory service) |
| Loading procedural instructions per task | A skill system |
| Machine-decidable enforcement | A hook, linter or gate |
| Recording and replaying episodes | Session history |

## 2. Why the split runs here

Three information kinds, three read mechanisms, none a substitute for another:

| Kind | Content | When needed | Mechanism |
|:--|:--|:--|:--|
| **Principle** | Must be followed | Always, within its scope | Scope injection (this project) |
| **Procedure** | How to do something | Once you know the task | Load on demand |
| **Knowledge** | What is true | When you think to look | Semantic retrieval |

Putting knowledge in the principle layer makes it occupy every turn's context
without gaining retrieval. Putting principles in the knowledge layer turns them
into suggestions, because retrieval is not guaranteed to happen.

## 3. Working with a gate

When a principle is machine-decidable, the correct arrangement keeps it in two
places:

| Location | Content | Role |
|:--|:--|:--|
| Content layer (PRINCIPLES here) | Rule text with its reason and exceptions | Source; readable, auditable, explains why |
| Enforcement point (hook, linter, gate) | A decidable predicate | Lock; does not rely on compliance |

**The content layer is the source and the gate is an attached lock.** Replacing
the content layer with a gate produces a system that can block but cannot
explain: when someone stopped by it asks why, nothing can answer.

The reverse arrangement — content without a gate — relies on compliance. That is
acceptable as long as the loss from a violation is visible.

## 4. Preconditions

astra-norma assumes three things:

1. **Rules can be classified by where they apply.** If most rules cannot say when
   they apply, the scope model becomes a burden compared with one resident file.
2. **The host can evaluate before every turn.** This requires an access point
   into context assembly.
3. **The rule set stays within a workable size.** Its purpose is to replace the
   dilution caused by keeping everything resident, not to replace retrieval. A
   rule set that grows to where retrieval is cheaper contains content that
   belongs in a knowledge base.

## 5. What it does not solve

| Problem | Note |
|:--|:--|
| Whether a rule is well written | A semantic quality question answered by review and measurement |
| Whether active scopes are determined correctly | The adapter's responsibility; this project only consumes the result |
| Whether a rule is actually followed | Injection guarantees presence, not execution |
| Whether the rule set has aged | Needs periodic audit; missing descriptions raise a warning |

**Injection guarantees reachability, not compliance.** A rule correctly injected
but not followed is a separate problem — unclear expression, context interference
or insufficient judgement — and needs different means. Treating it as a norma
defect leads to technical solutions to a problem that is not technical.
