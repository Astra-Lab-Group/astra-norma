"""Negative self-test for the pairing gate.

A checker that passes while checking nothing is the failure mode this guards
against. Each probe mutates one side, runs the gate, and requires a non-zero
exit; the final probe restores the file and requires zero.

Run alone, or as part of `make check`.

    python3 scripts/pairing-selftest.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GATE = [sys.executable, str(ROOT / "scripts" / "verify-pairing.py")]

PROBES = [
    (
        "table row edit",
        "docs/SPEC.zh.md",
        "| 输入 | 一组活跃作用域路径 |",
        "| 输入 | 一组活跃的作用域路径 |",
    ),
    (
        "prose edit",
        "docs/BOUNDARIES.zh.md",
        "注入保证的是可达性",
        "注入保证的只是可达性",
    ),
    (
        "heading depth",
        "docs/BOUNDARIES.zh.md",
        "## 2. 为什么这样切分",
        "### 2. 为什么这样切分",
    ),
    (
        "switcher removed",
        "docs/INTEGRATION.zh.md",
        "[English](INTEGRATION.md) | 中文",
        "",
    ),
    (
        "code block body",
        "docs/FORMAT.zh.md",
        "id: git.commit-identity",
        "id: git.commit-identity ",
    ),
]


def run_gate() -> int:
    return subprocess.run(GATE, cwd=ROOT, capture_output=True, text=True).returncode


def main() -> int:
    if run_gate() != 0:
        print("pairing-selftest: baseline is already red; fix that first", file=sys.stderr)
        return 2

    failures = 0
    for name, relative, original, replacement in PROBES:
        path = ROOT / relative
        text = path.read_text()
        if original not in text:
            print(f"pairing-selftest: {name}: anchor not found in {relative}", file=sys.stderr)
            failures += 1
            continue

        path.write_text(text.replace(original, replacement, 1))
        try:
            caught = run_gate() != 0
        finally:
            path.write_text(text)

        if caught:
            print(f"ok    {name}")
        else:
            print(f"FAIL  {name}: the gate stayed green", file=sys.stderr)
            failures += 1

    if run_gate() != 0:
        print("pairing-selftest: the gate did not return to green", file=sys.stderr)
        failures += 1
    else:
        print("ok    restored")

    if failures:
        print(f"\n{failures} probe(s) failed", file=sys.stderr)
        return 1
    print(f"\n{len(PROBES) + 1} probes green")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
