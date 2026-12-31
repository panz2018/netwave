/** Browser Touchstone surface.
 *
 * Runs under Node (fake worker harness) AND a real browser unchanged.
 * Expected values are independent literals / closed-form;
 * MA→rect is transcendental so those legs compare within core_tol. */
import { beforeAll, describe, expect, it, vi } from "vitest";
import { installResidentWorkerHarness } from "./harness.ts";

beforeAll(async () => {
  await installResidentWorkerHarness();
});

const S1P = `! comment one
# GHZ S RI R 50
1.0 1.0 0.1
2.0 0.9 -0.2
`;

// 2-port Z, v1.1 per-port R, MA: z11=10∠0 z12=20∠90 z21=30∠-90 z22=40∠180.
// v1.x 2-port files use legacy order (z11, z21, z12, z22).
const Z2P = `# GHZ Z MA R 50 45
1.0 10 0 30 -90
20 90 40 180
`;

describe("browser touchstone factories", () => {
  it("fromText routes through the touchstone namespace", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(S1P, 1, "/tmp/dir/filter.s1p");
    expect(await ts.nports()).toBe(1);
    expect(await ts.npoints).toBe(2);
    expect(await ts.name()).toBe("filter");
    expect(await ts.version()).toBe("1.0");
    expect(await ts.parameter()).toBe("S");
    expect(await ts.comments()).toBe("comment one");
    expect(Array.from(await ts.f)).toEqual([1e9, 2e9]);
    expect(Array.from(await ts.z0)).toEqual([50.0]);
    expect(Array.from(await ts.s)).toEqual([1.0, 0.1, 0.9, -0.2]);
    await ts.drop();
    await expect(ts.npoints).rejects.toThrow(/dropped/);
  });

  it("fromText infers nports from the path grammar", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(S1P, undefined, "/x/a.s1p");
    expect(await ts.nports()).toBe(1);
    await ts.drop();
  });

  it("parse errors reject quoting the offending token", async () => {
    const m = await import("../../src/index.browser.ts");
    await expect(m.Touchstone.fromText("# GHZ S RI R 50\n1.0 abc 0.1\n", 1)).rejects.toThrow(/abc/);
  });

  it("zero-port filename error rejects with the filename", async () => {
    const m = await import("../../src/index.browser.ts");
    // `.s0p` matches the grammar but 0 ports is illegal (not a mismatch).
    await expect(m.Touchstone.nportsFromFilename("x.s0p")).rejects.toThrow(/x\.s0p/);
    await expect(m.Touchstone.fromText("# GHZ S RI R 50\n", undefined, "/d/x.s0p")).rejects.toThrow(
      /port count 0/,
    );
  });

  it("setZ0/setPortZ0 flip version both ways", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText("# GHZ S RI R 50\n1.0 1 2 3 4 5 6 7 8", 2);
    expect(await ts.version()).toBe("1.0");
    await ts.setZ0([50.0, 25.0]);
    expect(await ts.nports()).toBe(2); // setZ0 never changes the port count
    expect(Array.from(await ts.z0)).toEqual([50.0, 25.0]);
    expect(await ts.version()).toBe("1.1");
    await ts.setZ0([50.0, 50.0]);
    expect(await ts.version()).toBe("1.0"); // all-equal folds back to scalar
    await ts.setPortZ0(1, 25.0);
    expect(await ts.version()).toBe("1.1");
    await expect(ts.setPortZ0(2, 25.0)).rejects.toThrow(/out of range/);
    await expect(ts.setZ0([Number.NaN, 50.0])).rejects.toThrow(/finite/);
    await expect(ts.setZ0([1.0, 2.0, 3.0])).rejects.toThrow(/z0 length/);
    // A non-number value argument rejects (the arg-parse arm, not a silent 0).
    await expect(ts.setPortZ0(0, undefined as unknown as number)).rejects.toThrow(
      /must be a number/,
    );
    await ts.drop();
  });

  it("fromFile streams the file in (no whole-file buffer)", async () => {
    const m = await import("../../src/index.browser.ts");
    const bytes = new TextEncoder().encode(Z2P);
    const ts = await m.Touchstone.fromFile({
      name: "dut.s2p",
      stream: () =>
        new ReadableStream({
          start(controller) {
            controller.enqueue(bytes);
            controller.close();
          },
        }),
    } as unknown as File);
    expect(await ts.name()).toBe("dut");
    expect(await ts.nports()).toBe(2);
    expect(await ts.version()).toBe("1.1");
    expect(Array.from(await ts.z0)).toEqual([50.0, 45.0]);
    await ts.drop();
  });

  it("fromUrl resolves a Promise", async () => {
    const m = await import("../../src/index.browser.ts");
    // The harness worker forwards to core; a fetch to an unreachable host
    // must reject verbatim (no swallow, no retry).
    await expect(m.Touchstone.fromUrl("http://127.0.0.1:1/none.s1p")).rejects.toThrow();
  });

  it("fromFile explicit encoding is an instruction; explicit nports overrides filename", async () => {
    const m = await import("../../src/index.browser.ts");
    const fileOf = (name: string, bytes: Uint8Array) =>
      ({
        name,
        stream: () =>
          new ReadableStream({
            start(controller) {
              controller.enqueue(bytes);
              controller.close();
            },
          }),
      }) as unknown as File;
    await expect(
      m.Touchstone.fromFile(fileOf("dut.s1p", LATIN1.slice()), undefined, "UTF-8"),
    ).rejects.toThrow(/UTF-8/);
    const ts = await m.Touchstone.fromFile(fileOf("dut.s2p", BODY_1P.slice()), 1);
    expect(await ts.nports()).toBe(1);
    expect(await ts.name()).toBe("dut");
    await ts.drop();
  });

  // Node-only: the mock drives the success callback under the fake worker
  // scope. In a real browser the same path is covered by
  // browser/test/e2e/browser-fromurl.test.ts (a same-origin fixture), so skip here.
  it.skipIf(typeof (globalThis as { window?: unknown }).window !== "undefined")(
    "fromUrl resolves and parses a fetched body",
    async () => {
      const m = await import("../../src/index.browser.ts");
      // core's web_sys::fetch path resolves js_sys::global() (which prefers
      // `self`, the harness's fake worker scope), casts it to Window/
      // WorkerGlobalScope via `instanceof`, then calls `.fetch` on it. Install
      // scope constructors that accept the global and attach a fetch stub to
      // the worker scope — driving the success callback without a real server.
      function FakeScope(): void {}
      Object.defineProperty(FakeScope, Symbol.hasInstance, { value: () => true });
      const fetchMock = vi.fn().mockResolvedValue(new Response(S1P, { status: 200 }));
      const scope = globalThis.self as unknown as { fetch?: unknown };
      const hadFetch = "fetch" in scope;
      const prevFetch = scope.fetch;
      vi.stubGlobal("Window", FakeScope);
      vi.stubGlobal("WorkerGlobalScope", FakeScope);
      scope.fetch = fetchMock;
      try {
        const ts = await m.Touchstone.fromUrl("http://example.test/filter.s1p");
        expect(fetchMock).toHaveBeenCalledWith("http://example.test/filter.s1p");
        expect(await ts.name()).toBe("filter");
        expect(await ts.nports()).toBe(1);
        expect(Array.from(await ts.f)).toEqual([1e9, 2e9]);
        expect(Array.from(await ts.s)).toEqual([1.0, 0.1, 0.9, -0.2]);
        await ts.drop();
      } finally {
        vi.unstubAllGlobals();
        if (hadFetch) scope.fetch = prevFetch;
        else delete scope.fetch;
      }
    },
  );

  // Node-only: drives the fromUrl decode chain (guess ignores the charset
  // header, explicit encoding is an instruction) via a fetch stub whose
  // Response body is latin-1. Real-browser equivalent lives in
  // browser/test/e2e/browser-fromurl.test.ts.
  it.skipIf(typeof (globalThis as { window?: unknown }).window !== "undefined")(
    "fromUrl decoding follows from_bytes: guess ignores charset, explicit encoding is an instruction",
    async () => {
      const m = await import("../../src/index.browser.ts");
      function FakeScope(): void {}
      Object.defineProperty(FakeScope, Symbol.hasInstance, { value: () => true });
      const latinResponse = () =>
        new Response(LATIN1.slice(), {
          status: 200,
          headers: { "content-type": "text/plain; charset=utf-8" },
        });
      const scope = globalThis.self as unknown as { fetch?: unknown };
      const hadFetch = "fetch" in scope;
      const prevFetch = scope.fetch;
      vi.stubGlobal("Window", FakeScope);
      vi.stubGlobal("WorkerGlobalScope", FakeScope);
      scope.fetch = vi.fn().mockImplementation(() => Promise.resolve(latinResponse()));
      try {
        const guessed = await m.Touchstone.fromUrl("http://example.test/latin.s1p");
        expect(await guessed.comments()).toBe("\u00b5");
        await guessed.drop();
        const explicit = await m.Touchstone.fromUrl(
          "http://example.test/latin.s1p",
          undefined,
          "ISO-8859-1",
        );
        expect(await explicit.comments()).toBe("\u00b5");
        await explicit.drop();
        await expect(
          m.Touchstone.fromUrl("http://example.test/latin.s1p", undefined, "UTF-8"),
        ).rejects.toThrow(/UTF-8/);
      } finally {
        vi.unstubAllGlobals();
        if (hadFetch) scope.fetch = prevFetch;
        else delete scope.fetch;
      }
    },
  );
});

describe("browser touchstone data plane", () => {
  it("data (S, RI) is the flat interleaved body", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(S1P, 1);
    const d = await ts.data("S", "RI");
    expect(d.shape).toEqual([2, 1, 1, 2]);
    expect(d.values.length).toBe(4);
    expect(Array.from(d.values)).toEqual([1.0, 0.1, 0.9, -0.2]);
    await ts.drop();
  });

  it("data missing args reject", async () => {
    // Both parameters are mandatory; no silent (S, RI) default.
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(S1P, 1);
    await expect((ts as unknown as { data(): Promise<unknown> }).data()).rejects.toThrow();
    await expect(
      (ts as unknown as { data(p: string): Promise<unknown> }).data("S"),
    ).rejects.toThrow();
    await ts.drop();
  });

  it("data MA returns real pairs (mag, deg)", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(S1P, 1);
    const ma = await ts.data("S", "MA");
    expect(ma.shape).toEqual([2, 1, 1, 2]);
    expect(ma.values[0]).toBeCloseTo(Math.hypot(1.0, 0.1), 9);
    expect(ma.values[1]).toBeCloseTo((Math.atan2(0.1, 1.0) * 180) / Math.PI, 9);
    await ts.drop();
  });

  it("G on a 1-port network rejects", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(S1P, 1);
    await expect(ts.data("G", "RI")).rejects.toThrow(/2-port/);
    await ts.drop();
  });

  it("z/y/g/h shortcut getters return their domains", async () => {
    // The four computed shortcut getters forward to core's s_to_domain; a
    // 2-port object must resolve all of them (shortcut properties, not just
    // data()). Each domain is distinct, so the four results differ pairwise.
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(Z2P, 2);
    const zv = await ts.z;
    const yv = await ts.y;
    const gv = await ts.g;
    const hv = await ts.h;
    // 2×2 complex → 8 interleaved re/im for every domain.
    expect(zv.length).toBe(8);
    expect(yv.length).toBe(8);
    expect(gv.length).toBe(8);
    expect(hv.length).toBe(8);
    // z round-trips the parsed Z2P domain (row-major z11,z12,z21,z22);
    // MA→rect→S→Z is transcendental, so compare within tolerance.
    expect(zv[0]).toBeCloseTo(10, 9);
    expect(zv[1]).toBeCloseTo(0, 9);
    expect(Array.from(zv)).not.toEqual(Array.from(yv));
    expect(Array.from(gv)).not.toEqual(Array.from(hv));
    await ts.drop();
  });
});

describe("browser touchstone write", () => {
  it("toText renders text in core", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(Z2P, 2);
    const text = await ts.toText("S", "RI");
    const back = await m.Touchstone.fromText(text, 2);
    expect(Array.from(await back.s)).toEqual(Array.from(await ts.s));
    expect(await back.version()).toBe(await ts.version());
    await back.drop();
    await ts.drop();
  });

  it("toFile returns a File under the core-corrected filename", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(S1P, 1, "/tmp/dir/filter.s1p");
    // The shell wraps core's {filename, bytes} into a File — no DOM, no
    // automatic download; the filename decision is core's (write_path).
    const withPath = await ts.toFile("filter.s9p", "S", "RI");
    expect(withPath).toBeInstanceOf(File);
    expect(withPath.name).toBe("filter.s1p");
    // No path: core write_path falls back to name + correct extension.
    const noPath = await ts.toFile(undefined, "S", "RI");
    expect(noPath.name).toBe("filter.s1p");
    // The File carries the same bytes toBytes produces.
    const expected = await ts.toBytes("S", "RI");
    expect(new Uint8Array(await withPath.arrayBuffer())).toEqual(expected);
    await ts.drop();
  });

  it("toFile honors the latin-1 encoding alias", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromBytes(Uint8Array.from(LATIN1), 1);
    const file = await ts.toFile("out.s1p", "S", "RI", "ISO-8859-1");
    const bytes = new Uint8Array(await file.arrayBuffer());
    expect(Array.from(bytes.slice(0, 3))).toEqual([0x21, 0x20, 0xb5]); // µ = single byte B5
    await ts.drop();
  });
});

// Byte boundary (fromBytes / toBytes) through the resident worker. ASCII
// body; the µ comment marker is injected at the byte level so tests control
// the exact encoding bytes.
const BODY_1P = new TextEncoder().encode("# GHZ S RI R 50\n1.0 1.0 0.1\n2.0 0.9 -0.2\n");
const LATIN1 = Uint8Array.from([0x21, 0x20, 0xb5, 0x0a, ...BODY_1P]); // µ = single byte B5

describe("browser touchstone bytes", () => {
  it("fromBytes guesses latin-1 through the worker", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromBytes(Uint8Array.from(LATIN1), 1);
    expect(await ts.comments()).toBe("\u00b5");
    expect(Array.from(await ts.s)).toEqual([1.0, 0.1, 0.9, -0.2]);
    await ts.drop();
  });

  it("fromBytes infers nports from the path grammar", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromBytes(Uint8Array.from(LATIN1), undefined, "dut.s1p");
    expect(await ts.nports()).toBe(1);
    expect(await ts.name()).toBe("dut");
    await ts.drop();
  });

  it("fromBytes transfers the bytes (buffer detached afterwards)", async () => {
    const m = await import("../../src/index.browser.ts");
    const buf = Uint8Array.from(LATIN1).buffer as ArrayBuffer;
    const ts = await m.Touchstone.fromBytes(new Uint8Array(buf), 1);
    expect(buf.byteLength).toBe(0); // moved into the worker
    expect(await ts.comments()).toBe("\u00b5");
    await ts.drop();
  });

  it("fromBytes explicit UTF-8 on latin-1 rejects", async () => {
    const m = await import("../../src/index.browser.ts");
    await expect(
      m.Touchstone.fromBytes(Uint8Array.from(LATIN1), 1, undefined, "UTF-8"),
    ).rejects.toThrow(/UTF-8/);
  });

  it("toBytes returns a Uint8Array (default UTF-8, explicit latin-1)", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromBytes(Uint8Array.from(LATIN1), 1);
    const utf8 = await ts.toBytes("S", "RI");
    expect(utf8).toBeInstanceOf(Uint8Array);
    expect(Array.from(utf8.slice(0, 4))).toEqual([0x21, 0x20, 0xc2, 0xb5]);
    const latin = await ts.toBytes("S", "RI", "ISO-8859-1");
    expect(Array.from(latin.slice(0, 3))).toEqual([0x21, 0x20, 0xb5]);
    await ts.drop();
  });

  it("bytes round-trip bit-exact at the same encoding", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromBytes(Uint8Array.from(LATIN1), 1, undefined, "ISO-8859-1");
    const written = await ts.toBytes("S", "RI", "ISO-8859-1");
    const back = await m.Touchstone.fromBytes(written, 1, undefined, "ISO-8859-1");
    expect(Array.from(await back.s)).toEqual(Array.from(await ts.s));
    expect(await back.comments()).toBe(await ts.comments());
    await back.drop();
    await ts.drop();
  });
});

describe("browser touchstone name pipeline", () => {
  it("static helpers route through the namespace", async () => {
    const m = await import("../../src/index.browser.ts");
    expect(await m.Touchstone.filenameFromPath("/a/b/c.s2p")).toBe("c.s2p");
    expect(await m.Touchstone.nameFromFilename("2026.10.09")).toBe("2026.10.09");
    expect(await m.Touchstone.nameFromFilename("dut.s4p")).toBe("dut");
    expect(await m.Touchstone.nportsFromFilename("dut.s4p")).toBe(4);
    await expect(m.Touchstone.nportsFromFilename("no-ext")).rejects.toThrow(/nports/);
  });
});

describe("browser touchstone lifecycle", () => {
  it("drop frees the core resource; post-drop access rejects", async () => {
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(S1P, 1);
    await ts.drop();
    await expect(ts.nports()).rejects.toThrow(/handle/);
    // Idempotent: a second drop resolves.
    await ts.drop();
  });
});

// Dirty shapes are unit-test content: inline fixtures, not oracle/samples/.
const S1P_CRLF = S1P.replaceAll("\n", "\r\n");
const S1P_COMMENTS = `! comment one
# GHZ S RI R 50
1.0 1.0 0.1
! between rows
2.0 0.9 -0.2
`;
const S1P_TAB = "! comment one\n# GHZ S RI R 50\n1.0\t1.0\t0.1\n2.0\t0.9\t-0.2\n";
const S1P_UNSORTED = "! comment one\n# GHZ S RI R 50\n2.0 0.9 -0.2\n1.0 1.0 0.1\n";

describe("browser touchstone dirty shapes", () => {
  it.each([
    ["crlf", S1P_CRLF],
    ["tab", S1P_TAB],
    ["unsorted", S1P_UNSORTED],
  ])("%s carries no data", async (_shape, dirty) => {
    // Line endings, separators and row order change neither values nor bytes.
    const m = await import("../../src/index.browser.ts");
    const clean = await m.Touchstone.fromText(S1P, 1, "/tmp/dir/filter.s1p");
    const ts = await m.Touchstone.fromText(dirty, 1, "/tmp/dir/filter.s1p");
    expect(Array.from(await ts.f)).toEqual([1e9, 2e9]);
    expect(Array.from(await ts.s)).toEqual(Array.from(await clean.s));
    expect(Array.from(await ts.toBytes("S", "RI"))).toEqual(
      Array.from(await clean.toBytes("S", "RI")),
    );
  });

  it("keeps interleaved comment text in order and renders idempotently", async () => {
    // An extra comment changes the document, so the invariant is re-render stability.
    const m = await import("../../src/index.browser.ts");
    const ts = await m.Touchstone.fromText(S1P_COMMENTS, 1, "/tmp/dir/filter.s1p");
    expect((await ts.comments()).split("\n")).toEqual(["comment one", "between rows"]);
    const again = await m.Touchstone.fromText(await ts.toText("S", "RI"), 1, "/tmp/dir/filter.s1p");
    expect(Array.from(await again.s)).toEqual(Array.from(await ts.s));
    expect(Array.from(await again.toBytes("S", "RI"))).toEqual(
      Array.from(await ts.toBytes("S", "RI")),
    );
  });
});
