/** Real-browser-only: the parse pool on the platform's own `Worker`. The node harness shares
 * one realm across workers and fakes the boundary, so only a real browser proves the plan's
 * buffers survive a genuine structured clone and that Chromium accepts the transfer lists the
 * fan-out builds. Splitting at all is core's decision, so the first leg asks for a split and
 * the second holds the invariant that stands at any threshold: same answer as one worker. */
import { beforeAll, describe, expect, it } from "vitest";
import { type Harness, installResidentWorkerHarness } from "../unit/harness.ts";

let harness: Harness;
beforeAll(async () => {
  harness = await installResidentWorkerHarness();
  // Importing the shell builds the resident worker the raw legs below address.
  const m = await import("../../src/index.browser.ts");
  expect(await m.Touchstone.nportsFromFilename("dut.s1p")).toBe(1);
});

/** Each row carries its own number in both S values: a section out of order, twice or
 * missing is a wrong value at a known index. */
function s1p(rows: number): string {
  let text = "# GHZ S RI R 50\n";
  for (let i = 1; i <= rows; ++i) {
    text += `${i}.0 ${i} -${i}\n`;
  }
  return text;
}

const bytesOf = (text: string): Uint8Array => new TextEncoder().encode(text);

/** One raw worker request: the pooled argument is the internal entry's, so it
 * goes straight to the dispatcher instead of through a public verb. */
function drive<T>(handle: number | string, method: string, args: unknown[]): Promise<T> {
  const id = Math.floor(Math.random() * 1e9);
  return new Promise<T>((resolve, reject) => {
    const stop = harness.onReply((res) => {
      if (res.id !== id) return;
      stop();
      if (res.error) reject(new Error(res.error));
      else resolve(res.result as T);
    });
    harness.singleton()?.postMessage({ id, handle, method, args });
  });
}

const readBack = async (handle: number) => ({
  npoints: await drive<number>(handle, "npoints", []),
  f: Array.from(await drive<Float64Array>(handle, "f", [])),
  s: Array.from(await drive<Float64Array>(handle, "s", [])),
  comments: await drive<string>(handle, "comments", []),
  version: await drive<string>(handle, "version", []),
  parameter: await drive<string>(handle, "parameter", []),
});

describe("real browser: the parse pool on native workers", () => {
  it("a split document answers what the single-thread path answers", async () => {
    const text = s1p(300);
    // Four sections: three workers over the same script plus the resident one,
    // each answer crossing a real `postMessage`.
    const pooled = await drive<number>("touchstone", "fromBytes", [
      bytesOf(text),
      1,
      "dut.s1p",
      null,
      4,
      1,
    ]);
    const single = await drive<number>("touchstone", "fromText", [text, 1, "dut.s1p"]);
    const mine = await readBack(pooled);
    expect(mine).toEqual(await readBack(single));
    expect(mine.npoints).toBe(300);
    expect(mine.s.slice(0, 4)).toEqual([1, -1, 2, -2]);
    expect(mine.s.slice(-2)).toEqual([300, -300]);
    // One worker on the main thread: the pool belongs to the resident one, and wasm
    // stays off this thread.
    expect(harness.workerInstances()).toBe(1);
    expect((globalThis as Record<string, unknown>).__netwaveWasmMemory).toBeUndefined();
  });

  it("the public entry answers what the single-thread path answers", async () => {
    const m = await import("../../src/index.browser.ts");
    // Below core's row threshold, so these bytes parse inline; the split path is
    // the case above. Either way the public entry must answer identically.
    const text = s1p(65_536);
    const pooled = await m.Touchstone.fromBytes(bytesOf(text), 1, "dut.s1p");
    const single = await m.Touchstone.fromText(text, 1, "dut.s1p");
    expect(await pooled.npoints).toBe(65_536);
    expect(Array.from(await pooled.s)).toEqual(Array.from(await single.s));
    expect(Array.from(await pooled.f)).toEqual(Array.from(await single.f));
    expect(harness.workerInstances()).toBe(1);
    await pooled.drop();
    await single.drop();
  }, 60_000);
});
