#!/usr/bin/env python3
"""LL-reference gate: lessons-learned numbers and quoted spec titles resolve.

Three mechanical reconciliations, one verdict (exit 0):

- Every `LL-NNN` cited by a domain file must have a row in
  `openspec/specs/lessons-learned/INDEX.md`. Domain: live specs, every README,
  CONTRIBUTING.md, AGENTS.md, `openspec/config.yaml`, Plan/, and `scripts/*.py`
  docstrings — plus cross-references inside ledger shards (a retired number
  quoted by old ledger prose turns red: retirement means repo-wide invalid).
- INDEX rows and shard `### LL-NNN` headings reconcile both ways (no orphan
  row, no unlisted entry), and each INDEX row's scope column must equal the
  shard file name holding that entry.
- A `「X」` in a domain file that verbatim equals ANOTHER file's spec
  Requirement/Scenario title must be written as a markdown link with a
  `#anchor` — BAD ANCHOR (check_md.py) then owns the target. Same-file quotes
  and prose quotes that match no title are green.

Excluded: `openspec/changes/**` (frozen/migration text), `scripts/tests/**`
(deliberate decoys). Known blind spot (semantic, left to review): a half-quoted
pointer missing its title prefix is not a verbatim match and stays green.

Usage: python3 scripts/check_ll_refs.py   (wired into pnpm check:meta)
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "versions"))
from lib.repository import SKIP_DIRS  # noqa: E402 — single source

ROOT = Path(__file__).resolve().parent.parent
LEDGER = "openspec/specs/lessons-learned/"
INDEX = LEDGER + "INDEX.md"

_LL = re.compile(r"\bLL-\d+\b")
_INDEX_ROW = re.compile(r"^\|\s*(LL-\d+)\s*\|\s*(\w+)\s*\|", re.M)
_SHARD_ENTRY = re.compile(r"^### (LL-\d+)", re.M)
_TITLE = re.compile(r"^#{2,4} (?:Requirement|Scenario): (.+)$", re.M)
_QUOTED = re.compile(r"「([^」]+)」")
_LINKED = re.compile(r"\[[^\]]*「[^」]+」[^\]]*\]\([^)]*#[^)]+\)")


def _iter_domain_files(root: Path):
    """Yield repo-relative paths whose LL citations are judged."""
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS or part.startswith("target") for part in rel.parts):
            continue
        posix = rel.as_posix()
        if "openspec/changes/" in posix or posix.startswith("scripts/tests/"):
            continue
        if posix == INDEX:
            continue  # the index itself is reconciled structurally, not as a ref
        if path.suffix in (".md", ".yaml") and (
            posix.startswith(("openspec/specs/", "Plan/"))
            or posix.endswith("README.md")
            or posix in ("AGENTS.md", "CONTRIBUTING.md", "openspec/config.yaml")
        ):
            yield posix
        elif path.suffix == ".py" and posix.startswith("scripts/") and "versions/lib/" not in posix:
            yield posix


def _index_rows(root: Path) -> dict[str, str]:
    text = (root / INDEX).read_text(encoding="utf-8")
    return dict(_INDEX_ROW.findall(text))


def _shard_entries(root: Path) -> dict[str, str]:
    """LL number -> shard file name (without .md), from `### LL-NNN` headings."""
    entries: dict[str, str] = {}
    for shard in sorted((root / LEDGER).glob("*.md")):
        if shard.name == "INDEX.md" or shard.name == "spec.md":
            continue
        for num in _SHARD_ENTRY.findall(shard.read_text(encoding="utf-8")):
            entries[num] = shard.stem
    return entries


def _spec_titles(root: Path) -> dict[str, str]:
    """Title text -> spec file path, for the quoted-name rule."""
    titles: dict[str, str] = {}
    for spec in sorted((root / "openspec/specs").rglob("spec.md")):
        rel = spec.relative_to(root).as_posix()
        for title in _TITLE.findall(spec.read_text(encoding="utf-8")):
            titles[title.strip()] = rel
    return titles


def _cited_numbers(root: Path):
    """Yield (file, line, number) for every LL citation in the domain. A
    ledger shard's own `### LL-NNN` heading defines an entry, not a citation."""
    for rel in _iter_domain_files(root):
        text = (root / rel).read_text(encoding="utf-8")
        is_shard = rel.startswith(LEDGER) and rel != INDEX
        for i, line in enumerate(text.splitlines(), 1):
            if is_shard and _SHARD_ENTRY.match(line):
                continue
            for num in _LL.findall(line):
                yield rel, i, num


def _quoted_name_errors(root: Path, titles: dict[str, str]):
    for rel in _iter_domain_files(root):
        if not rel.endswith(".md") and not rel.endswith(".yaml"):
            continue
        text = (root / rel).read_text(encoding="utf-8")
        for i, line in enumerate(text.splitlines(), 1):
            linked_spans = [m.span() for m in _LINKED.finditer(line)]
            for m in _QUOTED.finditer(line):
                title = m.group(1).strip()
                target = titles.get(title)
                if not target or target == rel:
                    continue  # prose quote, or same-file self-reference
                if any(a <= m.start() < b for a, b in linked_spans):
                    continue  # already an anchored link
                yield (
                    f"{rel}:{i}: 「{title}」 names a title of {target} "
                    "— write it as an anchored link"
                )


def check(root: Path):
    errors: list[str] = []
    index = _index_rows(root)
    shards = _shard_entries(root)
    for rel, i, num in _cited_numbers(root):
        if num not in index:
            errors.append(f"{rel}:{i}: {num} has no row in {INDEX}")
    for num, scope in index.items():
        if num not in shards:
            errors.append(f"{INDEX}: {num} row has no entry in any shard")
        elif shards[num] != scope:
            errors.append(f"{INDEX}: {num} scope '{scope}' != shard '{shards[num]}'")
    for num in shards:
        if num not in index:
            errors.append(f"{LEDGER}{shards[num]}.md: {num} entry has no INDEX row")
    errors.extend(_quoted_name_errors(root, _spec_titles(root)))
    return errors


def main(root=None) -> int:
    root = Path(root) if root else ROOT
    errors = check(root)
    for err in errors:
        print(err)
    if errors:
        return 1
    print("check_ll_refs: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
