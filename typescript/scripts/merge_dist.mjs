// Build step (runs first in the publish build): copy the node and browser
// packages' already-built dist artifacts into this package's dist/ so the
// published `netwave` package is self-contained (single npm package, exports
// conditions select node vs browser). Each end owns and builds its own
// artifacts; this step only copies — it never rebuilds or rewrites them. The
// node end's dist is entirely publishable (shell + napi glue + .node addon), so
// it is copied wholesale; the browser end ships extra build-only output (its own
// dts hub, the wasm-cov instrumented tree) that must not be published, so it is
// copied by an explicit manifest. The public dts hubs (index.d.ts / index.d.mts)
// are emitted by build-package.mjs, so neither end's own hub is copied here.
import { cpSync, existsSync, readdirSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";

const nodeDist = resolve("..", "node", "dist");
if (!existsSync(nodeDist)) {
  console.error(`node dist not found at ${nodeDist} — build it first: pnpm -C node build:release`);
  process.exit(1);
}
const browserDist = resolve("..", "browser", "dist");
if (!existsSync(browserDist)) {
  console.error(`browser dist not found at ${browserDist} — build it first: pnpm -C browser build`);
  process.exit(1);
}

const copied = [];

// Node end: every file in node/dist is a publishable build output (the shell,
// the napi JS/dts glue, and the .node addon). Copy flat.
for (const name of readdirSync(nodeDist)) {
  cpSync(join(nodeDist, name), join("dist", name));
  copied.push(name);
}

// Browser end: the files this package re-publishes. The browser package's own
// index.d.ts hub and the wasm-cov instrumented tree are build-only, excluded.
const browserFiles = [
  "index.browser.mjs",
  "index.browser.d.mts",
  "standalone.js",
  "netwave.worker.js",
  "values.generated.mjs",
  "values.generated.d.mts",
];
for (const name of browserFiles) {
  cpSync(join(browserDist, name), join("dist", name));
  copied.push(name);
}

// The wasm directory (binary + wasm-bindgen glue + its package.json). Replace
// wholesale so a stale artifact from a prior crate name never lingers.
rmSync(join("dist", "wasm"), { recursive: true, force: true });
cpSync(join(browserDist, "wasm"), join("dist", "wasm"), { recursive: true });
copied.push("wasm");

for (const name of copied) {
  console.log(`merged ${resolve(join("dist", name))}`);
}
