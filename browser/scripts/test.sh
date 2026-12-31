#!/usr/bin/env bash
# Browser test entry: build the wasm artifact, run the browser crate's native
# host tests, the node-driven unit suite and the real-browser suite. Single
# source of truth for browser test command details — local `pnpm test:browser`
# and the CI browser job both call this file, so parameters cannot drift apart.
set -Eeuo pipefail

# A host this repo cannot reproduce locally can die mid-chain with no output at
# all (CI run #274: browser windows-latest, green suite, exit 1, nothing
# printed). Name the failing line and command instead of exiting silently.
trap 'echo "browser/scripts/test.sh failed at line $LINENO: $BASH_COMMAND" >&2' ERR

cd "$(dirname "$0")/../.."

# Toolchain probes: missing tools print the install command and exit non-zero —
# never auto-install (machine side effect; CI has its own install steps).
if ! command -v wasm-pack >/dev/null 2>&1; then
  echo "wasm-pack not found — install it with: bash browser/scripts/install_wasm_pack.sh" >&2
  exit 1
fi
if ! command -v wasm-opt >/dev/null 2>&1; then
  echo "wasm-opt (binaryen) not found — install it with: bash browser/scripts/install_binaryen.sh" >&2
  exit 1
fi
# rustup target list follows the rust-toolchain.toml override, so this probe
# checks the ACTIVE (pinned) toolchain — not @stable. It assumes CI added the
# target to that toolchain (the browser job's "target for the pinned toolchain"
# step runs a bare `rustup target add`, which acts on the active toolchain).
if ! rustup target list --installed 2>/dev/null | grep -q '^wasm32-unknown-unknown$'; then
  echo "wasm32-unknown-unknown target not installed — add it with: rustup target add wasm32-unknown-unknown" >&2
  exit 1
fi
# Core purity gate: the browser build enables no core feature, so the wasm32
# dependency tree MUST carry no HTTP stack (reqwest). This replaces the compile
# guarantee the removed Cargo target gate used to give — core's from_url backend
# is now a plain feature, so the guarantee lives here instead.
if cargo tree --offline -p netwave --target wasm32-unknown-unknown 2>/dev/null | grep -qw reqwest; then
  echo "wasm32 dependency tree of netwave contains reqwest — core must not link an HTTP stack into the browser artifact" >&2
  exit 1
fi
# Chromium probe: the real-browser suite needs a playwright chromium. Detect the
# playwright browser cache; never auto-install (CI installs it in its own step).
pw_cache="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}"
case "$(uname)" in
  Darwin) pw_cache="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}" ;;
  MINGW* | MSYS* | CYGWIN*) pw_cache="${PLAYWRIGHT_BROWSERS_PATH:-${LOCALAPPDATA:-$HOME/AppData/Local}/ms-playwright}" ;;
esac
if ! find "$pw_cache" -maxdepth 1 -type d -name 'chromium*' 2>/dev/null | grep -q .; then
  echo "chromium not installed — install it with: pnpm -C browser exec playwright install --only-shell chromium" >&2
  exit 1
fi
# Linux only: a present chromium binary can still fail to launch when its system
# libraries are absent from the loader path. Catch it pre-flight with a clear
# hint instead of a cryptic linker error mid-suite.
if [[ "$(uname)" == "Linux" ]]; then
  shell_bin=$(find "$pw_cache" -name chrome-headless-shell -type f 2>/dev/null | head -1)
  if [[ -n "$shell_bin" ]] && ldd "$shell_bin" 2>/dev/null | grep -q "not found"; then
    echo "chromium system libraries missing — export LD_LIBRARY_PATH to the dir holding libglib-2.0.so.0 (find / -name 'libglib-2.0.so*')" >&2
    exit 1
  fi
fi

# Wasm rust coverage toolchain (the browser job measures core's browser-gated
# rust code): llc/llvm-profdata/llvm-cov come from the llvm-tools rustup
# component (pinned in rust-toolchain.toml), resolved under the active sysroot
# so local and CI share one path. wasi-sdk clang compiles the wasm32 C runtime
# minicov needs; wasm-bindgen-cli regenerates web glue from the instrumented
# cdylib (wasm-pack cannot build instrumented output). All three are probed,
# never auto-installed — CI has its own install steps.
LLVM_BIN="$(rustc --print sysroot)/lib/rustlib/$(rustc -vV | sed -n 's/^host: //p')/bin"
for tool in llc llvm-profdata llvm-cov; do
  if [ ! -x "$LLVM_BIN/$tool" ]; then
    echo "$tool not found under $LLVM_BIN — add it with: rustup component add llvm-tools" >&2
    exit 1
  fi
done
WASI_SDK_CLANG="$HOME/.local/opt/wasi-sdk/bin/clang"
if [ ! -x "$WASI_SDK_CLANG" ]; then
  echo "wasi-sdk clang not found at $WASI_SDK_CLANG — install it with: bash browser/scripts/install_wasi_sdk.sh" >&2
  exit 1
fi
# minicov resolves bare `clang` via PATH (ignores CC); mirror CI's GITHUB_PATH.
export PATH="$(dirname "$WASI_SDK_CLANG"):$PATH"
if ! command -v wasm-bindgen >/dev/null 2>&1; then
  echo "wasm-bindgen not found — install it with: bash browser/scripts/install_wasm_bindgen_cli.sh" >&2
  exit 1
fi

# Pre-run: drain stray profraw left by a previous broken chain, so the post-run
# drain below can only ever flag THIS round's leaks (spec: chain runs it before
# and after). The instrumented dir is SKIP_DIRS-whitelisted so its own profraw
# survives.
python3 scripts/run/clean_stray_profraw.py

pnpm -C browser build
# SIMD probe: grade the built artifact for f64x2 (simd128) instructions.
bash browser/scripts/check_simd.sh
# Browser crate native tests (host target): registry take-out survival tests,
# owned by this package. Placed before the instrumented wasm coverage chain —
# the chain is the repo's slowest segment, so the cheap host test fails fast.
# It grades no coverage: host target lines stay outside the wasm lcov denominator.
cargo test -q -p netwave-browser
# Type gate (tsc --noEmit): right after the build so type errors abort before the
# slow coverage chain below (node runs it last for historical reasons only).
pnpm -C browser typecheck
# Node-driven wasm suite (unit-test nature): the same test/unit code the browser
# job runs, here proving the wasm artifact loads and passes on this node version.
# TS-only v8 coverage — rust coverage is measured by the browser job below (the
# node harness's global() is a fakeSelf, so fetch arms never fire there).
pnpm -C browser test:unit

# Wasm rust coverage chain (browser-driven): measures the browser glue crate
# under the wasm target in a REAL browser. The fetch backends (web_sys::fetch on
# Window/WorkerGlobalScope) only resolve against a real browser global scope —
# the node harness's fakeSelf hits the "no fetch-capable scope" arm instead, so
# those lines are reachable ONLY here. wasm-pack cannot build instrumented output
# (release+LTO collides with the __covrec_* symbols), so this uses cargo build
# (debug) + wasm-bindgen-cli to regenerate the web glue the worker loads. The
# instrumented build, glue, profraw dump, merged profdata and llc host objects all
# live under browser/target-wasm-cov (gitignored, SKIP_DIRS-whitelisted) so the
# stray drain never deletes them and they are never committed. The grading signal
# is the lcov report (LL-093: a broken chain shows 0 hits, not a missing profraw).
# Floor 100: unmet lines are listed for human triage, never silently exempted.
# The ignore regex drops third-party crates so the denominator is netwave's own
# browser/src glue only (core's lines are graded by the native coverage chain).
WASM_COV_DIR="$PWD/browser/target-wasm-cov"
# Start with no instrumented dir at all. The grading step below globs every .ll
# under here, and a dependency bump leaves two cargo metadata hashes side by
# side: the guard on the checkout root cannot tell the superseded generation from
# this one, so grading it reports zero hits for lines this round did cover. The
# root cause was seen once after `cargo update -p syn` (codecov 0/741) and
# disappeared with exactly this wipe, which is why it stays unconditional.
rm -rf "$WASM_COV_DIR"
mkdir -p "$WASM_COV_DIR/profraw" coverage
CC="$WASI_SDK_CLANG" RUSTC_BOOTSTRAP=1 \
  CFLAGS_wasm32_unknown_unknown="--target=wasm32-unknown-unknown --sysroot=" \
  RUSTFLAGS="-Cinstrument-coverage -Zno-profiler-runtime --emit=llvm-ir" \
  CARGO_TARGET_DIR="$WASM_COV_DIR" \
  cargo build --manifest-path browser/Cargo.toml \
    --target wasm32-unknown-unknown --features coverage
wasm-bindgen --target web --out-dir "$PWD/browser/dist/wasm-cov" \
  "$WASM_COV_DIR/wasm32-unknown-unknown/debug/netwave_browser.wasm"
# v8 coverage is disabled here: the instrumented dispatch branch skips the
# production default-import line, so v8's 100% threshold is enforced by the
# plain test:browser run in CI's own step instead. This run only drives the wasm
# to dump profraw (the worker drains it and ships it back via a browser command).
NETWAVE_WASM_DIR="$PWD/browser/dist/wasm-cov" \
  NETWAVE_COV_OUT="$WASM_COV_DIR/profraw" \
  pnpm -C browser test:e2e --coverage.enabled=false
# Perf pass on the shipped artifact: the z() bench is excluded from the run above
# (instrumented debug measures instrumentation, not the product), so grade it here,
# where no alias redirects the worker and the browser loads dist/wasm — release,
# LTO, +simd128. Coverage off: this pass grades milliseconds, not lines.
pnpm -C browser test:e2e test/e2e/browser-simd-bench.test.ts --coverage.enabled=false
"$LLVM_BIN/llvm-profdata" merge -sparse "$WASM_COV_DIR"/profraw/*.profraw \
  -o "$WASM_COV_DIR/merged.profdata"
# llc needs the short host arch, not the full triple. The instrumented core CGU
# .ll is found by its source mapping, not its hash name. llc spells the x86-64
# backend "x86-64" (hyphen) while rustc's host triple uses "x86_64" (underscore);
# aarch64 matches on both sides, so only x86_64 needs remapping — a host that
# never runs the x86 cell cannot catch this (LL-096).
HOST_ARCH="$(rustc -vV | sed -n 's/^host: //p' | cut -d- -f1)"
case "$HOST_ARCH" in x86_64) HOST_ARCH="x86-64" ;; esac
# Locate the instrumented browser CGU .ll by its source mapping, not its hash
# name. The path separator inside the .ll debug info differs per host: Linux
# writes a single forward slash (browser/src/...), Windows escapes backslashes in
# the LLVM string literal so the file bytes are browser\\src\\... (double
# backslash). Match ONE-OR-MORE separators ([\\/]+) so every form works without
# guessing which the host emits — a single-separator class silently matches zero
# files on Windows, yielding no .o and a cryptic llvm-cov "no such file" (LL-096,
# three-round fix). Only the browser glue CGUs are graded here; core's lines are
# covered by the native chain, so its .ll files stay out of this denominator.
# `|| true` keeps the guard below reachable: under `set -e` a failing command
# substitution aborts the script at this line, so the message never prints.
COV_LL="$(grep -rlE 'browser[\\/]+src[\\/]+(lib|resources|frequency_glue|touchstone_glue)\.rs' \
  "$WASM_COV_DIR" --include='*.ll' || true)"
if [ -z "$COV_LL" ]; then
  echo "no instrumented browser .ll matched under $WASM_COV_DIR — coverage chain broken" >&2
  echo "(expected browser/src/{lib,resources,frequency_glue,touchstone_glue}.rs source mappings in .ll)" >&2
  exit 1
fi
# Same one-or-more separator class and the same `|| true` as the lookup above
# (LL-096): the roots scan is a second match over the same .ll bytes, so one
# single-separator class here still matches zero files on Windows, and under
# `set -euo pipefail` that aborts the script at this line.
roots="$(printf '%s\n' "$COV_LL" | while IFS= read -r ll; do
  grep -m1 -oE 'filename: "browser[\\/]+src[^"]*", directory: "[^"]*"' "$ll" \
    | sed -E 's/.*directory: "//; s/"$//' || true
done | sort -u)"
if [ -z "$roots" ]; then
  echo "no instrumented .ll carried a browser/src filename+directory mapping — the stale-root guard would be blind" >&2
  exit 1
fi
if [ "$(printf '%s\n' "$roots" | grep -c .)" -gt 1 ]; then
  echo "instrumented .ll map browser/src from more than one checkout root — this round would be graded against a stale cache:" >&2
  echo "$roots" | sed 's/^/  /' >&2
  echo "clear the cache and rerun: rm -rf browser/target-wasm-cov" >&2
  exit 1
fi
i=0
while IFS= read -r ll; do
  "$LLVM_BIN/llc" --march="$HOST_ARCH" --filetype=obj \
    -o "$WASM_COV_DIR/cgu$i.o" "$ll"
  i=$((i + 1))
done <<< "$COV_LL"
# The ignore regex must match every cargo home layout, not only the default:
# ~/.cargo/registry (forward slash), an XDG home under ~/.local/share/cargo,
# and Windows C:\Users\<u>\.cargo\registry (backslash) — the prefix class is
# [.\\/]+ (dot or separator) and [\\/]+ covers both separators. A leading \.
# silently matches zero files off ~/.cargo and third-party lines leak in (LL-096).
"$LLVM_BIN/llvm-cov" export --format=lcov "$WASM_COV_DIR"/cgu*.o \
  -instr-profile="$WASM_COV_DIR/merged.profdata" \
  --ignore-filename-regex='[.\\/]+cargo[\\/]+registry' > coverage/coverage-browser.lcov
# Floor 100: the fetch "no fetch-capable scope" arm now takes the global as a
# parameter (resolve_fetch_scope), so the coverage driver reaches it by passing a
# non-scope global — no arm is unreachable, so the floor is 100 like every other
# chain (decision wasm地板100).
python3 scripts/coverage_gate.py coverage/coverage-browser.lcov 100

# Production browser suite (TS-only v8 coverage, 100% threshold): the chain run
# above disables v8 (the instrumented dispatch branch skips the production
# default-import line), so the browser shell's v8 threshold is enforced here on
# the PRODUCTION wasm (no chain env → no alias, no dump hook). Same test code.
pnpm -C browser test:e2e

# Post-run: drain stray profraw so a broken chain this round is detected, never
# pushed past the gate. The instrumented dir is SKIP_DIRS-whitelisted so its own
# profraw survives; only chain-external strays are removed.
python3 scripts/run/clean_stray_profraw.py
