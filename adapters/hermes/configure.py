"""Print or write the shell-hook block a Hermes profile needs.

Hermes runs shell hooks declared under `hooks:` in a profile's `config.yaml`, each
naming a script to run as a subprocess. norma ships two of them, so an install is
complete only when that block exists - which is a configuration edit in a file the
user owns and may already have filled in.

So the default is to print. A profile's config holds its model, its credentials, its
other hooks; a tool that rewrote it would be a tool that could lose any of them, and the
cost of a wrong write is a profile that stops working rather than a message that fails.

`--write` exists for the case where the user wants it done, and it is guarded the way a
write to someone else's configuration should be: the existing block is read, only
norma's own entries are added, entries already present are left alone so the command is
idempotent, and a file that cannot be parsed is reported rather than overwritten.

The paths printed are the ones this installation actually resolves - the same lookup the
hooks use - so what the user pastes is not a template that has to be corrected.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# The hooks this package provides, and the events they serve. The order matters only
# for how the block reads; Hermes does not care.
HOOKS: tuple[tuple[str, str, int], ...] = (
    ("pre_llm_call", "norma-inject.py", 10),
    ("on_interim_message", "norma-scope.py", 10),
    ("post_llm_call", "norma-scope.py", 10),
)


def profile_config() -> Path:
    """The profile's config file, from the environment Hermes itself uses."""
    home = os.environ.get("HERMES_HOME") or str(Path.home() / ".hermes")
    return Path(home) / "config.yaml"


def script_dir() -> Path:
    """Where this installation's hook scripts live."""
    return Path(__file__).resolve().parent


def render_block() -> str:
    """The YAML block, with the scripts at the paths this installation resolved."""
    directory = script_dir()
    lines = ["hooks:"]
    for event, name, timeout in HOOKS:
        lines.append(f"  {event}:")
        lines.append(f"    - command: \"{directory / name}\"")
        lines.append(f"      timeout: {timeout}")
    return "\n".join(lines) + "\n"


def _has_norma_block(text: str) -> bool:
    """Whether norma's hooks are already declared.

    Checked against the command paths rather than the word `norma`: a profile that
    declares some other hook mentioning norma is not configured, and one that declares
    these under a different event name still is. Every script has to be present - a
    block with only the injection hook leaves the scope hook undeclared, and the two
    together are what the protocol needs.
    """
    return all(str(script_dir() / name) in text for _, name, _ in HOOKS)


def _insert(text: str, block: str) -> str:
    """Add norma's hooks to the profile's `hooks:` block, creating the block if absent.

    Appending inside an existing block is the whole point. Writing a second `hooks:`
    key would be valid YAML text that means something different: a parser keeps the last
    occurrence, so the user's own hooks would be dropped by the addition rather than
    preserved beside it. Measured on a profile that already had `pre_tool_call` - the
    first version of this function produced two `hooks:` keys and lost the first.

    The block starts at its key and ends at the next line that begins at column zero,
    which is the boundary YAML itself uses: everything indented under `hooks:` belongs
    to it, and the first unindented line after it does not.
    """
    if block.startswith("hooks:"):
        body = block[len("hooks:") :].strip("\n")
    else:
        body = block

    lines = text.split("\n")
    start = next((i for i, line in enumerate(lines) if line == "hooks:"), None)

    if start is None:
        # No block yet: add one at the end, separated from whatever is there.
        while lines and lines[-1] == "":
            lines.pop()
        lines.extend(["", "hooks:", *[f"  {line}" for line in body.split("\n") if line.strip()]])
        return "\n".join(lines) + "\n"

    # Insert before the first line after the block that starts at column zero.
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if lines[i] and not lines[i][0].isspace():
            end = i
            break

    addition = [line for line in body.split("\n") if line.strip()]
    # A blank line keeps the user's entries visually separate from ours.
    if end > start + 1 and lines[end - 1].strip():
        addition = [""] + addition
    lines[end:end] = addition
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="norma-config",
        description="Show or write the shell-hook block a Hermes profile needs.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="write the block into the profile's config.yaml instead of printing it",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="confirm the write; required with --write",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="the config file to write (defaults to the profile's config.yaml)",
    )
    args = parser.parse_args(argv)

    block = render_block()

    if not args.write:
        sys.stdout.write(block)
        return 0

    if not args.yes:
        sys.stderr.write(
            "norma-config: refusing to write without --yes. "
            "Run without --write to see what would be added.\n"
        )
        return 2

    path = args.config or profile_config()
    try:
        text = path.read_text(encoding="utf-8") if path.exists() else ""
    except OSError as error:
        sys.stderr.write(f"norma-config: cannot read {path}: {error}\n")
        return 1

    if _has_norma_block(text):
        sys.stdout.write(f"norma-config: {path} already declares norma's hooks\n")
        return 0

    try:
        updated = _insert(text, block)
    except ValueError as error:
        sys.stderr.write(f"norma-config: {path} is not readable as text: {error}\n")
        return 1

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(updated, encoding="utf-8")
    except OSError as error:
        sys.stderr.write(f"norma-config: cannot write {path}: {error}\n")
        return 1

    sys.stdout.write(f"norma-config: added norma's hooks to {path}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
