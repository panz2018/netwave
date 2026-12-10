#!/usr/bin/env python3
"""Doc-budget gate: governance text only decreases, never increases.

Each managed target's working-tree line count is compared against its HEAD
line count (read with `git show` / `git ls-tree`, never a history scan); the
working tree is red when it is larger. Managed targets: the governance spec,
the lessons-learned ledger (sum of its shards), AGENTS.md, openspec/config.yaml
and CONTRIBUTING.md. Capability specs and Plan/ are NOT managed — a functional
contract grows with its feature, and Plan/ is the scratch space AGENTS.md
mandates for new ideas (its end state is whole-directory deletion).

Why compare against HEAD instead of the minimum over all history: once this
gate is wired in, every commit is forced <= its parent, so by induction "<= HEAD"
equals "<= the smallest value ever recorded" while costing O(1) with no history
walk. Scanning history would also make the gate permanently red, since a file's
smallest ever size is 0 before it exists. The first commit that lands this gate
does not shrink the managed docs, so "working tree == HEAD" is a tie and green:
the ceiling starts at today's line count and only ratchets down from there.

Line counting matches `wc -l` (count of newline bytes) for both the worktree and
HEAD sides, so the two are always comparable.

Usage: python3 scripts/check_doc_budget.py   (wired into pnpm check:meta)
Exit code 1 on any violation, 0 otherwise. No warning mode.
"""

import subprocess
import sys
from glob import glob
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MANAGED_FILES = (
    "openspec/specs/project-governance/spec.md",
    "AGENTS.md",
    "openspec/config.yaml",
    "CONTRIBUTING.md",
)
LEDGER_DIR = "openspec/specs/lessons-learned"
LEDGER_LABEL = "lessons-learned ledger"


def _count_lines(text: str) -> int:
    """Newline count, matching `wc -l` exactly for both sides of the compare."""
    return text.count("\n")


def _worktree_lines(root: Path, rel: str) -> int:
    path = root / rel
    if not path.exists():
        return 0
    return _count_lines(path.read_text(encoding="utf-8"))


def _head_lines(root: Path, rel: str) -> int:
    """Line count of one path at HEAD; 0 when git cannot answer (no commit yet,
    or the path is absent at HEAD) — a fresh file has no ceiling to exceed."""
    try:
        out = subprocess.run(
            ["git", "show", f"HEAD:{rel}"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return 0
    return _count_lines(out)


def _head_ledger_files(root: Path) -> list[str]:
    """Ledger shard paths tracked at HEAD; [] when git cannot answer."""
    try:
        out = subprocess.run(
            ["git", "ls-tree", "-r", "--name-only", "HEAD", "--", LEDGER_DIR],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return [line for line in out.splitlines() if line.strip()]


def _worktree_ledger_lines(root: Path) -> int:
    return sum(
        _worktree_lines(root, str(Path(rel).relative_to(root)))
        for rel in glob(str(root / LEDGER_DIR / "*.md"))
    )


def _head_ledger_lines(root: Path) -> int:
    return sum(_head_lines(root, rel) for rel in _head_ledger_files(root))


def check(root: Path) -> list[str]:
    """Return one message per managed target whose worktree exceeds HEAD."""
    errors: list[str] = []
    for rel in MANAGED_FILES:
        current, head = _worktree_lines(root, rel), _head_lines(root, rel)
        if current > head:
            errors.append(f"{rel}: {current} lines > HEAD {head} (治理文字只降不增)")
    current, head = _worktree_ledger_lines(root), _head_ledger_lines(root)
    if current > head:
        errors.append(f"{LEDGER_LABEL}: {current} lines > HEAD {head} (治理文字只降不增)")
    return errors


def main(root=None) -> int:
    root = Path(root) if root else ROOT
    errors = check(root)
    for err in errors:
        print(err)
    if errors:
        return 1
    print("check_doc_budget: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
