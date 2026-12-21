/** Large-buffer transfer benchmark: records the four acceptance metrics —
 * pure compute, worker transfer, main-thread view rebuild, peak memory — on
 * a 64 MiB result buffer. The clone-vs-transfer comparison runs on the same
 * machine in the same run, so it is robust to machine speed. Peak memory is
 * recorded (RSS under Node, Chromium heap counter in the browser), never
 * asserted — shared-runner noise. */
import { beforeAll, describe, expect, it } from "vitest";
import { installResidentWorkerHarness } from "./harness.ts";

beforeAll(async () => {
  await installResidentWorkerHarness();
});

// 4M frequency points, 1 port, interleaved re/im = 8M f64 = 64 MiB buffer.
const NPOINTS = 4_000_000;
const BYTES = NPOINTS * 2 * 8;

const median = (xs: number[]) => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)];

/** Peak-memory probe: Node RSS or the Chromium JS heap. */
const memoryNow = (): number | undefined => {
  const proc = (globalThis as { process?: { memoryUsage?: () => { rss: number } } }).process;
  if (proc?.memoryUsage) return proc.memoryUsage().rss;
  const perfMem = (globalThis as { performance?: { memory?: { usedJSHeapSize: number } } })
    .performance?.memory;
  return perfMem?.usedJSHeapSize;
};

describe("worker reply transfer benchmark (64 MiB buffer)", () => {
  it("records compute/transfer/rebuild/memory and proves transfer beats the clone copy", async () => {
    const m = await import("../../src/index.browser.ts");
    const axis = new Float64Array(NPOINTS);
    for (let i = 0; i < NPOINTS; i++) axis[i] = i + 1;
    const f = await m.Frequency.fromF(axis, m.FrequencyUnit.Hz);
    const data = new Float64Array(NPOINTS * 2);
    for (let i = 0; i < NPOINTS; i++) {
      data[i * 2] = 0.5;
      data[i * 2 + 1] = -0.25;
    }
    const memBefore = memoryNow();
    const ts = await m.Touchstone.fromData(f, data, [50.0], "S");

    // Metric 1 — pure compute: `z` minus `s` over the same 64 MiB shape.
    const sTimes: number[] = [];
    const zTimes: number[] = [];
    let s: Float64Array = new Float64Array(0);
    for (let i = 0; i < 3; i++) {
      let t = performance.now();
      s = await ts.s;
      sTimes.push(performance.now() - t);
      t = performance.now();
      await ts.z;
      zTimes.push(performance.now() - t);
    }
    expect(s.length).toBe(NPOINTS * 2);
    expect(s[0]).toBe(0.5);
    expect(s[1]).toBe(-0.25);

    // Metric 3 — main-thread view rebuild (the shell's post-await step).
    const rebuildStart = performance.now();
    const view = new Float64Array(s.buffer, 0, s.length);
    const rebuildMs = performance.now() - rebuildStart;
    expect(view[0]).toBe(0.5);

    // Metric 2 — worker transfer: reply serialization, clone (old) vs
    // transfer (new). Each iteration needs a fresh buffer: transfer detaches.
    const cloneTimes: number[] = [];
    const transferTimes: number[] = [];
    for (let i = 0; i < 3; i++) {
      const src = new Float64Array(s);
      let t = performance.now();
      structuredClone({ values: src });
      cloneTimes.push(performance.now() - t);
      const fresh = new Float64Array(s);
      t = performance.now();
      structuredClone({ values: fresh }, { transfer: [fresh.buffer as ArrayBuffer] });
      transferTimes.push(performance.now() - t);
    }

    const memAfter = memoryNow();
    const peakDelta = memBefore !== undefined && memAfter !== undefined ? memAfter - memBefore : 0;

    const report = {
      bufferMiB: Math.round(BYTES / 2 ** 20),
      computeMs: +(median(zTimes) - median(sTimes)).toFixed(2),
      workerTransferMs: {
        clone: +median(cloneTimes).toFixed(2),
        transfer: +median(transferTimes).toFixed(3),
      },
      viewRebuildMs: +rebuildMs.toFixed(3),
      peakMemoryDeltaMiB: +(peakDelta / 2 ** 20).toFixed(1),
    };
    console.info(`[transfer-bench] ${JSON.stringify(report)}`);

    // The eliminated copy is real work: cloning must cost > transferring.
    expect(median(transferTimes)).toBeLessThan(median(cloneTimes));
    await ts.drop();
    await f.drop();
  }, 120_000);
});
