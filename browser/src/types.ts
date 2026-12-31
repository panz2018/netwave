// netwave public API types — the single source of truth for the shared
// public contract. Compute verbs are single-async: every public verb
// returns a Promise. Platform-only surfaces live in their entry shells:
// the node entry exports the `_`-prefixed sync passthroughs (@internal,
// index.node.ts); the browser entry exports none (main thread has no
// wasm).

/** @internal Protocol detail: opaque handle to a resource inside the
 * resident worker's core table. Handles are allocated by
 * core's single counter and are invalidated by `drop`. Shells hold one;
 * users never pass a handle across the public API. */
export type Handle = number;

/** Worker request envelope (main thread -> resident worker). Generic
 * dispatch (api-contract spec): `{id, handle, method, args}` forwarded
 * verbatim to the single core entry `call`. A numeric handle addresses an
 * instance in the core table; a string handle names a core module namespace
 * (factories + free functions). Adding a method changes no protocol type. */
export interface WorkerRequest {
  id: number;
  handle: Handle | string;
  method: string;
  args: unknown[];
}

/** @internal Coverage-chain control message (not a business verb): asks the
 * worker to dump its instrumented instance's profraw and reply base64, or to
 * install a fetch stub in its own realm so a later `fromUrl` drives core's
 * fetch error arms (only the worker realm can be stubbed — `fetch` runs on
 * its global scope). The fixed-template invariant (no verb names in the worker
 * source) is untouched — this channel never reaches core's dispatch table. */
export type ControlRequest =
  | { control: "dumpCoverage" }
  | { control: "driveCoverage" }
  | { control: "stubFetch"; mode: FetchStubMode };

/** @internal Which fetch failure a `stubFetch` control message installs:
 * `nobody` resolves a response whose `body` is null (drives the no-body arm);
 * `readreject` resolves a body stream whose `read()` rejects (drives the
 * stream-read arm, wrapped as a fetch failure); `invalid` streams bytes that
 * are not valid Touchstone (drives the parse-error arm in `fromUrl`). */
export type FetchStubMode = "nobody" | "readreject" | "invalid";

/** Coverage-chain reply payload: the raw profraw bytes (structuredClone
 * carries them across the worker boundary; the base64 encoding is only for
 * the vitest browser-command transport, done test-side) plus the minicov
 * module signature used to name the profraw file. */
export interface CoverageDump {
  profraw: Uint8Array;
  signature: string;
}

/** @internal A planned parse: core's answer to a whole-bytes `fromBytes` when the
 * document can be cut at row boundaries. `scatter` is one self-contained request per
 * section (bytes, row starts, spec — buffers a worker of its own reads and nothing
 * else), `finish` assembles their answers in send order. The resident worker runs it and
 * replies with the finished handle: no shell sees the plan and no public verb names it. */
export interface ParsePlan {
  scatter: { handle: Handle | string; method: string; args: unknown[] }[];
  finish: { handle: Handle | string; method: string; args: unknown[] };
}

/** Worker reply envelope (worker -> main thread). `result` is whatever core's
 * dispatch returned for that verb: a typed array, a handle, an object like
 * `data()`'s `{values, shape}`, or the `frequencyUnits` list. `coverage`
 * answers a control dump (null when the instance is not instrumented). */
export interface WorkerResponse {
  id: number;
  result?: Float64Array | Uint8Array | number | string[] | Record<string, unknown>;
  error?: string;
  coverage?: CoverageDump | null;
  /** Acknowledges a `stubFetch` control message (the stub is now installed). */
  stubbed?: boolean;
  /** Acknowledges a `driveCoverage` control message (defensive arms driven). */
  drove?: boolean;
}
