/** node shell public-API surface hygiene: the entry forbids `export *` (so
 * bundlers tree-shake) and re-exports the public names. Reads the SOURCE (the
 * shell lives in this package); the published-package structure contract lives
 * in typescript/test/exports.test.ts. */
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const shell = fileURLToPath(new URL("../src/index.node.ts", import.meta.url));

describe("node shell public API surface", () => {
  it("index.node.ts has no export * (tree-shaking)", () => {
    // Strip line comments before matching so prose like "no export *" does
    // not trigger a false positive.
    const code = readFileSync(shell, "utf8").replace(/\/\/.*$/gm, "");
    expect(code).not.toMatch(/export\s*\*/);
  });

  it("index.node.ts re-exports the public classes", () => {
    expect(readFileSync(shell, "utf8")).toContain("export { Frequency");
  });
});
