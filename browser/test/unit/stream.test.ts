/** Streaming byte entry: `fromFile` moves a `ReadableStream` into the worker and
 * wasm consumes it in fixed windows, so peak memory is the parsed data plus one
 * window — never the document. Under test: a streamed parse equals the
 * whole-buffer `fromBytes` parse at every window size, and a stream that fails
 * mid-way reports the failure once. The heap bound is measured where the wasm
 * memory handle is reachable (the node harness shares the worker realm); every
 * other leg runs in both realms. */
import { beforeAll, describe, expect, it } from "vitest";
import type { Handle } from "../../src/types.ts";
import { type Harness, installResidentWorkerHarness } from "./harness.ts";

let harness: Harness;
beforeAll(async () => {
  harness = await installResidentWorkerHarness();
});

/** The glue clamps a caller's window into [1 KiB, 8 MiB]; tests use the floor. */
const WINDOW = 1024;

const bytesOf = (text: string): Uint8Array => new TextEncoder().encode(text);

/** A `File` over a real stream: only genuine streams survive structuredClone
 * into the worker, so no fake reader object can be passed. */
function fileOf(name: string, bytes: Uint8Array, chunk = 1 << 16): File {
  const stream = streamOf(chunksOf(bytes, chunk));
  return { name, stream: () => stream } as unknown as File;
}

function chunksOf(bytes: Uint8Array, size: number): Uint8Array[] {
  const out: Uint8Array[] = [];
  for (let i = 0; i < bytes.length; i += size) out.push(bytes.subarray(i, i + size));
  return out;
}

function streamOf(chunks: unknown[]): ReadableStream {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk);
      controller.close();
    },
  });
}

/** One raw worker request. `fromStream` is the internal streaming entry, not a
 * public verb, so tests drive the dispatcher directly. */
function drive<T>(
  handle: Handle | string,
  method: string,
  args: unknown[] = [],
  transfer: Transferable[] = [],
): Promise<T> {
  const id = Math.floor(Math.random() * 1e9);
  return new Promise<T>((resolve, reject) => {
    const stop = harness.onReply((res) => {
      if (res.id !== id) return;
      stop();
      if (res.error) reject(new Error(res.error));
      else resolve(res.result as T);
    });
    harness.singleton()?.postMessage({ id, handle, method, args }, { transfer });
  });
}

const streamHandle = (
  stream: ReadableStream,
  nports: number | null = 1,
  path: string | null = "dut.s1p",
  window: number | null = null,
  budget: number | null = null,
): Promise<Handle> =>
  drive<Handle>("touchstone", "fromStream", [stream, nports, path, null, window, budget], [stream]);

/** Everything a parse is: read back through instance verbs so a streamed
 * result is compared field by field against the whole-buffer one. */
const readBack = async (handle: Handle) => ({
  s: Array.from(await drive<Float64Array>(handle, "s", [])),
  f: Array.from(await drive<Float64Array>(handle, "f", [])),
  z0: Array.from(await drive<Float64Array>(handle, "z0", [])),
  comments: await drive<string>(handle, "comments", []),
  version: await drive<string>(handle, "version", []),
  parameter: await drive<string>(handle, "parameter", []),
  nports: await drive<number>(handle, "nports", []),
});

const S1P = "# GHZ S RI R 50\n1.0 1.0 0.1\n2.0 0.9 -0.2\n";
// Shapes pass 1 rewrites into its own buffer rather than slicing: two blocks on
// one row, and one block split across rows.
const TWO_ON_ROW = "# GHZ S RI R 50\n1.0 0.1 -0.2 2.0 0.3 -0.4\n";
const ACROSS_ROWS = "# GHZ S MA R 50\n1.0 0.5 -30 0.6\n-40 0.7\n";

describe("streaming byte entry", () => {
  it("fromFile moves a ReadableStream in (no whole-file buffer)", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromFile(fileOf("dut.s1p", bytesOf(S1P)));
    const post = harness.sent.at(-1);
    expect(post?.msg.method).toBe("fromStream");
    expect(post?.transfer).toHaveLength(1);
    expect(post?.transfer[0]).toBeInstanceOf(ReadableStream);
    expect(await ts.name()).toBe("dut");
    expect(Array.from(await ts.s)).toEqual([1.0, 0.1, 0.9, -0.2]);
    await ts.drop();
  });

  it("a streamed parse equals fromBytes at every window size", async () => {
    const m = await import("../../src/index.browser.ts");
    // Any shell call first: it creates the resident worker `drive` needs.
    const warm = await m.Touchstone.fromText(S1P, 1);
    await warm.drop();
    const docs: [string, string][] = [
      ["clean 1-port", S1P],
      ["two blocks one row", TWO_ON_ROW],
      ["one block across rows", ACROSS_ROWS],
      ["comments", `! one\n! two\n${S1P}`],
      ["wide rows (window crossed)", `${"# GHZ S RI R 50\n"}${"1.0 0.1 0.2".padEnd(2000)}\n`],
    ];
    for (const [what, doc] of docs) {
      const wholeHandle = await m.Touchstone.fromBytes(bytesOf(doc).slice(), 1, "dut.s1p");
      const whole = await readBack(wholeHandle.handle);
      for (const window of [WINDOW, 4096, 1 << 20, 0]) {
        const handle = await streamHandle(
          streamOf(chunksOf(bytesOf(doc), 64)),
          1,
          "dut.s1p",
          window,
        );
        expect(await readBack(handle), `${what} @ window ${window}`).toEqual(whole);
        await drive(handle, "drop", []);
      }
      await wholeHandle.drop();
    }
  });

  it("a stream that fails mid-way rejects with the reason", async () => {
    const m = await import("../../src/index.browser.ts");
    const warm = await m.Touchstone.fromText(S1P, 1);
    await warm.drop();
    const broken = new ReadableStream({
      start(controller) {
        controller.enqueue(bytesOf("# GHZ S RI R 50\n1.0 1.0"));
        controller.error(new Error("source died"));
      },
    });
    await expect(streamHandle(broken)).rejects.toThrow(/stream read failed/);
  });

  it("a chunk that is not bytes rejects", async () => {
    const m = await import("../../src/index.browser.ts");
    const warm = await m.Touchstone.fromText(S1P, 1);
    await warm.drop();
    await expect(streamHandle(streamOf(["not bytes"]))).rejects.toThrow(/Uint8Array/);
  });

  it("a non-stream argument rejects", async () => {
    const m = await import("../../src/index.browser.ts");
    const warm = await m.Touchstone.fromText(S1P, 1);
    await warm.drop();
    await expect(drive("touchstone", "fromStream", [42])).rejects.toThrow(/ReadableStream/);
  });

  /** One row of a 1-port S sweep stores three f64 in the s body. */
  const ROW_BYTES = 3 * 8;

  /** `rows` data rows under a 1-port header: the point count the guard reports. */
  function rowsDoc(rows: number): string {
    const lines = ["# GHZ S RI R 50"];
    for (let i = 1; i <= rows; i++) lines.push(`${i}.0 0.5 0.25`);
    return `${lines.join("\n")}\n`;
  }

  it("a patched small budget aborts the stream and names the exact point count", async () => {
    const m = await import("../../src/index.browser.ts");
    const warm = await m.Touchstone.fromText(S1P, 1);
    await warm.drop();
    // The wasm build's ceiling is 2.5 GiB — no test document comes near it, so
    // the budget is patched through the internal entry (no new public verb, no
    // second wasm build) and the REAL guard decides. A five-row ceiling crosses
    // at the sixth row; counting then runs to the end of the document.
    const rows = 40;
    const budget = 5 * ROW_BYTES;
    await expect(
      streamHandle(streamOf(chunksOf(bytesOf(rowsDoc(rows)), 64)), 1, "dut.s1p", WINDOW, budget),
    ).rejects.toThrow(`${rows} frequency points exceed the ${budget}-byte memory budget`);
  });

  it("an unpatched parse answers to the build's own ceiling", async () => {
    const m = await import("../../src/index.browser.ts");
    const warm = await m.Touchstone.fromText(S1P, 1);
    await warm.drop();
    // Same document, no patched ceiling: the guard sees the build constant
    // (2.5 GiB under wasm32) and the parse completes exactly like `fromBytes`.
    const doc = rowsDoc(40);
    const handle = await streamHandle(streamOf(chunksOf(bytesOf(doc), 64)), 1, "dut.s1p", WINDOW);
    const whole = await m.Touchstone.fromBytes(bytesOf(doc).slice(), 1, "dut.s1p");
    expect(await readBack(handle)).toEqual(await readBack(whole.handle));
    await drive(handle, "drop", []);
    await whole.drop();
  });

  it("the wasm heap stays below the document size", async () => {
    const memory = (
      globalThis as unknown as {
        __netwaveWasmInstance?: { current?: { memory?: WebAssembly.Memory } };
      }
    ).__netwaveWasmInstance?.current?.memory;
    // Browser line: the heap handle lives in the worker realm, unreachable here.
    if (!memory) return;
    const m = await import("../../src/index.browser.ts");
    const warm = await m.Touchstone.fromText(S1P, 1);
    await warm.drop();
    // 20k points padded to ~4.6 MB of text: the parsed s body is 0.32 MB, so a
    // parse that also held the raw document would cross the document bound.
    const points = 20_000;
    const rows = ["# GHZ S RI R 50"];
    for (let i = 1; i <= points; i++) rows.push(`${i}.0 0.5 0.25`.padEnd(230));
    const bytes = bytesOf(`${rows.join("\n")}\n`);
    const before = memory.buffer.byteLength;
    const handle = await streamHandle(streamOf(chunksOf(bytes, 1 << 16)));
    const delta = memory.buffer.byteLength - before;
    expect(delta).toBeGreaterThanOrEqual(points * 16);
    expect(delta).toBeLessThan(bytes.length);
    await drive(handle, "drop", []);
  }, 60_000);
});
