"""Shared helpers for the norma shell hooks.

A shell hook speaks JSON on stdin and stdout; that protocol belongs to the host
and this module is the only place that knows its shape. Everything below it
calls `norma`, which owns the Scheme record, so nothing here parses Scheme.

Location resolution follows INTEGRATION §7:

    environment variable > in-deployment default > recommended shared path

The recommended shared path is never used implicitly; sharing stays an explicit
choice made by setting the variable.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

DEFAULT_DIR = Path.home() / ".hermes" / "norma"


def norma_root() -> Path:
    """The repository holding bin/norma and src/.

    Resolved from this file's own location so the adapter works wherever the
    repository is checked out. The adapter lives one directory below the root
    (adapters/hermes/), so the root is two levels up — a move within the
    repository must update this, or every call lands on the wrong path.
    """
    default = Path(__file__).resolve().parents[2]
    return Path(os.environ.get("NORMA_ROOT", default))


def norma_command() -> list[str]:
    """How to invoke the CLI on this machine."""
    override = os.environ.get("NORMA_BIN")
    if override:
        return [override]
    return [
        "guile",
        "--no-auto-compile",
        "-L",
        str(norma_root() / "src"),
        str(norma_root() / "bin" / "norma"),
    ]


def data_dir() -> Path:
    """The rule directory, honouring NORMA_DIR."""
    return Path(os.environ.get("NORMA_DIR", DEFAULT_DIR))


def environment() -> dict:
    """The environment a child `norma` call needs."""
    env = dict(os.environ)
    env.setdefault("NORMA_DIR", str(data_dir()))
    env.setdefault("GUILE_AUTO_COMPILE", "0")
    return env


def call(*args: str, timeout: float = 5.0) -> subprocess.CompletedProcess:
    """Run norma with ARGS and return the completed process."""
    return subprocess.run(
        [*norma_command(), *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=environment(),
    )


def read_payload() -> dict:
    """The hook payload JSON from stdin."""
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


def emit(payload: dict) -> None:
    """Write a response the host will read."""
    json.dump(payload, sys.stdout)
    sys.stdout.write("\n")


def session_id(payload: dict) -> str | None:
    """The session identifier, from the payload's top level or its extra dict."""
    for source in (payload, payload.get("extra") or {}):
        value = source.get("session_id")
        if value:
            return str(value)
    return None


def vocabulary_lines() -> list[str]:
    """The vocabulary as `path — description` lines, in tree order.

    Read through the CLI so the adapter never parses `SCOPES.scm` itself.
    """
    result = call("vocabulary")
    if result.returncode != 0:
        return []
    return [line for line in result.stdout.splitlines() if line.strip()]
