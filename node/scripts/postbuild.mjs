// Build step (runs at the end of build:release and build:debug): rewrite the
// "../dist/" import specifiers inside the node dist output to "./" so the
// built package is self-contained (dist/ is the only published directory). The
// src/ sources keep "../dist/" so vitest can run against src/ directly
// (coverage is measured there). The CJS twin must require the napi CJS glue,
// not the ESM one. This is node's own finalizer — symmetric with
// browser/scripts/publish_shell.mjs (each end rewrites its own dist). The
// published dts hubs and license copy are the netwave shell's job
// (typescript/scripts/build-package.mjs), not node's.
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const outputs = ["index.node.mjs", "index.node.cjs", "index.node.d.mts", "index.node.d.cts"];

for (const name of outputs) {
  const p = join("dist", name);
  let fixed = readFileSync(p, "utf8").replaceAll('"../dist/', '"./');
  if (name.endsWith(".cjs")) {
    fixed = fixed.replaceAll("./index.node.generated.mjs", "./index.node.generated.cjs");
  }
  writeFileSync(p, fixed);
}
