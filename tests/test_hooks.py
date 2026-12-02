"""Contract tests for the two shell hooks.

The hooks are driven as real subprocesses with a JSON payload on stdin, because
that is the protocol the host speaks. INTEGRATION §3 and §5.1 define what each
payload must produce.

Run alone, or as part of `make test`.

    python3 tests/test_hooks.py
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
HOOKS = ROOT / "adapters" / "hermes"
SCOPE_HOOK = HOOKS / "norma-scope.py"
INJECT_HOOK = HOOKS / "norma-inject.py"


def run(script: Path, payload: dict, state: Path) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.update(
        {
            "NORMA_SCOPES": str(ROOT / "examples" / "SCOPES.scm"),
            "NORMA_PRINCIPLES": str(ROOT / "examples" / "principles"),
            "NORMA_STATE_DIR": str(state),
            "GUILE_AUTO_COMPILE": "0",
            "PYTHONPATH": str(HOOKS),
        }
    )
    return subprocess.run(
        [sys.executable, str(script)],
        input=json.dumps(payload),
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


def context_of(completed: subprocess.CompletedProcess) -> str:
    """The injected text, or an empty string when the payload was not JSON."""
    try:
        return json.loads(completed.stdout).get("context", "")
    except (json.JSONDecodeError, AttributeError):
        return ""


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

    def contains(self, name: str, needle: str, haystack: str) -> None:
        self.check(name, True, needle in haystack)


def main() -> int:
    case = Case()
    state = Path(tempfile.mkdtemp(prefix="norma-hooks-"))
    try:
        # ── INTEGRATION §5.1: no declaration injects the vocabulary ──
        first = run(INJECT_HOOK, {"session_id": "s1", "hook_event_name": "pre_llm_call"}, state)
        text = context_of(first)
        case.check("inject exits zero", 0, first.returncode)
        case.contains("the undeclared shape prompts for a declaration", "[norma-scope:", text)
        case.contains("the undeclared shape lists the vocabulary", "all/dev/lang/rust", text)
        case.check("no rules are injected before a declaration", False,
                   "## Scope:" in text)

        # ── A declaration is recorded, from the mid-loop event ──
        declared = run(
            SCOPE_HOOK,
            {
                "session_id": "s1",
                "hook_event_name": "on_interim_message",
                "text": "Starting. [norma-scope: all/dev/git]",
            },
            state,
        )
        case.check("the scope hook accepts a declaration", 0, declared.returncode)
        record = (state / "s1.scm").read_text()
        case.contains("the record holds the scope", "all/dev/git", record)

        # ── INTEGRATION §5.1: a declaration injects rules and names the scopes ──
        after = run(INJECT_HOOK, {"session_id": "s1", "hook_event_name": "pre_llm_call"}, state)
        text = context_of(after)
        case.contains("the declared shape renders a scope section", "## Scope: all/dev/git", text)
        case.contains("the declared shape names the current scopes", "Scope: all/dev/git", text)
        case.check("the vocabulary is not repeated once declared",
                   False, "Vocabulary:" in text)
        case.check("the declaration prompt is gone once declared",
                   False, "[norma-scope: <path>" in text)
        case.check("the trailer reports the age", True,
                   bool(re.search(r"declared \d+[mhd] ago", text)))

        # ── INTEGRATION §3: a path outside the vocabulary rejects the whole declaration ──
        before = (state / "s1.scm").read_text()
        refused = run(
            SCOPE_HOOK,
            {
                "session_id": "s1",
                "hook_event_name": "post_llm_call",
                "assistant_response": "[norma-scope: all/dev/git, all/nonexistent]",
            },
            state,
        )
        case.check("a hook never fails on a refused declaration", 0, refused.returncode)
        case.contains("the refusal names the offending path", "all/nonexistent", refused.stderr)
        case.check("the refused declaration left the record unchanged",
                   before, (state / "s1.scm").read_text())

        # ── INTEGRATION §3.1: a later declaration replaces, never merges ──
        run(
            SCOPE_HOOK,
            {
                "session_id": "s1",
                "hook_event_name": "post_llm_call",
                "assistant_response": "[norma-scope: all/writing/doc]",
            },
            state,
        )
        replaced = run(INJECT_HOOK, {"session_id": "s1", "hook_event_name": "pre_llm_call"}, state)
        text = context_of(replaced)
        case.check("the new scope is present", True, "Scope: all/writing/doc" in text)
        case.check("the old scope is gone, not merged",
                   False, "all/dev/git" in text)

        # ── A payload without a session id records nothing and says why ──
        orphan = run(
            SCOPE_HOOK,
            {"hook_event_name": "on_interim_message", "text": "[norma-scope: all]"},
            state,
        )
        case.check("a payload without a session id is reported", 1, orphan.returncode)
        case.contains("the report names the missing field", "session_id", orphan.stderr)

        # ── A declaration naming several scopes keeps all of them ──
        run(
            SCOPE_HOOK,
            {
                "session_id": "s2",
                "hook_event_name": "on_interim_message",
                "text": "[norma-scope: all/dev/git, all/writing/doc]",
            },
            state,
        )
        multi = run(INJECT_HOOK, {"session_id": "s2", "hook_event_name": "pre_llm_call"}, state)
        text = context_of(multi)
        # Only a scope that has rules produces a section; what must survive is
        # the declaration itself, which the trailer names in full.
        case.contains("the scope with rules renders", "## Scope: all/dev/git", text)
        case.contains("every declared scope is named in the trailer",
                      "Scope: all/dev/git, all/writing/doc", text)

        # ── A declared scope with no rules of its own is named ──
        # INTEGRATION §5.1: a declaration that changes nothing must say so,
        # because it renders the same root section as one that worked.
        run(
            SCOPE_HOOK,
            {
                "session_id": "s4",
                "hook_event_name": "on_interim_message",
                "text": "[norma-scope: all/writing]",
            },
            state,
        )
        empty = run(INJECT_HOOK, {"session_id": "s4", "hook_event_name": "pre_llm_call"}, state)
        text = context_of(empty)
        case.contains("an empty scope is named", "No rules for all/writing", text)
        case.contains("the trailer keeps the declaration", "Scope: all/writing", text)

        # A scope that does have rules is not reported as empty.
        run(
            SCOPE_HOOK,
            {
                "session_id": "s5",
                "hook_event_name": "on_interim_message",
                "text": "[norma-scope: all/dev/git]",
            },
            state,
        )
        filled = run(INJECT_HOOK, {"session_id": "s5", "hook_event_name": "pre_llm_call"}, state)
        case.check("a scope with rules is not called empty", False,
                   "No rules for" in context_of(filled))

        # ── A later declaration in the same payload wins ──
        run(
            SCOPE_HOOK,
            {
                "session_id": "s3",
                "hook_event_name": "on_interim_message",
                "text": "[norma-scope: all/dev] then [norma-scope: all/ops/network]",
            },
            state,
        )
        last = run(INJECT_HOOK, {"session_id": "s3", "hook_event_name": "pre_llm_call"}, state)
        case.check("the last declaration wins", True,
                   "Scope: all/ops/network" in context_of(last))

        # ── An unreadable state directory does not crash the inject hook ──
        broken = run(INJECT_HOOK, {"session_id": "never-seen"}, state)
        case.check("a session with no record still injects", 0, broken.returncode)
        case.check("and injects the vocabulary shape", True,
                   "[norma-scope:" in context_of(broken))
    finally:
        shutil.rmtree(state, ignore_errors=True)

    print(f"{case.passed + case.failed} checks, {case.failed} failure(s)")
    return 0 if case.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
