#!/usr/bin/env python3
"""Command-existence gate: a command a document cites must exist.

Live documents (live specs, every README, CONTRIBUTING.md), AGENTS.md,
`openspec/config.yaml`, Plan/ and code comments quote commands they never
execute — a stale `pnpm <script>` or `python3 scripts/gone.py` there rots
silently because nothing ever runs it to fail. This gate makes "the cited
command resolves" a machine verdict (exit 0):

- `pnpm <script>` / `pnpm -C <pkg> <script>` — the script name must be either
  a pnpm built-in or a scripts key of the resolved package.json (root, or the
  `-C` package). Built-ins are parsed from `pnpm help` at runtime (names and
  aliases), never a repo-side list — a checked-in list would itself drift.
  If the CLI is unavailable or its output cannot be parsed, the set is empty
  (fail-closed): every non-package citation turns red so the outage is loud.
- Any repo path token (slash + known extension) inside a command span
  (`pnpm`/`python3`/`bash`/`uv`/`cargo`/`npx`/`node`/`sh`) must exist on disk,
  resolved like check_dead_paths.py does (root / file dir / package ancestor).
  A span that is only a path with no command word is left to check_dead_paths.
- Plan/ may cite planned scripts (no package.json check), but a path token it
  quotes is judged retired-vs-future by git history, same criterion as
  check_dead_paths.py. The lessons-learned ledger and `openspec/changes/**`
  are exempt (frozen/migration text); `scripts/tests/**` fixtures carry
  deliberate decoys and are skipped.

Known blind spot (semantic, left to review): `pnpm --filter ... run <script>`
and other flag-heavy forms stop at the first unknown flag and are not judged;
half-quoted script names inside prose are not tokens.

Usage: python3 scripts/check_commands.py   (wired into pnpm check:meta)
"""

import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "versions"))
import check_dead_paths as dp  # noqa: E402 — reuse token/allowlist/resolve rules
from lib.repository import SKIP_DIRS  # noqa: E402 — single source

ROOT = Path(__file__).resolve().parent.parent
LEDGER = "openspec/specs/lessons-learned/"

# Words that mark a backtick span as a command rather than a bare path mention.
_COMMAND_WORDS = frozenset(
    ("pnpm", "python3", "python", "bash", "sh", "uv", "cargo", "npx", "node")
)
# pnpm flags that keep the following token as the script name (recursive forms
# resolve the script against any workspace package).
_RECURSIVE_FLAGS = frozenset(("-r", "--recursive", "-w", "--workspace-root"))
_MD_SPAN = re.compile(r"`([^`]+)`")


def _parse_help(text: str) -> set[str]:
    """pnpm subcommand names and aliases from `pnpm help` output: the indented
    first tokens of the `Commands:` block plus every `[alias(es): …]` name."""
    names: set[str] = set()
    in_block = False
    for line in text.splitlines():
        if line.strip() == "Commands:":
            in_block = True
            continue
        if not in_block:
            continue
        if line.strip() and not line.startswith("  "):
            break  # next top-level section (Options:)
        if not line.strip():
            continue
        first = line.split()[0]
        names.add(first)
        for group in re.findall(r"\[alias(?:es)?: ([^\]]+)\]", line):
            names.update(a.strip() for a in group.split(",") if a.strip())
    return names


def pnpm_builtins() -> set[str]:
    """Built-in pnpm subcommands, parsed from the CLI at runtime. Empty set on
    any failure (missing CLI, timeout, unparsable output) — fail-closed."""
    try:
        out = subprocess.run(
            ["pnpm", "help"], capture_output=True, text=True, check=True, timeout=60
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return _parse_help(out)


def _package_scripts(root: Path, pkgdir: str) -> dict[str, str]:
    pkg_file = (root / pkgdir if pkgdir else root) / "package.json"
    if not pkg_file.is_file():
        return {}
    try:
        return json.loads(pkg_file.read_text(encoding="utf-8")).get("scripts", {})
    except (json.JSONDecodeError, OSError):
        return {}


def _all_workspace_scripts(root: Path) -> set[str]:
    found: set[str] = set(_package_scripts(root, ""))
    for pkg_file in root.rglob("package.json"):
        parts = pkg_file.relative_to(root).parts
        if any(part in SKIP_DIRS or part.startswith("target") for part in parts):
            continue
        found.update(_package_scripts(root, str(pkg_file.parent.relative_to(root))))
    return found


def _has_placeholder(token: str) -> bool:
    return any(c in token for c in "$*<>{}~@") or "://" in token


def _pnpm_errors(span: str, root: Path, builtins: set[str], workspace_scripts: set[str], kind: str):
    """Yield an error per pnpm invocation in the span whose script resolves to
    neither a built-in nor a package.json script. Plan/ may cite planned
    scripts (no check). Flag-heavy forms stop at the first unknown flag
    (documented blind spot)."""
    if kind == "plan":
        return
    tokens = span.split()
    for i, tok in enumerate(tokens):
        if tok != "pnpm" and not tok.endswith("/pnpm"):
            continue
        pkg, recursive, j = "", False, i + 1
        script = None
        while j < len(tokens):
            t = tokens[j]
            if t == "-C":
                if j + 1 >= len(tokens) or _has_placeholder(tokens[j + 1]):
                    break  # unresolvable package target: skip the invocation
                pkg, j = tokens[j + 1], j + 2
                continue
            if t in _RECURSIVE_FLAGS:
                recursive, j = True, j + 1
                continue
            if t.startswith("-"):
                break  # --version, --filter …: no script to judge
            script, j = t, j + 1
            break
        if script is None or _has_placeholder(script):
            continue
        if script in builtins:
            continue
        pool = workspace_scripts if recursive else set(_package_scripts(root, pkg))
        if script not in pool:
            where = f" of package `{pkg}`" if pkg else ""
            if not pkg and recursive:
                where = " in any workspace package"
            yield f"pnpm script '{script}' is not a built-in nor a scripts key{where}"


def _span_path_errors(span: str, file_dir: Path, root: Path, kind: str, ever, patterns):
    """Yield an error per repo path token inside a command span that does not
    resolve. Spans without a command word are dead_paths' territory, skipped."""
    words = {w.strip("(),;'\"") for w in span.split()}
    if not words & _COMMAND_WORDS:
        return
    for token in dp._candidate(span, False):
        if dp._allowed(token, patterns):
            continue
        if dp._exists(token, file_dir, root):
            continue
        if kind == "plan":
            if ever is None:
                continue  # git unavailable: skip the planned-path criterion
            if token in ever or any(p.startswith(token + "/") for p in ever):
                yield f"retired path '{token}' quoted as fact in a command"
            continue
        yield f"dead path '{token}' in a command span does not exist"


def _iter_files(root: Path):
    """Yield (path, kind) for scannable files: kind is 'live', 'plan' or
    'code'. Same domain as check_dead_paths plus AGENTS.md and config.yaml;
    ledger and openspec/changes/** exempt."""
    extra = [root / "openspec" / "config.yaml"]
    for path in sorted({*root.rglob("*.md"), *extra}):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS or part.startswith("target") for part in rel.parts):
            continue
        posix = rel.as_posix()
        if "openspec/changes/" in posix:
            continue
        if posix.startswith("Plan/"):
            yield path, "plan"
        elif LEDGER in posix:
            continue
        elif (
            posix.startswith("openspec/specs/")
            or posix.endswith("README.md")
            or posix in ("AGENTS.md", "CONTRIBUTING.md", "openspec/config.yaml")
        ):
            yield path, "live"
    for suffix in ("*.rs", "*.py", "*.ts", "*.mjs", "*.sh"):
        for path in sorted(root.rglob(suffix)):
            if not path.is_file():
                continue
            rel = path.relative_to(root)
            if any(part in SKIP_DIRS or part.startswith("target") for part in rel.parts):
                continue
            posix = rel.as_posix()
            if "openspec/changes/" in posix or posix.startswith("scripts/tests/"):
                continue
            yield path, "code"


def _spans(line: str, is_md: bool):
    """Command-bearing text spans of a line: markdown reads backtick spans;
    code reads only backticked spans too — prose words like "pnpm here" in a
    comment are not commands (design D2: the token lives in a backtick span)."""
    yield from _MD_SPAN.findall(line)


def check(root: Path, builtins=None, ever=None):
    """Every command-citation error. `builtins` is the pnpm built-in set
    (computed when None); `ever` is the git-history path set for Plan/."""
    patterns, _ = dp.load_allowlist(root)
    if builtins is None:
        builtins = pnpm_builtins()
    workspace_scripts = _all_workspace_scripts(root)
    if ever is None:
        ever = dp.ever_seen_paths(root)
    errors: list[str] = []
    for path, kind in _iter_files(root):
        rel = path.relative_to(root)
        is_md = path.suffix in (".md", ".yaml")
        in_code = False
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if is_md and line.lstrip().startswith("```"):
                in_code = not in_code
                continue
            if is_md and (in_code or not line.strip()):
                continue
            if kind == "code" and not line.lstrip().startswith(dp._COMMENT_PREFIX):
                continue
            for span in _spans(line, is_md):
                for err in _pnpm_errors(span, root, builtins, workspace_scripts, kind):
                    errors.append(f"{rel}:{i}: {err}")
                for err in _span_path_errors(span, path.parent, root, kind, ever, patterns):
                    errors.append(f"{rel}:{i}: {err}")
    return errors


def main(root=None, builtins=None) -> int:
    root = Path(root) if root else ROOT
    errors = check(root, builtins=builtins)
    for err in errors:
        print(err)
    if errors:
        return 1
    print("check_commands: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
