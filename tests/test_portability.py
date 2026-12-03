"""The two adapters agree on the rules they deliver.

INTEGRATION §8 states the portability limit plainly: the same rule set produces
the same output on two hosts only when both compute the same active set. The
adapters differ in how often they assemble and how a declaration reaches them,
never in what a declaration means.

This test drives both adapters against one rule set and one declaration, and
compares what each hands the model.

    python3 tests/test_portability.py
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERMES = ROOT / "adapters" / "hermes" / "norma-inject.py"
DSH = ROOT / "adapters" / "dsh"


def environment(state: Path) -> dict:
    return {
        **os.environ,
        "GUILE_AUTO_COMPILE": "0",
        "NORMA_SCOPES": str(ROOT / "examples" / "SCOPES.scm"),
        "NORMA_PRINCIPLES": str(ROOT / "examples" / "principles"),
        "NORMA_STATE_DIR": str(state),
        "PYTHONPATH": str(ROOT / "adapters" / "hermes"),
        "NORMA_ROOT": str(ROOT),
    }


def declare_hermes(scopes: str, state: Path) -> None:
    payload = {
        "session_id": "parity",
        "hook_event_name": "on_interim_message",
        "text": f"[norma-scope: {scopes}]",
    }
    subprocess.run(
        [sys.executable, str(HERMES.parent / "norma-scope.py")],
        input=json.dumps(payload),
        env=environment(state),
        cwd=ROOT,
        capture_output=True,
        text=True,
    )


def hermes_context(state: Path) -> str:
    payload = {"session_id": "parity", "hook_event_name": "pre_llm_call"}
    completed = subprocess.run(
        [sys.executable, str(HERMES)],
        input=json.dumps(payload),
        env=environment(state),
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout).get("context", "")


class AdapterNotBuilt(RuntimeError):
    """The DSH adapter has not been built, so its half of the parity check cannot run.

    Kept distinct from a probe that ran and failed: skipping on either one reported
    green while a broken build went untested, which is how a package that could not
    even be imported reached the registry.
    """


DSH_PROBE = """
const { pathToFileURL } = await import('node:url')
const module = await import(pathToFileURL(process.env.DSH_MODULE).href)
const sections = []
const handlers = {}
const scope = { systemPrompt: { section: s => { sections.push(s); return () => {} } } }
const agent = {
  session: { id: 'parity' },
  ctx: { inject: (_services, factory) => { factory(scope); return { dispose: async () => {} } } },
}
module.apply({ agents: { list: () => [agent] }, on: (event, handler) => { handlers[event] = handler } })

if (process.env.DSH_DECLARE) {
  handlers['session/event'](
    { id: 'parity' },
    { type: 'assistant/message', data: { message: { content: [
      { type: 'text', text: `[norma-scope: ${process.env.DSH_DECLARE}]` },
    ] } } },
  )
  // The declaration is written by a subprocess; give it time to land.
  await new Promise(resolve => setTimeout(resolve, 1500))
}

process.stdout.write(await sections[0].text())
"""


def dsh_context(state: Path, declared: str | None = None) -> str:
    """The DSH section text, through the built plugin when one exists."""
    module = DSH / "lib" / "index.js"
    if not module.exists():
        raise AdapterNotBuilt(
            f"build the DSH adapter first: pnpm --dir {DSH} build"
        )
    env = {**environment(state), "DSH_MODULE": str(module)}
    if declared:
        env["DSH_DECLARE"] = declared
    completed = subprocess.run(
        ["node", "--input-type=module", "-e", DSH_PROBE],
        env=env,
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr.strip() or "the DSH probe failed")
    return completed.stdout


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


def normalise(context: str) -> str:
    """The delivered text with the one legitimately variable part blanked.

    The age is elapsed time, so two runs a second apart differ there and nowhere
    else. Replacing just that value keeps the comparison strict: a change to any
    other character — a word, a scope, the trailer's wording — fails.
    """
    return re.sub(r"declared \d+[mhd] ago", "declared <age>", context).strip()


def shape(context: str) -> list[str]:
    """The scope section headings, in order."""
    return [line for line in context.splitlines() if line.startswith("## Scope:")]


def main() -> int:
    case = Case()
    state = Path(tempfile.mkdtemp(prefix="norma-parity-"))
    try:
        # ── the undeclared shape ──
        hermes_undeclared = hermes_context(state / "hermes")
        case.contains("Hermes prompts for a declaration", "[norma-scope:", hermes_undeclared)
        case.contains("Hermes lists the vocabulary", "all/dev/lang/rust", hermes_undeclared)

        try:
            dsh_undeclared = dsh_context(state / "dsh")
        except AdapterNotBuilt as error:
            # Only an unbuilt adapter is skipped. A probe that ran and failed falls
            # through to the outer handler and fails the run, because a green suite
            # that never loaded the module is the failure this distinguishes.
            print(f"SKIP the DSH half: {error}", file=sys.stderr)
            print(f"{case.passed + case.failed} checks, {case.failed} failure(s)")
            return 0 if case.failed == 0 else 1

        case.contains("DSH prompts for a declaration", "[norma-scope:", dsh_undeclared)
        case.contains("DSH lists the vocabulary", "all/dev/lang/rust", dsh_undeclared)

        # ── one declaration, both hosts ──
        declare_hermes("all/dev/git", state / "hermes")
        hermes_declared = hermes_context(state / "hermes")
        dsh_declared = dsh_context(state / "dsh", "all/dev/git")

        case.check("both hosts render the same sections",
                   shape(dsh_declared), shape(hermes_declared))
        case.check("the declaration produced rules", True, bool(shape(hermes_declared)))
        # The whole delivered text, not just its first line: a difference in the
        # trailer's wording is as much a portability defect as a missing rule.
        case.check("both hosts deliver identical text",
                   normalise(hermes_declared), normalise(dsh_declared))

        # ── a multi-scope declaration means the same thing on both ──
        declare_hermes("all/dev/lang/rust, all/writing/doc", state / "hermes2")
        h2 = hermes_context(state / "hermes2")
        d2 = dsh_context(state / "dsh2", "all/dev/lang/rust, all/writing/doc")
        case.check("a multi-scope declaration renders identically",
                   normalise(h2), normalise(d2))
        case.contains("the cross-language rule is delivered", "wire format", h2)
        case.contains("and the writing rule is delivered", "rules document", h2)

        # ── a scope with no rules is reported by both ──
        declare_hermes("all/ops", state / "hermes3")
        h3 = hermes_context(state / "hermes3")
        d3 = dsh_context(state / "dsh3", "all/ops")
        case.contains("Hermes names an empty scope", "No rules for all/ops", h3)
        case.contains("DSH names the same empty scope", "No rules for all/ops", d3)
    finally:
        shutil.rmtree(state, ignore_errors=True)

    print(f"{case.passed + case.failed} checks, {case.failed} failure(s)")
    return 0 if case.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
