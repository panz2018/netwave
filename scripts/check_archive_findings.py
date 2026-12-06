#!/usr/bin/env python3
"""Archive-commit gate: a commit that files a change into archive/ must carry the
archive-state health check for it.

The archive-state health check runs after apply, when every in-flight gate has
already stopped watching the change — so this hook is its only mechanical check.
`.findings/` is gitignored (governance decision), so the commit itself never
contains the reports: this gate detects the staged directory moves into
`openspec/changes/archive/` and grades the change's findings **on disk**.

For each archived change it reads `tasks.md` on disk, takes every `体检` task, and
requires its latest findings round to be `verdict: approved` with a heading-and-
conclusion line for each of the five health-check dimensions (①-⑤). Apply-state
findings (①-④ only) do not satisfy an archive commit: dimension ⑤ needs the
whole-repo view taken at archive time. A change with no `体检` task skipped the
health check outright and is rejected the same way. Zero findings are legal — a
dimension line reading "已查，无" is a conclusion.

The check is existence-and-heading-counting only (deterministic); it never judges
whether a finding is correct. A commit with no archive move costs one git call and
passes through.

Remedy on failure: run the archive-state health check for the named change and
land the report in that change's `.findings/` directory, then commit again.

Wired into the pre-commit hook; never in CI (CI has no staging area).

Usage: python3 scripts/check_archive_findings.py
"""

import subprocess
import sys
from pathlib import Path

from check_tasks import (
    DIMENSIONS,
    _dimension_line,
    latest_findings,
    parse_findings,
    parse_tasks,
)

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE_DIR = ROOT / "openspec" / "changes" / "archive"
ARCHIVE_PREFIX = "openspec/changes/archive/"
# Staged statuses that put a file into archive/: rename (a directory move, the
# normal archive), add and copy (an archive split across commits).
MOVE_STATUSES = ("R", "A", "C")


def staged_archive_moves():
    """Raw `git diff --cached --name-status -M` lines, or [] when git is unavailable
    or the repository has no commits yet (an empty staging area is not an error)."""
    try:
        out = subprocess.run(
            ["git", "-c", "core.quotePath=false", "diff", "--cached", "--name-status", "-M"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return out.splitlines()


def archived_changes(lines):
    """Sorted change names whose staged entries land under archive/. `lines` are
    name-status records; the destination is the last tab-separated field (a rename
    carries `R<score>\\t<source>\\t<dest>`)."""
    names = set()
    for line in lines:
        parts = line.split("\t")
        if not parts or not parts[0].startswith(MOVE_STATUSES):
            continue
        dest = parts[-1]
        if not dest.startswith(ARCHIVE_PREFIX):
            continue
        name = dest[len(ARCHIVE_PREFIX) :].split("/", 1)[0]
        if name:
            names.add(name)
    return sorted(names)


def _remedy(name: str, number: str):
    """The exact fix: which health check to run and where its report must land."""
    return (
        f"run the archive-state health check for '{name}' and write the report to "
        f"{ARCHIVE_PREFIX}{name}/.findings/task-{number}-r<N>.md"
    )


def _grade_exam_task(change_dir: Path, number: str):
    """Errors for one 体检 task's findings: the latest round must exist, be approved,
    and carry a heading-and-conclusion line for each of the five dimensions."""
    name = change_dir.name
    findings = latest_findings(change_dir, number)
    verdict, _state, body = parse_findings(findings) if findings else (None, "", [])
    if verdict is None:
        return [f"{name}: task {number} (体检) has no findings file — {_remedy(name, number)}"]
    if verdict != "approved":
        return [
            f"{name}: task {number} findings verdict '{verdict}' is not approved "
            f"— {_remedy(name, number)}"
        ]
    missing = [dim for dim in DIMENSIONS if not _dimension_line(body, dim)]
    if missing:
        return [
            f"{name}: task {number} approved findings missing dimension(s) "
            f"{', '.join(missing)} — {_remedy(name, number)}"
        ]
    return []


def grade_change(change_dir: Path):
    """Errors for one archived change: its `体检` task(s) must each carry a latest
    findings round that is approved and covers all five dimensions."""
    name = change_dir.name
    tasks_file = change_dir / "tasks.md"
    if not tasks_file.is_file():
        return [f"{name}: archived change has no tasks.md — {_remedy(name, '<number>')}"]
    exam = [t for t in parse_tasks(tasks_file.read_text(encoding="utf-8")) if "体检" in t["desc"]]
    if not exam:
        return [f"{name}: tasks.md has no 体检 task — {_remedy(name, '<number>')}"]
    return [error for task in exam for error in _grade_exam_task(change_dir, task["number"])]


def main() -> int:
    changes = archived_changes(staged_archive_moves())
    if not changes:
        print("check_archive_findings OK: no staged archive moves")
        return 0
    errors = [error for name in changes for error in grade_change(ARCHIVE_DIR / name)]
    if errors:
        for error in errors:
            print(f"::error::{error}", file=sys.stderr)
        return 1
    print("check_archive_findings OK: every archived change carries archive-state findings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
