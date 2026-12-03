#!/usr/bin/env python3
"""Print the npm dist-tag a version should be published under.

npm refuses to publish a pre-release without an explicit `--tag`, and a plain
`npm publish` would otherwise move `latest` onto an alpha. The rule is therefore
mechanical: a version with a pre-release suffix goes to `next`, and only a final
version claims `latest`.

This lives in a script rather than inline in the workflow because the same decision is
needed by a manual publish, and two copies of it drift - one of them ends up publishing
an alpha to `latest`, which is the failure this prevents.

Usage:
  publish-dist-tag.py <version>        decide from an explicit version
  publish-dist-tag.py --from <file>     read the version out of a package.json

The `--from` form exists so a caller never has to nest a command substitution inside
another one. The first version of the release workflow did exactly that, and the
quoting did not survive the round trip through the workflow file - the job died with
`unexpected EOF while looking for matching` before npm was ever invoked.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# A pre-release marker in either ecosystem's spelling: npm's `0.1.0-alpha.1`, PEP 440's
# `0.1.0a1` / `0.1.0rc1` / `0.1.0.dev1`. `-` and a trailing non-final segment both
# count, which is why this does not try to be a full SemVer parser.
PRE_RELEASE_MARKERS = ("-", "a", "b", "rc", "alpha", "beta", "pre", "preview", "dev")


def dist_tag(version: str) -> str:
    lowered = version.strip().lower()

    # An explicit dash is npm's own pre-release syntax.
    if "-" in lowered:
        return "next"

    # PEP 440 spells the same thing without a dash. Only look at the part after the
    # numeric release, so `1.0.0` is not mistaken for a version containing "a".
    core = lowered.split("+", 1)[0]
    release = ""
    for char in core:
        if char.isdigit() or char == ".":
            release += char
        else:
            break
    suffix = core[len(release):]
    if suffix and any(suffix.startswith(marker) for marker in PRE_RELEASE_MARKERS):
        return "next"

    return "latest"


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "--from":
        path = Path(argv[2])
        try:
            version = str(json.loads(path.read_text(encoding="utf-8"))["version"])
        except (OSError, KeyError, json.JSONDecodeError) as error:
            print(f"cannot read a version from {path}: {error}", file=sys.stderr)
            return 2
        print(dist_tag(version))
        return 0

    if len(argv) != 2:
        print("usage: publish-dist-tag.py <version> | --from <file>", file=sys.stderr)
        return 2
    print(dist_tag(argv[1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
