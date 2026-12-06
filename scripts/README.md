# netwave scripts

Workspace-level tools only: CI gates and toolchain helpers. Not part of any
published package. Cross-binding grading lives in
[`oracle/compare_cross.py`](../oracle/compare_cross.py). A dump that serves a
single subproject lives in that subproject's `scripts/`
(`core/scripts/dump.rs`, `python/scripts/dump.py`, `node/scripts/dump.mjs`,
`browser/scripts/dump.mjs`).

## Scripts

| Script                       | Purpose                                                                                                                                                                                                                                                                                                                                                                                                                                                            | Usage (from repo root)                                             |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------ |
| `bench_gate.py`              | criterion regression gate: fails on mean regression above the threshold (default `0.20`, ci-matrix spec)                                                                                                                                                                                                                                                                                                                                                           | `python3 scripts/bench_gate.py target/criterion [threshold]`       |
| `install_cargo_llvm_cov.sh`  | installs `cargo-llvm-cov` from GitHub **latest** official prebuilt tarballs (linux/macOS/windows; faster than `cargo install`)                                                                                                                                                                                                                                                                                                                                     | `bash scripts/install_cargo_llvm_cov.sh`                           |
| `coverage_gate.py`           | coverage floor gate: reads a cargo-llvm-cov `codecov.json` (OR-merged line coverage) and fails below the floor; called by each test entry that produces a coverage report                                                                                                                                                                                                                                                                                          | `python3 scripts/coverage_gate.py coverage/coverage-core.json 100` |
| `versions/`                  | version governance domain: rule-driven consistency gate + networked freshness check (see [versions/README.md](versions/README.md))                                                                                                                                                                                                                                                                                                                                 | `uv run python scripts/versions/check_versions.py`                 |
| `run/clean_stray_profraw.py` | stray `*.profraw` cleanup — the single implementation shell (logic: `drain_stray_profraw` in `versions/lib/repository.py`); deletes profraw outside `target/` and fails listing names; consumed by `run/test_rs.sh`, `python/scripts/test.sh`, `node/scripts/test.sh`, and the vitest native global setup                                                                                                                                                          | `python3 scripts/run/clean_stray_profraw.py [root]`                |
| `run/test_rs.sh`             | rust test entry: core coverage chain + floor + build watchdog + profraw drain + before/after `rm -rf target/llvm-cov-target` (stale instrumented binaries pollute reports at old line numbers) — the single source of rust test command details; local `pnpm test:rs` and the CI rust job both call it (needs `cargo-llvm-cov`; prints the install command and fails if missing)                                                                                   | `bash scripts/run/test_rs.sh`                                      |
| `run/test_cross.sh`          | cross-binding test entry: python glue build (via `python/scripts/build.sh`) + four-end dump + grading + cross-end vocabulary gates — the single source of cross-binding test command details; probes napi/browser artifacts (built by `node/scripts/test.sh` and `pnpm -C browser build`) and prints the build command when one is missing; local `pnpm test:cross` and the CI node job both call it (needs `uv`; prints the install command and fails if missing) | `bash scripts/run/test_cross.sh`                                   |

The `check_*.py` gates are not run individually — they are wired into the
aggregate commands defined in [`package.json`](../package.json):
`pnpm check:md` (markdown links/anchors + code-span detection),
`pnpm check:meta` (CI completeness, license, vocab, comment hygiene, proposal
sections, version consistency, Python hygiene), `pnpm check:tasks` (task-list
grading). One exception: `check_archive_findings.py` runs only from the
pre-commit hook, guarding staged archive moves. Cross-binding dump + compare
runs via `pnpm test:cross` (a test gate: it executes all four ends).
`pnpm check` chains the static gates.

The cross-binding pipeline (`pnpm test:cross`) and the grading contract
live in [CONTRIBUTING.md](../CONTRIBUTING.md) and
[oracle/README.md](../oracle/README.md); tolerance tiers are defined in the
[governance spec](../openspec/specs/project-governance/spec.md).
