/** z() perf pin on the SHIPPED artifact (real browser): per-call ms on a
 * 4-port x 2000-point object, taken as the MINIMUM of N calls — a loaded runner
 * inflates the tail, never the minimum. The coverage chain's instrumented binary
 * (debug, counters in every block, no simd128) measures instrumentation, so
 * `vitest.e2e.config.ts` drops this file from that pass and
 * `browser/scripts/test.sh` grades it against `dist/wasm`. Whether simd128
 * codegen happened at all is graded by `browser/scripts/check_simd.sh`. */
import { describe, expect, it } from "vitest";

describe("z() benchmark (shipped artifact)", () => {
  it("4-port x 2000-point z() conversion stays under the ceiling", async () => {
    const m = await import("../../src/index.browser.ts");
    const npoints = 2000;
    const nports = 4;
    const f = new Float64Array(npoints);
    for (let i = 0; i < npoints; i++) f[i] = 1e6 + i * 1e5;
    const axis = await m.Frequency.fromF(f, m.FrequencyUnit.Hz);
    const data = new Float64Array(npoints * 2 * nports * nports);
    for (let i = 0; i < data.length; i++) data[i] = (i % 17) / 34 - 0.25;
    const ts = await m.Touchstone.fromData(axis, data, [50.0], "S");

    const calls = 20;
    // Warm-up call: the first conversion carries one-time setup costs that must
    // not enter the timed set.
    await ts.z;
    let minMs = Number.POSITIVE_INFINITY;
    let maxMs = 0;
    for (let i = 0; i < calls; i++) {
      const started = performance.now();
      await ts.z;
      const elapsed = performance.now() - started;
      minMs = Math.min(minMs, elapsed);
      maxMs = Math.max(maxMs, elapsed);
    }
    console.log(
      `z() benchmark: min ${minMs.toFixed(3)} ms/call (worst ${maxMs.toFixed(3)}) ` +
        `(${nports}p x ${npoints}pt)`,
    );
    // Same artifact measured in node: 1.28 ms/call for z(), 0.14 ms for the
    // result copy alone. ~5x headroom absorbs a loaded runner while still
    // tripping on a lost optimization or an extra whole-array copy.
    expect(minMs).toBeLessThan(8);
    await ts.drop();
  }, 30_000);
});
