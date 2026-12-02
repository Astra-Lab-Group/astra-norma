"""Contract tests for vocabulary layering.

FORMAT §2.2 defines how a deployment's `SCOPES.local.scm` layers over the master
copy: local additions take effect, a shared path takes the local description,
and removal is unsupported. Each override is reported at info level on stderr —
never stdout, which carries the machine-readable result.

Run alone, or as part of `make test`.

    python3 tests/test_vocabulary.py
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

MASTER = (ROOT / "examples" / "SCOPES.scm").read_text()

LOCAL = """\
(all "overridden root"
  (dev "all development"
    (lang "languages"
      (rust "overridden rust")
      (go "Go projects"))))
"""


def norma(*args: str, scopes: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["guile", "--no-auto-compile", "-L", str(ROOT / "src"), str(NORMA), *args],
        cwd=ROOT,
        env={**os.environ, "GUILE_AUTO_COMPILE": "0", "NORMA_SCOPES": str(scopes)},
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
    tmp = Path(tempfile.mkdtemp(prefix="norma-vocab-"))
    try:
        scopes = tmp / "SCOPES.scm"
        scopes.write_text(MASTER)

        # Without a local file the master stands alone.
        alone = norma("vocabulary", scopes=scopes)
        case.check("the master alone exits zero", 0, alone.returncode)
        case.contains("the master description is used", "跨领域通用的原则", alone.stdout)
        case.check("no override is reported", 0, alone.stderr.count("info:"))

        # §2.2: a local file adds, overrides, and reports each override.
        (tmp / "SCOPES.local.scm").write_text(LOCAL)
        layered = norma("vocabulary", scopes=scopes)
        case.check("a layered vocabulary exits zero", 0, layered.returncode)

        case.contains("a local description wins", "overridden root", layered.stdout)
        case.contains("a nested local description wins", "overridden rust", layered.stdout)
        case.contains("a local addition takes effect", "all/dev/lang/go", layered.stdout)

        case.contains("the root override is reported", "info: all description overridden", layered.stderr)
        case.contains("the nested override is reported",
                      "info: all/dev/lang/rust description overridden", layered.stderr)
        # Every path whose description changed is reported — the local file
        # also restates `dev` and `lang`, so four is the correct count here.
        case.check("every changed description is reported", 4, layered.stderr.count("info:"))

        # §2.2: overrides are informational, never on stdout, which carries data.
        case.excludes("no info line pollutes stdout", "info:", layered.stdout)

        # Nodes the local file does not mention survive untouched.
        case.contains("an untouched master node survives", "版本控制", layered.stdout)
        case.contains("an untouched master node keeps its description",
                      "技术文档", layered.stdout)

        # §2.2: removal is unsupported. Dropping a node from the local file
        # cannot remove it from the master.
        (tmp / "SCOPES.local.scm").write_text('(all "only the root")\n')
        reduced = norma("vocabulary", scopes=scopes)
        case.contains("a master node survives a local file that omits it",
                      "all/dev/git", reduced.stdout)
        case.contains("and keeps its master description", "版本控制", reduced.stdout)

        # A local file that repeats a master description verbatim reports nothing.
        (tmp / "SCOPES.local.scm").write_text('(all "跨领域通用的原则")\n')
        same = norma("vocabulary", scopes=scopes)
        case.check("an identical description is not an override", 0, same.stderr.count("info:"))

        # A declaration naming a locally added node is accepted.
        add_rule = tmp / "principles"
        add_rule.mkdir()
        (add_rule / "go.md").write_text(
            "---\nscopes:\n  - all/dev/lang/go\nid: go.format\nlevel: must\n---\n\n[MUST] gofmt.\n")
        (tmp / "SCOPES.local.scm").write_text(LOCAL)
        check = subprocess.run(
            ["guile", "--no-auto-compile", "-L", str(ROOT / "src"), str(NORMA), "check",
             str(add_rule)],
            cwd=ROOT,
            env={**os.environ, "GUILE_AUTO_COMPILE": "0",
                 "NORMA_SCOPES": str(scopes),
                 "NORMA_PRINCIPLES": str(add_rule)},
            capture_output=True,
            text=True,
        )
        case.check("a rule under a locally added node validates", 0, check.returncode)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"{case.passed + case.failed} checks, {case.failed} failure(s)")
    return 0 if case.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
