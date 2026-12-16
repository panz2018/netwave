// Coverage-chain dump helper, imported by the resident worker. Lives in its
// own module (outside the v8 coverage `include`): the dump arms only ever
// execute against an instrumented instance, which production v8 runs never
// load — keeping them out of the TS coverage denominator keeps that threshold
// honest.

/** The dump entry points the instrumented glue exports (absent on a
 * production instance). */
export interface CoverageInstance {
  __cov_dump: () => void;
  __cov_ptr: () => number;
  __cov_len: () => number;
  __cov_signature: () => bigint;
  __cov_drive?: () => void;
  memory: WebAssembly.Memory;
}

/** @internal Run the instrumented binary's defensive-arm driver once. It
 * exercises core's dropped guards and dispatch error arms directly (JS dispatch
 * cannot reach them), so their counters are live when `dumpCoverage` runs.
 * No-op on a production instance (no `__cov_drive`). */
export function driveCoverage(instance: Record<string, unknown> | undefined): void {
  if (!instance) return;
  const wasm = instance as unknown as CoverageInstance;
  if (typeof wasm.__cov_drive === "function") wasm.__cov_drive();
}

/** Drain the instrumented instance's coverage counters. Returns null when
 * the loaded instance is not instrumented (production build: no dump
 * exports, nothing to drain). The buffer view MUST be built after the dump
 * call: capture_coverage may grow (reallocate) linear memory and detach any
 * earlier view. */
export function dumpCoverage(
  instance: Record<string, unknown> | undefined,
): { profraw: Uint8Array; signature: string } | null {
  if (!instance || typeof instance.__cov_dump !== "function") return null;
  const wasm = instance as unknown as CoverageInstance;
  const signature = wasm.__cov_signature().toString();
  wasm.__cov_dump();
  // Re-read the buffer after dump: capture_coverage may have grown (reallocated)
  // linear memory, detaching any earlier typed-array view.
  const bytes = new Uint8Array(wasm.memory.buffer, wasm.__cov_ptr(), wasm.__cov_len());
  return { profraw: bytes.slice(), signature };
}

/** @internal Install a fetch stub on the worker's own global so a later
 * `fromUrl` drives core's fetch error arms. web_sys looks up `fetch` on the
 * global at call time (`arg0.fetch(...)` in the glue), so replacing it here is
 * observed by wasm. `reject` makes `Response.arrayBuffer()` reject (the
 * await error arm); `invalid` resolves bytes that are not valid Touchstone
 * (the parse-error arm — core's `from_bytes` rejects them). Coverage-chain
 * only: production never calls it. */
export function installFetchStub(mode: "textthrow" | "reject" | "invalid"): void {
  const scope = globalThis as unknown as { fetch: typeof fetch };
  // web_sys maps a synchronous throw from `arrayBuffer()` to Rust `Err` (the
  // `resp.array_buffer().map_err` arm); a rejected Promise maps to the await
  // error arm; invalid Touchstone bytes make core's `from_bytes` reject
  // (parse arm).
  const arrayBuffer = () => {
    if (mode === "textthrow") throw new Error("stub arrayBuffer throw");
    if (mode === "reject") return Promise.reject(new Error("stub arrayBuffer reject"));
    return Promise.resolve(new TextEncoder().encode("not a touchstone file").buffer as ArrayBuffer);
  };
  scope.fetch = (() =>
    Promise.resolve({ ok: true, status: 200, arrayBuffer })) as unknown as typeof fetch;
}
