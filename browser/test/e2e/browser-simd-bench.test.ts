/** z() conversion benchmark (SIMD acceptance evidence, real browser): the
 * per-call ms on a 4-port × 2000-point object, pinned under a ceiling so a
 * codegen regression fails loudly. */
import { describe, expect, it } from "vitest";

describe("z() benchmark (simd128 acceptance)", () => {
  it("4-port x 2000-point z() conversion stays well under the scalar ceiling", async () => {
    const m = await import("../../src/index.browser.ts");
    const npoints = 2000;
    const nports = 4;
    const f = new Float64Array(npoints);
    for (let i = 0; i < npoints; i++) f[i] = 1e6 + i * 1e5;
    const axis = await m.Frequency.fromF(f, m.FrequencyUnit.Hz);
    const data = new Float64Array(npoints * 2 * nports * nports);
    for (let i = 0; i < data.length; i++) data[i] = (i % 17) / 34 - 0.25;
    const ts = await m.Touchstone.fromData(axis, data, [50.0], "S");

    await ts.z;
    const calls = 20;
    const t0 = performance.now();
    for (let i = 0; i < calls; i++) await ts.z;
    const ms = (performance.now() - t0) / calls;
    console.log(`z() benchmark: ${ms.toFixed(3)} ms/call (${nports}p x ${npoints}pt)`);
    // Generous ceiling: a CI machine under load must pass.
    expect(ms).toBeLessThan(50);
    await ts.drop();
  }, 30_000);
});
