#!/usr/bin/env python3
"""Task-completion gate: every checked task must carry fresh, reproducible evidence.

An in-flight change's `tasks.md` marks a task done with `- [x]`. This gate refuses
to accept that mark unless the task's own `验证:` command re-runs to a zero exit
code — so "checked" cannot mean "claimed". The trust anchor is a deterministic
command's exit code, never an agent's prose.

For each `- [x]` task in every in-flight change (`openspec/changes/*/`, excluding
`archive/`):

- Collect every checked task's `验证:` command, expand each over the root and
  sub-package `package.json` script graph into leaf commands, and run only the
  maximal ones (a command whose leaves are covered by another is dropped), each
  once. A root aggregate (`&&` chain) runs segment-by-segment so a failure names
  the broken segment and every task it covered is judged not done. A failing
  command also echoes its own command line and the tail of its output to stderr:
  an exit code alone cannot say where or why it broke. A command
  pointing back at this gate (`check_tasks.py` / `check:tasks`) is skipped —
  never run, never an error. A checked task with `验证: none` (or no `验证:`
  field) is an error: every task must carry a reproducible command, judgement
  tasks included.
- Reject unknown files at the change top level: a change directory holds only
  its artifacts (`tasks.md`, `proposal.md`, `design.md`, `.openspec.yaml`).

Wired into the pre-commit hook and the apply-end sequence; never in CI.

Usage: python3 scripts/check_tasks.py
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGES_DIR = ROOT / "openspec" / "changes"
ARCHIVE_DIR = CHANGES_DIR / "archive"

# Top-level files a change directory legitimately holds; anything else is an
# orphan left behind by some run.
KNOWN_ARTIFACTS = {"tasks.md", "proposal.md", "design.md", ".openspec.yaml"}

TASK_LINE = re.compile(r"^\s*-\s*\[([ xX])\]\s+(\S+)")
# The verify command is always the final backticked token on the task line, so
# anchor at end-of-line: a task whose *description* mentions `验证:` literally
# must not have that mention mistaken for the command.
VERIFY_CMD = re.compile(r"验证:\s*`([^`]+)`\s*$")
# The `验证:` field without a backticked command (`验证: none`), cut off the
# description so the task text stays clean.
VERIFY_FIELD = re.compile(r"验证:.*$")


def parse_tasks(text: str):
    """Parse task items into {number, checked, verify, desc}. `verify` is the
    backticked command after `验证:`, or None for `验证: none` / no field.
    `desc` is the task text before the command. Continuation lines are ignored —
    the checkbox, number and 验证 field all sit on the task line."""
    tasks = []
    for line in text.splitlines():
        m = TASK_LINE.match(line)
        if not m:
            continue
        head = line[m.end() :]
        cmd = VERIFY_CMD.search(head)
        # A backticked command is the only runnable form; `验证: none` and a missing
        # field both mean "no command to rerun" (verify=None), which a checked
        # task may not have. The description is the task text before that field.
        verify = cmd.group(1) if cmd else None
        desc = head[: cmd.start()] if cmd else VERIFY_FIELD.sub("", head)
        tasks.append(
            {
                "number": m.group(2),
                "checked": m.group(1) in "xX",
                "verify": verify,
                "desc": desc.strip(),
            }
        )
    return tasks


# How much of a failing command's output is echoed: the useful part of a failure
# sits at the end, and a chatty suite must not flood the terminal.
FAILURE_TAIL_LINES = 40
FAILURE_LINE_CHARS = 300


def _output_tail(proc: subprocess.CompletedProcess) -> list[str]:
    """The command's last non-empty output lines (stdout then stderr), clipped."""
    text = b"".join(part for part in (proc.stdout, proc.stderr) if part).decode("utf-8", "replace")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return [ln[:FAILURE_LINE_CHARS] for ln in lines[-FAILURE_TAIL_LINES:]]


def run_command(cmd: str) -> int:
    """Run a task's verification command through the shell and return its exit
    code. A non-zero exit echoes the command plus the tail of its output to
    stderr: an exit code alone cannot say which step broke or why (CI run #274
    — browser chain green, exit 1, nothing printed)."""
    try:
        proc = subprocess.run(cmd, cwd=ROOT, shell=True, capture_output=True)
    except OSError:
        print(f"verify command could not run: {cmd}", file=sys.stderr)
        return 127
    if proc.returncode != 0:
        print(f"verify command exit {proc.returncode}: {cmd}", file=sys.stderr)
        for line in _output_tail(proc):
            print(f"  | {line}", file=sys.stderr)
    return proc.returncode


# A verify command naming these substrings points back at this gate; running it
# would recurse, so it is skipped.
SELF_CHECK_MARKERS = ("check_tasks.py", "check:tasks")


def _is_self_check(cmd: str):
    """True when a verify command points back at this gate."""
    return any(marker in cmd for marker in SELF_CHECK_MARKERS)


def _load_scripts(path: Path):
    """The `scripts` map of a package.json, or {} when the file is absent or
    unreadable — a command naming an unknown script degrades to a leaf."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data.get("scripts") or {}


def _pnpm_parts(cmd: str):
    """(package_dir, script) for the supported pnpm forms — `pnpm <script>`,
    `pnpm run <script>`, `pnpm -C <dir> <script>`, `pnpm --filter <dir> <script>`
    — or None for anything else. The expansion boundary is the script graph:
    shell internals are never parsed."""
    parts = cmd.split()
    if not parts or parts[0] != "pnpm":
        return None
    if len(parts) >= 4 and parts[1] in ("-C", "--filter"):
        return parts[2], parts[3]
    if len(parts) == 3 and parts[1] == "run":
        return "", parts[2]
    if len(parts) == 2:
        return "", parts[1]
    return None


def _leaf_commands(cmd: str, root: Path, seen=frozenset()):
    """Expand a verify command into its leaf commands over the package.json
    script graph: a pnpm script becomes the &&-chain leaves of its body (a
    sub-package command follows `<dir>/package.json`); anything outside the
    graph — shell internals included — is a leaf itself. `seen` breaks cycles."""
    parts = _pnpm_parts(cmd)
    if parts is None or parts in seen:
        return {cmd}
    pkg_dir, script = parts
    pkg = root / pkg_dir / "package.json" if pkg_dir else root / "package.json"
    body = _load_scripts(pkg).get(script)
    if body is None:
        return {cmd}
    leaves = set()
    for segment in body.split("&&"):
        leaves |= _leaf_commands(segment.strip(), root, seen | {parts})
    return leaves


def _maximal_commands(leaves: dict):
    """Keep only the maximal commands, order-independently: a command is dropped
    when its leaf set is a *proper* subset of any other command's (that one covers
    it), so the result never depends on the order tasks.md happens to list them
    in. Commands with equal leaf sets keep the first occurrence."""
    maximal, kept = [], []
    for cmd, own in leaves.items():
        if any(own < other for other in leaves.values()):
            continue
        if any(own == other for other in kept):
            continue
        maximal.append(cmd)
        kept.append(own)
    return maximal


def _chain_segments(cmd: str, root: Path):
    """The && segments of a root-package aggregate script, run one at a time so
    a failure can name the broken segment; None when the command runs whole —
    non-pnpm, a sub-package (`-C`/`--filter`) command whose cwd matters, an
    unknown script, or a single-segment script."""
    parts = _pnpm_parts(cmd)
    if parts is None or parts[0] != "":
        return None
    body = _load_scripts(root / "package.json").get(parts[1])
    if body is None:
        return None
    segments = [s.strip() for s in body.split("&&") if s.strip()]
    return segments if len(segments) > 1 else None


def _run_maximal(cmd: str, run):
    """Run one maximal command once and return (exit_code, failure_detail). A
    root aggregate runs segment-by-segment, stopping at the first non-zero
    segment and reporting where the chain broke; anything else runs whole."""
    segments = _chain_segments(cmd, ROOT)
    if segments is None:
        return run(cmd), None
    for i, segment in enumerate(segments):
        code = run(segment)
        if code != 0:
            detail = f"chain broke at {segment}"
            if i + 1 < len(segments):
                detail += f", {segments[i + 1]} not reached"
            return code, detail
    return 0, None


def _stray_files(change_dir: Path):
    """Unknown files at the change top level — orphans a run left behind."""
    return sorted(
        path.name
        for path in change_dir.iterdir()
        if path.is_file() and path.name not in KNOWN_ARTIFACTS
    )


def _rel(path: Path):
    """Repo-relative path for messages; falls back to the path itself when it lies
    outside ROOT (test fixtures under tmp_path)."""
    try:
        return path.relative_to(ROOT)
    except ValueError:
        return path


def check_change(change_dir: Path, run=run_command):
    """Return errors for one change: each checked task must carry a `验证:`
    command (`none` is banned) that is covered by a maximal command which re-ran
    clean (self-referential commands are skipped, not run), and no orphan file
    may sit at the change top level. `run` is injectable so tests supply exit
    codes without executing real commands."""
    tasks_file = change_dir / "tasks.md"
    if not tasks_file.is_file():
        return []
    rel = _rel(change_dir)
    errors = []
    checked = [t for t in parse_tasks(tasks_file.read_text(encoding="utf-8")) if t["checked"]]
    # Maximal command set: expand every verify command over the script graph
    # (dict keys dedup identical strings), drop covered commands, run each
    # survivor once.
    leaves = {}
    for task in checked:
        cmd = task["verify"]
        if cmd is None or _is_self_check(cmd):
            continue
        leaves[cmd] = frozenset(_leaf_commands(cmd, ROOT))
    maximal = _maximal_commands(leaves)
    results = {cmd: _run_maximal(cmd, run) for cmd in maximal}
    for task in checked:
        number = task["number"]
        cmd = task["verify"]
        if cmd is None:
            errors.append(
                f"{rel}: task {number} 验证: none is banned; rewrite as a reproducible command"
            )
        elif not _is_self_check(cmd):
            owner = next(m for m in maximal if leaves[cmd] <= leaves[m])
            code, detail = results[owner]
            if code != 0:
                broke = f" ({detail})" if detail else ""
                errors.append(f"{rel}: task {number} 验证 command exit {code}{broke} — not done")
    for name in _stray_files(change_dir):
        errors.append(f"{rel}: orphan file '{name}' — a change holds only its artifacts")
    return errors


def main() -> int:
    if not CHANGES_DIR.is_dir():
        print("check_tasks OK: no changes directory")
        return 0
    errors = []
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
