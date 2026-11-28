// Build step (runs after merge_dist.mjs): emit the public dts hubs that tsdown
// does not generate, and ship both license full texts inside the package. The
// merged node/browser dist is already self-contained (each end rewrote its own
// import specifiers); this step only adds the cross-end entry points and the
// license files npm's `files` field references.
import { copyFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

// Public dts hubs. The contract is identical on both ends; each hub points at
// the shell matching its module format so TS resolves the right twin.
writeFileSync(join("dist", "index.d.mts"), 'export * from "./index.browser.mjs";\n');
writeFileSync(join("dist", "index.d.ts"), 'export * from "./index.node.cjs";\n');

// Ship both license full texts inside the package (license-compliance spec):
// npm's `files` cannot reference ../, so copy the root licenses into the package
// dir where `files` lists them.
for (const lic of ["LICENSE-MIT", "LICENSE-APACHE"]) {
  copyFileSync(join("..", lic), lic);
}

console.log("build-package OK: dts hubs emitted, licenses copied");
