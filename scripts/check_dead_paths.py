#!/usr/bin/env python3
"""Gate: every file path a live document or code comment points at MUST exist.

A stale path presented as current fact is a dead reference — the same class of
bug that let `typescript/native` survive its own rename. This gate makes "the
reference is valid" a machine verdict (exit 0), not an agent's prose claim.

Two scan domains, two criteria:

- Live documents (`openspec/specs/**` except the lessons-learned ledger, every
  `README.md`, `CONTRIBUTING.md`) and code comments: a path token that does not
  exist on disk is red — these texts state current reality.
- `Plan/`: a path that does not exist AND appeared in git history
  (`git log --diff-filter=A`) is red (a retired path quoted as current); one that
  never existed is a planned future file and passes.

The lessons-learned ledger is exempt repo-wide: it quotes violating paths as
counter-examples by design, so scanning it would force destroying the evidence
(same exemption as check_md.py's DECISION TAG rule and the review three-axis
ledger carve-out).

Only tokens ending in a real file extension are checked — bare directory
gestures (`dist/`, `src/`, `tests/`) name a category, not a concrete file, and
checking them floods the gate with false reds.

Legit exceptions (external-repo paths, build-generated files) live in
`scripts/dead_paths_allowlist.txt`, one `<glob> # <category>: <reason>` per
line; a line without a reason or with an unknown category is itself red.

Usage: python3 scripts/check_dead_paths.py   (wired into pnpm check:meta)
"""

import json
import re
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent / "versions"))
from lib.repository import SKIP_DIRS  # noqa: E402 — single source, LL-076

ROOT = Path(__file__).resolve().parent.parent
LEDGER = "openspec/specs/lessons-learned/"

# A path token must end in one of these to be checked. Bare `dist/` / `src/`
# gestures and units like `m/s` never match, so they are not scanned.
KNOWN_EXTS = frozenset(
    """rs py pyi ts tsx mts cjs mjs json md toml yaml yml sh lock txt csv html
    node wasm bin""".split()
)
_EXT_ALT = "|".join(sorted((re.escape(e) for e in KNOWN_EXTS), key=len, reverse=True))
# A checked token: has a slash, ends in a known extension, no scheme/glob/
# placeholder characters. Backtick-delimited in markdown; free-standing in comments.
_EXT_END = re.compile(rf"\.(?:{_EXT_ALT})$", re.IGNORECASE)
_PATHISH = re.compile(r"^[\w.\-]+(?:/[\w.\-]+)+$")
_BACKTICK = re.compile(r"`([^`\s]+)`")
# A colon-shaped token is a pnpm script name candidate (`test:unit`, `build:native`).
# Requiring letters, an interior colon and no slash keeps ratios/times/urls out.
_SCRIPTISH = re.compile(r"^[a-z][a-z0-9]*(?::[a-z0-9_-]+)+$")
_COMMENT_PREFIX = ("//", "#", "*", "//!", "///")

ALLOWLIST_CATEGORIES = ("external", "generated")


def _keep(rel_parts) -> bool:
    return not any(part in SKIP_DIRS or part.startswith("target") for part in rel_parts)


def _iter_files(root: Path):
    """Yield (path, kind) for every scannable file: kind is 'live', 'plan' or
    'code'. The in-flight change dirs and archive are excluded (migration text)."""
    for path in sorted(root.rglob("*.md")):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if not _keep(rel.parts):
            continue
        posix = rel.as_posix()
        if "openspec/changes/" in posix:  # archive + in-flight: migration prose
            continue
        if posix.startswith("Plan/"):
            yield path, "plan"
        elif LEDGER in posix:
            continue  # ledger exempt repo-wide
        elif (
            posix.startswith("openspec/specs/")
            or posix.endswith("README.md")
            or posix == "CONTRIBUTING.md"
        ):
            yield path, "live"
    for suffix in ("*.rs", "*.py", "*.ts", "*.mjs", "*.sh"):
        for path in sorted(root.rglob(suffix)):
            if not path.is_file():
                continue
            rel = path.relative_to(root)
            if not _keep(rel.parts):
                continue
            posix = rel.as_posix()
            if "openspec/changes/" in posix or posix.startswith("scripts/tests/"):
                continue  # fixtures carry deliberate decoys
            yield path, "code"


def _candidate(line: str, is_md: bool):
    """Path-like tokens on a line. Markdown reads backtick spans; code reads the
    whole comment line (stripping surrounding backticks/quotes). A token must
    contain a slash and end in a known extension."""
    raws = _BACKTICK.findall(line) if is_md else line.replace("`", " ").split()
    for raw in raws:
        tok = raw.strip("(),;'\"")
        if "://" in tok or any(c in tok for c in "*<>{}~@"):
            continue
        if tok.startswith(".") or "..." in tok:
            continue  # extension-list prose (.pyi/.d.ts) or placeholder (specs/.../x)
        if not _PATHISH.match(tok) or not _EXT_END.search(tok):
            continue
        yield tok


def _scriptish(line: str, is_md: bool):
    """Colon-shaped tokens (pnpm script-name candidates) on a markdown line."""
    if not is_md:
        return
    for raw in _BACKTICK.findall(line):
        tok = raw.strip()
        if _SCRIPTISH.match(tok):
            yield tok


def _exists(token: str, file_dir: Path, root: Path) -> bool:
    """Resolve a token against repo root, the file's own dir, and the nearest
    package.json ancestor of the file (package-relative paths)."""
    if (root / token).exists():
        return True
    if (file_dir / token).exists():
        return True
    for ancestor in [file_dir, *file_dir.parents]:
        if (ancestor / "package.json").is_file() and (ancestor / token).exists():
            return True
    return False


def ever_seen_paths(root: Path):
    """Every path git has ever added, for the Plan/ retired-vs-future test.
    None when git is unavailable (the caller then skips the Plan/ criterion and
    says so, rather than silently passing)."""
    try:
        out = subprocess.run(
            [
                "git",
                "-c",
                "core.quotePath=false",
                "log",
                "--diff-filter=A",
                "--name-only",
                "--pretty=format:",
            ],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return {line for line in out.splitlines() if line.strip()}


def load_allowlist(root: Path):
    """Return (patterns, errors). Each valid line is `<glob> # <category>: reason`
    with category in ALLOWLIST_CATEGORIES. A line missing a reason or using an
    unknown category is an error."""
    path = root / "scripts" / "dead_paths_allowlist.txt"
    if not path.is_file():
        return [], []
    patterns, errors = [], []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        glob_part, _, rest = stripped.partition("#")
        glob_part = glob_part.strip()
        reason = rest.strip()
        category, colon, detail = reason.partition(":")
        if not glob_part or not colon or not detail.strip():
            errors.append(f"allowlist:{i}: need '<glob> # <category>: <reason>'")
            continue
        if category.strip() not in ALLOWLIST_CATEGORIES:
            errors.append(
                f"allowlist:{i}: category '{category.strip()}' not in {ALLOWLIST_CATEGORIES}"
            )
            continue
        patterns.append(glob_part)
    return patterns, errors


def _allowed(token: str, patterns) -> bool:
    return any(fnmatch(token, pat) or fnmatch(token.rstrip("/"), pat) for pat in patterns)


def _manifest_names(root: Path):
    """Union of every package.json script name and cargo workspace member, for the
    no-restatement check. Missing files contribute nothing."""
    names = set()
    for pkg in sorted(root.rglob("package.json")):
        if not _keep(pkg.relative_to(root).parts):
            continue
        try:
            names.update(json.loads(pkg.read_text(encoding="utf-8")).get("scripts", {}))
        except (ValueError, OSError):
            continue
    root_cargo = root / "Cargo.toml"
    if root_cargo.is_file():
        try:
            data = tomllib.loads(root_cargo.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            data = {}
        names.update(str(m) for m in data.get("workspace", {}).get("members", []))
    return names


def check(root: Path, ever=None):
    """Return every dead-reference error. `ever` is the git-history path set; when
    None it is computed. Empty list means every scanned reference resolves."""
    patterns, errors = load_allowlist(root)
    if ever is None:
        ever = ever_seen_paths(root)
    manifest = _manifest_names(root)

    for path, kind in _iter_files(root):
        rel = path.relative_to(root)
        is_md = path.suffix == ".md"
        in_code = False
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if is_md and line.lstrip().startswith("```"):
                in_code = not in_code
                continue
            if is_md and in_code:
                continue
            if kind == "code" and not line.lstrip().startswith(_COMMENT_PREFIX):
                continue
            for token in _candidate(line, is_md):
                if _allowed(token, patterns):
                    continue
                if _exists(token, path.parent, root):
                    continue
                if kind == "plan":
                    if ever is None:
                        continue  # git unavailable: skip Plan/ criterion, noted in main()
                    if token in ever or any(p.startswith(token + "/") for p in ever):
                        errors.append(f"{rel}:{i}: retired path '{token}' quoted as fact")
                    continue
                errors.append(f"{rel}:{i}: dead path '{token}' does not exist")
            for name in _scriptish(line, is_md):
                if kind != "live":
                    continue  # only live docs assert a script exists; Plan/spec discuss patterns
                if _allowed(name, patterns):
                    continue
                if name not in manifest:
                    errors.append(f"{rel}:{i}: script/member '{name}' not in any manifest")
    return errors


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    ever = ever_seen_paths(root)
    if ever is None:
        print("check_dead_paths: git unavailable — skipping Plan/ retired-path criterion")
    errors = check(root, ever=ever)
    for err in errors:
        print(err)
    if errors:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
