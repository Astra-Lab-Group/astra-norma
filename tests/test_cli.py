"""Contract tests for the command line entry.

Each block names the requirement it exercises. The commands are driven as real
subprocesses, because the contract a hook depends on is the process exit code
and its stdout, not an in-process function return.

Run alone, or as part of `make test`.

    python3 tests/test_cli.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NORMA = ROOT / "bin" / "norma"


def run(*args: str, state: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.update(
        {
            "NORMA_SCOPES": str(ROOT / "examples" / "SCOPES.scm"),
            "NORMA_PRINCIPLES": str(ROOT / "examples" / "principles"),
            "NORMA_STATE_DIR": str(state),
            "GUILE_AUTO_COMPILE": "0",
        }
    )
    return subprocess.run(
        [sys.executable] if False else ["guile", "--no-auto-compile", "-L",
                                        str(ROOT / "src"), str(NORMA), *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


class Case:
    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0

    def check(self, name: str, expected, actual) -> None:
        if expected == actual:
            self.passed += 1
        else:
            self.failed += 1
            print(f"FAIL {name}\n  expected: {expected!r}\n  actual:   {actual!r}", file=sys.stderr)


def main() -> int:
    case = Case()
    state = Path(tempfile.mkdtemp(prefix="norma-cli-"))
    try:
        # A declaration for a session with no record yet creates one.
        written = run("session", "set", "s1", "all/dev/git", state=state)
        case.check("set exits zero", 0, written.returncode)
        case.check("set prints the stored scopes", ["all/dev/git"],
                   [l for l in written.stdout.splitlines() if l])

        record = (state / "s1.scm").read_text()
        case.check("the record starts with the document head", True,
                   record.startswith("(session"))
        case.check("the record names the session", True, '"s1"' in record)

        # get reads the same value back.
        read = run("session", "get", "s1", state=state)
        case.check("get exits zero", 0, read.returncode)
        case.check("get prints one scope per line", ["all/dev/git"],
                   [l for l in read.stdout.splitlines() if l])

        # Several scopes keep declaration order.
        run("session", "set", "s2", "all/writing/doc", "all", state=state)
        many = run("session", "get", "s2", state=state)
        case.check("declaration order is preserved",
                   ["all/writing/doc", "all"],
                   [l for l in many.stdout.splitlines() if l])

        # A scope outside the vocabulary rejects the whole declaration.
        before = (state / "s1.scm").read_text()
        rejected = run("session", "set", "s1", "all/dev/git", "all/nonexistent", state=state)
        case.check("an unknown scope exits non-zero", 1, rejected.returncode)
        case.check("the rejection names the path", True, "all/nonexistent" in rejected.stderr)
        case.check("the rejected declaration wrote nothing", before, (state / "s1.scm").read_text())

        # Reading a session that never declared anything fails loudly.
        missing = run("session", "get", "never", state=state)
        case.check("a missing record exits non-zero", 1, missing.returncode)

        # render still works with no state at all.
        rendered = run("render", "all/dev/git", state=state)
        case.check("render exits zero", 0, rendered.returncode)
        case.check("render emits a scope section", True,
                   "## Scope: all/dev/git" in rendered.stdout)

        # render for an unknown scope yields only the root rules, which is not
        # an error: the root is always active.
        empty = run("render", state=state)
        case.check("render with no argument is a usage error", 2, empty.returncode)

        # check reports a clean tree.
        clean = run("check", state=state)
        case.check("check exits zero on the example set", 0, clean.returncode)
    finally:
        shutil.rmtree(state, ignore_errors=True)

    print(f"{case.passed + case.failed} checks, {case.failed} failure(s)")
    return 0 if case.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
