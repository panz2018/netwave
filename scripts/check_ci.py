#!/usr/bin/env python3
"""CI gate completeness (all-package scope): every `test:*` script and the
exact-named `typecheck` script in EVERY package.json — the root plus each
workspace package (browser, node, typescript) — must be wired into
.github/workflows/ci.yml. A script is wired when either its
exact command value appears verbatim in ci.yml (a `bash <path>.sh` run-script or a
`pnpm -C <pkg> <cmd>` delegation), OR it is invoked by some command that IS wired
into ci.yml (transitively, through the package `test` entries and the `.sh` files
they run).

Why: a suite that never runs in CI is not a gate. The rule used to watch
only the root package.json; once a package's own `test:unit`/`test:e2e` became the
real coverage entries (called from that package's `test.sh`, which CI runs), a
root-only view would miss them. This rule lifts the source of truth to every
package.json and follows the call graph into each wired command.

Usage: python3 scripts/check_ci.py
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "versions"))
from lib.repository import RE_PNPM_BARE as _RE_PNPM_BARE  # noqa: E402 — single source
from lib.repository import RE_PNPM_C as _RE_PNPM_C  # noqa: E402 — single source

ROOT = Path(__file__).resolve().parent.parent

# Directories that never hold a workspace package.json worth scanning.
_SKIP_DIRS = {"node_modules", "dist", "coverage", ".git", "oracle", "tmp"}

# `bash <path>.sh` — a run-script invocation.
_RE_BASH = re.compile(r"bash\s+(\S+\.sh)")


def _governed(name: str) -> bool:
    """Whether a package.json script key must be wired into CI: any `test:*` or
    the EXACT name `typecheck`. Exact match on purpose — a broad "name contains
    check/type/lint" rule would drag human-tool keys (`fix:*`, `build:release`)
    into false red."""
    return name.startswith("test:") or name == "typecheck"


def _package_jsons(root: Path) -> list[Path]:
    """Every workspace package.json (root + subpackages), skipping build/vendor dirs."""
    root_pkg = root / "package.json"
    found = [root_pkg]
    for pkg in sorted(root.rglob("package.json")):
        rel_parts = pkg.relative_to(root).parts
        if any(part in _SKIP_DIRS or part.startswith("target") for part in rel_parts):
            continue
        if pkg != root_pkg:
            found.append(pkg)
    return found


def _scripts_of(root: Path, pkgdir: str) -> dict[str, str]:
    """The scripts map of the package at `pkgdir` (relative to root); {} if absent."""
    base = root / pkgdir if pkgdir != "." else root
    pkg_file = base / "package.json"
    if not pkg_file.is_file():
        return {}
    try:
        return json.loads(pkg_file.read_text(encoding="utf-8")).get("scripts", {})
    except (json.JSONDecodeError, OSError):
        return {}


def _expand(root: Path, pkgdir: str, script: str, reachable: set, seen: set) -> None:
    """Follow one wired command into the package scripts / .sh files it invokes,
    recording every (pkgdir, script) pair it transitively runs."""
    key = ("pkg", pkgdir, script)
    if key in seen:
        return
    seen.add(key)
    reachable.add((pkgdir, script))
    value = _scripts_of(root, pkgdir).get(script)
    if value is None:
        return
    for d, s in _RE_PNPM_C.findall(value):
        _expand(root, d, s, reachable, seen)
    for s in _RE_PNPM_BARE.findall(value):
        _expand(root, pkgdir, s, reachable, seen)
    for path in _RE_BASH.findall(value):
        _expand_file(root, pkgdir, path, reachable, seen)


def _expand_file(root: Path, pkgdir: str, rel_path: str, reachable: set, seen: set) -> None:
    """Follow a wired `bash <path>.sh` step into the pnpm invocations inside it.
    The path is relative to the invoking package dir (a `pnpm -C <pkg>` step runs
    in that dir), so a package's own `bash scripts/test.sh` resolves under it."""
    key = ("file", pkgdir, rel_path)
    if key in seen:
        return
    seen.add(key)
    base = root / pkgdir if pkgdir != "." else root
    script_file = base / rel_path
    if not script_file.is_file():
        return
    text = script_file.read_text(encoding="utf-8")
    for d, s in _RE_PNPM_C.findall(text):
        _expand(root, d, s, reachable, seen)


def _reachable_from_ci(root: Path, ci: str) -> set[tuple[str, str]]:
    """Every (pkgdir, script) pair executed by a command that appears in ci.yml."""
    reachable: set[tuple[str, str]] = set()
    seen: set = set()
    for path in _RE_BASH.findall(ci):
        _expand_file(root, ".", path, reachable, seen)
    for d, s in _RE_PNPM_C.findall(ci):
        _expand(root, d, s, reachable, seen)
    return reachable


def check(root: Path) -> list[dict[str, str]]:
    """Return every governed script (`test:*` or exact `typecheck`, across all
    package.json files) that is not wired into ci.yml. Each entry:
    {pkg, name, value}. Empty means all wired."""
    ci = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    reachable = _reachable_from_ci(root, ci)
    root_pkg = root / "package.json"
    missing: list[dict[str, str]] = []
    for pkg_file in _package_jsons(root):
        pkgdir = "." if pkg_file == root_pkg else str(pkg_file.parent.relative_to(root))
        scripts = _scripts_of(root, pkgdir)
        for name, value in scripts.items():
            if not _governed(name):
                continue
            # Wired directly: the exact command value runs as a ci.yml step.
            if value in ci:
                continue
            # Wired transitively: a ci.yml command invokes this package's script.
            if (pkgdir, name) in reachable:
                continue
            missing.append({"pkg": pkgdir, "name": name, "value": value})
    return missing


# --- step-level pattern checks -------------------------------------------------

# Ledger pitfalls that a plain grep over ci.yml steps catches mechanically:
# bash-only syntax without `shell: bash` (Windows default shell breaks),
# writing coverage/ without `mkdir -p coverage` (clean checkout has no dir),
# api.github.com queries without GITHUB_TOKEN (rate limit), and path regex
# using the single-separator class `[\\/]` instead of `[\\/]+`.

_BASH_ONLY = re.compile(r"\(cd|\[\[|\$'")
_COVERAGE_WRITE = re.compile(r"--output-path\s+\S*coverage/")
_PATH_REGEX_ARG = re.compile(r"(?:filename-regex|regex)\s+'([^']*)'")
_SINGLE_SEP = re.compile(r"\[\\\\/\](?!\+)")


def _parse_steps(ci: str) -> list[dict[str, str]]:
    """Minimal step extractor: each `- ` item under a `steps:` list becomes a
    dict of its scalar fields; block-scalar `run: |` bodies are joined. Enough
    for the pattern checks, not a general YAML parser."""
    steps: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    item_indent: int | None = None
    in_run_block = False
    for line in ci.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        m_item = re.match(r"^(\s*)-\s+(.*)$", line)
        if m_item and (item_indent is None or indent == item_indent):
            if current is not None:
                steps.append(current)
            item_indent = indent
            current = {}
            in_run_block = False
            m_field = re.match(r"([A-Za-z_]+):\s*(.*)$", m_item.group(2))
            if m_field:
                key, val = m_field.group(1), m_field.group(2)
                if key == "run" and val.strip() in {"|", "|-", ">", ">-"}:
                    in_run_block = True
                    current["run"] = ""
                else:
                    current[key] = val
            continue
        if current is None:
            continue
        m_field = re.match(r"^\s+([A-Za-z_]+):\s*(.*)$", line)
        if in_run_block and indent > item_indent:
            current["run"] += line.strip() + "\n"
            continue
        in_run_block = False
        if m_field:
            key, val = m_field.group(1), m_field.group(2)
            if key == "run" and val.strip() in {"|", "|-", ">", ">-"}:
                in_run_block = True
                current["run"] = ""
            else:
                current[key] = val
    if current is not None:
        steps.append(current)
    return [s for s in steps if "run" in s]


def check_step_patterns(root: Path) -> list[str]:
    """Return errors for the four step-level pitfalls in ci.yml."""
    ci = (root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    errors: list[str] = []
    for step in _parse_steps(ci):
        run = step.get("run", "")
        name = step.get("name", run.splitlines()[0] if run else "?")
        shell = step.get("shell", "")
        if _BASH_ONLY.search(run) and shell != "bash":
            errors.append(
                f"ci.yml step '{name}': bash-only syntax ((cd / [[ / $') without `shell: bash`"
            )
        if _COVERAGE_WRITE.search(run) and "mkdir -p coverage" not in run:
            errors.append(f"ci.yml step '{name}': writes coverage/ without `mkdir -p coverage`")
        if "api.github.com" in run and "GITHUB_TOKEN" not in run:
            errors.append(f"ci.yml step '{name}': queries api.github.com without GITHUB_TOKEN")
        for pattern in _PATH_REGEX_ARG.findall(run):
            if _SINGLE_SEP.search(pattern):
                errors.append(
                    f"ci.yml step '{name}': path regex '{pattern}' uses single-separator "
                    "`[\\\\/]` — use `[\\\\/]+` (Windows escapes backslashes)"
                )
    return errors


def main() -> int:
    missing = check(ROOT)
    patterns = check_step_patterns(ROOT)
    for error in patterns:
        print(f"::error::{error}", file=sys.stderr)
    for item in missing:
        where = "root" if item["pkg"] == "." else f"`{item['pkg']}` package"
        print(
            f"::error::ci.yml never runs `{item['value']}` ({where} script `{item['name']}`)",
            file=sys.stderr,
        )
    if missing or patterns:
        return 1
    total = sum(
        1
        for pkg_file in _package_jsons(ROOT)
        for name in json.loads(pkg_file.read_text(encoding="utf-8")).get("scripts", {})
        if _governed(name)
    )
    print(f"CI gate check OK: {total} test/typecheck scripts across all packages wired into ci.yml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
