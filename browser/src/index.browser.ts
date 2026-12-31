// netwave browser conditional shell: a PURE TRANSPORT over the resident
// worker. The main thread never inits
// wasm and holds no data copy — wasm lives only inside the single resident
// worker (src/netwave.worker.ts) and the handle table lives in core Rust
// inside that worker. The shells here hold nothing but a numeric handle
// (@internal protocol detail); every method body is one postMessage of
// `{handle, method, args}` (generic dispatch, api-contract spec): a string
// handle names a core module namespace for factories, a numeric handle
// addresses an instance. No shell ever computes.
// Explicit named exports (no `export *`, preserves tree-shaking); NO
// `_`-prefixed sync compute exists here (sync compute has nowhere to run
// without main-thread wasm; node keeps `_`).
//
// Singleton: `getWorker()` registers the worker on `globalThis`, so
// multiple imports, multiple shells, or even duplicate library copies on
// one page structurally share ONE worker (never a second one).
// `FrequencyUnit`/`WavelengthUnit` are re-exported straight from the build-time
// generated values: they are plain JS numeric-constant objects, so importing
// them never instantiates wasm (only worker commands touch wasm).
// `frequencyUnits()`/`liveCount()` DO run wasm, so they go through the
// worker's `"frequency"` namespace like every other verb — the list is
// built in Rust, the shell never derives it.

import type {
  FrequencyUnit as FrequencyUnitType,
  WavelengthUnit as WavelengthUnitType,
} from "../dist/values.generated.mjs";
import { FrequencyUnit, SPEED_OF_LIGHT, WavelengthUnit } from "../dist/values.generated.mjs";
import type { Handle, WorkerRequest, WorkerResponse } from "./types.js";

export { FrequencyUnit, SPEED_OF_LIGHT, WavelengthUnit };

/** The shell's singleton worker, registered on globalThis. */
declare global {
  var __netwaveWorker: Worker | undefined;
}

// The worker specifier is a `.ts` path: legal under noEmit and resolvable by
// vite in browser tests; publish_shell.mjs rewrites it to
// "./netwave.worker.js" in the dist output. The `new URL(...)` MUST stay the
// direct argument of `new Worker(...)` with nothing between them — vite's
// worker plugin only rewrites that exact adjacency into its `?worker_file`
// form, and a comment or variable in between makes the worker load as a plain
// module (its dynamic glue import then hangs).
const getWorker = (): Worker =>
  (globalThis.__netwaveWorker ??= new Worker(new URL("./netwave.worker.ts", import.meta.url), {
    type: "module",
  }));

let seq = 0;
const pending = new Map<number, { resolve: (v: unknown) => void; reject: (e: Error) => void }>();

// One persistent message listener on the resident worker; replies are
// demultiplexed by request id (generic dispatch, api-contract spec).
getWorker().addEventListener("message", ({ data }: MessageEvent<WorkerResponse>) => {
  const slot = pending.get(data.id);
  if (!slot) return;
  pending.delete(data.id);
  if (data.error) slot.reject(new Error(data.error));
  else slot.resolve(data.result);
});

/** Send one generic request to the resident worker and await its reply.
 * `handle`: string = core module namespace (factories/free functions),
 * number = instance in the core table. `transfer` moves an `ArrayBuffer` (bytes)
 * or a `ReadableStream` (`fromFile`) into the worker: the caller's copy dies. */
const call = <T>(
  handle: Handle | string,
  method: string,
  args: unknown[],
  transfer?: Transferable[],
): Promise<T> => {
  const id = ++seq;
  return new Promise<T>((resolve, reject) => {
    pending.set(id, { resolve: resolve as (v: unknown) => void, reject });
    getWorker().postMessage({ id, handle, method, args } satisfies WorkerRequest, {
      transfer: transfer ?? [],
    });
  });
};

/** GC safety net: when a shell is collected without `drop()`, tell the
 * worker to free the core resource. The held value is the handle NUMBER,
 * never the shell (a shell-referencing held value would pin the shell
 * alive and defeat reclamation). */
const registry = new FinalizationRegistry<Handle>((handle) => {
  // Fire-and-forget: no caller awaits a GC-driven drop. The worker frees
  // (core `drop` → `remove` → Rust `Drop`).
  getWorker().postMessage({ id: 0, handle, method: "drop", args: [] } satisfies WorkerRequest);
});

/**
 * A frequency sweep shell. `fromF` is the data entry (core `from_f`
 * verbatim, mechanical camelCase); `drop` is the deterministic manual
 * reclamation shared with RAII. Post-drop access rejects.
 */
export class Frequency {
  /** @internal Protocol detail — not public API. */
  readonly handle: Handle;
  private dropped = false;

  /** Build a sweep inside the worker from hertz points + unit (the enum
   * member, passed by member — never coerced; validation stays in core). */
  static fromF(fHz: Float64Array, unit: FrequencyUnitType): Promise<Frequency> {
    return call<Handle>("frequency", "fromF", [fHz, unit]).then((handle) => new Frequency(handle));
  }

  /** Build a sweep inside the worker from wavelength points in `wlUnit`
   * through a medium of phase index `n` (required): `f = c / (n × λ)`. */
  static fromWavelength(
    wl: Float64Array,
    wlUnit: WavelengthUnitType,
    n: number,
  ): Promise<Frequency> {
    return call<Handle>("frequency", "fromWavelength", [wl, wlUnit, n]).then(
      (handle) => new Frequency(handle),
    );
  }

  /** @internal Wrap a core handle in a shell and arm the GC fallback. */
  private constructor(handle: Handle) {
    this.handle = handle;
    registry.register(this, handle, this);
  }

  /** The frequency axis in hertz — a COPY built inside the worker and
   * transferred back (the main thread never runs
   * wasm; the copy crosses the realm boundary). */
  get f(): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "f", []);
  }

  /** The axis in the current display unit (`f / multiplier`), derived in
   * core. */
  get fScaled(): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "fScaled", []);
  }

  /** Angular frequency ω = 2πf (rad/s), derived in core. */
  get w(): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "w", []);
  }

  /** The display unit (numeric enum member). Async getter: `await f.unit`. */
  get unit(): Promise<FrequencyUnitType> {
    return call<FrequencyUnitType>(this.handle, "unit", []);
  }

  /** Set the display unit (enum member | string). Fire-and-forget: the
   * resident worker is a single FIFO thread, so any later read observes the
   * new unit. A rejected setUnit (illegal string) is swallowed here — the
   * validation contract is observable on the awaited factory path
   * (`fromF`/`fromWavelength`), which is how the browser surfaces it (the
   * worker boundary makes a property setter inherently un-awaitable).
   * Pure transport. */
  set unit(value: FrequencyUnitType | string) {
    call<void>(this.handle, "setUnit", [value]).catch(() => {});
  }

  /** Wavelength λ = c / (n × f) in `wl_unit`; DC → Infinity. */
  wavelength(wlUnit: WavelengthUnitType, n: number): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "wavelength", [wlUnit, n]);
  }

  /** An independent copy (a new handle in the worker). `copy` is a
   * factory (it allocates a new handle), so it rides the namespace channel
   * with this shell's handle as the source argument. */
  copy(): Promise<Frequency> {
    return call<Handle>("frequency", "copy", [this.handle]).then((handle) => new Frequency(handle));
  }

  /** The cross-end uniform display string (async: worker roundtrip). */
  toString(): Promise<string> {
    return call<string>(this.handle, "toString", []);
  }

  /** Number of frequency points. Rejects after `drop`. */
  npoints(): Promise<number> {
    return call<number>(this.handle, "npoints", []);
  }

  /** Deterministic manual reclamation (the unified cross-end verb).
   * Idempotent; post-drop access rejects. */
  drop(): Promise<void> {
    if (this.dropped) return Promise.resolve();
    this.dropped = true;
    registry.unregister(this);
    return call<void>(this.handle, "drop", []);
  }
}

/**
 * List every frequency unit in canonical spelling, definition order. Runs
 * wasm, so it goes through the resident worker's `"frequency"` namespace
 * (the main thread never executes wasm;
 * the list is built in Rust, the shell never derives it).
 */
export const frequencyUnits = (): Promise<string[]> =>
  call<string[]>("frequency", "frequencyUnits", []);

/** Witness: how many `Frequency` resources are alive in the worker. Runs
 * wasm, so it goes through the resident worker's `"frequency"` namespace. */
export const liveCount = (): Promise<number> => call<number>("frequency", "liveCount", []);

/** The `{ values, shape }` payload of `Touchstone.data()` (flat addressing:
 * `idx = ((f*n + r)*n + c)*2`, +0=re/mag/db, +1=im/deg). JS has no complex
 * type, so `shape` is always `(nfreq, n, n, 2)` — the last axis is the
 * interleaved pair. */
export interface TouchstoneData {
  values: Float64Array;
  shape: number[];
}

/**
 * A parsed Touchstone shell. Construction IS parsing: the factories
 * (`fromText`/`fromBytes`/`fromFile`/`fromUrl`) host a fully validated
 * object in the worker's core table and return a shell over its numeric
 * handle. Data
 * lives in the worker; the shell holds only the handle.
 * `toFile`/`fromFile` are shell-only async platform glue (the browser
 * has no filesystem): `fromFile` transfers a byte stream in, `toFile`
 * receives `{filename, bytes}` back and wraps them into a `File`.
 */
export class Touchstone {
  /** @internal Protocol detail — not public API. */
  readonly handle: Handle;
  private dropped = false;

  /** Parse Touchstone text inside the worker. `nports` explicit, else
   * inferred from the `path` filename grammar; `path`'s stem becomes `name`. */
  static fromText(text: string, nports?: number, path?: string): Promise<Touchstone> {
    return call<Handle>("touchstone", "fromText", [text, nports ?? null, path ?? null]).then(
      (handle) => new Touchstone(handle),
    );
  }

  /** Parse raw bytes inside the worker. `encoding` whitelists `"UTF-8"` and `"ISO-8859-1"`
   * (case/hyphen-insensitive aliases `utf8`/`latin1`/`latin-1`/`iso88591`); omit it to
   * guess: strict UTF-8 (BOM stripped) first, falling back to ISO-8859-1. An explicit
   * `encoding` is an instruction — decode failures error, never silently switch encoding.
   * The bytes are MOVED via transfer (single ownership): afterwards the caller's buffer is
   * detached. A document big enough to split is parsed by section workers the resident
   * worker derives from this machine's own concurrency; either way, the same handle. */
  static fromBytes(
    bytes: Uint8Array,
    nports?: number,
    path?: string,
    encoding?: string,
  ): Promise<Touchstone> {
    return call<Handle>(
      "touchstone",
      "fromBytes",
      [bytes, nports ?? null, path ?? null, encoding ?? null, navigator.hardwareConcurrency],
      [bytes.buffer as ArrayBuffer],
    ).then((handle) => new Touchstone(handle));
  }

  /** Read a `File` by streaming it into the worker's incremental parser: bytes
   * cross as a `ReadableStream` opened off the `File` here and MOVED via
   * transfer, so that stream ends closed while the `File` stays usable; wasm
   * consumes it in fixed windows, keeping peak memory the parsed data plus one
   * window, not the file. The filename rides along for the name pipeline;
   * `nports`/`encoding` behave as in `fromBytes`. */
  static async fromFile(file: File, nports?: number, encoding?: string): Promise<Touchstone> {
    const stream = file.stream();
    const handle = await call<Handle>(
      "touchstone",
      "fromStream",
      [stream, nports ?? null, file.name, encoding ?? null],
      [stream],
    );
    return new Touchstone(handle);
  }

  /** Fetch over HTTP inside the worker and parse (Promise; the main thread
   * never runs wasm). CORS/network errors reject verbatim. Decoding follows
   * the `fromBytes` contract — the HTTP `charset` header never participates;
   * `nports`/`encoding` behave as in `fromBytes`. */
  static fromUrl(url: string, nports?: number, encoding?: string): Promise<Touchstone> {
    return call<Handle>("touchstone", "fromUrl", [url, nports ?? null, encoding ?? null]).then(
      (handle) => new Touchstone(handle),
    );
  }

  /** Pure-data factory (construction only through
   * `fromX` factories): hosts `(frequency, data, z0, parameter)` in the
   * worker's core table and returns a shell over its new handle. `data` is
   * a flat interleaved re/im `Float64Array` in domain `parameter`; `z0` a
   * scalar-or-per-port real; `parameter` (S/Z/Y/G/H) required — no silent
   * S default. The shell reads `frequency.handle` internally (the user
   * passes the object, never the handle). `data` is MOVED via transfer
   * (single ownership): afterwards the caller's buffer is
   * detached. */
  static fromData(
    frequency: Frequency,
    data: Float64Array,
    z0: Float64Array | number[],
    parameter: string,
  ): Promise<Touchstone> {
    return call<Handle>(
      "touchstone",
      "fromData",
      [frequency.handle, data, z0, parameter],
      [data.buffer as ArrayBuffer],
    ).then((handle) => new Touchstone(handle));
  }

  /** @internal Wrap a core handle in a shell and arm the GC fallback. */
  private constructor(handle: Handle) {
    this.handle = handle;
    registry.register(this, handle, this);
  }

  /** The stored S master data (flat interleaved re/im), transferred back. */
  get s(): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "s", []);
  }

  /** Z domain, computed fresh in core. */
  get z(): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "z", []);
  }

  /** Y domain, computed fresh in core. */
  get y(): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "y", []);
  }

  /** G domain (2-port only), computed fresh in core. */
  get g(): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "g", []);
  }

  /** H domain (2-port only), computed fresh in core. */
  get h(): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "h", []);
  }

  /** The frequency axis in hertz — a COPY built in the worker. */
  get f(): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "f", []);
  }

  /** Per-port reference impedance (the single authority). */
  get z0(): Promise<Float64Array> {
    return call<Float64Array>(this.handle, "z0", []);
  }

  /** Replace the reference impedance: len 1 (shared) or len `nports`;
   * all-equal folds to the shared form. Values must be finite. */
  setZ0(values: ArrayLike<number>): Promise<void> {
    return call<void>(this.handle, "setZ0", [Array.from(values)]);
  }

  /** Replace one port's reference impedance (0-based index). */
  setPortZ0(index: number, value: number): Promise<void> {
    return call<void>(this.handle, "setPortZ0", [index, value]);
  }

  /** Port count. */
  nports(): Promise<number> {
    return call<number>(this.handle, "nports", []);
  }

  /** Number of frequency points. Rejects after `drop` or on overflow. */
  get npoints(): Promise<number> {
    return call<number>(this.handle, "npoints", []);
  }

  /** File stem without extension. */
  name(): Promise<string> {
    return call<string>(this.handle, "name", []);
  }

  /** Merged `!` comment text. */
  comments(): Promise<string> {
    return call<string>(this.handle, "comments", []);
  }

  /** File format version, `"1.0"` / `"1.1"`. */
  version(): Promise<string> {
    return call<string>(this.handle, "version", []);
  }

  /** Original parameter domain (metadata), canonical uppercase. */
  parameter(): Promise<string> {
    return call<string>(this.handle, "parameter", []);
  }

  /** Unified accessor domain × format (both mandatory; use `s` for the
   * zero-copy default). */
  data(parameter: string, format: string): Promise<TouchstoneData> {
    return call<TouchstoneData>(this.handle, "data", [parameter, format]);
  }

  /** Render Touchstone text in `parameter`/`format` (rendered in core). */
  toText(parameter: string, format: string): Promise<string> {
    return call<string>(this.handle, "toText", [parameter, format]);
  }

  /** Render and encode to bytes in core (JS `TextEncoder` only speaks
   * UTF-8, so latin-1 lives in Rust). `encoding` whitelists `"UTF-8"` and
   * `"ISO-8859-1"` (same aliases as `fromBytes`); default UTF-8. Chars
   * beyond U+00FF reject under latin-1 instead of truncating. The bytes
   * come back as a fresh `Uint8Array` whose buffer is transferred (moved,
   * not copied). */
  toBytes(parameter: string, format: string, encoding?: string): Promise<Uint8Array> {
    return call<Uint8Array>(this.handle, "toBytes", [parameter, format, encoding ?? null]);
  }

  /** Render and encode in core, hand back a `File` (shell-only platform
   * glue). Core encodes the bytes (`to_bytes`, default UTF-8) and corrects
   * the filename (`write_path`); the shell wraps them into a `File` — download
   * / clipboard / save-as are the caller's decision. The bytes arrive
   * transferred (no clone); the `File` constructor copies internally, so the
   * shell adds no extra copy. */
  async toFile(
    path: string | undefined,
    parameter: string,
    format: string,
    encoding?: string,
  ): Promise<File> {
    const { filename, bytes } = await call<{ filename: string; bytes: Uint8Array }>(
      this.handle,
      "toFile",
      [parameter, format, path ?? null, encoding ?? null],
    );
    return new File([bytes.buffer as ArrayBuffer], filename);
  }

  /** Stream the rendered document into a `WritableStream`: the browser-only
   * export verb for callers with no filesystem and no room for the whole
   * document. Core owns every byte — the pump takes the header then one row
   * chunk per call, the same loop `toFile`'s one-shot export walks, and each
   * chunk's buffer arrives transferred, so peak memory is the data plus one
   * chunk. The pump loop and `onProgress` (one call per row chunk, as
   * `(chunksDone, chunksTotal)`) live here: worker protocol, no math.
   * `parameter`/`format`/`encoding` behave as in `toBytes`; every logic error
   * rejects before a byte reaches `writable`, which is then closed on success
   * and aborted with the failure otherwise. */
  async toWritable(
    writable: WritableStream<Uint8Array>,
    parameter: string,
    format: string,
    encoding?: string,
    onProgress?: (chunksDone: number, chunksTotal: number) => void,
  ): Promise<void> {
    const { handle, bytes, nchunks } = await call<{
      handle: number;
      bytes: Uint8Array;
      nchunks: number;
    }>(this.handle, "toChunks", [parameter, format, encoding ?? null]);
    const writer = writable.getWriter();
    try {
      await writer.write(bytes);
      let chunksDone = 0;
      for (;;) {
        const chunk = await call<Uint8Array | null>(handle, "next", []);
        if (chunk === null) break;
        await writer.write(chunk);
        chunksDone += 1;
        onProgress?.(chunksDone, nchunks);
      }
      await writer.close();
    } catch (err) {
      // Tell the sink why nothing more is coming, then rethrow the caller's own.
      await writer.abort(err);
      throw err;
    } finally {
      await call<void>(handle, "drop", []);
    }
  }

  /** Path/URL → filename with extension (worker `"touchstone"` namespace). */
  static filenameFromPath(path: string): Promise<string> {
    return call<string>("touchstone", "filenameFromPath", [path]);
  }

  /** Filename → stem (Touchstone grammar; no match → whole string). */
  static nameFromFilename(filename: string): Promise<string> {
    return call<string>("touchstone", "nameFromFilename", [filename]);
  }

  /** Filename → port count (grammar `\.[ghsyz]\d+p`); no match rejects. */
  static nportsFromFilename(filename: string): Promise<number> {
    return call<number>("touchstone", "nportsFromFilename", [filename]);
  }

  /** Deterministic manual reclamation (the unified cross-end verb).
   * Idempotent; post-drop access rejects. */
  drop(): Promise<void> {
    if (this.dropped) return Promise.resolve();
    this.dropped = true;
    registry.unregister(this);
    return call<void>(this.handle, "drop", []);
  }
}
