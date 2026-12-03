#!/usr/bin/env python3
"""Refuse a tag that does not name the version every package carries.

Publishing is driven by a tag, and a tag pushed by mistake publishes a version that
cannot be retracted - PyPI and npm both reserve a version for good. So the check that
matters is not "is this a tag" but "does this tag agree with the code", and it runs
before anything is built.

Four sources carry the version: the tag itself, the Python package, the npm core, and
the DSH adapter. They are checked against each other rather than against a constant,
because the failure this prevents is precisely a bump that reached one of them and not
the others - a release where `pip install astra-norma==0.1.1` resolves a package whose
adapter declares 0.1.0.

The comparison is by normalised form, not by string. A pre-release is spelled
differently by the two ecosystems for the same version: npm's SemVer accepts
`0.1.0-alpha.1` while PEP 440 resolves that same string to `0.1.0a1`, and the Python
metadata records the normalised spelling. Comparing raw strings would therefore report
a mismatch on every pre-release and pass on every final one - the opposite of useful,
since pre-releases are exactly when versions are being corrected. Both normalisations
are applied here, so the tag, `pyproject.toml` and the two `package.json` files can each
use their ecosystem's spelling of the same version.

Run from the repository root. Exits non-zero with a message naming the mismatch, which
is what the workflow surfaces; a silent pass would publish whatever was tagged.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

TAG_PREFIX = "v"

# PEP 440's accepted spelling plus its normalised form. The normalisation matters for
# pre-releases: `0.1.0-alpha.1`, `0.1.0a1` and `0.1.0alpha1` all mean `0.1.0a1`.
_PEP440 = re.compile(
    r"""
    ^v?
    (?P<release>\d+(?:\.\d+)*)
    (?:[-_.]?(?P<pre_l>a|alpha|b|beta|c|rc|pre|preview)[-_.]?(?P<pre_n>\d*))?
    (?:[-_.]?(?:post|rev|r)[-_.]?(?P<post_n>\d*))?
    (?:[-_.]?dev[-_.]?(?P<dev_n>\d*))?
    (?:\+[a-z0-9.]+)?$
    """,
    re.VERBOSE | re.IGNORECASE,
)

_PRE_PREFIX = {"alpha": "a", "a": "a", "beta": "b", "b": "b",
               "c": "rc", "rc": "rc", "pre": "rc", "preview": "rc"}


def normalised(version: str) -> str:
    """Return the version in PEP 440's normalised spelling, or unchanged if unparseable.

    Unparseable input is returned as-is so the caller compares it literally and reports
    it; the point of this function is to make equal versions compare equal, not to
    validate.
    """
    match = _PEP440.match(version.strip())
    if not match:
        return version.strip()

    out = match.group("release")
    if match.group("pre_l"):
        out += _PRE_PREFIX.get(match.group("pre_l").lower(), match.group("pre_l").lower())
        out += match.group("pre_n") or "0"
    if match.group("post_n") is not None:
        out += ".post" + (match.group("post_n") or "0")
    if match.group("dev_n") is not None:
        out += ".dev" + (match.group("dev_n") or "0")
    return out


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
    tagged_raw = tag[len(TAG_PREFIX) :]
    tagged = normalised(tagged_raw)

    sources: dict[str, str | None] = {
        "pyproject.toml": _version_of_toml(
            (root / "pyproject.toml").read_text(encoding="utf-8")
        ),
        "package.json": _version_of_json(
            (root / "package.json").read_text(encoding="utf-8")
        ),
        "adapters/dsh/package.json": _version_of_json(
            (root / "adapters" / "dsh" / "package.json").read_text(encoding="utf-8")
        ),
    }

    missing = [name for name, version in sources.items() if version is None]
    if missing:
        print(f"could not read a version from: {', '.join(missing)}", file=sys.stderr)
        return 1

    disagreeing = {
        name: version
        for name, version in sources.items()
        if normalised(version or "") != tagged
    }
    if disagreeing:
        lines = [f"tag {tag} names {tagged_raw} ({tagged}), but:"]
        lines += [
            f"  {name} declares {version} ({normalised(version or '')})"
            for name, version in disagreeing.items()
        ]
        lines.append(f"  expected all to name {tagged}")
        print("\n".join(lines), file=sys.stderr)
        return 1

    print(f"tag {tag} agrees with {', '.join(sources)} (all {tagged})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
