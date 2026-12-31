//! Browser dispatch glue for the `touchstone` namespace: instance + namespace
//! `match`es over core's [`Touchstone`], plus the browser byte sources — the
//! `ReadableStream` pump behind `fromFile`/`fromUrl` and the fetch backend for
//! `fromUrl`. Rust has no reflection — the arm list IS the method table.

use std::collections::BTreeMap;
use std::str::FromStr;
use std::sync::atomic::AtomicU32;
use std::sync::{Mutex, OnceLock};

use wasm_bindgen::prelude::*;

use netwave::touchstone::{
    POOL_MIN_ROWS, ParseSegment, ParseSpec, PendingParse, Touchstone, TouchstoneChunks,
    TouchstoneEncoding, TouchstoneError, TouchstoneStreamParser,
};

use crate::resources;

/// Wrap an owned f64 block as a `Float64Array` for the worker reply
/// (structured-cloned across the realm boundary).
fn f64_array(v: &[f64]) -> JsValue {
    js_sys::Float64Array::from(v).into()
}

/// Read a domain/format keyword from a JS string argument (core `FromStr`
/// quotes the offending token in the error).
fn js_ts_kw<T: FromStr>(v: &JsValue) -> Result<T, JsValue>
where
    T::Err: std::fmt::Display,
{
    v.as_string()
        .ok_or_else(|| resources::js("argument must be a string"))
        .and_then(|s| T::from_str(&s).map_err(|e| resources::js(e.to_string())))
}

/// Read an optional keyword argument (`undefined`/`null` → `None`; a string
/// goes through core `FromStr`, which quotes the offending token).
fn js_ts_kw_opt<T: FromStr>(v: Option<&JsValue>) -> Result<Option<T>, JsValue>
where
    T::Err: std::fmt::Display,
{
    match v {
        Some(v) if !v.is_undefined() && !v.is_null() => js_ts_kw(v).map(Some),
        _ => Ok(None),
    }
}

/// Read argument `i` as a `Uint8Array`, copied into an owned `Vec<u8>`: the
/// bytes a request carries are its own, and a section that travels to another
/// worker must outlive the buffer it was cut from.
fn arg_bytes(args: &[JsValue], i: usize) -> Result<Vec<u8>, JsValue> {
    args.get(i)
        .and_then(|v| v.dyn_ref::<js_sys::Uint8Array>())
        .map(js_sys::Uint8Array::to_vec)
        .ok_or_else(|| resources::js(format!("argument {i} must be a Uint8Array")))
}

/// Read argument `i` as the `Uint32Array` of row starts pass 1 found for one
/// section, relative to that section's first byte.
fn arg_rows(args: &[JsValue], i: usize) -> Result<Vec<u32>, JsValue> {
    args.get(i)
        .and_then(|v| v.dyn_ref::<js_sys::Uint32Array>())
        .map(js_sys::Uint32Array::to_vec)
        .ok_or_else(|| resources::js(format!("argument {i} must be a Uint32Array")))
}

/// Read argument `i` as the opaque parse spec core wrote for this plan. A
/// foreign or truncated spec is refused here, so no section is ever valued
/// under the wrong block size or number format.
fn arg_spec(args: &[JsValue], i: usize) -> Result<ParseSpec, JsValue> {
    let bytes = arg_bytes(args, i)?;
    ParseSpec::from_bytes(&bytes)
        .ok_or_else(|| resources::js(format!("argument {i} is not a spec")))
}

/// Resolve the worker's global scope to a pending `fetch(url)` request. wasm
/// lives only inside the resident worker, so the global is a
/// `WorkerGlobalScope` — never a main-thread `Window`. A scope without fetch
/// capability errors synchronously (before any await), so the coverage driver
/// reaches that arm by polling `fetch_bytes` with a non-scope global.
fn resolve_fetch_scope(global: &JsValue, url: &str) -> Result<js_sys::Promise, JsValue> {
    if let Some(w) = global.dyn_ref::<web_sys::WorkerGlobalScope>() {
        Ok(w.fetch_with_str(url))
    } else {
        Err(resources::js("no fetch-capable global scope"))
    }
}

/// Coverage-chain driver: reach the "no fetch-capable global scope" arm AND its
/// `map_err` closure in [`fetch_parse`]. The arm is synchronous (before any
/// await), so polling `fetch_parse` once with a non-scope global runs the body
/// up to the error and completes it — counting both the reject branch and the
/// closure that wraps it into a `Fetch` error. Compiled only under the
/// `coverage` feature; production builds exclude it.
#[cfg(feature = "coverage")]
pub fn drive_fetch_parse_reject_arm() {
    use std::future::Future;
    use std::pin::pin;
    use std::task::{Context, Waker};

    let fake_global = JsValue::from_str("not-a-scope");
    let mut future = pin!(fetch_parse(
        &fake_global,
        "http://example.invalid/x.s1p",
        None,
        None
    ));
    // The future errors synchronously (before its first await), so a single
    // poll returns `Ready` and the noop waker is never invoked.
    let mut cx = Context::from_waker(Waker::noop());
    let _ = future.as_mut().poll(&mut cx);
}

/// Bytes handed to the incremental parser per `feed`, and the clamp for a caller-supplied window.
/// The parser's own carry holds at most one line, so THIS number — not the source's chunk size —
/// bounds a streamed parse: Node and Chromium both hand a whole `File` as one chunk. The floor
/// keeps a caller from spinning the slice loop forever; the ceiling keeps the window off the
/// linear memory budget that guards the s body.
fn clamped_window(requested: Option<usize>) -> usize {
    requested
        .unwrap_or(STREAM_WINDOW_BYTES)
        .clamp(1 << 10, 8 << 20)
}

const STREAM_WINDOW_BYTES: usize = 1 << 18;

/// Read a `ReadableStream` of `Uint8Array` to its end, feeding the incremental parser in fixed
/// windows: each chunk is re-sliced with `subarray` (a view) and copied into one reusable buffer,
/// so peak memory is the s body plus one window however the source batches bytes. No restart, no
/// re-read — a stream that fails mid-way stays failed. Failures return as
/// reason text; the caller decides whether that is a `Fetch` error or a stream error.
async fn pump_stream(
    stream: &web_sys::ReadableStream,
    parser: &mut TouchstoneStreamParser,
    window_bytes: usize,
) -> Result<(), String> {
    // `getReader()` returns a default reader for a byte stream by spec, so the
    // cast has no reachable failure — `dyn_into` here would add a line no test
    // can drive (a fake reader cannot survive structuredClone into the worker).
    let reader = stream
        .get_reader()
        .unchecked_into::<web_sys::ReadableStreamDefaultReader>();
    let mut window = vec![0u8; clamped_window(Some(window_bytes))];
    loop {
        let next = wasm_bindgen_futures::JsFuture::from(reader.read())
            .await
            .map_err(|e| format!("{e:?}"))?;
        // `{done, value}` is an IDL record with no global constructor to cast
        // against, so its fields are read by name.
        let done = js_sys::Reflect::get(&next, &JsValue::from_str("done"))
            .ok()
            .and_then(|v| v.as_bool())
            .unwrap_or(false);
        if done {
            return Ok(());
        }
        let chunk = js_sys::Reflect::get(&next, &JsValue::from_str("value"))
            .ok()
            .and_then(|v| v.dyn_into::<js_sys::Uint8Array>().ok())
            .ok_or_else(|| "stream chunks must be Uint8Array".to_owned())?;
        let length = chunk.length() as usize;
        let mut offset = 0;
        while offset < length {
            let end = (offset + window.len()).min(length);
            let slice = chunk.subarray(offset as u32, end as u32);
            let size = slice.length() as usize;
            slice.copy_to(&mut window[..size]);
            parser.feed(&window[..size]);
            offset = end;
        }
    }
}

/// Browser HTTP backend for `fromUrl`: `fetch` on the given scope (Promise; the
/// main thread never runs wasm during I/O — fetch runs in the worker), then the
/// response BODY streamed into the incremental parser. Delivered as raw bytes —
/// decoding is core's `from_bytes` contract, so the `charset` header never
/// steers it. Non-OK status and a missing body surface verbatim.
///
/// The scope is a parameter, not `js_sys::global()`: production passes the real
/// worker global, the coverage driver passes a non-scope value so the "no
/// fetch-capable scope" arm is reachable.
async fn fetch_parse(
    global: &JsValue,
    url: &str,
    nports: Option<usize>,
    enc: Option<TouchstoneEncoding>,
) -> Result<Touchstone, TouchstoneError> {
    let pending = resolve_fetch_scope(global, url).map_err(|e| TouchstoneError::Fetch {
        url: url.to_owned(),
        reason: e.as_string().unwrap_or_default(),
    })?;
    let resp: web_sys::Response = wasm_bindgen_futures::JsFuture::from(pending)
        .await
        .map_err(|e| TouchstoneError::Fetch {
            url: url.to_owned(),
            reason: format!("{e:?}"),
        })?
        .into();
    let ok: bool = resp.ok();
    let status = resp.status();
    if !ok {
        return Err(TouchstoneError::Fetch {
            url: url.to_owned(),
            reason: status.to_string(),
        });
    }
    let body = resp.body().ok_or_else(|| TouchstoneError::Fetch {
        url: url.to_owned(),
        reason: "response has no body".to_owned(),
    })?;
    let path = Touchstone::url_filename(url);
    let mut parser = TouchstoneStreamParser::for_stream(nports, path.as_deref(), enc, None);
    pump_stream(&body, &mut parser, STREAM_WINDOW_BYTES)
        .await
        .map_err(|reason| TouchstoneError::Fetch {
            url: url.to_owned(),
            reason,
        })?;
    parser.finish()
}

/// Instance dispatch: the numeric-handle half of the shell's `Touchstone`.
/// `drop` never reaches here — the dispatcher intercepts it (removing the
/// table entry is the table's own operation).
impl resources::Resource for Touchstone {
    fn as_any(&self) -> &dyn std::any::Any {
        self
    }

    fn call(&mut self, method: &str, args: &[JsValue]) -> Result<JsValue, JsValue> {
        use resources::{js, js_object, unknown_method};
        let n = self.nports() as usize;
        match method {
            "s" => Ok(f64_array(self.s())),
            "z" => Ok(f64_array(&self.z())),
            "y" => Ok(f64_array(&self.y())),
            "g" => self
                .g()
                .map(|v| f64_array(&v))
                .map_err(|e| js(e.to_string())),
            "h" => self
                .h()
                .map(|v| f64_array(&v))
                .map_err(|e| js(e.to_string())),
            "f" => Ok(f64_array(&self.f())),
            "z0" => Ok(f64_array(&self.z0())),
            // Mutation verbs: the table holds owned values, so `&mut self`
            // is the only owner and later reads see the new z0.
            "setZ0" => {
                let values = resources::arg_f64_vec(args, 0)?;
                self.set_z0(&values)
                    .map(|()| JsValue::UNDEFINED)
                    .map_err(|e| js(e.to_string()))
            }
            "setPortZ0" => {
                let index = resources::arg_u32(args, 0)? as usize;
                let value = args
                    .get(1)
                    .and_then(|v| v.as_f64())
                    .ok_or_else(|| js("argument 1 must be a number"))?;
                self.set_port_z0(index, value)
                    .map(|()| JsValue::UNDEFINED)
                    .map_err(|e| js(e.to_string()))
            }
            "nports" => Ok(JsValue::from_f64(self.nports() as f64)),
            "npoints" => Ok(JsValue::from_f64(f64::from(
                self.npoints().map_err(|e| js(e.to_string()))?,
            ))),
            "name" => Ok(JsValue::from_str(self.name())),
            "comments" => Ok(JsValue::from_str(self.comments())),
            "version" => Ok(JsValue::from_str(self.version())),
            "parameter" => Ok(JsValue::from_str(self.parameter().as_ref())),
            "data" => {
                let p = js_ts_kw(args.first().ok_or_else(|| js("parameter required"))?)?;
                let f = js_ts_kw(args.get(1).ok_or_else(|| js("format required"))?)?;
                let nf = self.npoints().map_err(|e| js(e.to_string()))?;
                let cow = self.data(p, f).map_err(|e| js(e.to_string()))?;
                // JS has no complex type: every format crosses as flat
                // interleaved pairs, so the shape always ends in 2.
                let shape = js_sys::Array::of4(
                    &JsValue::from_f64(nf as f64),
                    &JsValue::from_f64(n as f64),
                    &JsValue::from_f64(n as f64),
                    &JsValue::from_f64(2.0),
                );
                Ok(js_object(&[
                    ("values", f64_array(&cow)),
                    ("shape", shape.into()),
                ]))
            }
            "toText" => {
                let p = js_ts_kw(args.first().ok_or_else(|| js("parameter required"))?)?;
                let f = js_ts_kw(args.get(1).ok_or_else(|| js("format required"))?)?;
                self.to_text(p, f)
                    .map(|t| JsValue::from_str(&t))
                    .map_err(|e| js(e.to_string()))
            }
            // Byte-boundary output: encode in core (JS TextEncoder only
            // speaks UTF-8) and hand the bytes back as a Uint8Array (the
            // worker transfers the fresh buffer — moved, not cloned).
            "toBytes" => {
                let p = js_ts_kw(args.first().ok_or_else(|| js("parameter required"))?)?;
                let f = js_ts_kw(args.get(1).ok_or_else(|| js("format required"))?)?;
                let enc = js_ts_kw_opt::<TouchstoneEncoding>(args.get(2))?;
                let bytes = self.to_bytes(p, f, enc).map_err(|e| js(e.to_string()))?;
                Ok(js_sys::Uint8Array::from(bytes.as_slice()).into())
            }
            // The browser has no filesystem: encode in core and hand
            // `{filename, bytes}` back; the shell wraps them into a `File`.
            "toFile" => {
                let p = js_ts_kw(args.first().ok_or_else(|| js("parameter required"))?)?;
                let f = js_ts_kw(args.get(1).ok_or_else(|| js("format required"))?)?;
                let path = resources::arg_opt_str(args, 2);
                let enc = js_ts_kw_opt::<TouchstoneEncoding>(args.get(3))?;
                let bytes = self.to_bytes(p, f, enc).map_err(|e| js(e.to_string()))?;
                let filename = self.write_path(path.as_deref(), p);
                Ok(js_object(&[
                    ("filename", JsValue::from_str(&filename)),
                    ("bytes", js_sys::Uint8Array::from(bytes.as_slice()).into()),
                ]))
            }
            // Incremental export — the browser-only `toWritable` pump's source,
            // named after the core method it answers. The header comes back with
            // a cursor over the row chunks, hosted as a handle of its own (the
            // shell drives it one `next` per chunk and `drop`s it when the sink is
            // done). `bytes` is the field name the worker's shape-based transfer
            // list recognises, so the header moves instead of copying. Every logic
            // error surfaces here, before the shell touches the caller's stream.
            "toChunks" => {
                let p = js_ts_kw(args.first().ok_or_else(|| js("parameter required"))?)?;
                let f = js_ts_kw(args.get(1).ok_or_else(|| js("format required"))?)?;
                let enc = js_ts_kw_opt::<TouchstoneEncoding>(args.get(2))?;
                let (header, chunks) = self.to_chunks(p, f, enc).map_err(|e| js(e.to_string()))?;
                let nchunks = chunks.nchunks() as f64;
                let cursor = resources::insert(Box::new(chunks));
                Ok(js_object(&[
                    ("handle", JsValue::from_f64(f64::from(cursor))),
                    ("bytes", js_sys::Uint8Array::from(header.as_slice()).into()),
                    ("nchunks", JsValue::from_f64(nchunks)),
                ]))
            }
            _ => Err(unknown_method("touchstone", method)),
        }
    }
}

/// Hosted incremental export: the core chunk cursor as a resource of its own,
/// so the shell's pump holds it between calls and `drop` reclaims it like any
/// other handle. It owns what it renders, so it needs no source handle.
impl resources::Resource for TouchstoneChunks {
    fn as_any(&self) -> &dyn std::any::Any {
        self
    }

    fn call(&mut self, method: &str, _args: &[JsValue]) -> Result<JsValue, JsValue> {
        match method {
            // One rendered chunk per call (the worker transfers its fresh buffer
            // back); `null` says the body is complete. Infallible: logic errors
            // all surfaced in `toChunks`, before the sink saw a byte.
            "next" => self.next_chunk().map_or(Ok(JsValue::NULL), |bytes| {
                Ok(js_sys::Uint8Array::from(bytes.as_slice()).into())
            }),
            _ => Err(resources::unknown_method("export", method)),
        }
    }
}

/// A planned parse waiting for its sections: what pass 1 decided before pass 2, the
/// document it was cut from (comments and bad tokens are read out of it by offset), where
/// each section begins, and the rows and block size the finished parse must have. No
/// handle reaches JS; `parseFinish` takes the entry out first, so an error frees it.
struct Planned {
    pending: PendingParse,
    document: Vec<u8>,
    /// First byte of each section, in the order the plan sends them: a bad
    /// token's offset is relative to its own section, this makes it absolute.
    sections: Vec<usize>,
    /// Rows the sections must add up to, however many of them bring them.
    rows: usize,
    /// Values per row, so the sections' bodies are checked against their rows.
    block: usize,
}

/// The block size a spec carries, read out of the 6-byte form a section worker is
/// given: core keeps the field private, and a finish checks bodies against it.
fn spec_block(spec: &ParseSpec) -> usize {
    let [lo, mid, hi, top, ..] = spec.to_bytes();
    u32::from_le_bytes([lo, mid, hi, top]) as usize
}

/// Plans in flight, keyed by an id only this module issues. Separate from the instance
/// table: a plan has no verbs of its own and lives until its finish, whatever that does.
static PLANS: OnceLock<Mutex<BTreeMap<u32, Planned>>> = OnceLock::new();

/// Ids for [`PLANS`], never reused: a finish can only consume the plan it was given.
static PLAN_ID: AtomicU32 = AtomicU32::new(1);

fn plans() -> &'static Mutex<BTreeMap<u32, Planned>> {
    PLANS.get_or_init(|| Mutex::new(BTreeMap::new()))
}

/// The plan the resident worker fans out: one self-contained request per section — bytes,
/// row starts and spec, each a buffer of its own so moving one cannot detach another's —
/// plus the `finish` collecting answers in send order. Core decides cut, sections, verbs.
fn plan_reply(
    pending: PendingParse,
    document: Vec<u8>,
    spec: ParseSpec,
    segments: &[ParseSegment],
) -> JsValue {
    use resources::js_object;
    let id = PLAN_ID.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    let rows = segments.iter().map(|s| s.rows.len()).sum();
    let scatter = js_sys::Array::new();
    for segment in segments {
        let args = js_sys::Array::of3(
            &js_sys::Uint8Array::from(&document[segment.start..segment.end]),
            &js_sys::Uint32Array::from(segment.rows.as_slice()),
            &js_sys::Uint8Array::from(spec.to_bytes().as_slice()),
        );
        scatter.push(&js_object(&[
            ("handle", JsValue::from_str("touchstone")),
            ("method", JsValue::from_str("parseFill")),
            ("args", args.into()),
        ]));
    }
    let finish = js_object(&[
        ("handle", JsValue::from_str("touchstone")),
        ("method", JsValue::from_str("parseFinish")),
        (
            "args",
            js_sys::Array::of1(&JsValue::from_f64(f64::from(id))).into(),
        ),
    ]);
    plans().lock().unwrap().insert(
        id,
        Planned {
            pending,
            document,
            sections: segments.iter().map(|s| s.start).collect(),
            rows,
            block: spec_block(&spec),
        },
    );
    js_object(&[("scatter", scatter.into()), ("finish", finish)])
}

/// What a section contributes to the assembly: its rows, or a token to report.
enum Part {
    Rows(Vec<f64>, Vec<f64>),
    Bad(usize, usize),
}

/// Element `i` of a JS array as a number: 0 when it is not one, so a malformed
/// internal message costs a wrong offset, never a trap that kills the worker.
fn number_at(array: &js_sys::Array, i: u32) -> usize {
    array.get(i).as_f64().unwrap_or(0.0).max(0.0) as usize
}

/// One section's answer: the rows it filled (`f` and `s`), or the byte range of the
/// token that is not a number (`bad`, relative to its section, made absolute here and
/// clamped). A part with neither fails in the typed-array read, like any byte argument.
fn part_answer(value: &JsValue, section: usize, document: usize) -> Result<Part, JsValue> {
    let bad = js_sys::Reflect::get(value, &JsValue::from_str("bad")).unwrap_or_default();
    if js_sys::Array::is_array(&bad) {
        let token = js_sys::Array::from(&bad);
        let start = (number_at(&token, 0) + section).min(document);
        let end = (start + number_at(&token, 1)).min(document);
        return Ok(Part::Bad(start, end - start));
    }
    let f = js_sys::Reflect::get(value, &JsValue::from_str("f")).unwrap_or_default();
    let s = js_sys::Reflect::get(value, &JsValue::from_str("s")).unwrap_or_default();
    Ok(Part::Rows(
        js_sys::Float64Array::from(f).to_vec(),
        js_sys::Float64Array::from(s).to_vec(),
    ))
}

/// Namespace dispatch: the `"touchstone"` namespace's factories and the name
/// pipeline (mechanical camelCase of the core snake names).
pub fn call_namespace(method: &str, args: &[JsValue]) -> Result<JsValue, JsValue> {
    use resources::{arg_opt_str, arg_str, arg_u32, insert, js, js_object, unknown_method};
    match method {
        "fromText" => {
            let text = arg_str(args, 0)?;
            let nports = args.get(1).and_then(|v| v.as_f64()).map(|v| v as usize);
            let path = arg_opt_str(args, 2);
            let ts = Touchstone::from_text(&text, nports, path.as_deref())
                .map_err(|e| js(e.to_string()))?;
            Ok(JsValue::from_f64(insert(Box::new(ts)) as f64))
        }
        // The bytes arrive transferred from the shell (`fromFile(file)` or the public
        // `fromBytes`); the filename rides along for the name pipeline and decoding
        // lives in core — the same `from_bytes` every surface uses. `workers` (arg 4)
        // is the machine's own concurrency, moved in by the shell: with fewer than two
        // of them, or fewer rows than `minRows`, core hands back no plan and this arm
        // parses inline. `minRows` (arg 5) is a test seam in the shape
        // `fromStream`'s window and budget already use, so a few hundred rows — below
        // core's own threshold — still drive the fan-out.
        "fromBytes" => {
            let bytes = arg_bytes(args, 0)?;
            let nports = args.get(1).and_then(|v| v.as_f64()).map(|v| v as usize);
            let path = arg_opt_str(args, 2);
            let enc = js_ts_kw_opt::<TouchstoneEncoding>(args.get(3))?;
            let workers = args.get(4).and_then(|v| v.as_f64()).unwrap_or(1.0) as usize;
            let min_rows = args
                .get(5)
                .and_then(|v| v.as_f64())
                .unwrap_or(POOL_MIN_ROWS as f64) as usize;
            if let Some((pending, spec, segments)) =
                Touchstone::parse_plan(&bytes, nports, path.as_deref(), enc, workers, min_rows)
            {
                return Ok(plan_reply(pending, bytes, spec, &segments));
            }
            let ts = Touchstone::from_bytes(&bytes, nports, path.as_deref(), enc)
                .map_err(|e| js(e.to_string()))?;
            Ok(JsValue::from_f64(insert(Box::new(ts)) as f64))
        }
        // One section of a planned parse, filled by a worker holding no handles and
        // counting no lines: pass 1 said where its rows begin and the spec says how to
        // read them; a bad token is a range in THESE bytes, located by the finish.
        "parseFill" => {
            let bytes = arg_bytes(args, 0)?;
            let rows = arg_rows(args, 1)?;
            let spec = arg_spec(args, 2)?;
            Ok(Touchstone::parse_fill(&bytes, &rows, &spec).map_or_else(
                |(start, len)| {
                    js_object(&[(
                        "bad",
                        js_sys::Array::of2(
                            &JsValue::from_f64(start as f64),
                            &JsValue::from_f64(len as f64),
                        )
                        .into(),
                    )])
                },
                |(f, s)| js_object(&[("f", f64_array(&f)), ("s", f64_array(&s))]),
            ))
        }
        // The assembly of a planned parse: sections in send order, then the same
        // `assemble` a single-threaded parse reaches. The plan leaves the table before
        // anything is checked, so every refusal frees its document with the error; a plan
        // whose sections miss rows is refused rather than assembled as a partial model.
        "parseFinish" => {
            let id = arg_u32(args, 0)?;
            let planned = plans()
                .lock()
                .unwrap()
                .remove(&id)
                .ok_or_else(|| js(format!("unknown parse: {id}")))?;
            let mut parts: Vec<(Vec<f64>, Vec<f64>)> = Vec::new();
            let mut errors: Vec<(usize, usize)> = Vec::new();
            let (mut rows, mut body) = (0usize, 0usize);
            for (section, answer) in planned.sections.iter().zip(args.iter().skip(1)) {
                match part_answer(answer, *section, planned.document.len())? {
                    Part::Bad(start, len) => errors.push((start, len)),
                    Part::Rows(f, s) => {
                        rows += f.len();
                        body += s.len();
                        parts.push((f, s));
                    }
                }
            }
            if errors.is_empty() && (rows != planned.rows || body != rows * planned.block) {
                return Err(js("planned sections do not cover the document"));
            }
            planned
                .pending
                .finish(&planned.document, parts, &errors)
                .map(|ts| JsValue::from_f64(insert(Box::new(ts)) as f64))
                .map_err(|e| js(e.to_string()))
        }
        // Pure-data factory: arg 0 is the handle of an already-hosted
        // `Frequency` (the shell reads `frequency.handle` internally — the
        // user only ever passes the object). The table entry is type-
        // erased, so `as_any` downcasts it back to `Frequency` (internal,
        // never surfaces on a binding). The hosted axis is read out as owned
        // Hz and the new `Frequency` is rebuilt after `with_any` returns — same
        // pattern as the `frequency`/`copy` arm. `data` arrives moved via the
        // shell's transfer list (the `upload` replacement).
        "fromData" => {
            let freq_handle = resources::arg_u32(args, 0)?;
            let data = resources::arg_f64_vec(args, 1)?;
            let z0 = resources::arg_f64_vec(args, 2)?;
            let parameter = js_ts_kw(args.get(3).ok_or_else(|| js("parameter required"))?)?;
            let name = resources::arg_opt_str(args, 4).unwrap_or_default();
            let comments = resources::arg_opt_str(args, 5).unwrap_or_default();
            let axis_hz = resources::with_any(freq_handle, |any| {
                any.downcast_ref::<netwave::frequency::Frequency>()
                    .and_then(|f| f.f().ok())
            })
            .map_err(js)?
            .ok_or_else(|| js("handle is not a live Frequency"))?;
            let frequency = netwave::frequency::Frequency::from_f(
                axis_hz,
                netwave::frequency::FrequencyUnit::Hz,
            );
            let ts = Touchstone::from_data(&frequency, &data, &z0, parameter, &name, &comments)
                .map_err(|e| js(e.to_string()))?;
            Ok(JsValue::from_f64(insert(Box::new(ts)) as f64))
        }
        // The one internal streaming entry: arg 0 is a `ReadableStream` of
        // `Uint8Array` (transferred in — the caller's stream is unusable
        // afterwards, like `fromBytes`' buffer); `fromFile`/`fromUrl` wrap this.
        // `windowBytes` (arg 4) and `budgetBytes` (arg 5) are test seams for the
        // slice loop and the memory guard: they patch a small window or a small
        // s-body ceiling so the real core guard fires in the browser, where the
        // build constant is 2.5 GiB and no test document comes near it. Omitted
        // (production) → core keeps its build constant.
        "fromStream" => {
            let stream = args
                .first()
                .and_then(|v| v.dyn_ref::<web_sys::ReadableStream>())
                .ok_or_else(|| js("argument 0 must be a ReadableStream"))?
                .clone();
            let nports = args.get(1).and_then(|v| v.as_f64()).map(|v| v as usize);
            let path = arg_opt_str(args, 2);
            let enc = js_ts_kw_opt::<TouchstoneEncoding>(args.get(3))?;
            let window = clamped_window(args.get(4).and_then(|v| v.as_f64()).map(|v| v as usize));
            let budget = args.get(5).and_then(|v| v.as_f64()).map(|v| v as u64);
            let promise = wasm_bindgen_futures::future_to_promise(async move {
                let mut parser =
                    TouchstoneStreamParser::for_stream(nports, path.as_deref(), enc, budget);
                pump_stream(&stream, &mut parser, window)
                    .await
                    .map_err(|reason| js(format!("stream read failed: {reason}")))?;
                parser
                    .finish()
                    .map(|ts| JsValue::from_f64(insert(Box::new(ts)) as f64))
                    .map_err(|e| js(e.to_string()))
            });
            Ok(promise.into())
        }
        // Async in the browser glue (web_sys::fetch): the worker awaits the
        // Promise before posting the reply, so the main thread never runs wasm.
        // The fetch backend lives here (not core) because it is a wasm-only
        // dependency; the body streams through the same parser `fromStream` uses.
        // `nports`/`encoding` behave exactly as in `fromBytes`.
        "fromUrl" => {
            let url = arg_str(args, 0)?;
            let nports = args.get(1).and_then(|v| v.as_f64()).map(|v| v as usize);
            let enc = js_ts_kw_opt::<TouchstoneEncoding>(args.get(2))?;
            let promise = wasm_bindgen_futures::future_to_promise(async move {
                let global = js_sys::global();
                fetch_parse(&global, &url, nports, enc)
                    .await
                    .map(|ts| JsValue::from_f64(insert(Box::new(ts)) as f64))
                    .map_err(|e| js(e.to_string()))
            });
            Ok(promise.into())
        }
        "filenameFromPath" => Ok(JsValue::from_str(&Touchstone::filename_from_path(
            &arg_str(args, 0)?,
        ))),
        "nameFromFilename" => Ok(JsValue::from_str(&Touchstone::name_from_filename(
            &arg_str(args, 0)?,
        ))),
        "nportsFromFilename" => Touchstone::nports_from_filename(&arg_str(args, 0)?)
            .map(|n| JsValue::from_f64(n as f64))
            .map_err(|e| js(e.to_string())),
        _ => Err(unknown_method("touchstone", method)),
    }
}

/// Coverage-chain driver: fill a section in THIS realm. The fan-out runs the arm only
/// inside section workers, gone before this worker drains its counters, so the chain
/// would report it unexercised though every pooled parse took it. Both answers are driven.
#[cfg(feature = "coverage")]
pub fn drive_section_fill() {
    let document = b"# GHZ S RI R 50\n1.0 1.0 0.1\n2.0 0.9 -0.2\n";
    let broken = b"# GHZ S RI R 50\n1.0 1.0 0.1\n2.0 nope -0.2\n";
    let (_, spec, segments) = Touchstone::parse_plan(document, Some(1), None, None, 2, 0)
        .expect("two workers plan two rows");
    let spec = js_sys::Uint8Array::from(spec.to_bytes().as_slice());
    for ((segment, body), answer) in segments
        .iter()
        .zip([document.as_slice(), broken.as_slice()])
        .zip(["f", "bad"])
    {
        let rows = js_sys::Uint32Array::from(segment.rows.as_slice());
        // The section's own bytes: a row offset is relative to where it begins.
        let body = js_sys::Uint8Array::from(&body[segment.start..segment.end]);
        let reply = call_namespace(
            "parseFill",
            &[body.into(), rows.into(), spec.clone().into()],
        )
        .expect("a section fills or reports the token");
        assert!(
            !js_sys::Reflect::get(&reply, &JsValue::from_str(answer))
                .unwrap_or_default()
                .is_undefined(),
            "a section's answer must carry {answer:?}"
        );
    }
}

/// Coverage-chain driver: take `parseFinish`'s refusal of sections that do not cover the
/// document. The fan-out answers once per section, so no browser call hands core a short
/// plan; only a driver inside this crate delivers one, and it asserts the plan is freed.
#[cfg(feature = "coverage")]
pub fn drive_finish_refusal() {
    let document = b"# GHZ S RI R 50\n1.0 1.0 0.1\n2.0 0.9 -0.2\n".to_vec();
    let (pending, spec, segments) = Touchstone::parse_plan(&document, Some(1), None, None, 2, 0)
        .expect("two workers plan two rows");
    let id = PLAN_ID.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    plans().lock().unwrap().insert(
        id,
        Planned {
            block: spec_block(&spec),
            document,
            pending,
            rows: segments.iter().map(|s| s.rows.len()).sum(),
            sections: segments.iter().map(|s| s.start).collect(),
        },
    );
    // No section at all: the refusal fires, and the plan's document is freed with
    // the error rather than kept for a retry that cannot be correct. Only this
    // realm can see the table, so the driver is where "the refusal frees what the
    // plan held" is checked; the refusal's own text is asserted by the node suite.
    let refused = call_namespace("parseFinish", &[JsValue::from_f64(f64::from(id))]).is_err();
    assert!(refused, "a short plan must be refused");
    assert!(
        plans().lock().unwrap().get(&id).is_none(),
        "a refused plan must free its document"
    );
}

/// Mount the `"touchstone"` namespace. Called once from the
/// `#[wasm_bindgen(start)]` hook in `lib.rs`.
pub fn register() {
    resources::register_namespace("touchstone", call_namespace);
}
