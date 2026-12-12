"""Retire-reminder gate for the lessons-learned ledger.

An entry whose 复发检测 field cites an existing enforcer — a `pnpm <script>`
defined in package.json, a `scripts/*.py` file on disk, or a test file path on
disk — claims a machine already catches the pitfall. Per the ledger retirement
criteria such an entry MUST either be retired or carry a
`保留判定：<non-empty reason>` line explaining what the gate does NOT cover.
Entries citing only review-prose or missing commands are exempt: nothing to
retire against.

Run from repo root: python3 scripts/check_ll_retire.py
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER_DIR = "openspec/specs/lessons-learned"

_ENTRY = re.compile(r"^### (LL-\d+)")
_RECURRENCE = re.compile(r"复发检测[：:]")
_KEEP = re.compile(r"保留判定[：:]\s*(\S.*)$")
_BACKTICK = re.compile(r"`([^`]+)`")


def _existing_scripts(root: Path) -> set[str]:
    pkg = root / "package.json"
    if not pkg.is_file():
        return set()
    return set(json.loads(pkg.read_text(encoding="utf-8")).get("scripts", {}))


def _cites_enforcer(token: str, scripts: set[str], root: Path) -> bool:
    m = re.match(r"pnpm\s+([\w:.-]+)", token)
    if m:
        return m.group(1) in scripts
    if token.startswith("scripts/") and token.endswith(".py"):
        return (root / token).is_file()
    name = Path(token).name
    looks_test = name.startswith("test_") or name.endswith(".test.ts")
    if looks_test or "/test/" in token or "/tests/" in token:
        return (root / token).is_file()
    return False


def _scan_entry(entry_id: str, body: list[str], scripts: set[str], root: Path) -> list[str]:
    cited = False
    keep = False
    in_recurrence = False
    for line in body:
        if _RECURRENCE.search(line):
            in_recurrence = True
        elif line.startswith("- "):
            in_recurrence = False
        if in_recurrence:
            for token in _BACKTICK.findall(line):
                if _cites_enforcer(token, scripts, root):
                    cited = True
        keep_match = _KEEP.search(line)
        if keep_match:
            keep = True
    if cited and not keep:
        return [
            f"{LEDGER_DIR}: {entry_id} 复发检测引用现存执法者但无 `保留判定：<理由>` 行"
            "——按退役判据应退役或写明闸门未覆盖的部分"
        ]
    return []


def check(root: Path) -> list[str]:
    scripts = _existing_scripts(root)
    errors: list[str] = []
    ledger = root / LEDGER_DIR
    for shard in sorted(ledger.glob("*.md")):
        if shard.name == "spec.md":
            continue
        lines = shard.read_text(encoding="utf-8").splitlines()
        current: str | None = None
        body: list[str] = []
        for line in lines:
            match = _ENTRY.match(line)
            if match:
                if current is not None:
                    errors.extend(_scan_entry(current, body, scripts, root))
                current = match.group(1)
                body = []
            elif current is not None:
                body.append(line)
        if current is not None:
            errors.extend(_scan_entry(current, body, scripts, root))
    return errors


def main(root: Path | None = None) -> int:
    root = root or ROOT
    errors = check(root)
    if errors:
        for error in errors:
            print(error)
        return 1
    print("check_ll_retire: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
