#!/usr/bin/env python3
"""Record the scopes an agent declares.

Reads a hook payload on stdin, extracts `[norma-scope: ...]` declarations from
the assistant text it carries, and hands them to `norma session set`, which
validates against the vocabulary and writes the record.

Two host events feed this script; both carry the model's own text:

    on_interim_message  text seen mid-loop, so a declaration lands in the same turn
    post_llm_call       assistant_response at turn end, the fallback path

A declaration is accepted whole or refused whole. A partial acceptance looks
like success to the model, and the rules it lost are the ones nobody notices
missing — INTEGRATION §3.
"""

from __future__ import annotations

import re
import sys

import norma_hook

DECLARATION = re.compile(r"\[norma-scope:\s*([^\]]*)\]")


def declarations(text: str) -> list[list[str]]:
    """Every declaration in TEXT, in the order it appears.

    A later declaration replaces an earlier one, so the caller uses the last.
    """
    found = []
    for match in DECLARATION.finditer(text or ""):
        body = match.group(1)
        scopes = [part.strip() for part in body.split(",") if part.strip()]
        if scopes:
            found.append(scopes)
    return found


def assistant_text(payload: dict) -> str:
    """The model's text in this payload, whichever field carries it."""
    for field in ("text", "assistant_response", "message"):
        value = payload.get(field)
        if isinstance(value, str) and value.strip():
            return value
    extra = payload.get("extra") or {}
    for field in ("text", "assistant_response", "message"):
        value = extra.get(field)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def main() -> int:
    payload = norma_hook.read_payload()
    seen = declarations(assistant_text(payload))
    if not seen:
        return 0

    session = norma_hook.session_id(payload)
    if not session:
        # No session identity means nowhere to record it. Stay silent rather
        # than guessing: a guessed id would file rules against the wrong task.
        print("norma-scope: payload carries no session_id", file=sys.stderr)
        return 1

    scopes = seen[-1]
    result = norma_hook.call("session", "set", session, *scopes)
    if result.returncode != 0:
        # The rejection is the record: stderr already names the offending path.
        print(f"norma-scope: declaration refused: {result.stderr.strip()}", file=sys.stderr)
        return 0  # a refused declaration is not a hook failure
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
