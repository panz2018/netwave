# netwave (publish shell)

The published npm package `netwave`: a single package with dual delivery —
`node` resolves to the napi native addon, `browser`/`default` to the WASM build —
dispatched by `exports` conditions in `package.json`. This directory holds no
source of its own: it assembles the published `dist/` from the sibling private
packages `../node` (napi addon + node shell) and `../browser` (wasm worker,
standalone, glue), then emits the cross-end type hubs and ships the licenses.

Both bindings are thin transports over the Rust core (`../core`); they never
recompute values (governance spec rule: bindings only move memory; see
[`openspec/specs/project-governance/spec.md`](../openspec/specs/project-governance/spec.md)).

## Layout

- `scripts/merge_dist.mjs` — copies the already-built `../node/dist/` and
  `../browser/dist/` artifacts into `dist/` so the published package is
  self-contained (copies only, never rebuilds)
- `scripts/build-package.mjs` — emits the public dts hubs (`index.d.ts` /
  `index.d.mts`) that point at the node/browser twins, and copies both license
  full texts into the package dir where `files` lists them
- `scripts/check_dts_any.mjs` — type guard: fails if a published shell declaration
  carries `any`-typed exports (a symptom that a glue was missing at build time)
- `dist/` — build output; the only published directory (`files: ["dist"]`). Flat,
  with node/browser file-name suffixes (industry convention): `index.node.*` from
  the node package, `index.browser.*` / `standalone.js` / `netwave.worker.js` /
  `wasm/` from the browser package, plus the `index.d.ts` / `index.d.mts` hubs
- `test/exports.test.ts` — the published-package structure contract: exports
  conditions, subpaths, merged artifact existence, engines/no-UMD

## Commands (run from the repo root)

The node and browser artifacts come from their own packages — build them first
(`pnpm -C node build:release`, `pnpm -C browser build`), then assemble here.

| Command                        | What it does                                                                                             |
| ------------------------------ | -------------------------------------------------------------------------------------------------------- |
| `pnpm -C typescript build`     | Assemble the published package: merge_dist.mjs (copy both ends) + build-package.mjs (dts hubs, licenses) |
| `pnpm -C typescript test`      | Full shell QC: build + structure test (test:unit) + dts any guard (typecheck)                            |
| `pnpm -C typescript test:unit` | vitest structure contract against the built `dist/` (no coverage — it tests artifacts, not source)       |
| `pnpm -C typescript typecheck` | dts any-typed guard (`scripts/check_dts_any.mjs`)                                                        |

Lint/format run from the repo root:

```bash
pnpm check:ts             # Biome lint+format (build-free)
pnpm fix:ts               # Biome auto-fix
```
