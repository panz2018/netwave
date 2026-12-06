# netwave-node

The node binding: a napi native addon (`.node`) plus the node TypeScript shell,
consumed privately by the published `netwave` shell (the `typescript/` package).
This package owns and builds every node artifact — the napi crate, the shell, its
type declarations, and the `.node` addon. The browser artifacts live in the
sibling `netwave-browser` package; this one never builds them.

The shell is a thin transport over the Rust core (`../core`); it never recomputes
values (governance spec rule: bindings only move memory; see
[`openspec/specs/project-governance/spec.md`](../openspec/specs/project-governance/spec.md)).
The napi core runs in-process, so the node shell exposes `_`-prefixed sync compute
(the browser shell does not — its wasm lives only in the worker).

## Commands (run from the repo root)

| Command                      | What it does                                                                                                                  |
| ---------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| `pnpm -C node build:release` | release napi build (ESM + CJS two passes) + tsdown + postbuild                                                                |
| `pnpm -C node build:debug`   | same pipeline without `--release` (fast local iteration; the coverage chain uses this)                                        |
| `pnpm -C node test`          | Full node test chain: cargo-llvm-cov probe, profraw drain, instrumented build:debug + vitest + report + floor gate, typecheck |
| `pnpm -C node test:unit`     | vitest unit suite (v8 coverage, 100% required)                                                                                |
| `pnpm -C node dump <dir>`    | node-end cross-binding dump writing `<dir>/node/*` answer sheets                                                              |
| `pnpm -C node typecheck`     | `tsc --noEmit` type gate (needs the napi glue in `dist/`, so run after a build)                                               |

The native rust coverage chain (driven by `scripts/test.sh`) needs
`cargo-llvm-cov`; the script only probes for it and prints the install command when
missing — it never installs anything itself.

```bash
bash scripts/install_cargo_llvm_cov.sh   # installs cargo-llvm-cov (latest official binary)
```
