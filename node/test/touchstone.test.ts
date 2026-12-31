/** Touchstone node surface.
 *
 * Expected values are independent literals / closed-form.
 * Same-machine RI round-trips are bit-exact; MA/DB compare within the
 * manifest core_tol. */

import { existsSync, mkdtempSync } from "node:fs";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { describe, expect, it } from "vitest";
import { Frequency, Touchstone } from "../src/index.node.ts";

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

describe("touchstone node factories", () => {
  it("fromText parses data and metadata", async () => {
    const ts = await Touchstone.fromText(S1P, 1, "/tmp/dir/filter.s1p");
    expect(ts.nports).toBe(1);
    expect(ts.npoints).toBe(2);
    expect(ts.name).toBe("filter");
    expect(ts.version).toBe("1.0");
    expect(ts.parameter).toBe("S");
    expect(ts.comments).toBe("comment one");
    expect(Array.from(ts.f)).toEqual([1e9, 2e9]);
    expect(Array.from(ts.z0)).toEqual([50.0]);
    // s: interleaved flat [re, im, ...].
    expect(Array.from(ts.s)).toEqual([1.0, 0.1, 0.9, -0.2]);
  });

  it("fromText infers nports from the path grammar", async () => {
    const ts = await Touchstone.fromText(S1P, undefined, "/x/a.s1p");
    expect(ts.nports).toBe(1);
  });

  it("fromText without nports or path rejects", async () => {
    await expect(Touchstone.fromText(S1P)).rejects.toThrow(/nports/);
  });

  it("fromText without a # option line rejects", async () => {
    await expect(Touchstone.fromText("1.0 0.1 0.2\n", 1)).rejects.toThrow(/option line/);
  });

  it("partial option line uses spec defaults GHz S MA R 50", async () => {
    const ts = await Touchstone.fromText("#\n1.0 0.5 -30\n", 1);
    expect(Array.from(ts.z0)).toEqual([50]);
    const s = Array.from(ts.s);
    expect(s[0]).toBeCloseTo(0.5 * Math.cos((-30 * Math.PI) / 180), 12);
    expect(s[1]).toBeCloseTo(0.5 * Math.sin((-30 * Math.PI) / 180), 12);
  });

  it("syntax error quotes the offending token", async () => {
    await expect(Touchstone.fromText("# GHZ S RI R 50\n1.0 abc 0.1\n", 1)).rejects.toThrow(/abc/);
  });

  it("duplicate frequency rejects with the value", async () => {
    const dup = "# GHZ S RI R 50\n1.0 1.0 0.1\n1.0 0.5 0.0\n";
    await expect(Touchstone.fromText(dup, 1)).rejects.toThrow(/1/);
  });

  it("async verbs keep the event loop alive", async () => {
    // AsyncTask witness: while a large parse runs off the main thread, a
    // setInterval ticker must keep firing (event loop not frozen).
    const rows = Array.from({ length: 200_000 }, (_, i) => `${i + 1} 0.5 -0.25`).join("\n");
    const text = `# GHZ S RI R 50\n${rows}\n`;
    let ticks = 0;
    const ticker = setInterval(() => {
      ticks += 1;
    }, 5);
    try {
      const ts = await Touchstone.fromText(text, 1);
      expect(ts.npoints).toBe(200_000);
    } finally {
      clearInterval(ticker);
    }
    expect(ticks).toBeGreaterThan(0);
  });

  it("fromFile is async and parses", async () => {
    const dir = mkdtempSync(join(tmpdir(), "nw-"));
    const path = join(dir, "dut.s2p");
    await import("node:fs").then((fs) => fs.writeFileSync(path, Z2P));
    const ts = await Touchstone.fromFile(path);
    expect(ts.name).toBe("dut");
    expect(ts.nports).toBe(2);
    expect(ts.version).toBe("1.1");
    expect(Array.from(ts.z0)).toEqual([50.0, 45.0]);
  });

  it("fromFile guesses latin-1 when UTF-8 is invalid", async () => {
    const dir = mkdtempSync(join(tmpdir(), "nw-"));
    const path = join(dir, "dut.s1p");
    await import("node:fs").then((fs) => fs.writeFileSync(path, Buffer.from(LATIN1)));
    const ts = await Touchstone.fromFile(path);
    expect(ts.comments).toBe("\u00b5");
  });

  it("fromFile rejects a missing path", async () => {
    await expect(Touchstone.fromFile("/nonexistent/dir/absent.s1p")).rejects.toThrow(/absent\.s1p/);
  });

  it("fromFile rejects a file with invalid content", async () => {
    // The file reads fine but the body fails to parse; the from_text map_err
    // arm propagates the parse error.
    const dir = mkdtempSync(join(tmpdir(), "nw-"));
    const path = join(dir, "bad.s1p");
    await import("node:fs").then((fs) => fs.writeFileSync(path, "not a touchstone\n"));
    await expect(Touchstone.fromFile(path)).rejects.toThrow();
  });

  it("fromFile explicit encoding is an instruction; explicit nports overrides filename", async () => {
    const dir = mkdtempSync(join(tmpdir(), "nw-"));
    const latin = join(dir, "dut.s1p");
    await import("node:fs").then((fs) => fs.writeFileSync(latin, Buffer.from(LATIN1)));
    await expect(Touchstone.fromFile(latin, undefined, "UTF-8")).rejects.toThrow(/UTF-8/);
    const wrong = join(dir, "dut.s2p");
    await import("node:fs").then((fs) => fs.writeFileSync(wrong, Buffer.from(BODY_1P)));
    const ts = await Touchstone.fromFile(wrong, 1);
    expect(ts.nports).toBe(1);
    expect(ts.name).toBe("dut");
  });

  it("fromData derives version from z0 values", () => {
    const f = Frequency.fromF([1.0], "GHz");
    const ts = Touchstone.fromData(f, [10, 0, 20, 90, 30, -90, 40, 180], [50.0, 45.0], "Z");
    expect(ts.version).toBe("1.1");
    expect(ts.nports).toBe(2);
    // Z data converts to S at construction; parameter keeps the origin.
    expect(ts.parameter).toBe("Z");
  });

  it("fromData rejects a bad z0 shape", () => {
    const f = Frequency.fromF([1.0], "GHz");
    expect(() => Touchstone.fromData(f, [1.0, 0.0], [50.0, 45.0], "S")).toThrow(/z0/);
  });

  it("zero-port filename error propagates with the filename", async () => {
    // `.s0p` matches the grammar but 0 ports is illegal (not a mismatch).
    expect(() => Touchstone.nportsFromFilename("x.s0p")).toThrow(/x\.s0p/);
    await expect(Touchstone.fromText("# GHZ S RI R 50\n", undefined, "/d/x.s0p")).rejects.toThrow(
      /port count 0/,
    );
  });

  it("setZ0/setPortZ0 flip version both ways", async () => {
    const ts = await Touchstone.fromText("# GHZ S RI R 50\n1.0 1 2 3 4 5 6 7 8", 2);
    expect(ts.version).toBe("1.0");
    ts.setZ0([50.0, 25.0]);
    expect(ts.nports).toBe(2); // setZ0 never changes the port count
    expect(Array.from(ts.z0)).toEqual([50.0, 25.0]);
    expect(ts.version).toBe("1.1");
    ts.setZ0([50.0, 50.0]);
    expect(ts.version).toBe("1.0"); // all-equal folds back to the scalar form
    ts.setPortZ0(1, 25.0);
    expect(ts.version).toBe("1.1");
    expect(() => ts.setPortZ0(2, 25.0)).toThrow(/out of range/);
    expect(() => ts.setZ0([Number.NaN, 50.0])).toThrow(/finite/);
    expect(() => ts.setZ0([1.0, 2.0, 3.0])).toThrow(/z0 length/);
  });
});

describe("touchstone node data plane", () => {
  it("data (S, RI) is the flat interleaved body", async () => {
    const ts = await Touchstone.fromText(S1P, 1);
    const d = ts.data("S", "RI");
    expect(d.shape).toEqual([2, 1, 1, 2]);
    expect(d.values.length).toBe(4);
    expect(Array.from(d.values)).toEqual([1.0, 0.1, 0.9, -0.2]);
  });

  it("data missing args throw", async () => {
    // Both parameters are mandatory; no silent (S, RI) default.
    const ts = await Touchstone.fromText(S1P, 1);
    expect(() => (ts as unknown as { data(): unknown }).data()).toThrow();
    expect(() => (ts as unknown as { data(p: string): unknown }).data("S")).toThrow();
  });

  it("data MA returns real pairs (mag, deg)", async () => {
    const ts = await Touchstone.fromText(S1P, 1);
    const ma = ts.data("S", "MA");
    expect(ma.shape).toEqual([2, 1, 1, 2]);
    expect(ma.values[0]).toBeCloseTo(Math.hypot(1.0, 0.1), 12);
    expect(ma.values[1]).toBeCloseTo((Math.atan2(0.1, 1.0) * 180) / Math.PI, 12);
  });

  it("flat index formula idx = ((f*n + r)*n + c)*2", async () => {
    const ts = await Touchstone.fromText(Z2P, 2);
    const z = ts.data("Z", "RI");
    expect(z.shape).toEqual([1, 2, 2, 2]);
    // z11 = 10 + 0j at flat index 0; z12 = 0 + 20j at index 2. MA→rect
    // is transcendental, so compare within the manifest core_tol.
    const expected = [10, 0, 0, 20, 0, -30, -40, 0];
    expected.forEach((v, i) => {
      expect(z.values[i]).toBeCloseTo(v, 9);
    });
  });

  it("G/H require 2 ports", async () => {
    const ts = await Touchstone.fromText(S1P, 1);
    expect(() => ts.data("G", "RI")).toThrow(/2-port/);
  });

  it("g/h getters reject a 1-port device", async () => {
    // The g/h getters forward core's domain conversion; on a 1-port device
    // core returns Err and the map_err arm propagates it as a rejection.
    const ts = await Touchstone.fromText(S1P, 1);
    await expect(ts.g).rejects.toThrow(/2-port/);
    await expect(ts.h).rejects.toThrow(/2-port/);
  });

  it("toText/toBytes reject a 1-port device in G domain", async () => {
    // resolve_ts_kw accepts "G", but core's G conversion fails on 1 port; the
    // to_text / to_bytes map_err arms propagate the conversion error.
    const ts = await Touchstone.fromText(S1P, 1);
    await expect(ts.toText("G", "RI")).rejects.toThrow(/2-port/);
    await expect(ts.toBytes("G", "RI")).rejects.toThrow(/2-port/);
  });

  it("y getter recomputes the ingested Y matrix", async () => {
    // `.y` derives Y from stored S; a Y file round-trips to the ingested
    // matrix (independent truth = input literals). Flat interleaved re/im.
    const text = "# GHZ Y RI R 50\n1.0 -0.02 0 0.01 0 0.01 0 0.02 0";
    const ts = await Touchstone.fromText(text, 2);
    const y = await ts.y;
    expect(Array.from(y)).toHaveLength(8);
    const expected = [-0.02, 0, 0.01, 0, 0.01, 0, 0.02, 0];
    expected.forEach((v, i) => {
      expect(y[i]).toBeCloseTo(v, 9);
    });
  });

  it("g getter recomputes the ingested G matrix", async () => {
    // `.g` on a valid 2-port G file round-trips to the ingested matrix
    // (G = [[0.02,0.001],[0.002,0.01]]; legacy order g11,g21,g12,g22).
    const text = "# GHZ G RI R 50\n1.0 0.02 0 0.002 0 0.001 0 0.01 0";
    const ts = await Touchstone.fromText(text, 2);
    const g = await ts.g;
    const expected = [0.02, 0, 0.001, 0, 0.002, 0, 0.01, 0];
    expected.forEach((v, i) => {
      expect(g[i]).toBeCloseTo(v, 9);
    });
  });

  it("h getter recomputes the ingested H matrix", async () => {
    // `.h` on a valid 2-port H file round-trips to the ingested matrix
    // (H = [[0.5,0.1],[0.2,0.4]]; legacy order h11,h21,h12,h22).
    const text = "# GHZ H RI R 50\n1.0 0.5 0 0.2 0 0.1 0 0.4 0";
    const ts = await Touchstone.fromText(text, 2);
    const h = await ts.h;
    const expected = [0.5, 0, 0.1, 0, 0.2, 0, 0.4, 0];
    expected.forEach((v, i) => {
      expect(h[i]).toBeCloseTo(v, 9);
    });
  });

  it("empty-data touchstone exposes an empty s view", async () => {
    // A `#` option line with zero data rows parses to a valid object whose S
    // buffer is empty (0 is a multiple of any stride). `get_s` must return an
    // empty view via its len==0 guard rather than an external buffer over a
    // dangling pointer.
    const ts = await Touchstone.fromText("# GHZ S RI R 50\n", 1);
    expect(ts.nports).toBe(1);
    expect(ts.s.length).toBe(0);
  });
});

describe("touchstone node write", () => {
  it("toText RI round-trips bit-exact", async () => {
    const ts = await Touchstone.fromText(Z2P, 2);
    const text = await ts.toText("S", "RI");
    const back = await Touchstone.fromText(text, 2);
    expect(Array.from(back.s)).toEqual(Array.from(ts.s));
    expect(back.version).toBe(ts.version);
    expect(Array.from(back.z0)).toEqual(Array.from(ts.z0));
  });

  it("toFile corrects the extension", async () => {
    const ts = await Touchstone.fromText(S1P, 1, "/tmp/dir/filter.s1p");
    const dir = mkdtempSync(join(tmpdir(), "nw-"));
    await ts.toFile(join(dir, "filter.s9p"), "S", "RI");
    expect(existsSync(join(dir, "filter.s1p"))).toBe(true);
    expect(existsSync(join(dir, "filter.s9p"))).toBe(false);
  });

  it("toFile lands the same bytes as toBytes", async () => {
    const ts = await Touchstone.fromText(S1P, 1);
    const dir = mkdtempSync(join(tmpdir(), "nw-"));
    const out = join(dir, "out.s1p");
    await ts.toFile(out, "S", "RI");
    const landed = await import("node:fs").then((fs) => fs.readFileSync(out));
    expect(Array.from(landed)).toEqual(Array.from(await ts.toBytes("S", "RI")));
  });

  it("toFile honors the latin-1 encoding alias", async () => {
    const ts = await Touchstone.fromBytes(LATIN1, 1);
    const dir = mkdtempSync(join(tmpdir(), "nw-"));
    const out = join(dir, "out.s1p");
    await ts.toFile(out, "S", "RI", "ISO-8859-1");
    const landed = await import("node:fs").then((fs) => fs.readFileSync(out));
    expect(landed[2]).toBe(0xb5); // µ as single latin-1 byte
  });

  it("toFile rejects a char beyond U+00FF under latin-1", async () => {
    // U+4E2D (CJK) has no latin-1 byte; the encoder must reject, not truncate.
    const ts = await Touchstone.fromText(`! \u4e2d\n${S1P}`, 1);
    const dir = mkdtempSync(join(tmpdir(), "nw-"));
    await expect(ts.toFile(join(dir, "out.s1p"), "S", "RI", "ISO-8859-1")).rejects.toThrow();
  });

  it("toFile rejects an unwritable path", async () => {
    const ts = await Touchstone.fromText(S1P, 1);
    await expect(ts.toFile("/nonexistent/dir/out.s1p", "S", "RI")).rejects.toThrow();
  });
});

// Byte boundary (fromBytes / toBytes). ASCII body; the µ comment marker is
// injected at the byte level so tests control the exact encoding bytes.
const BODY_1P = new TextEncoder().encode("# GHZ S RI R 50\n1.0 1.0 0.1\n2.0 0.9 -0.2\n");
const LATIN1 = Uint8Array.from([0x21, 0x20, 0xb5, 0x0a, ...BODY_1P]); // µ = single byte B5
const UTF8 = new TextEncoder().encode("! µ\n");

describe("touchstone node bytes", () => {
  it("fromBytes guesses latin-1 when UTF-8 is invalid", async () => {
    const ts = await Touchstone.fromBytes(LATIN1, 1);
    expect(ts.comments).toBe("\u00b5");
    expect(Array.from(ts.s)).toEqual([1.0, 0.1, 0.9, -0.2]);
  });

  it("fromBytes default guess matches explicit latin-1", async () => {
    const guessed = await Touchstone.fromBytes(LATIN1, 1);
    const explicit = await Touchstone.fromBytes(LATIN1, 1, undefined, "ISO-8859-1");
    expect(Array.from(guessed.s)).toEqual(Array.from(explicit.s));
    expect(guessed.comments).toBe(explicit.comments);
  });

  it("fromBytes accepts a Buffer (Uint8Array subclass)", async () => {
    const ts = await Touchstone.fromBytes(Buffer.from(LATIN1), 1);
    expect(ts.comments).toBe("\u00b5");
  });

  it("fromBytes explicit UTF-8 on latin-1 rejects", async () => {
    await expect(Touchstone.fromBytes(LATIN1, 1, undefined, "UTF-8")).rejects.toThrow(/UTF-8/);
  });

  it("fromBytes rejects an encoding outside the whitelist", async () => {
    await expect(Touchstone.fromBytes(UTF8, 1, undefined, "UTF-16")).rejects.toThrow(/UTF-16/);
  });

  it("toBytes default UTF-8 and explicit latin-1", async () => {
    const ts = await Touchstone.fromBytes(LATIN1, 1);
    // Default write = UTF-8: µ becomes C2 B5.
    expect(Array.from(await ts.toBytes("S", "RI")).slice(0, 4)).toEqual([0x21, 0x20, 0xc2, 0xb5]);
    // Explicit latin-1: µ stays single byte B5.
    expect(Array.from(await ts.toBytes("S", "RI", "ISO-8859-1")).slice(0, 3)).toEqual([
      0x21, 0x20, 0xb5,
    ]);
  });

  it("toBytes rejects a char beyond latin-1", async () => {
    const body = new TextEncoder().encode("# GHZ S RI R 50\n1.0 1.0 0.1\n");
    const ts = await Touchstone.fromBytes(
      Uint8Array.from([...new TextEncoder().encode("! ℃\n"), ...body]),
      1,
    );
    await expect(ts.toBytes("S", "RI", "ISO-8859-1")).rejects.toThrow(/ISO-8859-1/);
  });

  it("bytes round-trip bit-exact at the same encoding", async () => {
    const ts = await Touchstone.fromBytes(LATIN1, 1, undefined, "ISO-8859-1");
    const written = await ts.toBytes("S", "RI", "ISO-8859-1");
    const back = await Touchstone.fromBytes(written, 1, undefined, "ISO-8859-1");
    expect(Array.from(back.s)).toEqual(Array.from(ts.s));
    expect(back.comments).toBe(ts.comments);
  });
});

describe("touchstone node fromUrl", () => {
  it("fetches and parses; HTTP errors propagate", async () => {
    const server = createServer((req, res) => {
      if (req.url?.startsWith("/data/")) {
        res.writeHead(200, { "content-type": "text/plain" });
        res.end(S1P);
      } else {
        res.writeHead(404);
        res.end();
      }
    });
    await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
    const port = (server.address() as { port: number }).port;
    try {
      const ts = await Touchstone.fromUrl(`http://127.0.0.1:${port}/data/filter.s1p`);
      expect(ts.name).toBe("filter");
      expect(ts.nports).toBe(1);
      expect(Array.from(ts.s)).toEqual([1.0, 0.1, 0.9, -0.2]);
      await expect(Touchstone.fromUrl(`http://127.0.0.1:${port}/missing.s1p`)).rejects.toThrow(
        /404/,
      );
    } finally {
      server.close();
    }
  });

  it("decoding follows from_bytes: guess ignores charset header, explicit encoding is an instruction", async () => {
    const server = createServer((_req, res) => {
      // latin-1 body while the charset header claims UTF-8.
      res.writeHead(200, { "content-type": "text/plain; charset=utf-8" });
      res.end(Buffer.from(LATIN1));
    });
    await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
    const port = (server.address() as { port: number }).port;
    try {
      const ts = await Touchstone.fromUrl(`http://127.0.0.1:${port}/latin/dut.s1p`);
      expect(ts.comments).toBe("\u00b5");
      const explicit = await Touchstone.fromUrl(
        `http://127.0.0.1:${port}/latin/dut.s1p`,
        undefined,
        "ISO-8859-1",
      );
      expect(explicit.comments).toBe("\u00b5");
      await expect(
        Touchstone.fromUrl(`http://127.0.0.1:${port}/latin/dut.s1p`, undefined, "UTF-8"),
      ).rejects.toThrow(/UTF-8/);
    } finally {
      server.close();
    }
  });
});

describe("touchstone node lifecycle", () => {
  it("drop is idempotent; post-drop access throws", async () => {
    const ts = await Touchstone.fromText(S1P, 1);
    expect(ts.nports).toBe(1);
    ts.drop();
    expect(() => ts.nports).toThrow(/dropped/);
    expect(() => ts.s).toThrow(/dropped/);
    await expect(ts.toText("S", "RI")).rejects.toThrow(/dropped/);
    ts.drop(); // idempotent
  });
});

describe("touchstone node name pipeline", () => {
  it("static helpers match core grammar", () => {
    expect(Touchstone.filenameFromPath("/a/b/c.s2p")).toBe("c.s2p");
    expect(Touchstone.nameFromFilename("2026.10.09")).toBe("2026.10.09");
    expect(Touchstone.nameFromFilename("dut.s4p")).toBe("dut");
    expect(Touchstone.nportsFromFilename("dut.s4p")).toBe(4);
    expect(() => Touchstone.nportsFromFilename("no-ext")).toThrow(/nports/);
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

describe("touchstone node dirty shapes", () => {
  it.each([
    ["crlf", S1P_CRLF],
    ["tab", S1P_TAB],
    ["unsorted", S1P_UNSORTED],
  ])("%s carries no data", async (_shape, dirty) => {
    // Line endings, separators and row order change neither values nor bytes.
    const clean = await Touchstone.fromText(S1P, 1, "/tmp/dir/filter.s1p");
    const ts = await Touchstone.fromText(dirty, 1, "/tmp/dir/filter.s1p");
    expect(Array.from(ts.f)).toEqual([1e9, 2e9]);
    expect(Array.from(ts.s)).toEqual(Array.from(clean.s));
    expect(Array.from(await ts.toBytes("S", "RI"))).toEqual(
      Array.from(await clean.toBytes("S", "RI")),
    );
  });

  it("keeps interleaved comment text in order and renders idempotently", async () => {
    // An extra comment changes the document, so the invariant is re-render stability.
    const ts = await Touchstone.fromText(S1P_COMMENTS, 1, "/tmp/dir/filter.s1p");
    expect(ts.comments.split("\n")).toEqual(["comment one", "between rows"]);
    const again = await Touchstone.fromText(await ts.toText("S", "RI"), 1, "/tmp/dir/filter.s1p");
    expect(Array.from(again.s)).toEqual(Array.from(ts.s));
    expect(Array.from(await again.toBytes("S", "RI"))).toEqual(
      Array.from(await ts.toBytes("S", "RI")),
    );
  });
});
