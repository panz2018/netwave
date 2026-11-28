#!/usr/bin/env bash
# Node test entry: napi debug build + native rust coverage chain + node vitest +
# node typecheck. Single source of truth for node test command details — local
# `pnpm test:node` and the CI node job both call this file, so parameters cannot
# drift apart. Self-contained: node's shell is independent of the browser
# package, so its typecheck resolves only the napi glue (no browser build here).
set -euo pipefail

cd "$(dirname "$0")/../.."

# Toolchain probes: missing tools print the install command and exit non-zero —
# never auto-install (machine side effect; CI has its own install steps).
if ! command -v cargo-llvm-cov >/dev/null 2>&1; then
  echo "cargo-llvm-cov not found — install it with: bash scripts/install_cargo_llvm_cov.sh" >&2
  exit 1
fi

python3 scripts/run/clean_stray_profraw.py node

# show-env, clean, instrumented build, vitest and report MUST share one process —
# the instrumentation env does not cross processes. debug build (not release):
# instrumented release is slow and optimization shifts line mappings off the
# source; the .node exports the same symbols and zero-copy protocol.
# `--no-cfg-coverage` keeps the napi glue compiled in (show-env would otherwise
# set cfg(coverage) and strip it). vitest runs on the threads pool with execArgv
# cleared and gc via NODE_OPTIONS: worker threads reject --expose-gc
# (ERR_WORKER_INVALID_EXEC_ARGV) and do not run libc atexit, so the threads
# pool's normal main-process exit is what flushes profraw; --no-file-parallelism
# serializes files because every worker shares one .node's Rust static live_count
# (memory-lifecycle counts would race). v8 TS coverage still hits its 100%
# threshold under the threads pool. The --coverage flag itself is baked into
# node/package.json's test:unit, not repeated here.
# report needs --target: napi --platform builds objects under target/<triple>/,
# which report does not search by default. Floor 100: the #[napi] attribute lines
# (rustc#79651) are exempted by pattern in the gate. The ignore regex excludes
# python as well as core: report scans every object's covmap section under target/,
# so a shared local target/ that a prior `maturin develop` instrumented would pull
# python/src/lib.rs into the native report at 0% (CI's fresh-checkout node job has
# no python object, so the exclusion is a no-op there). The native report is the
# native glue's coverage; python rows belong to coverage-python.json (python/scripts/test.sh).
mkdir -p coverage
eval "$(cargo llvm-cov show-env --sh --no-cfg-coverage)"
export NODE_OPTIONS=--expose-gc
cargo llvm-cov clean --workspace
pnpm -C node build:debug
pnpm -C node test:unit --pool=threads --execArgv="" --no-file-parallelism
cargo llvm-cov report --target "$(rustc -vV | sed -n 's/^host: //p')" \
  --codecov --output-path coverage/coverage-native.json \
  --ignore-filename-regex '[\\/](core|python)[\\/]'
python3 scripts/coverage_gate.py coverage/coverage-native.json 100

# Type gate after the glue exists: the shell imports the generated napi binding
# from dist/, so tsc needs the napi glue present.
pnpm -C node typecheck

# Post-run: drain first so its "broken chain this round" detection is never
# pushed to the end by a later-appended command; the stray scan (SKIP_DIRS
# covers target/) and the instrumented clean (target/ only) act on disjoint sets.
python3 scripts/run/clean_stray_profraw.py node
cargo llvm-cov clean --workspace
