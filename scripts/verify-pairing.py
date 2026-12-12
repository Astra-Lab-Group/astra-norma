"""Verify that every English document has a complete, structurally aligned
Chinese counterpart.

Checks, for each in-scope pair:

1. All three files exist: ``X.md``, ``X.zh.md``, ``X.i18n.yaml``.
2. Each side carries its language switcher immediately after the H1.
3. Heading depth and order match one to one.
4. Fenced code block sequences match byte for byte.
5. Table row and column counts match positionally.
6. The recorded hashes equal the hashes computed from current contents.

The record format follows the Astra Harness convention: one entry per heading
section, keyed by the English heading-slug path, holding a 16-hex-digit
SHA-256 prefix of each side's top-level blocks with fenced code excluded.

Usage::

    python3 scripts/verify-pairing.py            # check
    python3 scripts/verify-pairing.py --write    # record confirmed pairs
"""

from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IN_SCOPE = [
    "README",
    "docs/index",
    "docs/SPEC",
    "docs/FORMAT",
    "docs/INTEGRATION",
    "docs/BOUNDARIES",
    "docs/EUTOPIA",
]

HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
FENCE = re.compile(r"^(`{3,}|~{3,})(.*)$")
KEY_LINE = re.compile(r"^(\/[^\s:#]*):$")
HASH_LINE = re.compile(r"^ {2}(en|zh): ([0-9a-f]{16})$")


def paths(stem: str) -> tuple[Path, Path, Path]:
    en = ROOT / f"{stem}.md"
    zh = ROOT / f"{stem}.zh.md"
    meta = ROOT / f"{stem}.i18n.yaml"
    return en, zh, meta


def slug(text: str) -> str:
    out = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return out or "section"


def parse(text: str) -> dict:
    """Split into sections and collect structure facts.

    Returns ``sections`` (list of ``(heading_path, blocks)``), ``switcher``
    (the first non-empty line after the H1), ``headings`` (list of depths) and
    ``code`` (list of fenced block bodies), plus ``tables`` (row/col counts).
    """
    lines = text.split("\n")
    sections: list[tuple[str, list[str]]] = [("/", [])]
    stack: list[str] = []
    headings: list[int] = []
    code: list[str] = []
    tables: list[tuple[int, int]] = []
    switcher = ""

    in_fence = False
    fence_marker = ""
    buffer: list[str] = []

    for index, line in enumerate(lines):
        fence = FENCE.match(line)
        if fence:
            marker = fence.group(1)
            if not in_fence:
                in_fence, fence_marker, buffer = True, marker, []
                continue
            if marker[0] == fence_marker[0] and len(marker) >= len(fence_marker):
                code.append("\n".join(buffer))
                in_fence = False
                continue
        if in_fence:
            buffer.append(line)
            continue

        heading = HEADING.match(line)
        if heading:
            depth = len(heading.group(1))
            text_ = heading.group(2).strip()
            headings.append(depth)
            while stack and len(stack) >= depth:
                stack.pop()
            stack.append(slug(text_))
            sections.append(("/" + "/".join(stack), []))
            if depth == 1 and index + 1 < len(lines):
                for probe in lines[index + 1 :]:
                    if probe.strip():
                        switcher = probe.strip()
                        break
            continue

        if line.lstrip().startswith("|"):
            cells = [c for c in line.strip().strip("|").split("|")]
            if not re.fullmatch(r"[\s:\-|]+", line.strip()):
                if tables and tables[-1][0] and index and lines[index - 1].lstrip().startswith("|"):
                    rows, cols = tables[-1]
                    tables[-1] = (rows + 1, max(cols, len(cells)))
                else:
                    tables.append((1, len(cells)))
            sections[-1][1].append(line)
            continue

        sections[-1][1].append(line)

    return {
        "sections": sections,
        "switcher": switcher,
        "headings": headings,
        "code": code,
        "tables": tables,
    }


def digest(blocks: list[str]) -> str:
    payload = "\n".join(b for b in blocks if b.strip())
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def compute(stem: str, en_text: str, zh_text: str) -> dict[str, dict[str, str]]:
    en, zh = parse(en_text), parse(zh_text)
    if len(en["headings"]) != len(zh["headings"]):
        raise SystemExit(
            f"{stem}: heading count differs ({len(en['headings'])} vs {len(zh['headings'])})"
        )
    if en["headings"] != zh["headings"]:
        raise SystemExit(f"{stem}: heading depths differ")
    if en["code"] != zh["code"]:
        raise SystemExit(f"{stem}: fenced code blocks differ")
    if en["tables"] != zh["tables"]:
        raise SystemExit(f"{stem}: table shapes differ")

    record: dict[str, dict[str, str]] = {}
    seen: dict[str, int] = {}
    for (en_key, en_blocks), (_, zh_blocks) in zip(en["sections"], zh["sections"]):
        key = en_key
        if key in seen:
            seen[key] += 1
            key = f"{key}~{seen[key]}"
        else:
            seen[key] = 0
        if not digest(en_blocks) or not "".join(en_blocks).strip():
            continue
        record[key] = {"en": digest(en_blocks), "zh": digest(zh_blocks)}
    return record


def read_record(meta: Path) -> dict[str, dict[str, str]]:
    if not meta.exists():
        return {}
    record: dict[str, dict[str, str]] = {}
    current = None
    for line in meta.read_text().split("\n"):
        key = KEY_LINE.match(line)
        if key:
            current = key.group(1)
            record[current] = {}
            continue
        value = HASH_LINE.match(line)
        if value and current:
            record[current][value.group(1)] = value.group(2)
    return record


def render_record(stem: str, record: dict[str, dict[str, str]]) -> str:
    head = (
        f"# Bilingual-pair consistency record for {Path(stem).name}.md.\n"
        "# Per heading section, a hash of the English and Chinese blocks outside\n"
        "# fenced code. After editing either side, re-record with:\n"
        "#   python3 scripts/verify-pairing.py --write\n"
    )
    body = []
    for key, hashes in record.items():
        body.append(f"{key}:")
        body.append(f"  en: {hashes['en']}")
        body.append(f"  zh: {hashes['zh']}")
    return head + "\n".join(body) + "\n"


def main(argv: list[str]) -> int:
    write = "--write" in argv
    failures: list[str] = []

    for stem in IN_SCOPE:
        en_path, zh_path, meta_path = paths(stem)
        missing = [p.name for p in (en_path, zh_path) if not p.exists()]
        if missing:
            failures.append(f"{stem}: missing {', '.join(missing)}")
            continue

        en_text, zh_text = en_path.read_text(), zh_path.read_text()
        en, zh = parse(en_text), parse(zh_text)

        if not en["switcher"].startswith("English | ["):
            failures.append(f"{en_path.relative_to(ROOT)}: language switcher missing after H1")
        if not zh["switcher"].endswith("| 中文"):
            failures.append(f"{zh_path.relative_to(ROOT)}: backlink missing after H1")

        try:
            current = compute(stem, en_text, zh_text)
        except SystemExit as error:
            failures.append(str(error))
            continue

        if write:
            meta_path.write_text(render_record(stem, current))
            print(f"recorded {meta_path.relative_to(ROOT)}")
            continue

        recorded = read_record(meta_path)
        if recorded != current:
            stale = sorted(set(recorded) ^ set(current)) or [
                key
                for key in current
                if recorded.get(key) != current[key]
            ]
            failures.append(
                f"{meta_path.relative_to(ROOT)}: record out of sync "
                f"(sections: {', '.join(stale) or 'unknown'})"
            )

    if write:
        return 0

    for failure in failures:
        print(f"verify-pairing: {failure}", file=sys.stderr)
    if failures:
        print(f"\n{len(failures)} problem(s). Re-record with: --write", file=sys.stderr)
        return 1

    print(f"verify-pairing: {len(IN_SCOPE)} pairs consistent")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
