"""The built site is actually navigable.

A green MkDocs build proves the configuration parses; it does not prove a page
exists or that a link resolves. This test reads the built tree and checks the
two things a reader needs most: every page in the nav was produced, and each
language switcher points at a page that exists.

    python3 tests/test_site.py

Skipped when no site has been built — `make site` produces it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

# Each page and the counterpart its switcher names.
PAIRS = [
    ("index.html", "index.zh"),
    ("SPEC/index.html", "SPEC.zh"),
    ("FORMAT/index.html", "FORMAT.zh"),
    ("INTEGRATION/index.html", "INTEGRATION.zh"),
    ("BOUNDARIES/index.html", "BOUNDARIES.zh"),
]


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


def resolve_link(from_page: Path, href: str) -> Path:
    """The file HREF lands on, relative to the page that carries it."""
    target = href.split("#")[0]
    if target.endswith("/"):
        target += "index.html"
    elif not target.endswith(".html"):
        target += "/index.html"
    return (from_page.parent / target).resolve()


def main() -> int:
    if not (SITE / "index.html").exists():
        print("skip: no site built (run `make site`)")
        return 0

    case = Case()
    for page, counterpart in PAIRS:
        path = SITE / page
        case.check(f"{page} was built", True, path.exists())
        zh = SITE / counterpart / "index.html"
        case.check(f"{counterpart} was built", True, zh.exists())
        if not path.exists() or not zh.exists():
            continue

        html = path.read_text()
        match = re.search(r'<a[^>]+href="([^"]+)"[^>]*>中文</a>', html)
        case.check(f"{page} carries a switcher", True, match is not None)
        if match is None:
            continue
        landed = resolve_link(path, match.group(1))
        case.check(f"{page} switcher resolves", True, landed.exists())

        # The counterpart links back, so neither language is a dead end.
        back = re.search(r'<a[^>]+href="([^"]+)"[^>]*>English</a>', zh.read_text())
        case.check(f"{counterpart} links back", True, back is not None)

    # The nav renders both language sections rather than one merged list.
    home = (SITE / "index.html").read_text()
    case.check("the nav separates the two languages", True,
               "中文" in home and "English" in home)

    # A paired record is not a page; it must not be published as one.
    case.check("pairing records are not published",
               [], sorted(p.name for p in SITE.glob("*.i18n.yaml")))

    print(f"{case.passed + case.failed} checks, {case.failed} failure(s)")
    return 0 if case.failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
