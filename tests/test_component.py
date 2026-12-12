"""Contract tests for the eutopia component.

docs/reference/norma.md fixes the component: it contributes the principles a session's
declared scopes select, the root scope is always active, and with no declaration it
contributes the vocabulary tree instead. It never assembles a prompt.

Run alone, or as part of `make test`.

    python3 tests/test_component.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ROOT_RULE = """\
---
scopes:
  - all
id: test.root
level: must
---

Root principle.
"""

LANG_RULE = """\
---
scopes:
  - all/dev/lang
id: test.lang
level: must
---

Language principle.
"""


def guile(code: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["guile", "--no-auto-compile", "-L", str(ROOT / "src"), "-c", code],
        cwd=ROOT,
        env={**os.environ, "GUILE_AUTO_COMPILE": "0"},
        capture_output=True,
        text=True,
    )


class Case:
    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0

    def check(self, name, expected, actual) -> None:
        if expected == actual:
            self.passed += 1
        else:
            self.failed += 1
            print(f"FAIL {name}\n  expected: {expected!r}\n  actual:   {actual!r}", file=sys.stderr)

    def contains(self, name, needle, haystack) -> None:
        self.check(name, True, needle in haystack)

    def excludes(self, name, needle, haystack) -> None:
        self.check(name, False, needle in haystack)


def main() -> int:
    case = Case()
    tmp = Path(tempfile.mkdtemp(prefix="norma-component-"))
    try:
        rules = tmp / "principles"
        rules.mkdir()
        (rules / "root.md").write_text(ROOT_RULE)
        (rules / "lang.md").write_text(LANG_RULE)
        vocabulary = ROOT / "examples" / "SCOPES.scm"

        program = f"""\
(use-modules (eutopia norma) (norma))
(define rules (list (read-principle "{rules}/root.md")
                    (read-principle "{rules}/lang.md")))
(define vocabulary (read-vocabulary-file "{vocabulary}"))
(norma-contribute 'declared rules vocabulary '("all/dev/lang"))
(display "==declared==") (newline)
(display (cadr (car (norma-contributed)))) (newline)
(norma-contribute 'bare rules vocabulary '())
(display "==bare==") (newline)
(display (cadr (cadr (norma-contributed)))) (newline)
(display "==count==") (newline)
(display (length (norma-contributed))) (newline)
"""
        run = guile(program)
        if run.returncode != 0:
            print(run.stderr, file=sys.stderr)
            case.check("the component runs", 0, run.returncode)
            return 1

        _, _, rest = run.stdout.partition("==declared==\n")
        declared, _, rest = rest.partition("==bare==\n")
        bare, _, rest = rest.partition("==count==\n")
        count = rest.strip()

        # A declared scope selects its principles, and the root's with them.
        case.contains("a declared scope delivers its principles", "Language principle.", declared)
        case.contains("the root is always active", "Root principle.", declared)
        case.excludes("a scope that was not declared delivers nothing", "all/dev/git", declared)

        # With nothing declared the vocabulary tree is contributed instead.
        case.contains("no declaration delivers the vocabulary", "all/dev/lang", bare)
        case.excludes("no declaration delivers no principles", "Root principle.", bare)

        # Contributing is not assembling, and contributions accumulate.
        case.check("contributions accumulate", "2", count)
        case.excludes("nothing assembles a prompt", "## Prompt", declared + bare)

        # The contract states the split the component depends on: a principle is not a
        # step, and neither is a fact. The split runs where the reading mechanism changes.
        contract = " ".join((ROOT / "docs" / "EUTOPIA.md").read_text().lower().split())
        case.contains("the contract says a principle is not a step",
                      "a principle is not a step", contract)
        case.contains("the contract says neither is a fact", "neither is a fact", contract)

        print(f"{case.passed + case.failed} checks, {case.failed} failure(s)")
        return 0 if case.failed == 0 else 1
    finally:
        for path in sorted(tmp.rglob("*"), reverse=True):
            path.unlink() if path.is_file() else path.rmdir()
        tmp.rmdir()


if __name__ == "__main__":
    sys.exit(main())
