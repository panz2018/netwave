#!/usr/bin/env bash
# Core test entry (package-owned, like the python/node/browser scripts/test.sh):
# core coverage chain + floor + build watchdog + stray-profraw drain. Single
# source of truth for rust test command details — local `pnpm test:rs` and the
# CI rust job both call this file, so parameters cannot drift apart.
# The workspace build watchdog stays here instead of each crate's entry: this
# chain already compiles the workspace for coverage, so one chain builds every
# crate's targets as a free side effect — the cheapest full-repo compile point.
set -euo pipefail

cd "$(dirname "$0")/../.."

if ! command -v cargo-llvm-cov >/dev/null 2>&1; then
  echo "cargo-llvm-cov not found — install it with: bash scripts/install_cargo_llvm_cov.sh" >&2
  exit 1
fi

python3 scripts/run/clean_stray_profraw.py

# `cargo llvm-cov clean` silently no-ops when target/llvm-cov-target lacks
# CACHEDIR.TAG, leaving stale instrumented binaries that pollute the report at
# old line numbers — rm -rf is the deterministic delete.
rm -rf target/llvm-cov-target

# coverage/ is gitignored and absent on a clean checkout, and llvm-cov
# does not create parent dirs of --output-path — create it first.
mkdir -p coverage
# native-http is on so from_url/fetch_bytes join the graded denominator and the
# httpmock url suite runs here (cargo llvm-cov executes every test of the
# package, so no separate cargo test step is needed for the feature).
cargo llvm-cov -p netwave --features native-http --codecov --output-path coverage/coverage-core.json
python3 scripts/coverage_gate.py coverage/coverage-core.json 100
# The binding is linked the way it ships: maturin builds an extension module
# (python/netwave/_netwave.abi3.so links no libpython), while pyo3's default
# auto mode would link a libpython that nothing here ever loads into, making
# the whole-workspace build demand one from whichever interpreter it happens
# to resolve.
cargo build --workspace --all-targets --features pyo3/extension-module

# Post-run: drain first so its "broken chain this round" detection is never
# pushed to the end by a later-appended command; the stray scan (SKIP_DIRS
# covers target/) and the instrumented clean (target/ only) act on disjoint sets.
# Stale instrumented binaries are the pollution vector itself; the next run
# deletes the directory again, so removing it here costs nothing.
python3 scripts/run/clean_stray_profraw.py
rm -rf target/llvm-cov-target
