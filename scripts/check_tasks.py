#!/usr/bin/env python3
"""Task-completion gate: every checked task must carry fresh, reproducible evidence.

An in-flight change's `tasks.md` marks a task done with `- [x]`. This gate refuses
to accept that mark unless the task's own `验证:` command re-runs to a zero exit
code AND an approved findings file exists — so "checked" cannot mean "claimed".
The trust anchor is a deterministic command's exit code, never an agent's prose.

For each `- [x]` task in every in-flight change (`openspec/changes/*/`, excluding
`archive/`):

- Re-run its backticked `验证:` command and require exit 0. Identical commands
  run once (dedup). A `验证: none` task (judgement, no runnable command) skips the
  rerun but still requires findings.
- Require `findings-<number>-r<N>.md` whose latest round has `verdict: approved`.
- Reject any top-level file in the change directory that is neither a known
  artifact nor a `findings-*.md` — the reviewer may write reports only.

When `~/.claude/superpowers` is absent, the skill-presence check is skipped (the
gate still grades findings and exit codes), so a machine without superpowers does
not break.

Wired into the pre-commit hook and the apply-end sequence; never in CI.

Usage: python3 scripts/check_tasks.py
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGES_DIR = ROOT / "openspec" / "changes"
ARCHIVE_DIR = CHANGES_DIR / "archive"

SUPERPOWERS = Path.home() / ".claude" / "superpowers"
SKILLS = ("verification-before-completion", "subagent-driven-development")

# Top-level files a change directory legitimately holds; anything else is a
# reviewer writing outside its report-only boundary.
KNOWN_ARTIFACTS = {"tasks.md", "proposal.md", "design.md", ".openspec.yaml"}

TASK_LINE = re.compile(r"^\s*-\s*\[([ xX])\]\s+(\S+)")
# The verify command is always the final backticked token on the task line, so
# anchor at end-of-line: a task whose *description* mentions `验证:` literally
# must not have that mention mistaken for the command.
VERIFY_CMD = re.compile(r"验证:\s*`([^`]+)`\s*$")
FINDINGS_NAME = re.compile(r"^findings-(.+)-r(\d+)\.md$")
VERDICT_LINE = re.compile(r"^verdict:\s*(\S+)\s*$")


def parse_tasks(text: str):
    """Parse task items into {number, checked, verify}. `verify` is the backticked
    command after `验证:`, or None for `验证: none` / no field. Continuation lines
    are ignored — the checkbox, number and 验证 field all sit on the task line."""
    tasks = []
    for line in text.splitlines():
        m = TASK_LINE.match(line)
        if not m:
            continue
        cmd = VERIFY_CMD.search(line)
        # A backticked command is the only runnable form; `验证: none` and a missing
        # field both mean "no command to rerun" (verify=None), still needing findings.
        verify = cmd.group(1) if cmd else None
        tasks.append({"number": m.group(2), "checked": m.group(1) in "xX", "verify": verify})
    return tasks


def parse_verdict(path: Path):
    """Return the `verdict:` value in a findings file, or None when absent."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    for line in text.splitlines():
        m = VERDICT_LINE.match(line.strip())
        if m:
            return m.group(1)
    return None


def latest_verdict(change_dir: Path, number: str):
    """Verdict of the highest-numbered findings round for a task, or None when no
    findings file exists. Round numbers compare numerically (r10 > r2)."""
    best_round, best_verdict = -1, None
    for path in change_dir.glob(f"findings-{number}-r*.md"):
        m = FINDINGS_NAME.match(path.name)
        if not m or m.group(1) != number:
            continue
        round_no = int(m.group(2))
        if round_no > best_round:
            best_round, best_verdict = round_no, parse_verdict(path)
    return best_verdict


def run_command(cmd: str) -> int:
    """Run a task's verification command through the shell and return its exit code."""
    try:
        return subprocess.run(cmd, cwd=ROOT, shell=True, capture_output=True).returncode
    except OSError:
        return 127


def _stray_files(change_dir: Path):
    """Top-level files that are neither known artifacts nor findings reports —
    a reviewer writing outside its report-only boundary."""
    strays = []
    for path in change_dir.iterdir():
        if not path.is_file():
            continue
        if path.name in KNOWN_ARTIFACTS or FINDINGS_NAME.match(path.name):
            continue
        strays.append(path.name)
    return sorted(strays)


def _rel(path: Path):
    """Repo-relative path for messages; falls back to the path itself when it lies
    outside ROOT (test fixtures under tmp_path)."""
    try:
        return path.relative_to(ROOT)
    except ValueError:
        return path


def check_change(change_dir: Path, run=run_command):
    """Return errors for one change: each checked task must re-run clean and have an
    approved findings file; no stray (non-findings) files may appear. `run` is
    injectable so tests supply exit codes without executing real commands."""
    tasks_file = change_dir / "tasks.md"
    if not tasks_file.is_file():
        return []
    rel = _rel(change_dir)
    errors = []
    exit_cache: dict[str, int] = {}
    for task in parse_tasks(tasks_file.read_text(encoding="utf-8")):
        if not task["checked"]:
            continue
        number = task["number"]
        if task["verify"] is not None:
            cmd = task["verify"]
            if cmd not in exit_cache:  # dedup: identical command runs once
                exit_cache[cmd] = run(cmd)
            code = exit_cache[cmd]
            if code != 0:
                errors.append(f"{rel}: task {number} 验证 command exit {code} — not done")
        verdict = latest_verdict(change_dir, number)
        if verdict is None:
            errors.append(f"{rel}: task {number} checked but has no findings file")
        elif verdict != "approved":
            errors.append(f"{rel}: task {number} findings verdict '{verdict}' is not approved")
    for name in _stray_files(change_dir):
        errors.append(f"{rel}: stray file '{name}' — reviewer may write findings-*.md only")
    return errors


def check_skills():
    """When superpowers is installed, require both integrated skills to be present.
    Absent install -> skip (return no errors) so machines without it still pass."""
    if not SUPERPOWERS.is_dir():
        return []
    skills_dir = SUPERPOWERS / "skills"
    return [
        f"superpowers skill '{skill}' not found under {skills_dir}"
        for skill in SKILLS
        if not (skills_dir / skill).is_dir()
    ]


def main() -> int:
    if not CHANGES_DIR.is_dir():
        print("check_tasks OK: no changes directory")
        return 0
    errors = list(check_skills())
    for change_dir in sorted(
        d
        for d in CHANGES_DIR.glob("*/")
        if d != ARCHIVE_DIR and not d.name.startswith(".") and (d / "tasks.md").is_file()
    ):
        errors.extend(check_change(change_dir))
    if errors:
        for e in errors:
            print(f"::error::{e}", file=sys.stderr)
        return 1
    print("check_tasks OK: every checked task carries fresh evidence")
    return 0


if __name__ == "__main__":
    sys.exit(main())
