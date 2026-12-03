#!/usr/bin/env python3
"""Refuse a tag that does not name the version every package carries.

Publishing is driven by a tag, and a tag pushed by mistake publishes a version that
cannot be retracted - PyPI and npm both reserve a version for good. So the check that
matters is not "is this a tag" but "does this tag agree with the code", and it runs
before anything is built.

Three sources carry the version: the tag itself, the Python package, and the DSH
adapter. They are checked against each other rather than against a constant, because
the failure this prevents is precisely a bump that reached one of them and not the
others - a release where `pip install astra-norma==0.1.1` resolves a package whose
adapter declares 0.1.0.

Run from the repository root. Exits non-zero with a message naming the mismatch, which
is what the workflow surfaces; a silent pass would publish whatever was tagged.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

TAG_PREFIX = "v"


def _version_of_toml(text: str) -> str | None:
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    return match.group(1) if match else None


def _version_of_json(text: str) -> str | None:
    try:
        value = json.loads(text).get("version")
    except json.JSONDecodeError:
        return None
    return str(value) if value is not None else None


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: check-tag.py <tag>", file=sys.stderr)
        return 2

    tag = argv[1]
    root = Path.cwd()

    if not tag.startswith(TAG_PREFIX):
        print(f"tag {tag!r} does not start with {TAG_PREFIX!r}", file=sys.stderr)
        return 1
    tagged = tag[len(TAG_PREFIX) :]

    sources: dict[str, str | None] = {
        "pyproject.toml": _version_of_toml(
            (root / "pyproject.toml").read_text(encoding="utf-8")
        ),
        "adapters/dsh/package.json": _version_of_json(
            (root / "adapters/dsh" / "package.json").read_text(encoding="utf-8")
        ),
    }

    missing = [name for name, version in sources.items() if version is None]
    if missing:
        print(f"could not read a version from: {', '.join(missing)}", file=sys.stderr)
        return 1

    disagreeing = {
        name: version for name, version in sources.items() if version != tagged
    }
    if disagreeing:
        lines = [f"tag {tag} names {tagged}, but:"]
        lines += [f"  {name} declares {version}" for name, version in disagreeing.items()]
        lines.append(f"  expected all three to be {tagged}")
        print("\n".join(lines), file=sys.stderr)
        return 1

    print(f"tag {tag} agrees with {', '.join(sources)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
