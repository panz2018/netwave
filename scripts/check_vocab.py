#!/usr/bin/env python3
"""Binding-boundary grep gate: two rules, one per pollution family.

    python3 scripts/check_vocab.py

Rule 1 — vocabulary hand-copy: the unit vocabulary lives ONLY in the core
enum; every binding crate generates its enum from core at build time
(python/node build.rs emit the pyo3/napi enums, browser gen_values extracts
members) and every type artifact (.pyi / .d.ts) is generated at build time.
A unit name written as a string literal in a binding source is a
hand-copy that can silently drift from core, so this gate fails the build
on any occurrence.

Rule 2 — core purity: core is a pure math library, so `core/src/` and
`core/Cargo.toml` MUST NOT contain any binding symbol or dependency (napi /
pyo3 / wasm-bindgen families, spec: workspace-layout "core zero binding
deps"), and MUST NOT carry platform cfgs (`target_arch` / `target_os`) —
platform selection belongs to the consumer crates. Plain substring match,
comments included.

Scanned (Rule 1, binding source only):
    python/src, python/netwave, python/scripts, node/src
Scanned (Rule 2, core purity):
    core/src (all files), core/Cargo.toml

Exempt by design:
    - build artifacts (.pyi / .d.ts / generated glue): generated, not
      hand-copied — they legitimately contain the names
    - test directories (python/tests, node/test): tests assert the
      contract with independent literals on purpose (tripwires); a core
      rename SHOULD turn them red, so they are not the drift surface

Exit code 1 on any hit. Pure stdlib; wired into `pnpm check` via
`check:meta`.
"""

import re
import sys
from pathlib import Path

# Repo root = parent of this scripts/ dir, so the gate works from any cwd.
ROOT = Path(__file__).resolve().parent.parent

# Complete unit spellings, each delimited by a quote on both sides so a
# substring inside a longer identifier or word never matches (e.g. the
# `kHz` inside a doc comment word, or `Hz` inside `MHz`).
UNITS = ("Hz", "kHz", "MHz", "GHz", "THz")
QUOTE = "\"'`"
PATTERN = re.compile(rf"[{QUOTE}](?:{'|'.join(UNITS)})[{QUOTE}]")

# Directories whose sources are scanned for hand-copied vocabulary.
SCAN_DIRS = ("python/src", "python/netwave", "python/scripts", "node/src")
# Extensions that are binding source (generated .pyi/.d.ts are excluded).
SOURCE_SUFFIXES = (".rs", ".py", ".ts", ".mts", ".cts", ".mjs", ".cjs", ".js")

# Rule 2 — binding-boundary pollution: core is a pure math library, so its
# source and manifest MUST NOT reference any binding symbol or dependency.
# Plain substring match, comments included, so a binding name in a core
# comment is also red.
BINDING_TOKENS = (
    "napi",
    "pyo3",
    "pyclass",
    "wasm_bindgen",
    "wasm-bindgen",
    "js_sys",
    "web_sys",
)
# Rule 2 — platform cfgs are core pollution too: the depended-upon library
# MUST NOT know which platform compiles it (platform selection belongs to the
# consumer crates), so `target_arch`/`target_os` are red in core source and
# manifest exactly like binding symbols.
PLATFORM_TOKENS = ("target_arch", "target_os")
# core paths scanned for binding symbols (source dir + the manifest).
CORE_SRC_DIR = "core/src"
CORE_MANIFEST = "core/Cargo.toml"


RUST_SCAN_DIRS = ("core/src", "core/benches", "browser/src", "node/src", "python/src")
_WINDOW_CALL = "web_sys::window("
_COVERAGE_OFF = "#[coverage(off)]"
_BENCH_CALL = "c.bench_function("
# scaffold_noop measures harness overhead; black_box would change what it measures.
_BENCH_EXEMPT = "scaffold_noop"


def check_code_patterns(root: Path) -> list[str]:
    """Return errors for the three code-pattern rules over Rust sources:
    `web_sys::window(` (workers have no window — use js_sys::global()),
    `#[coverage(off)]` (nightly-only, the pinned toolchain is stable), and
    criterion bench calls without `black_box` (optimizer folds the work)."""
    errors: list[str] = []
    for scan in RUST_SCAN_DIRS:
        base = root / scan
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.rs")):
            for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if _WINDOW_CALL in line:
                    errors.append(
                        f"{path}:{lineno}: {path.name}: web_sys::window() in wasm-facing "
                        "code — take the global via js_sys::global() (no window in workers)"
                    )
                if _COVERAGE_OFF in line:
                    errors.append(
                        f"{path}:{lineno}: {path.name}: #[coverage(off)] is nightly-only "
                        "and breaks the pinned stable toolchain"
                    )
                if _BENCH_CALL in line and "black_box" not in line and _BENCH_EXEMPT not in line:
                    errors.append(
                        f"{path}:{lineno}: {path.name}: bench call without black_box — "
                        "the optimizer folds unshielded inputs/outputs away"
                    )
    return errors


def check_core_purity(root: Path) -> list[str]:
    """Return errors for Rule 2: core source + manifest carry no binding
    symbol and no platform cfg (`target_arch`/`target_os` — platform
    selection belongs to the consumer crates, not the depended-upon lib)."""
    errors: list[str] = []
    core_dir = root / CORE_SRC_DIR
    if not core_dir.is_dir():
        return [f"VOCAB GATE: core dir missing: {CORE_SRC_DIR}"]
    core_files = [p for p in core_dir.rglob("*") if p.is_file()]
    manifest = root / CORE_MANIFEST
    if not manifest.is_file():
        return [f"VOCAB GATE: core manifest missing: {CORE_MANIFEST}"]
    core_files.append(manifest)
    for path in sorted(core_files):
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            hit = next((tok for tok in (*BINDING_TOKENS, *PLATFORM_TOKENS) if tok in line), None)
            if hit:
                errors.append(f"CORE POLLUTION {path}:{lineno}: {hit}: {line.strip()}")
    return errors


def main() -> int:
    bad = 0
    scanned = 0
    for scan in SCAN_DIRS:
        root = ROOT / scan
        if not root.is_dir():
            print(f"VOCAB GATE: scan dir missing: {scan}", file=sys.stderr)
            return 1
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix not in SOURCE_SUFFIXES:
                continue
            scanned += 1
            for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                if PATTERN.search(line):
                    print(f"VOCAB DRIFT {path}:{lineno}: {line.strip()}")
                    bad += 1
    # Rule 2: core source + manifest carry no binding symbol and no platform cfg.
    for error in check_core_purity(ROOT):
        print(error)
        bad += 1
    for error in check_code_patterns(ROOT):
        print(f"CODE PATTERN {error}")
        bad += 1
    print(
        f"scanned {scanned} binding source files;",
        "OK" if bad == 0 else f"{bad} violation(s)",
    )
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
