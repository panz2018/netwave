import { defineConfig } from "vitest/config";

// The publish shell's tests assert the built package structure (package.json
// exports + merged dist artifacts), not source — so no v8 coverage applies here
// (the coverage-sink gate exempts this package). Run after `pnpm -C typescript
// build` so dist/ exists.
export default defineConfig({
  test: {
    include: ["test/**/*.test.ts"],
  },
});
