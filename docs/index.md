# astra-norma

English | [中文](index.zh.md)

> Scope-aware delivery of engineering principles to AI agents.

An agent's principles are not a flat list. Some hold only when writing Rust, some
only when writing documentation, some in every situation. astra-norma lets you
write each principle as its own Markdown fragment, declare where it applies, and
have the right subset reach the model at the right time.

## The problem it answers

Three common approaches each pay a price:

- **Keep every rule resident.** The rules that matter are diluted by the ones that
  do not, and the dilution is invisible.
- **Rely on skill triggers.** Delivery becomes a probability, and a miss leaves no
  signal.
- **Split by directory.** The scheme breaks the moment one repository carries more
  than one language.

astra-norma replaces the guesswork with an explicit scope tree. Rules declare
their own scopes, the caller reports which scopes are active, and matching is
deterministic.

## Where active scopes come from

This is the part every other design gets wrong, so it is worth stating plainly.

A working directory, the files a session touched, the shape of its tool calls —
none of these say which project a session is about. Each was measured against
real session records and each fails. The knowledge exists in exactly one place:
the model's own understanding of what it is doing.

So the protocol asks the model to state it, once:

```
[norma-scope: all/dev/lang/rust]
```

An adapter reads that declaration, calls the core, and delivers the text. It never
guesses.

## What it is not

astra-norma is not a knowledge base, not a memory layer, and not a skill system.
It handles one thing: principles. [Boundaries](BOUNDARIES.md) states the split and
why each side matters.

## Read next

| You want to | Read |
|:--|:--|
| Understand how matching works | [Mechanism](SPEC.md) |
| Write a rule file | [Format](FORMAT.md) |
| Connect it to a host | [Integrate](INTEGRATION.md) |
| Embed it in Eutopia | [Component](EUTOPIA.md) |
| Know what it does not do | [Boundaries](BOUNDARIES.md) |

Each page has a Chinese counterpart; the language switcher sits at the top of
every document.
