#!/usr/bin/env python3
"""Task-completion gate: every checked task must carry fresh, reproducible evidence.

An in-flight change's `tasks.md` marks a task done with `- [x]`. This gate refuses
to accept that mark unless the task's own `验证:` command re-runs to a zero exit
code AND an approved findings file exists — so "checked" cannot mean "claimed".
The trust anchor is a deterministic command's exit code, never an agent's prose.

For each `- [x]` task in every in-flight change (`openspec/changes/*/`, excluding
`archive/`):

- Collect every checked task's `验证:` command, expand each over the root and
  sub-package `package.json` script graph into leaf commands, and run only the
  maximal ones (a command whose leaves are covered by another is dropped), each
  once. A root aggregate (`&&` chain) runs segment-by-segment so a failure names
  the broken segment and every task it covered is judged not done. A command
  pointing back at this gate (`check_tasks.py` / `check:tasks`) is skipped —
  never run, never an error. A checked task with `验证: none` (or no `验证:`
  field) is an error: every task must carry a reproducible command, judgement
  tasks included.
- Require `.findings/task-<number>-r<N>.md` whose latest round has
  `verdict: approved` and real content beyond the machine header: a normal task
  needs one non-empty body line; a `体检` task needs a heading-and-conclusion
  line per health-check dimension (①-④, plus ⑤ when the header says
  `state: archive`). Findings live in the change's `.findings/` directory, which
  is gitignored and travels with the change into `archive/` on archive.
- Reject a misplaced `task-*.md` at the change top level, or any non-`task-*.md`
  file inside `.findings/` — the reviewer may write reports only, and only there.

When `~/.claude/superpowers` is absent, the skill-presence check is skipped (the
gate still grades findings and exit codes), so a machine without superpowers does
not break.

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

SUPERPOWERS = Path.home() / ".claude" / "superpowers"
SKILLS = ("verification-before-completion", "subagent-driven-development")

# Top-level files a change directory legitimately holds; anything else is a
# reviewer writing outside its report-only boundary. `.findings` is the report
# directory itself (a directory, so iterdir's file filter skips it).
KNOWN_ARTIFACTS = {"tasks.md", "proposal.md", "design.md", ".openspec.yaml"}
FINDINGS_DIR = ".findings"

TASK_LINE = re.compile(r"^\s*-\s*\[([ xX])\]\s+(\S+)")
# The verify command is always the final backticked token on the task line, so
# anchor at end-of-line: a task whose *description* mentions `验证:` literally
# must not have that mention mistaken for the command.
VERIFY_CMD = re.compile(r"验证:\s*`([^`]+)`\s*$")
# The `验证:` field without a backticked command (`验证: none`), cut off the
# description so the task text stays clean.
VERIFY_FIELD = re.compile(r"验证:.*$")
FINDINGS_NAME = re.compile(r"^task-(.+)-r(\d+)\.md$")
# A machine-header field of a findings file, in either accepted shape (bare
# leading `key: value` lines, or the same lines inside a ```yaml fenced block).
FINDINGS_FIELD = re.compile(r"^(verdict|command|exit_code|severity|state):")

# Full-name headings a 体检 findings body must carry, one per health-check
# dimension; the last applies only in archive state.
DIMENSIONS = (
    "维度①文档断言",
    "维度②死代码",
    "维度③规则重复",
    "维度④可门禁化LL",
    "维度⑤Plan过期",
)
APPLY_DIMENSIONS = 4  # apply state checks ①-④; ⑤ needs the whole-repo view


def parse_tasks(text: str):
    """Parse task items into {number, checked, verify, desc}. `verify` is the
    backticked command after `验证:`, or None for `验证: none` / no field.
    `desc` is the task text before the command, used to spot 体检 tasks.
    Continuation lines are ignored — the checkbox, number and 验证 field all sit
    on the task line."""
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


def parse_findings(path: Path):
    """(verdict, state, body) of a findings file. The machine header is either
    the leading `key: value` lines or, in the shape reviewer.agent.md prescribes,
    a `# Title` heading followed by those lines inside a ```yaml fenced block;
    the heading and fence lines are skipped, not body. Everything after the
    header block is the body. `state` defaults to "apply" when the header omits
    it; verdict is None when the file is absent, unreadable or names no
    verdict."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None, "apply", []
    idx = 0
    # Prescribed shape: skip the title heading and reach the fence; a bare
    # header starts with fields directly and no skipping happens.
    if idx < len(lines) and lines[idx].lstrip().startswith("#"):
        idx += 1
        while idx < len(lines) and not lines[idx].strip():
            idx += 1
    fenced = idx < len(lines) and lines[idx].lstrip().startswith("```")
    if fenced:
        idx += 1  # skip the opening fence line
    fields = {}
    while idx < len(lines):
        stripped = lines[idx].strip()
        if fenced and stripped.startswith("```"):
            idx += 1  # skip the closing fence line; body starts after it
            break
        if not FINDINGS_FIELD.match(stripped):
            break
        key, _, value = stripped.partition(":")
        fields[key] = value.strip()
        idx += 1
    return fields.get("verdict"), fields.get("state", "apply"), lines[idx:]


def latest_findings(change_dir: Path, number: str):
    """Path of the highest-numbered findings round for a task, or None when no
    findings file exists. Round numbers compare numerically (r10 > r2)."""
    best_round, best_path = -1, None
    for path in (change_dir / FINDINGS_DIR).glob(f"task-{number}-r*.md"):
        m = FINDINGS_NAME.match(path.name)
        if not m or m.group(1) != number:
            continue
        round_no = int(m.group(2))
        if round_no > best_round:
            best_round, best_path = round_no, path
    return best_path


def _dimension_line(body, dim: str):
    """True when a body line names the dimension and carries its conclusion on
    the same line ('已查，无' is a legal conclusion)."""
    for line in body:
        if dim in line:
            rest = line.replace(dim, "", 1).strip("# :：")
            if rest:
                return True
    return False


def _grade_findings_body(desc: str, state: str, body):
    """Problems with an approved findings body, graded by task type: a normal
    task needs one non-empty line; a health-check task (named with the exact
    `体检` anchor, not merely mentioning the word) needs a heading-and-conclusion
    line for each dimension of its state (①-④ apply, ①-⑤ archive)."""
    if "`体检`" not in desc:
        return (
            [] if any(line.strip() for line in body) else ["have no body beyond the machine header"]
        )
    required = DIMENSIONS if state == "archive" else DIMENSIONS[:APPLY_DIMENSIONS]
    return [
        f"missing 体检 dimension '{dim}' (heading and conclusion required)"
        for dim in required
        if not _dimension_line(body, dim)
    ]


def run_command(cmd: str) -> int:
    """Run a task's verification command through the shell and return its exit code."""
    try:
        return subprocess.run(cmd, cwd=ROOT, shell=True, capture_output=True).returncode
    except OSError:
        return 127


# A verify command naming these substrings points back at this gate; running it
# would recurse, so it is skipped (the task is still graded for findings).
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


def _grade_findings(change_dir: Path, rel, task):
    """Errors for one checked task's findings: the latest round must exist, be
    approved, and carry a body graded by task type."""
    number = task["number"]
    findings = latest_findings(change_dir, number)
    verdict, state, body = parse_findings(findings) if findings else (None, "apply", [])
    if verdict is None:
        return [f"{rel}: task {number} checked but has no findings file"]
    if verdict != "approved":
        return [f"{rel}: task {number} findings verdict '{verdict}' is not approved"]
    return [
        f"{rel}: task {number} approved findings {problem}"
        for problem in _grade_findings_body(task["desc"], state, body)
    ]


def _stray_files(change_dir: Path):
    """Files a reviewer wrote outside its report-only boundary. Two layers:
    - change top level: only known artifacts belong; a `task-*.md` here is a
      misplaced report (it must live under `.findings/`), any other unknown file
      is a stray.
    - `.findings/`: every file must be a `task-*.md` report; anything else is a
      reviewer writing outside its reports."""
    strays = []
    for path in change_dir.iterdir():
        if not path.is_file() or path.name in KNOWN_ARTIFACTS:
            continue
        strays.append(path.name)
    findings_dir = change_dir / FINDINGS_DIR
    if findings_dir.is_dir():
        for path in findings_dir.iterdir():
            if path.is_file() and not FINDINGS_NAME.match(path.name):
                strays.append(f"{FINDINGS_DIR}/{path.name}")
    return sorted(strays)


def _rel(path: Path):
    """Repo-relative path for messages; falls back to the path itself when it lies
    outside ROOT (test fixtures under tmp_path)."""
    try:
        return path.relative_to(ROOT)
    except ValueError:
        return path


def check_change(change_dir: Path, run=run_command):
    """Return errors for one change: each checked task must carry a `验证:`
    command (`none` is banned), that command must be covered by a maximal
    command that re-ran clean (self-referential commands are skipped, not run),
    and each must have an approved findings file with a graded body; no stray
    (non-findings) files may appear. `run` is injectable so tests supply exit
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
        errors.extend(_grade_findings(change_dir, rel, task))
    for name in _stray_files(change_dir):
        errors.append(f"{rel}: stray file '{name}' — reviewer may write .findings/task-*.md only")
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
