/** Resident-worker contract tests (zero-copy-roundtrip rewrite).
 * Runs unmodified under Node (fake scopes, real structuredClone
 * transfer) and in a real browser (native Worker) via the shared harness.
 *
 * Spec scenarios covered: fromData detaches the caller buffer (single
 * ownership); success replies transfer the result buffer (the worker-side
 * original ends detached); drop invalidates the handle; shells hold only a
 * numeric handle and every read is a worker roundtrip; multiple imports +
 * shells share ONE worker (singleton); the handle table lives in core, not JS. */
import { beforeAll, describe, expect, it } from "vitest";
// The worker source as a raw string (vite `?raw`): readable in BOTH realms
// (Node vitest and real-browser vitest), unlike node:fs which is absent in a
// browser. Used by the verb-count-zero-change sentinel below.
import workerSource from "../../src/netwave.worker.ts?raw";
import type { WorkerResponse } from "../../src/types.ts";
import { type Harness, installResidentWorkerHarness } from "./harness.ts";

// The transfer LIST a worker reply carried is observable only under the Node
// harness (the real browser gives the main thread no hook into the worker's
// own postMessage); the real-browser proof lives in test/e2e/browser-resident
// .test.ts, where a wrong transfer list breaks the next call instead.
const nodeRealm = typeof (globalThis as { window?: unknown }).window === "undefined";

let h: Harness;

beforeAll(async () => {
  h = await installResidentWorkerHarness();
});

const shell = () => import("../../src/index.browser.ts");

/** Build a 1-port Touchstone through the worker (independent literals):
 * S = 0.5+0.25j, z0 = 50. */
const makeTs = async () => {
  const m = await shell();
  const f = await m.Frequency.fromF(new Float64Array([1.0]), m.FrequencyUnit.GHz);
  const ts = await m.Touchstone.fromData(f, new Float64Array([0.5, 0.25]), [50.0], "S");
  await f.drop();
  return ts;
};

describe("resident worker contract", () => {
  it("Touchstone.fromData: shell over a core handle, reads round-trip", async () => {
    const m = await shell();
    const f = await m.Frequency.fromF(new Float64Array([1.0]), m.FrequencyUnit.GHz);
    const postsBefore = h.shellPosts();
    const ts = await m.Touchstone.fromData(f, new Float64Array([0.5, 0.25]), [50.0], "S");
    // One request out, one reply back — the handle rides the reply.
    expect(h.shellPosts()).toBe(postsBefore + 1);
    const s = await ts.s;
    expect(s[0]).toBeCloseTo(0.5, 12);
    expect(s[1]).toBeCloseTo(0.25, 12);
    // Derived Z = z0(1+s)/(1-s) = 110+80j, computed in the worker.
    const z = await ts.z;
    expect(z[0]).toBeCloseTo(110.0, 6);
    expect(z[1]).toBeCloseTo(80.0, 6);
    await ts.drop();
    await f.drop();
    void m;
  });

  it("fromData: caller buffer detached (single ownership); shell reads work", async () => {
    const m = await shell();
    const f = await m.Frequency.fromF(new Float64Array([1.0, 2.0]), m.FrequencyUnit.GHz);
    const src = new Float64Array([1.5, -1.5, 2.5, -2.5]);
    const ts = await m.Touchstone.fromData(f, src, [50.0], "S");
    // Explicit transfer: the caller's buffer is detached after the call.
    expect(src.buffer.byteLength).toBe(0);
    const s = await ts.s;
    expect(s[2]).toBe(2.5);
    // Hosted data stays readable repeatedly (input hosted, not consumed).
    const s2 = await ts.s;
    expect(s2[3]).toBe(-2.5);
    await ts.drop();
    await f.drop();
  });

  it("drop: handle invalidated, later reads reject naming the handle", async () => {
    const ts = await makeTs();
    const handle = ts.handle;
    await ts.drop();
    await expect(ts.s).rejects.toThrow(new RegExp(String(handle)));
    // Double drop is idempotent (the unified verb): no throw, no second
    // core Drop (the shell short-circuits after the first).
    await expect(ts.drop()).resolves.toBeUndefined();
  });

  it("multiple imports + multiple shells share ONE worker", async () => {
    const m1 = await shell();
    const m2 = await shell();
    const f1 = await m1.Frequency.fromF(new Float64Array([1.0]), m1.FrequencyUnit.GHz);
    const f2 = await m2.Frequency.fromF(new Float64Array([2.0]), m2.FrequencyUnit.GHz);
    const t1 = await m1.Touchstone.fromData(f1, new Float64Array([0.1, 0.1]), [50.0], "S");
    const t2 = await m2.Touchstone.fromData(f2, new Float64Array([0.2, 0.2]), [50.0], "S");
    expect(h.workerInstances()).toBe(1);
    // Handles address independently in the single core table.
    expect((await t1.s)[0]).toBeCloseTo(0.1, 12);
    expect((await t2.s)[1]).toBeCloseTo(0.2, 12);
    await t1.drop();
    await t2.drop();
    await f1.drop();
    await f2.drop();
  });

  it("unknown method / namespace replies with error", async () => {
    await shell();
    const live = await makeTs();
    const w = h.singleton();
    if (!w) throw new Error("shell did not register the singleton worker");
    const ask = (id: number, handle: number | string, method: string) =>
      new Promise<string | undefined>((resolve) => {
        const stop = h.onReply((res) => {
          if (res.id === id) {
            stop();
            resolve(res.error);
          }
        });
        w.postMessage({ id, handle, method, args: [] });
      });
    // Unknown method on a live instance handle (numeric half).
    expect(await ask(999_998, live.handle, "nope")).toContain("unknown method");
    // Unknown namespace (string half).
    expect(await ask(999_999, "circuit", "fromData")).toContain("unknown namespace");
    await live.drop();
  });
  it("coverage control message: production instance replies null (no dump exports)", async () => {
    await shell();
    const warm = await makeTs(); // ensure the worker is up
    const w = h.singleton();
    if (!w) throw new Error("shell did not register the singleton worker");
    const coverage = await new Promise<unknown>((resolve) => {
      const stop = h.onReply((res) => {
        if (res.id === 0 && "coverage" in res) {
          stop();
          resolve(res.coverage);
        }
      });
      w.postMessage({ control: "dumpCoverage" } as never);
    });
    // The reply shape depends on the loaded instance: the node suite loads the
    // PRODUCTION wasm (no `coverage` feature) → no dump exports → null; the
    // instrumented browser chain loads a coverage build → {profraw, signature}.
    // Both are valid; the test exercises the worker's control-message branch.
    if (coverage !== null) {
      expect(coverage).toMatchObject({ signature: expect.any(String) });
      expect((coverage as { profraw: Uint8Array }).profraw).toBeInstanceOf(Uint8Array);
    }
    await warm.drop();
  });
  it("stubFetch control message: worker installs the stub and acks", async () => {
    await shell();
    const warm = await makeTs(); // ensure the worker is up
    const w = h.singleton();
    if (!w) throw new Error("shell did not register the singleton worker");
    // The stub replaces the realm's global fetch; restore it so sibling tests
    // (and the real fromUrl rejection test) keep the genuine fetch.
    const scope = globalThis as unknown as { fetch: typeof fetch };
    const origFetch = scope.fetch;
    try {
      const ack = await new Promise<unknown>((resolve) => {
        const stop = h.onReply((res) => {
          if (res.id === 0 && "stubbed" in res) {
            stop();
            resolve(res.stubbed);
          }
        });
        w.postMessage({ control: "stubFetch", mode: "reject" } as never);
      });
      expect(ack).toBe(true);
    } finally {
      scope.fetch = origFetch;
    }
    await warm.drop();
  });
  it("driveCoverage control message: production instance acks (no __cov_drive)", async () => {
    await shell();
    const warm = await makeTs(); // ensure the worker is up
    const w = h.singleton();
    if (!w) throw new Error("shell did not register the singleton worker");
    // The driver is a no-op on the production instance (no __cov_drive export);
    // the worker still acks. The instrumented browser chain runs the real drive.
    const ack = await new Promise<unknown>((resolve) => {
      const stop = h.onReply((res) => {
        if (res.id === 0 && "drove" in res) {
          stop();
          resolve(res.drove);
        }
      });
      w.postMessage({ control: "driveCoverage" } as never);
    });
    expect(ack).toBe(true);
    await warm.drop();
  });
  it("adding a verb needs zero changes: the worker source names no verb (fixed template)", () => {
    // Generic dispatch invariant: the worker is ONE forwarding template;
    // verb names must never appear in its source. Adding a method touches
    // only the core module's `match`.
    for (const verb of ["fromData", "fromF", "npoints", "frequencyUnits", "liveCount"]) {
      expect(workerSource).not.toContain(verb);
    }
  });
});

/** The newest observed worker reply matching `pred`. */
const lastReply = (pred: (msg: WorkerResponse) => boolean) => {
  for (let i = h.posted.length - 1; i >= 0; i--) {
    if (pred(h.posted[i].msg)) return h.posted[i];
  }
  throw new Error("no matching worker reply observed");
};

describe("worker reply transfer", () => {
  it.skipIf(!nodeRealm)(
    "success replies transfer exactly the result buffer; the worker-side original is detached",
    async () => {
      const m = await shell();
      const f = await m.Frequency.fromF(new Float64Array([1.0, 2.0]), m.FrequencyUnit.GHz);
      const ts = await m.Touchstone.fromData(
        f,
        new Float64Array([0.5, 0.25, 0.1, -0.1]),
        [50.0],
        "S",
      );
      // Float64Array result (`s`): transferred, worker side detached.
      const s = await ts.s;
      const sReply = lastReply((r) => r.result instanceof Float64Array);
      expect(sReply.transfer).toHaveLength(1);
      expect(sReply.transfer?.[0]?.byteLength).toBe(0);
      expect(Array.from(sReply.msg.result as unknown as Float64Array)).toEqual([
        0.5, 0.25, 0.1, -0.1,
      ]);
      expect(Array.from(s)).toEqual([0.5, 0.25, 0.1, -0.1]);
      // { values, shape } result (`data`).
      const d = await ts.data("S", "RI");
      const dataReply = lastReply(
        (r) =>
          typeof r.result === "object" && r.result !== null && "values" in (r.result as object),
      );
      expect(dataReply.transfer).toHaveLength(1);
      expect(dataReply.transfer?.[0]?.byteLength).toBe(0);
      expect(
        Array.from((dataReply.msg.result as unknown as { values: Float64Array }).values),
      ).toEqual([0.5, 0.25, 0.1, -0.1]);
      expect(Array.from(d.values)).toEqual([0.5, 0.25, 0.1, -0.1]);
      // Uint8Array result (`toBytes`).
      const b = await ts.toBytes("S", "RI");
      const bytesReply = lastReply((r) => r.result instanceof Uint8Array);
      expect(bytesReply.transfer).toHaveLength(1);
      expect(bytesReply.transfer?.[0]?.byteLength).toBe(0);
      expect(Array.from(bytesReply.msg.result as unknown as Uint8Array)).toEqual(Array.from(b));
      // { filename, bytes } result (`toFile`).
      const file = await ts.toFile("out.s1p", "S", "RI");
      const fileReply = lastReply(
        (r) => typeof r.result === "object" && r.result !== null && "bytes" in (r.result as object),
      );
      expect(fileReply.transfer).toHaveLength(1);
      expect(fileReply.transfer?.[0]?.byteLength).toBe(0);
      expect(file.name).toBe("out.s1p");
      // Non-buffer results transfer nothing: numbers, string[], null (drop).
      const n = await ts.nports();
      const numReply = lastReply((r) => r.result === n);
      expect(numReply.transfer).toHaveLength(0);
      const units = await m.frequencyUnits();
      const unitsReply = lastReply((r) => Array.isArray(r.result));
      expect(unitsReply.transfer).toHaveLength(0);
      expect(units.length).toBeGreaterThan(0);
      await ts.drop();
      const dropReply = lastReply((r) => r.result === null);
      expect(dropReply.transfer).toHaveLength(0);
      await f.drop();
    },
  );

  it.skipIf(!nodeRealm)(
    "error replies carry no transfer and keep the error text verbatim",
    async () => {
      await shell();
      const live = await makeTs();
      const w = h.singleton();
      if (!w) throw new Error("shell did not register the singleton worker");
      const before = h.posted.length;
      await new Promise<void>((resolve) => {
        const stop = h.onReply((res) => {
          if (res.error?.includes("unknown method")) {
            stop();
            resolve();
          }
        });
        w.postMessage({ id: 999_997, handle: live.handle, method: "nope", args: [] });
      });
      const errReply = lastReply((r) => r.error !== undefined);
      expect(h.posted.length).toBeGreaterThan(before);
      expect(errReply.transfer).toBeUndefined();
      expect(errReply.msg.error).toContain("unknown method");
      await live.drop();
    },
  );

  // Realm-shared: correctness and lifecycle around transferred results.
  it("repeated reads each arrive on a fresh buffer with identical values", async () => {
    const ts = await makeTs();
    const a = await ts.s;
    const b = await ts.s;
    expect(Array.from(b)).toEqual(Array.from(a));
    // Each read allocates its own result buffer — a transferred one is gone.
    expect(a.buffer).not.toBe(b.buffer);
    await ts.drop();
  });

  it("multiple results in flight all arrive correct and independent", async () => {
    const ts = await makeTs();
    const [s1, s2, z] = await Promise.all([ts.s, ts.s, ts.z]);
    expect(Array.from(s1)).toEqual([0.5, 0.25]);
    expect(Array.from(s2)).toEqual([0.5, 0.25]);
    expect(z[0]).toBeCloseTo(110.0, 6);
    expect(z[1]).toBeCloseTo(80.0, 6);
    expect(s1.buffer).not.toBe(s2.buffer);
    await ts.drop();
  });

  it("a transferred result stays readable after drop; later reads reject", async () => {
    const ts = await makeTs();
    const s = await ts.s;
    const handle = ts.handle;
    await ts.drop();
    // The transferred buffer outlives the handle.
    expect(Array.from(s)).toEqual([0.5, 0.25]);
    await expect(ts.s).rejects.toThrow(new RegExp(String(handle)));
  });

  it("toFile content equals toBytes byte-for-byte (no shell-side copy lost)", async () => {
    const ts = await makeTs();
    const bytes = await ts.toBytes("S", "RI");
    const file = await ts.toFile("out.s1p", "S", "RI");
    expect(new Uint8Array(await file.arrayBuffer())).toEqual(bytes);
    await ts.drop();
  });
});
