# Norma in Eutopia

English | [中文](EUTOPIA.zh.md)

Delivers working principles to the context, in layers. A principle is what reaches the
context; norma is what puts it there.

## Scope

This document fixes `eutopia-norma`: what it delivers, how a scope is determined, and what
it deliberately does not do. It does not fix how a prompt is assembled — that is
`eutopia-system-prompt`'s — nor how a skill is loaded, which is `eutopia-skill`'s. It does
not fix where a principle is stored, which is a value of configuration.

## What it delivers

A body of working principles, delivered in layers rather than as one document.

**A layer exists so that a principle can be replaced without restating the ones it depends
on** — the same reason a component is a component. A document that mixes two subjects
cannot be replaced without deciding what to keep, which is why norma does not deliver one.

**A principle is not a step, and neither is a fact.** What must be followed is delivered in
layers; how to do something is a skill; what is true is retrieved. The split runs where the
reading mechanism changes, not where the subject matter changes.

**`eutopia-norma` is the tool; what it delivers is a body of working principles.** The name
is the component's, not the content's.

## How a scope is determined

The component reads the declaration the protocol carries, validates it against the
vocabulary, and contributes what that declaration selects. Where a declaration comes from,
and why no other signal can stand in for it, is [the core's to say](index.md).

**A declaration is accepted whole or refused whole.** A partial acceptance looks like
success to the model, and the rules it silently lost are the ones nobody notices missing.
A later declaration replaces the earlier one rather than merging with it: a model restating
its scopes is usually correcting itself, and merging would leave the old value in place with
no way to remove it.

**Where no declaration is known, the vocabulary tree is contributed instead** — small by
construction, a scope path per line — and it disappears from injection once a declaration
exists.

## Preconditions and postconditions

| Precondition | Postcondition |
|:--|:--|
| A declaration names the active scopes | The rules for those scopes are delivered |
| No declaration is known | The vocabulary tree is injected instead |
| A scope is one of the active scopes, or an ancestor of one | Its rules are delivered |
| A scope is neither | Its rules are not delivered |
| The root | Always active: an empty active set yields everything beneath it |
| A declaration arrives | It replaces the earlier one, not merges with it |

## Where the contribution goes

**The contribution is two parts, and where each goes is the point.**

A scope is not stable for a session: the model restates its scopes as the work moves, and
every restatement changes what they select. A prompt cache matches a prefix, and that prefix
runs from the prompt's first token through every message that came before. Text that changes
mid-session therefore cannot sit in the prompt at all: changing it would make everything
after it — the whole conversation — a different prefix.

| Part | Goes | Holds | Changes when |
|:--|:--|:--|:--|
| `norma-principles` | the prompt, early | the root's principles, or the vocabulary tree when nothing is declared (`norma-vocabulary`) | a principle changes |
| `norma-turn-text` | the current turn, after the messages | the principles the declared scopes select | the declaration changes |

A restated scope rewrites the turn and leaves every cached byte before it untouched.

## What this component does not do

It does not assemble a prompt. It adds to the context; the assembler reads from it.

It does not decide what a principle is. A principle is a value the deployment supplies;
norma delivers it, and the layer it belongs to is norma's to choose, not its content's.

It does not retrieve anything. Retrieval is a different mechanism with a different guarantee
— a principle that must be followed is always in context, while a fact is there only when
something prompts a lookup.

## Composition

`norma` is named in the composition alongside the assembler it contributes to, so a
deployment that pins its channels and stops — one that records nothing — carries no
principle layer.

## The obligation it carries

The layer this belongs to is necessary: a complete agent is given principles to follow.
`norma` ships with the harness, and it has no "disabled" configuration — a deployment that
records nothing delivers no principles, rather than switching the component off.
