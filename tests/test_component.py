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
id: all.root
level: must
---

Root principle.
"""

LANG_RULE = """\
---
scopes:
  - all/dev/lang
id: lang.lang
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


def norma(*args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["guile", "--no-auto-compile", "-L", str(ROOT / "src"), str(ROOT / "bin" / "norma"), *args],
        cwd=ROOT,
        env={**os.environ, "GUILE_AUTO_COMPILE": "0", **(env or {})},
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

        # The contribution is two parts, and where each goes is the point: a prompt cache
        # matches a prefix that runs through every earlier message, so text that changes
        # mid-session belongs after them, not in the prompt.
        sections_program = f"""\
(use-modules (eutopia norma) (norma))
(define rules (list (read-principle "{rules}/root.md")
                    (read-principle "{rules}/lang.md")))
(define vocabulary (read-vocabulary-file "{vocabulary}"))
(define (show label scopes)
  (display "==sections-") (display label) (display "==") (newline)
  (for-each (lambda (section)
              (display (car section)) (display "|") (display (cadr section)) (newline)
              (display (caddr section)) (newline)
              (display "--") (newline))
            (norma-sections rules vocabulary scopes))
  (display "==turn-") (display label) (display "==") (newline)
  (display (norma-turn-text rules scopes)) (newline)
  (display "==end==") (newline))
(show "lang" '("all/dev/lang"))
(show "git" '("all/dev/git"))
(show "none" '())
"""
        sections_run = guile(sections_program)
        if sections_run.returncode != 0:
            print(sections_run.stderr, file=sys.stderr)
            case.check("the sections run", 0, sections_run.returncode)
            return 1

        def block_of(kind: str, label: str) -> str:
            marker = f"=={kind}-{label}==\n"
            start = sections_run.stdout.find(marker)
            if start < 0:
                return ""
            start += len(marker)
            end = sections_run.stdout.find("==", start)
            return sections_run.stdout[start:end if end >= 0 else len(sections_run.stdout)]

        def sections_of(label: str) -> list[tuple[str, str, str]]:
            found = []
            for block in block_of("sections", label).split("--\n"):
                lines = block.split("\n")
                if not lines or "|" not in lines[0]:
                    continue
                finding, _, position = lines[0].partition("|")
                found.append((finding, position, "\n".join(lines[1:])))
            return found

        lang, git, none = sections_of("lang"), sections_of("git"), sections_of("none")
        turn_lang = block_of("turn", "lang").strip()
        turn_git = block_of("turn", "git").strip()

        case.check("the prompt carries the root's principles alone",
                   ["norma-principles"], [name for name, _, _ in lang])
        case.check("the root's principles come early", ["20"],
                   [position for _, position, _ in lang])
        case.check("no declaration contributes the vocabulary to the prompt",
                   ["norma-vocabulary"], [name for name, _, _ in none])
        case.check("the prompt is the same when the declaration moves",
                   lang[0][2], git[0][2])
        case.check("the turn follows the declaration", True, turn_lang != turn_git)
        case.contains("the prompt carries the root's principle", "Root principle.", lang[0][2])
        case.excludes("the prompt carries no scoped principle", "Language principle.", lang[0][2])
        case.contains("the turn carries the scoped principle", "Language principle.", turn_lang)
        case.check("with no declaration the turn is empty", "", block_of("turn", "none").strip())

        # A principle naming a scope the vocabulary does not have is refused, and the check
        # exits non-zero: a check that reports an error and exits zero gates nothing.
        bad = tmp / "bad"
        bad.mkdir()
        (bad / "bad-scope.md").write_text(
            "---\nscopes:\n  - all/dev/does-not-exist\nid: probe.bad-scope\nlevel: must\n---\n\nBad.\n")
        refused = norma("check", str(bad), env={"NORMA_SCOPES": str(vocabulary)})
        case.check("a principle outside the vocabulary is refused", 1, refused.returncode)
        case.contains("the refusal names the scope", "does-not-exist", refused.stderr)

        # The contract states the split the component depends on: a principle is not a
        # step, and neither is a fact. The split runs where the reading mechanism changes.
        contract = " ".join((ROOT / "docs" / "EUTOPIA.md").read_text().lower().split())
        case.contains("the contract says a principle is not a step",
                      "a principle is not a step", contract)
        case.contains("the contract says neither is a fact", "neither is a fact", contract)

        # A directory under the principles root may hold a README explaining how it is
        # organised. A file is a rule because it declares one, not because it ends in .md:
        # the loader read every markdown file and aborted the whole load on a README
        # (`scopes: missing or empty`), where the CLI's own loader already filtered by
        # frontmatter.
        (rules / "README.md").write_text("# How these principles are organised\n\nNot a rule.\n")
        readme_run = guile(f"""\
(use-modules (eutopia norma) (norma))
(define vocabulary (read-vocabulary-file "{vocabulary}"))
(define rules (norma-load "{rules}" vocabulary))
(display "==count==") (newline)
(display (length rules)) (newline)
""")
        if readme_run.returncode != 0:
            print(readme_run.stderr, file=sys.stderr)
            case.check("a README beside the principles is skipped", 0, readme_run.returncode)
        else:
            _, _, tail = readme_run.stdout.partition("==count==\n")
            case.check("a README beside the principles is skipped", "2", tail.strip())

        # SPEC.md §Vocabulary: a deployment layers its own scopes over the master file as
        # SCOPES.local.scm beside it. Reading the master alone silently dropped every scope
        # the deployment added.
        (tmp / "SCOPES.local.scm").write_text('(localonly "a scope this deployment adds")\n')
        merged_vocabulary = tmp / "SCOPES.scm"
        merged_vocabulary.write_text(vocabulary.read_text())
        overlay_run = guile(f"""\
(use-modules (eutopia norma) (norma))
(define vocabulary (read-vocabulary-file "{vocabulary}"))
(define merged ((module-ref (resolve-module '(eutopia norma)) 'read-vocabulary-with-overlay)
                "{merged_vocabulary}"))
(display "==master==") (newline)
(display (length vocabulary)) (newline)
(display "==merged==") (newline)
(display (length merged)) (newline)
(display "==has-local==") (newline)
(display (if (assoc "localonly" merged) "yes" "no")) (newline)
""")
        if overlay_run.returncode != 0:
            print(overlay_run.stderr, file=sys.stderr)
            case.check("a local vocabulary overlay is merged", 0, overlay_run.returncode)
        else:
            def value_of(name: str) -> str:
                marker = f"=={name}==\n"
                start = overlay_run.stdout.find(marker)
                if start < 0:
                    return ""
                start += len(marker)
                return overlay_run.stdout[start:].split("\n", 1)[0]
            case.check("a local vocabulary overlay is merged",
                       str(int(value_of("master")) + 1), value_of("merged"))
            case.check("the overlay's scope is in the merged vocabulary", "yes",
                       value_of("has-local"))

        # A settings surface draws a control from a component's declared configuration
        # fields (configuration.md §What a field accepts). Without component-config the
        # component's two fields were invisible to one.
        schema_run = guile(f"""\
(use-modules (eutopia norma))
(display "==fields==") (newline)
(display (map car (component-config))) (newline)
""")
        if schema_run.returncode != 0:
            print(schema_run.stderr, file=sys.stderr)
            case.check("the component declares its configuration fields", 0, schema_run.returncode)
        else:
            _, _, tail = schema_run.stdout.partition("==fields==\n")
            case.contains("the component declares its configuration fields", "vocabulary", tail)
            case.contains("the component declares its principles directory", "principles", tail)

        print(f"{case.passed + case.failed} checks, {case.failed} failure(s)")
        return 0 if case.failed == 0 else 1
    finally:
        for path in sorted(tmp.rglob("*"), reverse=True):
            path.unlink() if path.is_file() else path.rmdir()
        tmp.rmdir()


if __name__ == "__main__":
    sys.exit(main())
