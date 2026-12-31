/** `toWritable` — the browser-only streaming export.
 * Core owns every byte: the pump asks core for the header and then one row
 * chunk at a time (the same header/chunk/render steps the one-shot export
 * walks), so the bytes landing in a `WritableStream` are the bytes `toFile`
 * returns, chunk boundaries included. The pump loop and the progress callback
 * live in the TS glue only. Runs in both realms: Node's `WritableStream` and a
 * real browser's are the same API. */
import { beforeAll, describe, expect, it } from "vitest";
import { installResidentWorkerHarness } from "./harness.ts";

beforeAll(async () => {
  await installResidentWorkerHarness();
});

const bytesOf = (text: string): Uint8Array => new TextEncoder().encode(text);

/** One row of a 1-port S sweep in RI; enough rows to cross core's row chunk. */
function sweep(rows: number): string {
  const lines = ["# GHZ S RI R 50"];
  for (let i = 1; i <= rows; i++) lines.push(`${i}.0 0.5 -0.25`);
  return `${lines.join("\n")}\n`;
}

const TWO_PORT =
  "# GHZ S MA R 50\n" +
  "! a comment\n" +
  "1.0 0.5 -30 0.1 -10 0.2 -20 0.3 -40\n" +
  "2.0 0.6 -35 0.15 -15 0.25 -25 0.35 -45\n";

/** What a `WritableStream` saw: the bytes in arrival order and how it ended. */
interface Sink {
  stream: WritableStream<Uint8Array>;
  /** Concatenation of every chunk handed to `write`, in arrival order. */
  bytes(): Uint8Array;
  closed: boolean;
  aborted: unknown;
}

function collector(): Sink {
  const parts: Uint8Array[] = [];
  const sink = { closed: false, aborted: undefined } as Sink;
  sink.stream = new WritableStream<Uint8Array>({
    write(chunk) {
      parts.push(chunk);
    },
    close() {
      sink.closed = true;
    },
    abort(reason) {
      sink.aborted = reason;
    },
  });
  sink.bytes = () => {
    const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
    let at = 0;
    for (const p of parts) {
      out.set(p, at);
      at += p.length;
    }
    return out;
  };
  return sink;
}

const fileBytes = async (file: File): Promise<Uint8Array> =>
  new Uint8Array(await file.arrayBuffer());

describe("toWritable", () => {
  it("lands exactly the bytes toFile returns", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(TWO_PORT, 2);
    const sink = collector();
    await ts.toWritable(sink.stream, "S", "MA");
    expect(sink.bytes()).toEqual(await fileBytes(await ts.toFile(undefined, "S", "MA")));
    expect(sink.closed).toBe(true);
    expect(sink.aborted).toBeUndefined();
    await ts.drop();
  });

  it("lands exactly the bytes toFile returns across chunk boundaries", async () => {
    const m = await import("../../src/index.browser.ts");
    // 40k points is more than core's row chunk, so the pump runs more than one
    // `writer.write()` and byte-for-byte equality proves the chunk order.
    const ts = await m.Touchstone.fromBytes(bytesOf(sweep(40_000)).slice(), 1, "dut.s1p");
    const sink = collector();
    await ts.toWritable(sink.stream, "S", "RI");
    const expected = await fileBytes(await ts.toFile(undefined, "S", "RI"));
    expect(sink.bytes()).toEqual(expected);
    await ts.drop();
  }, 120_000);

  it("renders every requested domain, format and encoding", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(TWO_PORT, 2);
    for (const parameter of ["S", "Z", "Y", "G", "H"]) {
      for (const format of ["RI", "MA", "DB"]) {
        for (const encoding of [undefined, "UTF-8", "ISO-8859-1"]) {
          const sink = collector();
          await ts.toWritable(sink.stream, parameter, format, encoding);
          const expected = await fileBytes(await ts.toFile(undefined, parameter, format, encoding));
          expect(sink.bytes(), `${parameter}/${format}/${encoding}`).toEqual(expected);
        }
      }
    }
    await ts.drop();
  });

  it("reports progress once per chunk and ends at the total", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromBytes(bytesOf(sweep(40_000)).slice(), 1, "dut.s1p");
    const seen: [number, number][] = [];
    await ts.toWritable(collector().stream, "S", "RI", undefined, (done, total) =>
      seen.push([done, total]),
    );
    expect(seen.length).toBeGreaterThan(1);
    expect(seen.at(-1)?.[0]).toBe(seen.at(-1)?.[1]);
    expect(seen.map(([done]) => done)).toEqual(seen.map((_, i) => i + 1));
    await ts.drop();
  }, 120_000);

  it("writes nothing when core rejects the request", async () => {
    const m = await import("../../src/index.browser.ts");
    // G/H need two ports: core says so before a byte reaches the sink.
    const ts = await m.Touchstone.fromBytes(bytesOf(sweep(3)).slice(), 1, "dut.s1p");
    const sink = collector();
    await expect(ts.toWritable(sink.stream, "G", "RI")).rejects.toThrow(/only for 2-port/);
    expect(sink.bytes().length).toBe(0);
    await ts.drop();
  });

  it("aborts the stream and rethrows when a write fails", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromBytes(bytesOf(sweep(40_000)).slice(), 1, "dut.s1p");
    const seen = { writes: 0 };
    const stream = new WritableStream<Uint8Array>({
      write() {
        seen.writes += 1;
        if (seen.writes > 1) throw new Error("sink died");
      },
    });
    await expect(ts.toWritable(stream, "S", "RI")).rejects.toThrow(/sink died/);
    expect(seen.writes).toBe(2);
    await ts.drop();
  }, 120_000);
});
