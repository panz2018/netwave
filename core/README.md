# netwave core

The Rust core crate (`netwave`): the single source of truth for all
scattering-parameter math. The Python, Node (napi) and WASM bindings are
deliberately thin transports over this crate — they must never recompute values
(governance spec rule: bindings only move memory; see
[`openspec/specs/project-governance/spec.md`](../openspec/specs/project-governance/spec.md)).
The public API, data layout and encoding contracts live in the code itself.

## Commands

Run from this directory (or add `-p netwave` from the repo root).

```bash
cargo build                 # debug build
cargo fmt --check           # format check only (what CI runs)
cargo fmt                   # auto-fix formatting
cargo clippy -- -D warnings # lint, warnings are errors
cargo clippy --fix --allow-dirty  # auto-fix lint suggestions (review the diff!)
cargo test                  # all tests
cargo bench                 # criterion benchmarks
cargo llvm-cov -p netwave --fail-under-lines 100  # crate-scoped coverage gate
```

Cross-binding dump (core side of the four-way comparison) — run from the **repo
root**, so the output lands in the shared `oracle/tmp/` that all four dumps
write to (a relative path here would create `core/oracle/tmp/` and the
comparison would not find it):

```bash
cargo run -q -p netwave --example dump oracle/tmp
```
