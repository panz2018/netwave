// Coverage-chain dump helper, imported by the resident worker. Lives in its
// own module (outside the v8 coverage `include`): the dump arms only ever
// execute against an instrumented instance, which production v8 runs never
// load — keeping them out of the TS coverage denominator keeps that threshold
// honest.

import type { FetchStubMode } from "../src/types.ts";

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
 * observed by wasm. `nobody` resolves a response with no body; `readreject`
 * resolves a body stream whose `read()` rejects; `invalid` streams bytes that
 * are not valid Touchstone (core's parser rejects them). Coverage-chain
 * only: production never calls it. */
export function installFetchStub(mode: FetchStubMode): void {
  const scope = globalThis as unknown as { fetch: typeof fetch };
  const body = (chunks: Uint8Array[]): ReadableStream =>
    new ReadableStream({
      start(controller) {
        for (const chunk of chunks) controller.enqueue(chunk);
        controller.close();
      },
    });
  const response: { ok: boolean; status: number; body: ReadableStream | null } = {
    ok: true,
    status: 200,
    body:
      mode === "nobody"
        ? null
        : mode === "readreject"
          ? new ReadableStream({
              pull(controller) {
                controller.error(new Error("stub stream read reject"));
              },
            })
          : body([new TextEncoder().encode("not a touchstone file")]),
  };
  scope.fetch = (() => Promise.resolve(response)) as unknown as typeof fetch;
}
