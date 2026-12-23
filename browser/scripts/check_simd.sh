#!/usr/bin/env bash
# SIMD probe: the release wasm must contain f64x2 (simd128) instructions.
# The build line in browser/package.json passes RUSTFLAGS="-Ctarget-feature=+simd128";
# a silent loss of that flag (toolchain change, env override) would quietly drop
# the vectorised paths, so the artifact itself is graded here instead of the flag.
# Wired into browser/scripts/test.sh after the build and into the CI browser job
# after its build step.
set -euo pipefail

cd "$(dirname "$0")/../.."

wasm="browser/dist/wasm/netwave_browser_bg.wasm"
if [ ! -f "$wasm" ]; then
  echo "SIMD probe: $wasm not found — run pnpm -C browser build first" >&2
  exit 1
fi

count=$(wasm-opt --print "$wasm" 2>/dev/null | grep -c 'f64x2\.' || true)
if [ "$count" -eq 0 ]; then
  echo "SIMD probe FAILED: 0 f64x2 instructions in $wasm — simd128 codegen is missing (check RUSTFLAGS on the build line)" >&2
  exit 1
fi
echo "SIMD probe OK: $count f64x2 instructions in $wasm"
