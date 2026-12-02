#!/usr/bin/env python3
"""Inject the rules for a session's declared scopes.

Reads a `pre_llm_call` payload on stdin and writes `{"context": ...}` on stdout,
which the host prepends to the user message of the turn about to run.

Two shapes, per INTEGRATION §5.1:

    no declaration   the vocabulary tree, plus one prompt to declare
    declared         the rendered rules, plus a trailing line naming the
                     current scopes and their age

The trailing line is the only place a stale declaration is visible to the model,
which is what lets it correct itself without being reminded.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone

import norma_hook


def age_label(declared_at: str) -> str:
    """Elapsed time since DECLARED_AT, in the shortest useful unit."""
    stamp = declared_at.strip()
    # The record writes `+0800`; fromisoformat in older interpreters wants a
    # colon. Normalise rather than special-case, so one parser serves both.
    if len(stamp) > 5 and (stamp[-5] in "+-") and ":" not in stamp[-5:]:
        stamp = f"{stamp[:-2]}:{stamp[-2:]}"
    try:
        declared = datetime.fromisoformat(stamp)
    except ValueError:
        return "declared"
    if declared.tzinfo is None:
        declared = declared.replace(tzinfo=timezone.utc)
    minutes = max(0, int((datetime.now(timezone.utc) - declared).total_seconds() // 60))
    if minutes < 60:
        return f"declared {minutes}m ago"
    hours = minutes // 60
    if hours < 24:
        return f"declared {hours}h ago"
    return f"declared {hours // 24}d ago"


def declared_at_for(session: str) -> str:
    """The record's timestamp for SESSION, or an empty string."""
    result = norma_hook.call("session", "declared-at", session)
    if result.returncode != 0:
        return ""
    return result.stdout.strip()


def undeclared_context(vocabulary: list[str]) -> str:
    lines = [
        "[norma] No scope declared. Name the ones that apply, then continue:",
        "[norma-scope: <path>[, <path>...]]",
        "",
        "Vocabulary:",
    ]
    lines.extend(f"  {line}" for line in vocabulary)
    return "\n".join(lines)


def empty_scopes(scopes: list[str]) -> list[str]:
    """Declared scopes that contributed no rules of their own.

    A scope is empty when the renderer produced no section for it. Descendants
    are never pulled, so a parent node declared while every rule lives under its
    children is empty too — and that is the case worth naming, because the
    declaration looks like it took effect and did nothing.
    """
    rendered = norma_hook.call("render", *scopes)
    if rendered.returncode != 0:
        return []
    sections = {
        line.split(":", 1)[1].strip()
        for line in rendered.stdout.splitlines()
        if line.startswith("## Scope:")
    }
    return [s for s in scopes if s not in sections]


def declared_context(session: str, scopes: list[str]) -> str:
    rendered = norma_hook.call("render", *scopes)
    body = rendered.stdout.rstrip() if rendered.returncode == 0 else ""
    age = age_label(declared_at_for(session))
    trailer = (
        f"[norma] Scope: {', '.join(scopes)} ({age}). Restate with "
        "[norma-scope: ...] if this no longer applies."
    )
    empty = empty_scopes(scopes)
    if empty:
        # A declaration that changed nothing has to say so. Without this line
        # the model cannot tell a working declaration from a no-op, because both
        # render the same root section.
        trailer = (
            f"[norma] Scope: {', '.join(scopes)} ({age}).\n"
            f"        No rules for {', '.join(empty)}. Restate with "
            "[norma-scope: ...] to correct this."
        )
    return f"{body}\n\n{trailer}".strip()


def main() -> int:
    payload = norma_hook.read_payload()
    session = norma_hook.session_id(payload)

    scopes: list[str] = []
    if session:
        result = norma_hook.call("session", "get", session)
        if result.returncode == 0:
            scopes = [line for line in result.stdout.splitlines() if line.strip()]

    if scopes and session:
        context = declared_context(session, scopes)
    else:
        context = undeclared_context(norma_hook.vocabulary_lines())

    norma_hook.emit({"context": context})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
