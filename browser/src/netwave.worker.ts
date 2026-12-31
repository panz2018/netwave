// netwave/worker — the resident worker: the single wasm instance and the
// single data authority. wasm is inited
// HERE, never on the main thread. The handle table lives in core Rust
// (cfg=browser, type-erased): worker JS keeps ZERO state and every message
// is a mechanical forward of `{handle, method, args}` to the single core
// entry `call` (api-contract spec "worker generic dispatch and
// single-resident topology"). `handle` is a number (an instance in the core
// table) or a string (a core module namespace); `drop` removes the entry and
// runs the resource's Rust `Drop` — no wasm object ever floats up to JS.
// This template is verb-count-independent: adding a method — or a whole
// resource type — changes nothing here.

import { driveCoverage, dumpCoverage, installFetchStub } from "../test/coverage-dump.ts";
import type { ControlRequest, ParsePlan, WorkerRequest, WorkerResponse } from "./types.ts";

// The wasm glue + bytes live in dist/wasm by default. Under Node the rust
// coverage chain points them at an instrumented build via NETWAVE_WASM_DIR;
// unset (production + every browser path) keeps the default. The default
// specifiers MUST stay literal string constants: publish_shell.mjs rewrites
// the "../dist/" prefix to "./" for the published browser worker, and vite
// (browser mode) resolves them statically. The instrumented branch is a
// template literal (unresolvable at build time) so it carries @vite-ignore,
// and it only ever runs under the Node coverage chain — never in a browser.
const isNode = typeof process !== "undefined" && !!process.versions.node;

// Coverage-chain scaffolding, guarded by the compile-time flag so the
// published bundle (tsdown fills __NETWAVE_COVERAGE__=false) drops it via
// dce-only + tree-shaking. The probe reads NETWAVE_WASM_DIR and the live
// instance is exposed on globalThis so the coverage hook (registered in the
// same worker context via vitest setupFiles) can drain profraw out of linear
// memory after calling the dump entry points. Both are top-level side effects,
// so both MUST sit inside the guard — DCE only removes dead branches, not
// top-level assignments left outside it.
let covDir: string | undefined;
const wasmInstanceSlot: { current?: Record<string, unknown> } = {};
/* v8 ignore next 1 -- compile-time flag: test builds define it true, so the
   false-arm (the published-build path) is structurally unreachable under test */
if (__NETWAVE_COVERAGE__) {
  /* v8 ignore next 1 -- coverage-chain probe; unset in production and browser */
  covDir = isNode ? process.env.NETWAVE_WASM_DIR : undefined;
  (
    globalThis as unknown as { __netwaveWasmInstance?: typeof wasmInstanceSlot }
  ).__netwaveWasmInstance = wasmInstanceSlot;
}

// core `call` is typed `any` in the glue; pin it to the worker's result
// envelope field so postMessage stays type-checked (was implicit via the
// glue's any-typed named import before the dynamic-import refactor).
type WasmCall = (
  handle: number | string,
  method: string,
  args: unknown,
) => WorkerResponse["result"];

const initWasm = async (): Promise<WasmCall> => {
  /* v8 ignore start -- coverage-chain dispatch: the instrumented branch runs
     only under the rust coverage chain (instrumented build dir set); production
     and browser always take the default specifier. Guarded by the compile-time
     flag so the published bundle drops the instrumented import entirely. */
  const glue =
    __NETWAVE_COVERAGE__ && covDir
      ? await import(/* @vite-ignore */ `${covDir}/netwave_browser.js`)
      : await import("../dist/wasm/netwave_browser.js");
  /* v8 ignore stop */
  /* v8 ignore next 1 -- browser path: glue fetches relative to its own URL; exercised in real-browser tests */
  const bytes = isNode ? await readWasmBytes() : undefined;
  const instance = await glue.default({ module_or_path: bytes });
  wasmInstanceSlot.current = instance as unknown as Record<string, unknown>;
  return glue.call as WasmCall;
};

const readWasmBytes = async (): Promise<Uint8Array> => {
  const { readFile } = await import("node:fs/promises");
  /* v8 ignore start -- instrumented path; only the coverage chain sets covDir */
  if (__NETWAVE_COVERAGE__ && covDir) return readFile(`${covDir}/netwave_browser_bg.wasm`);
  /* v8 ignore stop */
  const { fileURLToPath } = await import("node:url");
  return readFile(fileURLToPath(new URL("../dist/wasm/netwave_browser_bg.wasm", import.meta.url)));
};

const ready = initWasm();

// The buffers a message MOVES instead of copying: every `ArrayBuffer` backing a view inside
// the value, deduplicated. Shape-based — no field and no verb named, so the template stays
// independent of what any verb returns. Core's output arms build fresh JS-side buffers that
// are never read after posting, so moving them is safe (a Memory-backed one throws).
const collectBuffers = (value: unknown, found: ArrayBuffer[]): void => {
  if (ArrayBuffer.isView(value)) found.push(value.buffer as ArrayBuffer);
  else if (Array.isArray(value)) for (const item of value) collectBuffers(item, found);
  else if (value && typeof value === "object")
    for (const item of Object.values(value)) collectBuffers(item, found);
};

const buffersOf = (value: unknown): ArrayBuffer[] => {
  const found: ArrayBuffer[] = [];
  collectBuffers(value, found);
  return [...new Set(found)];
};

// A reply that is not an answer but a plan: the template runs it instead of replying and
// never reads an item — core decides the sections and their verbs, so the fixed-template
// invariant (no verb names here) holds. Requests it posts into its own section workers
// carry a negative id, apart from the main thread's positive ones in a shared channel.
let sectionSeq = 0;

const isPlan = (result: unknown): result is ParsePlan =>
  !!result && typeof result === "object" && Array.isArray((result as ParsePlan).scatter);

/** Run one section in a worker of THIS very script — so each gets its own wasm instance
 * — and end that worker as soon as it answers, whatever the answer is. The resident
 * worker is the only one that outlives a request: a section worker that never started,
 * died mid-section or answered with an error is ended here, and its failure rejects. */
const runSection = (item: ParsePlan["scatter"][number]): Promise<unknown> =>
  new Promise((resolve, reject) => {
    const worker = new Worker(import.meta.url, { type: "module" });
    const id = --sectionSeq;
    const settle = <T>(done: (value: T) => void, value: T): void => {
      worker.terminate();
      done(value);
    };
    worker.addEventListener("message", ({ data }: MessageEvent<WorkerResponse>) => {
      if (data.id !== id) return;
      if (data.error) settle(reject, new Error(data.error));
      else settle(resolve, data.result);
    });
    // A worker whose script never loaded or whose realm died answers nothing.
    worker.addEventListener("error", (event: ErrorEvent) => {
      settle(reject, new Error(`section worker failed: ${event.message}`));
    });
    try {
      worker.postMessage({ ...item, id }, buffersOf(item.args));
    } catch (err) {
      // The section never arrived, so this worker has nothing to answer with.
      worker.terminate();
      reject(err);
    }
  });

// The DOM lib types `self` as `Window` (postMessage requires targetOrigin);
// this module only ever runs inside a Worker, so pin the scope type.
interface WorkerScope {
  onmessage: ((ev: MessageEvent<WorkerRequest>) => Promise<void>) | null;
  postMessage(message: WorkerResponse, transfer?: ArrayBuffer[]): void;
}
const workerScope = self as unknown as WorkerScope;

// The fixed template: await wasm ready, forward `{handle, method, args}`
// verbatim to core `call`, relay the result or the error. No tables, no
// maps, no counters — core's handle table is the single data authority.
// The one exception is the coverage-chain control channel: a
// `{control: "dumpCoverage"}` message asks THIS context to drain the
// instrumented instance's profraw (only the worker realm can read its
// memory). It never reaches core dispatch — it is not a business verb, so
// the fixed-template invariant (no verb names here) holds.
workerScope.onmessage = async ({ data }: MessageEvent<WorkerRequest | ControlRequest>) => {
  const call = await ready;
  /* v8 ignore next 1 -- compile-time flag: test builds define it true, so the
     false-arm (the published-build path) is structurally unreachable under test */
  if (__NETWAVE_COVERAGE__) {
    // Coverage-chain control channel, guarded by the compile-time flag so the
    // published bundle drops it. A `{control: "dumpCoverage"}` message asks
    // THIS context to drain the instrumented instance's profraw (only the
    // worker realm can read its memory). None of these reach core dispatch —
    // they are not business verbs, so the fixed-template invariant (no verb
    // names here) holds.
    if (data && "control" in data && data.control === "dumpCoverage") {
      // Raw bytes ride structuredClone back to the caller (the base64 encoding
      // is only needed for the vitest browser-command transport, done there).
      workerScope.postMessage({ id: 0, coverage: dumpCoverage(wasmInstanceSlot.current) });
      return;
    }
    if (data && "control" in data && data.control === "driveCoverage") {
      // Run the instrumented binary's defensive-arm driver in THIS realm before
      // a dump; no-op on a production instance. Never reaches core dispatch.
      driveCoverage(wasmInstanceSlot.current);
      workerScope.postMessage({ id: 0, drove: true });
      return;
    }
    if (data && "control" in data && data.control === "stubFetch") {
      // Install a fetch stub in THIS realm so a later `fromUrl` drives core's
      // fetch error arms (only the worker global is where wasm reads `fetch`).
      installFetchStub(data.mode);
      workerScope.postMessage({ id: 0, stubbed: true });
      return;
    }
  }
  const request = data as WorkerRequest;
  try {
    // `await` is structural: core `call` returns a plain value for every sync verb, and a JS Promise
    // for async ones (`fromUrl` — fetch runs inside the worker). Awaiting a non-Promise is a no-op,
    // so the template stays verb-count-independent.
    const result = await call(request.handle, request.method, request.args);
    if (isPlan(result)) {
      // One worker per section, then the assembly with answers in send order.
      let parts: unknown[];
      try {
        parts = await Promise.all(result.scatter.map((item) => runSection(item)));
      } catch (reason) {
        // A section that never answers ends the parse, and the plan core holds a
        // document for must not outlive it: asking for the assembly with no sections
        // attached is core's own refusal, which drops the plan; the caller still gets
        // the section's failure, not the refusal.
        try {
          await call(result.finish.handle, result.finish.method, result.finish.args);
        } catch {
          // The refusal is the point of asking.
        }
        throw reason;
      }
      const answer = await call(result.finish.handle, result.finish.method, [
        ...result.finish.args,
        ...parts,
      ]);
      workerScope.postMessage({ id: request.id, result: answer }, buffersOf(answer));
      return;
    }
    workerScope.postMessage({ id: request.id, result }, buffersOf(result));
  } catch (err) {
    workerScope.postMessage({ id: request.id, error: String(err) });
  }
};
