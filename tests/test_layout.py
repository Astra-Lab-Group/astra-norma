"""Contract tests for the directory layout.

INTEGRATION §5 defines three directories under the host's plugin data root, and
§5.2 defines how `principle/` is searched. These tests pin both, and the rule
that sessions never share a location with the rules.

Run alone, or as part of `make test`.

    python3 tests/test_layout.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOKS = ROOT / "adapters" / "hermes"
NORMA = ROOT / "bin" / "norma"


def norma(*args: str, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["guile", "--no-auto-compile", "-L", str(ROOT / "src"), str(NORMA), *args],
        cwd=ROOT,
        env={**os.environ, "GUILE_AUTO_COMPILE": "0", **env},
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


def main() -> int:
    case = Case()
    tmp = Path(tempfile.mkdtemp(prefix="norma-layout-"))
    try:
        # ── §5: the plugin data root drives the session path ──
        hermes_home = tmp / "hermes-home"
        hermes_home.mkdir()

        state = norma("session", "set", "s1", "all/dev/git",
                      env={"HERMES_HOME": str(hermes_home),
                           "NORMA_SCOPES": str(ROOT / "examples" / "SCOPES.scm"),
                           "NORMA_STATE_DIR": ""})
        case.check("set succeeds", 0, state.returncode)
        expected = hermes_home / "plugin-data" / "norma" / "sessions" / "s1.scm"
        case.check("the record lands under the plugin data root", True, expected.exists())

        # ── §5.1: sharing is opt-in, never implicit ──
        dsh_home = tmp / "dsh-home"
        dsh_home.mkdir()
        shared = norma("session", "set", "s2", "all/dev/git",
                       env={"HERMES_HOME": "", "DSH_HOME": str(dsh_home),
                            "NORMA_SCOPES": str(ROOT / "examples" / "SCOPES.scm"),
                            "NORMA_STATE_DIR": ""})
        case.check("dsh resolves its own root", 0, shared.returncode)
        case.check("and writes under storages",
                   True, (dsh_home / "storages" / "norma" / "sessions" / "s2.scm").exists())
        case.check("no cross-write into the other host",
                   False, (hermes_home / "plugin-data" / "norma" / "sessions" / "s2.scm").exists())

        # ── §5.2: principle/ is searched recursively ──
        rules = tmp / "rules"
        (rules / "principles" / "git").mkdir(parents=True)
        (rules / "principles" / "by-team" / "alice").mkdir(parents=True)
        (rules / "SCOPES.scm").write_text((ROOT / "examples" / "SCOPES.scm").read_text())
        (rules / "principles" / "git" / "commit.md").write_text(
            "---\nscopes:\n  - all/dev/git\nid: git.commit\nlevel: must\n---\n\n[MUST] nested one.\n")
        (rules / "principles" / "by-team" / "alice" / "deep.md").write_text(
            "---\nscopes:\n  - all/dev/git\nid: git.deep\nlevel: must\n---\n\n[MUST] deep two.\n")
        # A README with no frontmatter must be skipped, not rejected.
        (rules / "principles" / "README.md").write_text("# How this is organised\n\nBy topic.\n")

        checked = norma("check", env={"NORMA_SCOPES": str(rules / "SCOPES.scm"),
                                      "NORMA_PRINCIPLES": str(rules / "principles")})
        case.check("a tree with nesting and a README passes", 0, checked.returncode)
        case.contains("both nested rules were seen", "2 file(s)", checked.stderr)
        # The README appears in an info line, never in a rule count.
        case.check("the README was not counted as a rule", False,
                   "README.md: " in checked.stderr)

        rendered = norma("render", "all/dev/git",
                         env={"NORMA_SCOPES": str(rules / "SCOPES.scm"),
                              "NORMA_PRINCIPLES": str(rules / "principles")})
        case.contains("a rule two levels deep renders", "deep two", rendered.stdout)
        case.contains("a rule one level deep renders", "nested one", rendered.stdout)

        # ── §5.2: PRINCIPLES.md inside principle/ loads and warns ──
        (rules / "principles" / "PRINCIPLES.md").write_text(
            "---\nscopes:\n  - all/dev/git\nid: git.interface\nlevel: must\n---\n\n[MUST] interface placed inside.\n")
        warned = norma("check", env={"NORMA_SCOPES": str(rules / "SCOPES.scm"),
                                     "NORMA_PRINCIPLES": str(rules / "principles")})
        case.check("PRINCIPLES.md inside principle/ does not fail", 0, warned.returncode)
        case.contains("but it warns about the overlap", "PRINCIPLES.md", warned.stderr)
        case.contains("the warning is a warning", "warning:", warned.stderr)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"{case.passed + case.failed} checks, {case.failed} failure(s)")
    return 0 if case.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
