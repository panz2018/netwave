#!/usr/bin/env python3
"""Proposal gate: in-flight proposals must cite prior art and non-goals.

Every in-flight change proposal (`openspec/changes/*/proposal.md`, excluding
`archive/` — archived changes are settled history and are never retroactively
required to meet new rules) MUST carry two sections with substance:

- `## Non-goals`: at least one non-empty line before the next level-2
  heading — what this change explicitly will NOT do.
- `## Prior art`: at least one non-empty line, and at least one line that
  is a real citation: a URL, a repo-internal file path (a token ending in a
  known source/config extension), or the explicit statement 无现成方案
  ("no existing solution", which must be honest, not a dodge — the gate
  checks structure, review checks honesty).
- `## 专家增补` (expert blindspot): the section MUST exist, but content may
  be empty — an empty section or a lone 无 ("none") is a legal exit (the
  prompt asks "what would a top expert add that nobody requested"; honest
  silence is valid). When non-empty, every bullet line MUST carry a concrete
  reference — a backticked identifier, a repo file path, or a URL — or it
  is padding and red. Semantic quality stays with review.
- `## 已定裁决` (decision capture): the section MUST exist and be non-empty;
  each entry is `- `keyword`：explanation` and each keyword MUST be referenced
  (backticked) by a task line in tasks.md — the decision's execution carrier.
  At apply-complete state (every non-carrier task checked), each keyword's
  carrier task line must also be checked, so a late decision cannot close
  unchecked.

Zero exemptions: no skip markers, no allowlists. An honest 无现成方案 is a
legal exit, not an exemption. No in-flight changes means pass, so the gate
is green on the day it lands.

Section headings are matched case-insensitively at level 2 (`##` + space);
level-3 headings do not count as sections.

Quality of citations (authority, specificity) is a semantic judgement and
belongs to review, not here.

Usage: python3 scripts/check_proposal.py   (wired into pnpm check:meta)
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent / "versions"))
from lib.repository import SKIP_DIRS  # noqa: E402 — single source

ROOT = Path(__file__).resolve().parent.parent
CHANGES_DIR = ROOT / "openspec" / "changes"
ARCHIVE_DIR = CHANGES_DIR / "archive"

REQUIRED = ("Non-goals", "Prior art")
BLINDSPOT = "专家增补"
NO_PRIOR_STATEMENT = "无现成方案"
NO_ADDITION_STATEMENTS = {"无", "无。", "无."}
CITATION = re.compile(r"https?://|\S+\.(?:rs|py|ts|md|json|ya?ml|toml)\b", re.IGNORECASE)
BACKTICK = re.compile(r"`[^`]+`")

# Apply-step anchors are read from config.yaml at runtime (each guidance entry
# ends with a `（锚点 `X`）` marker), so config.yaml is the single source of
# truth and this gate cannot drift from the guidance it grades against. A
# closing task line in tasks.md must carry each anchor, otherwise an apply step
# was silently dropped.
ANCHOR_MARKER = re.compile(r"锚点\s*`([^`]+)`")
CHECKED_LINE = re.compile(r"^\s*-\s*\[[ xX]\]")
CONFIG_YAML = ROOT / "openspec" / "config.yaml"

# Decision-capture rule: an in-flight proposal must carry a `## 已定裁决`
# section listing every decision as `- `keyword`：explanation`, and every
# keyword must have a task line in tasks.md that references it (the keyword
# backticked anywhere in the line). At apply-complete state — every task that
# is not itself a decision carrier is checked — each keyword's carrier task
# line must also be checked, so a late decision cannot evaporate unchecked.
DECISION_SECTION = "已定裁决"
DECISION_KEYWORD = re.compile(r"^-\s*`([^`]+)`：")
TASK_LINE = re.compile(r"^\s*-\s*\[([ xX])\]")

# Verify-field rule (same criterion as check_tasks.py, which bans `验证: none` for
# checked tasks; this gate checks every task line, unchecked included, so
# drafting cannot introduce none). The only acceptable form is a backticked
# command at end of line — the same anchored pattern check_tasks.py uses, so a
# task whose description merely mentions `验证:` is not mistaken for the field.
VERIFY_CMD = re.compile(r"验证:\s*`([^`]+)`\s*$")

# Reference-relocation rule: when a change renames/moves/deletes files, the
# `引用归位` closing task must list every such file so its prose references in
# specs/docs get updated. The authoritative file set is the diff from this
# change's baseline (renamed/moved/deleted entries; pure content edits are out
# of scope — they change no reference). The gate checks list completeness only;
# whether the prose was actually updated is a semantic judgement left to review.
RELOCATE_ANCHOR = "引用归位"

# Phrases an agent might write to waive a closing step. They are not a
# self-report exit: when the machine-derived list is non-empty, declaring one of
# these is itself red (see check_reference_relocation / check_old_names_cleared).
_NOT_APPLICABLE_PHRASES = ("不适用。", "不适用.", "不适用")

# Spans that are *discussion* of the waiver, not a waiver declaration: 「...」
# quotes and `...` backticks. Stripped before scanning so a task that talks about
# removing the 不适用 exit (e.g. 「记不适用」, `删除不适用出口`) is not mistaken for
# one that declares 不适用.
_QUOTED_SPAN = re.compile(r"「[^」]*」|`[^`]*`")


def _declares_not_applicable(blob: str) -> bool:
    """True when the task text waives the step with a bare 不适用 declaration.
    Mentions inside 「」 quotes or backticks are stripped first, so prose that
    merely discusses the 不适用 exit does not count as declaring it."""
    stripped = _QUOTED_SPAN.sub("", blob)
    return any(phrase in stripped for phrase in _NOT_APPLICABLE_PHRASES)


# Emitted when the baseline cannot be derived and the gate falls back to HEAD,
# so committed renames/moves/deletes are silently out of scope for this run.
_BASELINE_FALLBACK_NOTE = (
    "check_proposal: 未能定位本 change 首提交，按 HEAD 核对，已提交改动不在核对范围内"
)


def _change_baseline(change_name):
    """Diff baseline for one change: the commit just before this change's first
    commit, so both committed and uncommitted renames/moves/deletes are visible.

    Derived as the parent of the earliest commit touching
    `openspec/changes/<name>/*`. Falls back to `HEAD` (with a stderr note, never
    silent) when the change directory has no commit yet (drafting) or git cannot
    answer. Known boundaries, accepted by design: a CI shallow clone cannot see
    the first commit and falls back to HEAD; two changes whose commits interleave
    on one long branch let each other's renames/moves/deletes leak into this diff
    (a false red, never a miss); after archiving the pathspec no longer matches
    the moved directory and falls back to HEAD."""
    try:
        out = subprocess.run(
            [
                "git",
                "log",
                "--format=%H",
                "--reverse",
                "--",
                f"openspec/changes/{change_name}/*",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        print(_BASELINE_FALLBACK_NOTE, file=sys.stderr)
        return "HEAD"
    commits = [ln for ln in out.splitlines() if ln.strip()]
    if not commits:
        print(_BASELINE_FALLBACK_NOTE, file=sys.stderr)
        return "HEAD"
    return f"{commits[0]}^"


def renamed_or_deleted_files(change_name):
    """Return the set of file paths the diff from this change's baseline reports
    as renamed/moved/deleted (renames contribute both old and new paths). Empty
    when git is unavailable, nothing changed against the baseline, or only
    adds/modifies exist — in those cases there is nothing for `引用归位` to list."""
    baseline = _change_baseline(change_name)
    try:
        # core.quotePath=false so non-ASCII paths print as raw UTF-8 (git's
        # default octal-quotes+wraps them in quotes, which would never match
        # the plain path a task line lists). -M forces rename detection on so a
        # move reports as one R entry (both paths) regardless of the user's
        # diff.renames config.
        out = subprocess.run(
            ["git", "-c", "core.quotePath=false", "diff", "-M", "--name-status", baseline],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return set()
    paths = set()
    for line in out.splitlines():
        parts = line.split("\t")
        status = parts[0]
        if status.startswith("R") and len(parts) >= 3:
            paths.add(parts[1])
            paths.add(parts[2])
        elif status.startswith("D") and len(parts) >= 2:
            paths.add(parts[1])
    return paths


# --- machine-derived retired list (旧名清零 / 引用归位 grading) ---------------------

# File suffixes whose comments/prose can hold a stale reference. The grep walks
# only these plus markdown, so binary/build outputs never slow it down.
_GREP_SUFFIXES = (
    ".rs",
    ".py",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".mts",
    ".sh",
    ".md",
    ".toml",
    ".json",
    ".yaml",
    ".yml",
)


def _diff_name_status(baseline):
    """Raw `git diff -M --name-status <baseline>` lines, or [] when git is unavailable."""
    try:
        return subprocess.run(
            ["git", "-c", "core.quotePath=false", "diff", "-M", "--name-status", baseline],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError):
        return []


def _git_show(baseline, path: str):
    """Content of `path` at `baseline`, or None when it does not exist there."""
    try:
        return subprocess.run(
            ["git", "show", f"{baseline}:{path}"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def _pkg_script_keys(text: str):
    """Set of `scripts` keys in a package.json text; empty on parse failure."""
    try:
        return set(json.loads(text).get("scripts", {}))
    except (ValueError, TypeError):
        return set()


def _cargo_member_feature_keys(text: str):
    """Set of `[workspace] members` and `[features]` keys in a Cargo.toml text."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return set()
    keys = {str(m) for m in data.get("workspace", {}).get("members", [])}
    keys |= set(data.get("features", {}))
    return keys


def _manifest_key_removals(baseline):
    """Identifiers removed from manifests by the diff: package.json script keys and
    Cargo.toml members/features present at baseline but gone now."""
    removals = set()
    for line in _diff_name_status(baseline):
        parts = line.split("\t")
        if not parts or parts[0].startswith("A"):
            continue  # added files retire nothing
        path = parts[-1]
        if path.endswith("package.json"):
            old, new = (
                _pkg_script_keys(_git_show(baseline, path) or ""),
                _pkg_script_keys(
                    (ROOT / path).read_text(encoding="utf-8") if (ROOT / path).is_file() else ""
                ),
            )
        elif path.endswith("Cargo.toml"):
            old, new = (
                _cargo_member_feature_keys(_git_show(baseline, path) or ""),
                (
                    _cargo_member_feature_keys((ROOT / path).read_text(encoding="utf-8"))
                    if (ROOT / path).is_file()
                    else set()
                ),
            )
        else:
            continue
        removals |= old - new
    return removals


def _tracked_basenames():
    """basename -> count of tracked paths carrying it (git ls-files), so the
    caller keeps only uniquely-named retired files for short-name grep."""
    try:
        out = subprocess.run(
            ["git", "-c", "core.quotePath=false", "ls-files"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return {}
    counts: dict[str, int] = {}
    for line in out.splitlines():
        if line.strip():
            name = line.rsplit("/", 1)[-1]
            counts[name] = counts.get(name, 0) + 1
    return counts


def _retired_paths(baseline):
    """Old paths retired by the diff: rename 'from' side + deleted paths (the new
    path of a rename still exists, so it is not retired)."""
    paths = set()
    for line in _diff_name_status(baseline):
        parts = line.split("\t")
        status = parts[0]
        if status.startswith("R") and len(parts) >= 3:
            paths.add(parts[1])
        elif status.startswith("D") and len(parts) >= 2:
            paths.add(parts[1])
    return paths


def retired_names(change_name):
    """Every identifier the diff retires, for machine grading of 旧名清零: retired
    full paths, uniquely-named retired basenames, and manifest key removals. Empty
    when git is unavailable or the diff has no rename/move/delete/manifest-key change."""
    baseline = _change_baseline(change_name)
    names = set(_retired_paths(baseline)) | _manifest_key_removals(baseline)
    counts = _tracked_basenames()
    for path in _retired_paths(baseline):
        base = path.rsplit("/", 1)[-1]
        if counts.get(base, 0) <= 1:  # unique name -> short reference is a real signal
            names.add(base)
    return names


def _grep_roots():
    """Yield scannable text files for the retired-name grep, excluding build/dep
    dirs, the archive, in-flight change prose, and test fixtures (deliberate decoys)."""
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in _GREP_SUFFIXES:
            continue
        rel = path.relative_to(ROOT)
        if any(part in SKIP_DIRS or part.startswith("target") for part in rel.parts):
            continue
        posix = rel.as_posix()
        if "openspec/changes/" in posix or posix.startswith("scripts/tests/"):
            continue
        yield path


def check_old_names_cleared(change_dir):
    """Grade the `旧名清零` anchor by machine: when a checked task carries it, derive
    the retired list from this change's baseline diff and grep the live tree — any
    surviving reference is red with file+line, regardless of what the agent listed.
    The list is computed first: when it is non-empty, declaring 不适用 is itself red
    (no self-report exit). Dormant when the anchor is absent or no task is checked."""
    if "旧名清零" not in guidance_anchors():
        return []
    tasks = change_dir / "tasks.md"
    if not tasks.is_file():
        return []
    items = _checked_item_texts(tasks.read_text(encoding="utf-8").splitlines(), "旧名清零")
    if not items:
        return []  # no checked 旧名清零 task yet -> nothing to grade
    blob = "\n".join(items)
    names = retired_names(change_dir.name)
    if not names:
        return []  # pure add/modify change: nothing retired to clear
    if _declares_not_applicable(blob):
        return [
            f"{_rel(change_dir)}: '旧名清零' declares 不适用 but the baseline diff "
            f"retires {sorted(names)} — a non-empty retired list must be cleared, not waived"
        ]
    errors = []
    for path in _grep_roots():
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        rel = _rel(path)
        for i, line in enumerate(lines, 1):
            for name in names:
                if name in line:
                    errors.append(
                        f"{rel}:{i}: retired name '{name}' still referenced "
                        "(旧名清零 graded by git diff, not by the agent's list)"
                    )
    return errors


def _checked_item_texts(lines, anchor):
    """Concatenated text of every checked task item (a `- [x]` line plus its
    indented continuation lines) whose text carries `anchor`. Long task text
    wraps across lines, so the anchor and the listed paths may sit on any of
    them; only checked items count."""
    items = []
    cur = None
    for ln in lines:
        if TASK_LINE.match(ln):
            if cur is not None:
                items.append(cur)
            checked = TASK_LINE.match(ln).group(1) in "xX"
            cur = ln if checked else None
        elif cur is not None and ln.strip():
            cur += "\n" + ln
    if cur is not None:
        items.append(cur)
    return [it for it in items if anchor in it]


def check_reference_relocation(change_dir):
    """Return errors for the `引用归位` rule on one change. Active only when
    config.yaml declares the anchor. The renamed/moved/deleted list is derived from
    this change's baseline diff first; when it is non-empty, a checked `引用归位`
    task must list every path — declaring 不适用 is itself red (no self-report exit).
    A missing path means a moved/renamed file's references were not accounted for."""
    if RELOCATE_ANCHOR not in guidance_anchors():
        return []
    rel = _rel(change_dir)
    tasks = change_dir / "tasks.md"
    if not tasks.is_file():
        return []
    items = _checked_item_texts(tasks.read_text(encoding="utf-8").splitlines(), RELOCATE_ANCHOR)
    if not items:
        return []  # anchor coverage (existence) is graded by check_guidance_coverage
    blob = "\n".join(items)
    rd = sorted(renamed_or_deleted_files(change_dir.name))
    if not rd:
        return []  # nothing renamed/moved/deleted against the baseline -> nothing to list
    if _declares_not_applicable(blob):
        return [
            f"{rel}: '引用归位' declares 不适用 but the baseline diff renames/moves/deletes "
            f"{rd} — a non-empty list must be listed, not waived"
        ]
    missing = [p for p in rd if p not in blob]
    return [
        f"{rel}: '引用归位' task does not list renamed/moved/deleted file '{p}' "
        "(every such file from the baseline diff must appear in the checked 引用归位 task)"
        for p in missing
    ]


def guidance_anchors():
    """Return the apply-guidance anchors, in order, parsed from the
    `operations.apply.guidance` block of openspec/config.yaml. Each guidance
    entry carries a trailing `（锚点 `X`）` marker; the anchors are extracted
    in document order so the gate mirrors the guidance exactly."""
    text = CONFIG_YAML.read_text(encoding="utf-8")
    apply_block = text.split("  apply:", 1)[1].split("  archive:", 1)[0]
    return ANCHOR_MARKER.findall(apply_block)


def _rules_tasks_section_text(text):
    """Body of the rules.tasks block in a config.yaml text: the lines after the
    2-space-indented `tasks:` key, up to the next line indented less than its
    items (a sibling rules key, `operations:`, or a column-0 comment). None when
    the section is absent."""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if re.match(r"^  tasks:\s*$", ln)), None)
    if start is None:
        return None
    body = []
    for ln in lines[start + 1 :]:
        if ln.strip() and not ln.startswith("    "):
            break
        body.append(ln)
    return "\n".join(body)


def check_config_rules_no_anchor_enumeration():
    """Return errors when config.yaml's rules.tasks copies the anchor enumeration.

    operations.apply.guidance defines each closing-step anchor with an end-of-line
    「锚点 `X`」 marker; rules.tasks MUST point at that machine-defined set, never
    list it — two copies of the same list drift apart.
    Threshold: >= 2 distinct guidance-anchor names appear as complete backticked
    spans inside rules.tasks = enumeration. A single legitimate reference (e.g. a
    rule keyed on `三轴`) stays green; a pointer span like `operations.apply.guidance`
    or unrelated backticked text (`验证:`, `- [ ]`) is not an anchor name and never
    counts. Dormant when rules.tasks is absent."""
    section = _rules_tasks_section_text(CONFIG_YAML.read_text(encoding="utf-8"))
    if section is None:
        return []
    anchors = set(guidance_anchors())
    found = {m.strip("`") for m in BACKTICK.findall(section)} & anchors
    if len(found) >= 2:
        return [
            f"{_rel(CONFIG_YAML)}: rules.tasks enumerates guidance anchors "
            f"{sorted(found)} — rewrite to point at the set "
            "(`operations.apply.guidance` 锚点标记定义的全集) instead of copying "
            "the list (two copies drift)"
        ]
    return []


def _rel(path):
    """Repo-relative path for error messages; falls back to the path itself
    when it lies outside ROOT (test fixtures under tmp_path)."""
    try:
        return path.relative_to(ROOT)
    except ValueError:
        return path


def section_body(lines, title):
    """Return body lines of a level-2 `## <title>` section (case-insensitive),
    up to the next level-2 heading; None if the heading is absent."""
    pat = re.compile(rf"^##\s+{re.escape(title)}\s*$", re.IGNORECASE)
    for i, line in enumerate(lines):
        if pat.match(line):
            body = []
            for nxt in lines[i + 1 :]:
                if re.match(r"^##\s", nxt):
                    break
                body.append(nxt)
            return body
    return None


def check_blindspot(lines, rel):
    """`## 专家增补`: existence hard, content optional; non-empty bullets
    must each carry a concrete reference (backtick / path / URL)."""
    pat = re.compile(rf"^##\s+{re.escape(BLINDSPOT)}\s*$", re.IGNORECASE)
    start = None
    for i, line in enumerate(lines):
        if pat.match(line):
            start = i
            break
    if start is None:
        return [f"{rel}: missing required section '## {BLINDSPOT}'"]
    errs = []
    items = []  # (start_line_no, joined_text) — a bullet plus its continuations
    cur_no, cur = None, []
    for offset, line in enumerate(lines[start + 1 :], start=start + 2):
        if re.match(r"^##\s", line):
            break
        stripped = line.strip()
        if stripped.startswith(("- ", "* ")):
            if cur_no is not None:
                items.append((cur_no, " ".join(cur)))
            cur_no, cur = offset, [stripped[2:]]
        elif stripped and cur_no is not None:
            cur.append(stripped)
    if cur_no is not None:
        items.append((cur_no, " ".join(cur)))
    for no, text in items:
        if text in NO_ADDITION_STATEMENTS:
            continue
        if not (BACKTICK.search(text) or CITATION.search(text)):
            errs.append(
                f"{rel}:{no}: '{BLINDSPOT}' bullet lacks a concrete "
                "reference (need a backticked identifier, repo file path, or URL)"
            )
    return errs


def check_file(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    rel = path.relative_to(ROOT)
    errs = []
    for title in REQUIRED:
        body = section_body(lines, title)
        if body is None:
            errs.append(f"{rel}: missing required section '## {title}'")
            continue
        content = [ln for ln in body if ln.strip()]
        if not content:
            errs.append(f"{rel}: section '## {title}' has no content")
        elif title == "Prior art" and not any(
            CITATION.search(ln) or NO_PRIOR_STATEMENT in ln for ln in content
        ):
            errs.append(
                f"{rel}: '## Prior art' has no citation "
                "(need a URL, a repo file path, or 无现成方案)"
            )
    errs.extend(check_blindspot(lines, rel))
    return errs


def check_guidance_coverage(change_dir):
    """Return the apply-guidance anchors missing from `change_dir/tasks.md`.

    An anchor is covered when at least one checked task line (`- [ ]` or
    `- [x]`) contains it. Prose, headings and non-checkbox bullets do not
    count. Existence only, never a count — one guidance step may map to
    several tasks, and an explicit skip written as a checked task line
    (anchor + 跳过 + ISO date) still carries the anchor and so counts as
    covered. Returns the missing anchors in guidance order; empty means the
    closing tasks cover every apply step."""
    tasks = change_dir / "tasks.md"
    anchors = guidance_anchors()
    if not tasks.is_file():
        return list(anchors)
    checked = [
        ln for ln in tasks.read_text(encoding="utf-8").splitlines() if CHECKED_LINE.match(ln)
    ]
    return [anchor for anchor in anchors if not any(anchor in ln for ln in checked)]


def check_verify_field(change_dir):
    """Return errors for the `验证:` field rule on one change: every task item in
    tasks.md MUST carry a backticked `验证:` command, so each task states how its
    completion is re-verified. `验证: none` is banned (same criterion as check_tasks.py,
    which bans it for checked tasks; this gate checks ALL task lines, unchecked
    included, because drafting must not introduce none): a judgement-type task
    rewrites its verification as a product-existence command (e.g. a `test -f`
    on the artifact plus a `grep -c` per-dimension heading count). An item is a
    `- [ ]`/`- [x]` line plus its indented continuation lines (markdown wraps
    long task text, so the field may sit on any of them). Missing field or a
    field without a backticked command -> red with the checkbox line number."""
    tasks = change_dir / "tasks.md"
    if not tasks.is_file():
        return []
    rel = _rel(change_dir)
    errors = []
    cur_no, cur_field, cur_cmd = None, False, False

    def _flush():
        if cur_no is None or cur_cmd:
            return
        errors.append(
            f"{rel}:{cur_no}: "
            + (
                "task line has `验证:` without a backticked command — `验证: none` "
                "is banned; rewrite as a reproducible command (judgement tasks: "
                "product-existence checks, e.g. `test -f <artifact>` + `grep -c`)"
                if cur_field
                else "task line has no `验证:` field (every task must carry `验证: `<command>``)"
            )
        )

    for i, ln in enumerate(tasks.read_text(encoding="utf-8").splitlines(), 1):
        if TASK_LINE.match(ln):
            _flush()
            cur_no, cur_field, cur_cmd = i, "验证:" in ln, bool(VERIFY_CMD.search(ln))
        elif cur_no is not None and ln.strip():
            cur_field = cur_field or "验证:" in ln
            cur_cmd = cur_cmd or bool(VERIFY_CMD.search(ln))
    _flush()
    return errors


def check_decision_capture(change_dir):
    """Return errors for the `## 已定裁决` decision-capture rule on one change.

    The proposal must carry a non-empty `## 已定裁决` section whose entries are
    `- `keyword`：explanation`, and every keyword must be referenced (backticked
    anywhere) by a task line in tasks.md — the decision's execution carrier.
    At apply-complete state — every task line that is not itself a decision
    carrier is checked — each keyword's carrier task line must also be checked,
    so a decision appended mid-apply cannot close unchecked."""
    rel = _rel(change_dir)
    lines = (change_dir / "proposal.md").read_text(encoding="utf-8").splitlines()
    body = section_body(lines, DECISION_SECTION)
    if body is None:
        return [f"{rel}: missing required section '## {DECISION_SECTION}'"]
    keywords = [m.group(1) for ln in body if (m := DECISION_KEYWORD.match(ln))]
    if not keywords:
        return [
            f"{rel}: section '## {DECISION_SECTION}' has no decision "
            "(need at least one `- `keyword`：` entry)"
        ]
    tasks = change_dir / "tasks.md"
    task_lines = tasks.read_text(encoding="utf-8").splitlines() if tasks.is_file() else []
    keyword_set = set(keywords)
    carriers = {kw: [] for kw in keywords}  # keyword -> checked flags of its task items
    other_unchecked = False  # a task item referencing no keyword stays unchecked
    # A task item is a `- [ ]`/`- [x]` line plus its indented continuation
    # lines (markdown wraps long task text); keywords may sit on any of them,
    # and the item's checked state is the checkbox on its first line.
    cur_checked = None
    cur_kws = set()

    def _flush():
        nonlocal other_unchecked
        if cur_checked is None:
            return
        if cur_kws:
            for kw in cur_kws:
                carriers[kw].append(cur_checked)
        elif not cur_checked:
            other_unchecked = True

    for ln in task_lines:
        m = TASK_LINE.match(ln)
        if m:
            _flush()
            cur_checked = m.group(1) != " "
            cur_kws = {k.strip("`") for k in BACKTICK.findall(ln)} & keyword_set
        elif cur_checked is not None and ln.strip():
            cur_kws |= {k.strip("`") for k in BACKTICK.findall(ln)} & keyword_set
    _flush()
    errs = [
        f"{rel}: decision keyword '{kw}' has no task line in tasks.md "
        "(every 已定裁决 keyword must map to a task carrying it)"
        for kw in keywords
        if not carriers[kw]
    ]
    if not other_unchecked:
        errs.extend(
            f"{rel}: decision keyword '{kw}' carrier task not checked at apply-complete "
            "state (all other tasks are done; the decision task must close too)"
            for kw in keywords
            if carriers[kw] and not all(carriers[kw])
        )
    return errs


# Machine-judgment rule: a change that ADDS rules (ADDED Requirement in its
# spec deltas, or new `### LL-` ledger entries in the working diff) must carry
# a `## 机器化判定` section with one line per addition — `- <name>：<existing
# command>` or `- <name>：不可机器化：<reason>`. MODIFIED deltas do not count
# (their semantic growth is graded by the shrink-only budget review axis).
# When nothing is added, the section states 无. Broad wording like 暂不可机器化
# without the exact prefix is not an exit.
MACHINE_SECTION = "机器化判定"
MJ_LINE = re.compile(r"^-\s*([^：:]+)[：:]\s*(.*)$")
NOT_MACHINEABLE = re.compile(r"^不可机器化[：:]\s*(\S.*)$")
ADDED_SECTION = re.compile(r"^##\s.*ADDED", re.IGNORECASE)
LEVEL2 = re.compile(r"^##\s")
REQ_TITLE = re.compile(r"^### Requirement:\s*(.+)$")
LEDGER_ADDED = re.compile(r"^\+\s*###\s+(LL-\d+)")
LEDGER_DIR_REL = "openspec/specs/lessons-learned"


def _added_requirement_titles(change_dir):
    """Titles of `### Requirement:` headings inside `## ADDED Requirements`
    sections of the change's spec deltas (MODIFIED sections excluded)."""
    titles = []
    specs_dir = change_dir / "specs"
    if not specs_dir.is_dir():
        return titles
    for spec in sorted(specs_dir.glob("*/*.md")):
        in_added = False
        for line in spec.read_text(encoding="utf-8").splitlines():
            if LEVEL2.match(line):
                in_added = bool(ADDED_SECTION.match(line))
            elif in_added:
                m = REQ_TITLE.match(line)
                if m:
                    titles.append(m.group(1).strip())
    return titles


def _ledger_added_entries():
    """`### LL-` numbers added to the ledger in the uncommitted working diff.
    Committed additions are out of scope for this run (the baseline fallback
    note in _change_baseline documents the same boundary)."""
    try:
        out = subprocess.run(
            ["git", "-c", "core.quotePath=false", "diff", "HEAD", "--", LEDGER_DIR_REL],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return set()
    return {m.group(1) for line in out.splitlines() if (m := LEDGER_ADDED.match(line))}


def _cites_existing_command(value: str) -> bool:
    """True when a backticked token in the line value names an existing
    enforcer: a `pnpm <script>` defined in package.json or a `scripts/*.py`
    on disk."""
    tokens = [t.strip("`") for t in BACKTICK.findall(value)]
    if not tokens:
        return False
    pkg = ROOT / "package.json"
    scripts = _pkg_script_keys(pkg.read_text(encoding="utf-8")) if pkg.is_file() else set()
    for token in tokens:
        m = re.match(r"pnpm\s+([\w:.-]+)", token)
        if m and m.group(1) in scripts:
            return True
        if token.startswith("scripts/") and token.endswith(".py") and (ROOT / token).is_file():
            return True
    return False


def check_machine_judgment(change_dir):
    """Return errors for the `## 机器化判定` rule on one change: every added
    rule (ADDED Requirement title or new ledger LL number) needs a matching
    `- <name>：` line whose value cites an existing command or uses the exact
    `不可机器化：<reason>` exit; with no additions the section states 无."""
    rel = _rel(change_dir)
    lines = (change_dir / "proposal.md").read_text(encoding="utf-8").splitlines()
    body = section_body(lines, MACHINE_SECTION)
    additions = _added_requirement_titles(change_dir) + sorted(_ledger_added_entries())
    if body is None:
        if additions:
            return [
                f"{rel}: missing required section '## {MACHINE_SECTION}' "
                f"(change adds {len(additions)} rule(s); each needs a carrier command "
                "or 不可机器化：<reason>)"
            ]
        return []
    entries = {}
    for ln in body:
        m = MJ_LINE.match(ln.strip())
        if m:
            entries[m.group(1).strip()] = m.group(2)
    if not additions:
        if any("无" in ln for ln in body if ln.strip()):
            return []
        return [
            f"{rel}: section '## {MACHINE_SECTION}' must state 无 when the change adds no rules"
        ]
    errs = []
    for name in additions:
        if name not in entries:
            errs.append(f"{rel}: '## {MACHINE_SECTION}' has no line for '{name}'")
            continue
        value = entries[name]
        if NOT_MACHINEABLE.match(value.strip()) or _cites_existing_command(value):
            continue
        errs.append(
            f"{rel}: '## {MACHINE_SECTION}' line '{name}' cites no existing command "
            "and lacks the exact 不可机器化：<reason> exit"
        )
    return errs


def main() -> int:
    config_errors = check_config_rules_no_anchor_enumeration()
    if config_errors:
        for e in config_errors:
            print(f"::error::{e}", file=sys.stderr)
        return 1
    if not CHANGES_DIR.is_dir():
        print("proposal gate OK: no changes directory")
        return 0
    proposals = sorted(
        p
        for p in CHANGES_DIR.glob("*/proposal.md")
        if p.parent != ARCHIVE_DIR and not p.parent.name.startswith(".")
    )
    errors = []
    for p in proposals:
        errors.extend(check_file(p))
    for change_dir in sorted(
        d
        for d in CHANGES_DIR.glob("*/")
        if d != ARCHIVE_DIR and not d.name.startswith(".") and (d / "tasks.md").is_file()
    ):
        for anchor in check_guidance_coverage(change_dir):
            errors.append(
                f"{change_dir.relative_to(ROOT)}: tasks.md closing tasks miss apply-guidance "
                f"anchor '{anchor}' (every operations.apply.guidance step must map to a "
                "checked task; an explicit skip is a checked line with the anchor + 跳过 + "
                "ISO date)"
            )
        if (change_dir / "proposal.md").is_file():
            errors.extend(check_decision_capture(change_dir))
            errors.extend(check_machine_judgment(change_dir))
        errors.extend(check_verify_field(change_dir))
        errors.extend(check_reference_relocation(change_dir))
        errors.extend(check_old_names_cleared(change_dir))
    if errors:
        for e in errors:
            print(f"::error::{e}", file=sys.stderr)
        return 1
    print(
        f"proposal gate OK: {len(proposals)} in-flight proposal(s) "
        "carry Non-goals + Prior art + 专家增补 + 已定裁决"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
