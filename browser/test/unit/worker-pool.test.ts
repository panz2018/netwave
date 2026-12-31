/** The parse pool as the resident worker runs it: row sections go out to workers of its
 * own, numeric answers come back in file order, and the assembly is the call a
 * single-threaded parse makes. The worker count and row threshold are the internal
 * `fromBytes` test arguments, so these legs drive a few hundred rows through the real
 * fan-out. Method names below are facts about the wire, read off the harness's channel: the
 * worker template itself never contains one. */
import { beforeAll, describe, expect, it } from "vitest";
import type { Harness } from "./harness.ts";
import { installResidentWorkerHarness } from "./harness.ts";

// The fan-out runs inside the resident worker's realm, so only the Node harness — one realm
// for every worker — can fake a section's answer; the browser proof is the shipped `Worker`.
const nodeRealm = typeof (globalThis as { window?: unknown }).window === "undefined";

let baseWorker: typeof Worker;
let harness: Harness;

beforeAll(async () => {
  harness = await installResidentWorkerHarness();
  baseWorker = globalThis.Worker;
  // Any shell call builds the resident worker the legs below then address.
  const shell = await import("../../src/index.browser.ts");
  expect(await shell.Touchstone.nportsFromFilename("dut.s1p")).toBe(1);
});

/** A 1-port RI file whose every row carries its own row number in both S values, so a
 * section that came back out of order, twice, or not at all shows as a wrong value. */
function s1p(rows: number): string {
  let text = "# GHZ S RI R 50\n";
  for (let i = 1; i <= rows; ++i) {
    text += `${i}.0 ${i} -${i}\n`;
  }
  return text;
}

const ROWS = 300;
const TEXT = s1p(ROWS);
/** Rows split over two lines: pass 1 rewrites them, so no cut is legal. */
const RAGGED = "# GHZ S RI R 50\n1.0 1\n-1\n2.0 2\n-2\n";
const BROKEN = s1p(100).replace("50.0 50 -50", "50.0 nope -50");
const bytesOf = (text: string) => new TextEncoder().encode(text);

/** One raw worker request, as the shell sends it: the internal entries the
 * tests drive have no public verb, so they go straight to the dispatcher. */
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

async function readHandle(handle: number) {
  return {
    npoints: await drive<number>(handle, "npoints", []),
    f: Array.from(await drive<Float64Array>(handle, "f", [])),
    s: Array.from(await drive<Float64Array>(handle, "s", [])),
    z0: Array.from(await drive<Float64Array>(handle, "z0", [])),
    comments: await drive<string | null>(handle, "comments", []),
    version: await drive<string>(handle, "version", []),
    parameter: await drive<string>(handle, "parameter", []),
  };
}

/** The pooled leg: the two trailing arguments are the worker count and row threshold. */
function pooledParse(
  text: string,
  workers = 4,
  minRows = 1,
  nports: number | null = 1,
  name = "dut.s1p",
) {
  return drive<number>("touchstone", "fromBytes", [
    bytesOf(text),
    nports,
    name,
    null,
    workers,
    minRows,
  ]);
}

/** Parsed inline: the same entry without a worker count to plan with. */
function inlineParse(text: string, nports = 1, name = "dut.s1p") {
  return drive<number>("touchstone", "fromBytes", [bytesOf(text), nports, name]);
}

/** The same document through the text entry: no bytes to move, never pooled. */
function textParse(text: string) {
  return drive<number>("touchstone", "fromText", [text, 1, "dut.s1p"]);
}

const fillRequests = () => harness.sent.filter((r) => r.msg.method === "parseFill").length;
const restoreWorkers = () => {
  globalThis.Worker = baseWorker;
};

/** Hands a section worker's answer straight to the template, as a dead worker would. */
function deliver(worker: Worker, reply: Record<string, unknown>) {
  const dispatch = (worker as Worker & { dispatchEvent?: (e: Event) => void }).dispatchEvent;
  if (typeof dispatch === "function") {
    dispatch.call(worker, new MessageEvent("message", { data: reply }));
  } else {
    (globalThis as unknown as { self: { postMessage(m: unknown): void } }).self.postMessage(reply);
  }
}

interface Seen extends Worker {
  /** Requests the template posted here, copied before the transfer moved its buffers. */
  seen: { id: number; handle: number | string; method: string; args: unknown[] }[];
  /** Set once the template ended it. */
  stopped?: boolean;
  /** Fires this worker's `"error"` listeners (the node harness's own hook). */
  emitError?(message: string): void;
}

/** Installs a Worker stub recording the section workers — the resident one is already
 * built when it goes in. `answer` may reply to a request instead of running it. */
function watchSectionWorkers(
  answer?: (request: Seen["seen"][number], worker: Seen) => boolean,
  /** `postThrows` refuses the request outright, as a rejected transfer list does. */
  options?: { postThrows?: boolean },
) {
  const created: Seen[] = [];
  let live = 0;
  class Stub extends baseWorker {
    seen: Seen["seen"] = [];
    constructor(url: string | URL, opts?: WorkerOptions) {
      super(url, opts);
      live += 1;
      created.push(this as Seen);
      const post = this.postMessage.bind(this);
      this.postMessage = ((msg: Seen["seen"][number], opts?: { transfer?: Transferable[] }) => {
        if (options?.postThrows) throw new Error("DataCloneError: section cannot move");
        this.seen.push(structuredClone(msg));
        if (!answer?.(msg, this as Seen)) post(msg, opts);
      }) as typeof this.postMessage;
    }
    terminate(): void {
      live -= 1;
      (this as Seen).stopped = true;
    }
  }
  globalThis.Worker = Stub as unknown as typeof Worker;
  return { created, live: () => live };
}

describe("resident worker parse pool", () => {
  it("the fan-out answers bit-for-bit what the single-thread path answers", async () => {
    const before = { fill: fillRequests() };
    const pooled = await pooledParse(TEXT);
    const inline = await inlineParse(TEXT);
    const single = await textParse(TEXT);

    const mine = await readHandle(pooled);
    expect(mine).toEqual(await readHandle(inline));
    expect(mine.s).toEqual((await readHandle(single)).s);
    expect(mine.npoints).toBe(ROWS);
    expect(mine.s.slice(0, 4)).toEqual([1, -1, 2, -2]);
    expect(mine.s.slice(-2)).toEqual([ROWS, -ROWS]);
    expect(mine.f.slice(0, 2)).toEqual([1e9, 2e9]);
    // Four sections. The wire is observable only under Node (a real browser's section
    // workers are the platform's own); the assembly's proof is the answer above.
    if (nodeRealm) expect(fillRequests() - before.fill).toBe(4);
  });

  it("a bad token in a section comes back as the same error the inline path gives", async () => {
    const before = fillRequests();
    await expect(pooledParse(BROKEN)).rejects.toThrow(/nope/);
    if (nodeRealm) expect(fillRequests()).toBeGreaterThan(before);
    await expect(inlineParse(BROKEN)).rejects.toThrow(/nope/);
  });

  it("runs a document the pool cannot cut in the same call, without a worker", async () => {
    const before = fillRequests();
    const pooled = await pooledParse(RAGGED);
    const single = await textParse(RAGGED);
    expect(await readHandle(pooled)).toEqual(await readHandle(single));
    // One worker is not a pool either.
    await expect(pooledParse(TEXT, 1)).resolves.toBeTruthy();
    if (nodeRealm) expect(fillRequests()).toBe(before);
  });

  it("keeps the guard ahead of the fan-out: what core will not plan is parsed inline", async () => {
    const before = fillRequests();
    // No port count anywhere to resolve: core hands back no plan and the same call
    // answers with the inline path's error — the pool never invents a geometry to cut on.
    // (The whole-bytes memory-budget guard is the same refusal in core, with no seam.)
    const unresolvable = "# GHZ S RI R 50\n1.0 0.1 -0.05\n";
    const pooled = await pooledParse(unresolvable, 4, 1, null, "dut").catch(
      (e: Error) => e.message,
    );
    const inline = await drive("touchstone", "fromBytes", [
      bytesOf(unresolvable),
      null,
      "dut",
    ]).catch((e: Error) => e.message);
    expect(typeof pooled).toBe("string");
    expect(pooled).toBe(inline);
    if (nodeRealm) expect(fillRequests()).toBe(before);
  });

  it("refuses a section request that does not carry what it needs", async () => {
    const spec = new Uint8Array([3, 0, 0, 0, 0, 0]);
    const rows = new Uint32Array([0]);
    await expect(drive("touchstone", "parseFill", [1, rows, spec])).rejects.toThrow(
      /argument 0 must be a Uint8Array/,
    );
    await expect(drive("touchstone", "parseFill", [bytesOf(TEXT), 7, spec])).rejects.toThrow(
      /argument 1 must be a Uint32Array/,
    );
    await expect(
      drive("touchstone", "parseFill", [bytesOf(TEXT), rows, new Uint8Array()]),
    ).rejects.toThrow(/argument 2 is not a spec/);
    await expect(drive("touchstone", "parseFinish", [9_999_999])).rejects.toThrow(/unknown parse/);
  });

  describe.skipIf(!nodeRealm)("a section worker that does not deliver", () => {
    it("ends every section worker it started, in file order", async () => {
      const watch = watchSectionWorkers();
      try {
        const handle = await pooledParse(TEXT);
        expect(watch.created).toHaveLength(4);
        expect(watch.live()).toBe(0);
        expect(watch.created.every((w) => w.stopped)).toBe(true);
        // The sections tile the body in file order: concatenated, their bytes are the
        // document from its first row on, nothing repeated or missing.
        const bodies = watch.created.map((w) => {
          expect(w.seen).toHaveLength(1);
          const [body, rowStarts, spec] = w.seen[0].args as [Uint8Array, Uint32Array, Uint8Array];
          expect(spec).toHaveLength(6);
          expect(rowStarts.length).toBeGreaterThan(0);
          return new TextDecoder().decode(body);
        });
        expect(bodies.join("")).toBe(TEXT.slice(TEXT.indexOf("1.0 ")));
        await expect(drive<number>(handle, "npoints", [])).resolves.toBe(ROWS);
      } finally {
        restoreWorkers();
      }
    });

    it("rejects the parse when a section answers with an error", async () => {
      let asked = 0;
      const watch = watchSectionWorkers((request, worker) => {
        if (asked++ > 0) return false;
        deliver(worker, { id: request.id, error: "section worker died" });
        return true;
      });
      try {
        await expect(pooledParse(TEXT)).rejects.toThrow(/section worker died/);
        await expect.poll(() => watch.live()).toBe(0);
      } finally {
        restoreWorkers();
      }
      // A failed section leaves nothing half-built: the next parse still works.
      const after = await pooledParse(TEXT);
      await expect(drive<number>(after, "npoints", [])).resolves.toBe(ROWS);
    });

    it("rejects the parse when a section worker's realm dies", async () => {
      let died = false;
      const watch = watchSectionWorkers((_request, worker) => {
        if (died) return false;
        died = true;
        worker.emitError?.("realm gone");
        return true;
      });
      try {
        // A dead worker answers nothing: the failure is the worker's, not a hung parse.
        await expect(pooledParse(TEXT)).rejects.toThrow(/section worker failed: realm gone/);
        await expect.poll(() => watch.live()).toBe(0);
        expect(watch.created.every((w) => w.stopped)).toBe(true);
      } finally {
        restoreWorkers();
      }
      const after = await pooledParse(TEXT);
      await expect(drive<number>(after, "npoints", [])).resolves.toBe(ROWS);
    });

    it("ends a section worker whose request cannot even be posted", async () => {
      const watch = watchSectionWorkers(undefined, { postThrows: true });
      try {
        await expect(pooledParse(TEXT)).rejects.toThrow(/DataCloneError/);
      } finally {
        restoreWorkers();
      }
      // A section that never arrived leaves no live realm holding its own wasm instance.
      expect(watch.created.length).toBe(4);
      expect(watch.live()).toBe(0);
      const after = await pooledParse(TEXT);
      await expect(drive<number>(after, "npoints", [])).resolves.toBe(ROWS);
    });

    it("refuses to assemble a document its sections do not cover", async () => {
      let short = false;
      watchSectionWorkers((request, worker) => {
        if (short) return false;
        short = true;
        deliver(worker, {
          id: request.id,
          result: { f: new Float64Array(0), s: new Float64Array(0) },
        });
        return true;
      });
      try {
        await expect(pooledParse(TEXT)).rejects.toThrow(/do not cover the document/);
      } finally {
        restoreWorkers();
      }
      // The refused plan is gone with its document: the next parse of it answers fully.
      const again = await pooledParse(TEXT);
      await expect(drive<number>(again, "npoints", [])).resolves.toBe(ROWS);
    });
  });
});
