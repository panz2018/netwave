//! netwave Node binding (napi-rs).
//!
//! Zero-copy: the core `Touchstone` owns an `Arc<Vec<f64>>` master buffer;
//! the `s` getter hands JS an external `Float64Array` pointing at that
//! buffer (no copy; one `Arc` clone rides the GC finalizer). Writing the
//! JS view mutates core memory in place, proven by derived readback in the
//! roundtrip test.

use std::str::FromStr;

use napi::bindgen_prelude::*;
use napi_derive::napi;
use netwave::frequency::{Frequency as CoreFrequency, FrequencyUnit, WavelengthUnit};
use netwave::touchstone::Touchstone as CoreTouchstone;

mod enums;

/// List every frequency unit in canonical spelling (core `frequency_units()`,
/// the vocabulary single source — this wrapper carries zero vocabulary).
#[napi]
pub fn frequency_units() -> Vec<String> {
    netwave::frequency::frequency_units()
}

/// Live `Frequency` count — the RAII `Drop` witness (logic lives in core).
#[napi]
pub fn live_count() -> u32 {
    netwave::frequency::live_count()
}

/// Convert a core point-count error to the Node exception contract.
fn npoints_err(error: netwave::frequency::NpointsError) -> Error {
    Error::from_reason(error.to_string())
}

/// Resolve a `FrequencyUnit` from a numeric enum member OR a string (the
/// union lives here in the binding). The numeric arm is
/// the JS enum value (ordinal); the string arm goes through core `FromStr`
/// (case-insensitive, error quotes the input).
fn resolve_freq_unit(u: Either<u8, String>) -> Result<FrequencyUnit> {
    match u {
        Either::A(n) => FrequencyUnit::from_ordinal(n)
            .ok_or_else(|| Error::from_reason("invalid frequency unit ordinal")),
        Either::B(s) => FrequencyUnit::from_str(&s).map_err(|e| Error::from_reason(e.to_string())),
    }
}

fn resolve_wl_unit(u: Either<u8, String>) -> Result<WavelengthUnit> {
    match u {
        Either::A(n) => WavelengthUnit::from_ordinal(n)
            .ok_or_else(|| Error::from_reason("invalid wavelength unit ordinal")),
        Either::B(s) => WavelengthUnit::from_str(&s).map_err(|e| Error::from_reason(e.to_string())),
    }
}

/// Speed of light in vacuum (m/s): the core constant re-exported by name
/// (ironclad rules 11/12 — the value is defined once in `core::constants`,
/// the binding carries the name mechanically, no hand-copied literal).
#[napi]
pub const SPEED_OF_LIGHT: f64 = netwave::constants::SPEED_OF_LIGHT;

/// napi binding for the core `Frequency`. napi's cleanup finalizer runs the
/// Rust `Drop` on GC, and `drop` is the deterministic early-release escape
/// hatch (idempotent via the core guard). The wrapper has no `impl Drop`, so
/// the method name `drop` shadows nothing on the Rust side.
#[napi(js_name = "Frequency")]
pub struct Frequency(CoreFrequency);

#[napi]
impl Frequency {
    /// Build a sweep from points in `unit` (enum member | string, required)
    /// stored as f64 hertz. `unit` crosses as `number | string`: the numeric
    /// arm is the JS enum ordinal, the string arm is core `FromStr` — the
    /// core enum never enters an FFI signature (the `node`+`browser`
    /// feature-merge build would drop its napi attribute).
    #[napi(factory)]
    pub fn from_f(f: Vec<f64>, unit: Either<u8, String>) -> Result<Self> {
        let unit = resolve_freq_unit(unit)?;
        Ok(Frequency(CoreFrequency::from_f(f, unit)))
    }

    /// Build a sweep from wavelength points in `wl_unit` (enum | string)
    /// through a medium of phase index `n` (required): `f = c / (n × λ)`.
    #[napi(factory)]
    pub fn from_wavelength(wl: Vec<f64>, wl_unit: Either<u8, String>, n: f64) -> Result<Self> {
        let wl_unit = resolve_wl_unit(wl_unit)?;
        Ok(Frequency(CoreFrequency::from_wavelength(wl, wl_unit, n)))
    }

    /// The frequency axis in hertz — a fresh COPY (read-only contract).
    #[napi(getter, js_name = "f")]
    pub fn get_f(&self) -> Result<Vec<f64>> {
        self.0.f().map_err(|e| Error::from_reason(e.to_string()))
    }

    /// The axis in the current display unit (`f / multiplier`), derived.
    #[napi(getter, js_name = "fScaled")]
    pub fn get_f_scaled(&self) -> Result<Vec<f64>> {
        self.0
            .f_scaled()
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// Angular frequency ω = 2πf (rad/s), derived.
    #[napi(getter, js_name = "w")]
    pub fn get_w(&self) -> Result<Vec<f64>> {
        self.0.w().map_err(|e| Error::from_reason(e.to_string()))
    }

    /// The display unit as its numeric enum ordinal (the JS enum is numeric;
    /// `f.unit === FrequencyUnit.GHz` holds). Errors after `drop`.
    #[napi(getter, js_name = "unit")]
    pub fn get_unit(&self) -> Result<u8> {
        self.0
            .unit()
            .map(|u| u as u8)
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// Set the display unit (enum member | string, case-insensitive; illegal
    /// string throws quoting the input). Only metadata changes.
    #[napi(setter, js_name = "unit")]
    pub fn set_unit(&mut self, unit: Either<u8, String>) -> Result<()> {
        let unit = resolve_freq_unit(unit)?;
        self.0.set_unit(unit);
        Ok(())
    }

    /// Wavelength λ = c / (n × f) in `wl_unit` (enum | string); DC → inf.
    #[napi]
    pub fn wavelength(&self, wl_unit: Either<u8, String>, n: f64) -> Result<Vec<f64>> {
        let wl_unit = resolve_wl_unit(wl_unit)?;
        self.0
            .wavelength(wl_unit, n)
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// An independent copy with the same axis and unit.
    #[napi]
    pub fn copy(&self) -> Result<Self> {
        self.0
            .copy()
            .map(Frequency)
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// The cross-end uniform display string (core `Display`, single source).
    #[napi(js_name = "toString")]
    pub fn display(&self) -> String {
        self.0.to_string()
    }

    /// Number of frequency points. Throws after `drop` (the post-drop
    /// contract is core's, passed through unchanged). `u32` not `usize`:
    /// napi maps `usize` to JS bigint, breaking cross-end type parity
    /// (wasm/Python expose a plain number).
    #[napi]
    pub fn npoints(&self) -> Result<u32> {
        self.0.npoints().map_err(npoints_err)
    }

    /// Deterministic early release (no GC needed). The unified cross-end
    /// verb: identical name and semantics on every
    /// platform, no `free` alias.
    // clippy's trait-suggestion cannot be honored without renaming the
    // unified verb; the wrapper has no `impl Drop`, so nothing is shadowed.
    #[allow(clippy::should_implement_trait)]
    #[napi]
    pub fn drop(&mut self) {
        self.0.drop();
    }
}

/// The `{ values: Float64Array, shape: number[] }` result of `data()` —
/// the flat addressing contract shared across ends
/// (`idx = ((f*n + r)*n + c)*2`).
#[napi(object)]
pub struct TouchstoneData {
    /// Flat interleaved values (re/im for RI, mag|db/deg for MA/DB).
    pub values: Float64Array,
    /// Always `(nfreq, n, n, 2)` — JS has no complex type, so the last
    /// axis is the re/im (or mag|db/deg) pair.
    pub shape: Vec<u32>,
}

/// Resolve a domain/format keyword from a string (core `FromStr` quotes the
/// offending token in the error).
fn resolve_ts_kw<T: FromStr>(s: &str) -> Result<T>
where
    T::Err: std::fmt::Display,
{
    T::from_str(s).map_err(|e| Error::from_reason(e.to_string()))
}

/// Bytes argument copied at the FFI boundary: `FromNapiValue` runs on the JS
/// thread before the `AsyncTask` dispatches, so the worker thread reads a
/// private copy and never touches live JS memory (a borrowed `Uint8Array`
/// handed to an async fn races JS writes — proven against napi 3.18).
/// `#[napi(ts_arg_type = "Uint8Array")]` keeps the d.ts spelling unchanged.
pub struct CopiedBytes(Vec<u8>);

impl FromNapiValue for CopiedBytes {
    /// # Safety
    /// `env`/`val` follow the `FromNapiValue` contract (a live env and a JS
    /// value); the copy is taken immediately, no handle is retained.
    unsafe fn from_napi_value(env: sys::napi_env, val: sys::napi_value) -> Result<Self> {
        let view = unsafe { Uint8Array::from_napi_value(env, val)? };
        Ok(CopiedBytes(view.as_ref().to_vec()))
    }
}

/// napi binding for the core `Touchstone`: construction IS parsing; the
/// factories `fromText`/`fromFile`/`fromUrl` and the pure-data constructor
/// return a validated object or throw quoting the offending input. Every
/// compute verb (`fromText`/`fromBytes`/`toText`/`toBytes`, the `z`/`y`/`g`/`h`
/// getters, and the I/O verbs) is async (napi AsyncTask): heavy math never
/// runs on the event-loop thread.
#[napi(js_name = "Touchstone")]
pub struct Touchstone(CoreTouchstone, bool);

impl Touchstone {
    /// Guard shared by every instance accessor: a dropped shell must not hand
    /// back stale data (memory-lifecycle spec — post-drop access throws). The
    /// live core object is returned while still held; already-cloned views the
    /// caller holds stay valid (the buffer is never cleared).
    fn core(&self) -> Result<&CoreTouchstone> {
        if self.1 {
            return Err(Error::from_reason("Touchstone is dropped"));
        }
        Ok(&self.0)
    }
}

#[napi]
impl Touchstone {
    /// Pure-data factory (construction only through
    /// `fromX` factories, never a bare constructor): `frequency` is a
    /// `Frequency` instance; `data` flat interleaved re/im in domain
    /// `parameter`; `z0` scalar-or-per-port real; `parameter` (S/Z/Y/G/H)
    /// required — no silent S default.
    #[napi(factory)]
    pub fn from_data(
        frequency: &Frequency,
        data: Vec<f64>,
        z0: Vec<f64>,
        parameter: String,
        name: Option<String>,
        comments: Option<String>,
    ) -> Result<Self> {
        let parameter = resolve_ts_kw(&parameter)?;
        CoreTouchstone::from_data(
            &frequency.0,
            &data,
            &z0,
            parameter,
            &name.unwrap_or_default(),
            &comments.unwrap_or_default(),
        )
        .map(|t| Touchstone(t, false))
        .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// Parse Touchstone text (async AsyncTask; the parse runs off the
    /// event-loop thread). `nports` explicit, else inferred from the
    /// `path` filename grammar; `path`'s stem becomes `name`.
    #[napi(factory)]
    pub async fn from_text(
        text: String,
        nports: Option<u32>,
        path: Option<String>,
    ) -> Result<Self> {
        CoreTouchstone::from_text(&text, nports.map(|n| n as usize), path.as_deref())
            .map(|t| Touchstone(t, false))
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// Parse raw bytes (async AsyncTask; the bytes are copied at the
    /// boundary, so a later JS write to the source buffer cannot corrupt the
    /// parse). `encoding` whitelists `"UTF-8"` and `"ISO-8859-1"`
    /// (case/hyphen-insensitive aliases `utf8`/`latin1`/`latin-1`/
    /// `iso88591`); omit it to guess: strict UTF-8 (BOM stripped) first,
    /// falling back to ISO-8859-1. An explicit `encoding` is an instruction
    /// — decode failures throw, never silently switch encoding. `bytes`
    /// crosses as a `Uint8Array` (a Node `Buffer` is one).
    #[napi(factory, js_name = "fromBytes")]
    pub async fn from_bytes(
        #[napi(ts_arg_type = "Uint8Array")] bytes: CopiedBytes,
        nports: Option<u32>,
        path: Option<String>,
        encoding: Option<String>,
    ) -> Result<Self> {
        let enc = match encoding.as_deref() {
            Some(s) => Some(resolve_ts_kw::<netwave::touchstone::TouchstoneEncoding>(s)?),
            None => None,
        };
        CoreTouchstone::from_bytes(&bytes.0, nports.map(|n| n as usize), path.as_deref(), enc)
            .map(|t| Touchstone(t, false))
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// Read and parse a file (async AsyncTask; std::fs off the main thread).
    /// Decoding follows the core `from_bytes` guess chain (UTF-8 → latin-1);
    /// `nports`/`encoding` behave exactly as in `fromBytes`.
    #[napi(factory)]
    pub async fn from_file(
        path: String,
        nports: Option<u32>,
        encoding: Option<String>,
    ) -> Result<Self> {
        let enc = match encoding.as_deref() {
            Some(s) => Some(resolve_ts_kw::<netwave::touchstone::TouchstoneEncoding>(s)?),
            None => None,
        };
        CoreTouchstone::from_file(&path, nports.map(|n| n as usize), enc)
            .map(|t| Touchstone(t, false))
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// Fetch over HTTP and parse (async; reqwest rustls backend in core).
    /// Decoding follows the core `from_bytes` guess chain — the HTTP `charset`
    /// header never participates; `nports`/`encoding` behave as in `fromBytes`.
    #[napi(factory)]
    pub async fn from_url(
        url: String,
        nports: Option<u32>,
        encoding: Option<String>,
    ) -> Result<Self> {
        let enc = match encoding.as_deref() {
            Some(s) => Some(resolve_ts_kw::<netwave::touchstone::TouchstoneEncoding>(s)?),
            None => None,
        };
        CoreTouchstone::from_url(&url, nports.map(|n| n as usize), enc)
            .await
            .map(|t| Touchstone(t, false))
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// The stored S master data as a zero-copy external `Float64Array`:
    /// the JS view points at the core `Arc<Vec<f64>>` buffer itself (no
    /// copy). One `Arc` clone rides the GC finalizer, so the buffer
    /// outlives this object and every other holder until JS releases the
    /// view. Writing the view mutates core memory in place (the roundtrip
    /// test proves it via derived readback). Throws after `drop`.
    #[napi(getter, js_name = "s")]
    pub fn get_s(&self) -> Result<Float64Array> {
        let arc = self.core()?.s_arc();
        let len = arc.len();
        if len == 0 {
            return Ok(Float64Array::new(Vec::new()));
        }
        let ptr = arc.as_ptr().cast_mut();
        // SAFETY: `ptr` stays valid for `len` f64 as long as the `Arc`
        // clone lives; the closure below owns that clone and drops it when
        // GC finalizes the buffer, so the region outlives the view. The
        // core buffer never reallocates (fixed shape).
        let buf = unsafe {
            Float64Array::with_external_data(ptr, len, move |_ptr, _len| {
                drop(arc);
            })
        };
        Ok(buf)
    }

    /// Z domain, computed fresh (flat interleaved re/im) on the AsyncTask
    /// pool; JS reads it as `await ts.z`.
    #[napi(getter, js_name = "z")]
    pub async fn get_z(&self) -> Result<Float64Array> {
        Ok(Float64Array::from(self.core()?.z()))
    }

    /// Y domain, computed fresh off the event-loop thread.
    #[napi(getter, js_name = "y")]
    pub async fn get_y(&self) -> Result<Float64Array> {
        Ok(Float64Array::from(self.core()?.y()))
    }

    /// G domain (2-port only), computed fresh off the event-loop thread.
    #[napi(getter, js_name = "g")]
    pub async fn get_g(&self) -> Result<Float64Array> {
        self.core()?
            .g()
            .map(Float64Array::from)
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// H domain (2-port only), computed fresh off the event-loop thread.
    #[napi(getter, js_name = "h")]
    pub async fn get_h(&self) -> Result<Float64Array> {
        self.core()?
            .h()
            .map(Float64Array::from)
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// The frequency axis in hertz — a fresh COPY (read-only contract).
    #[napi(getter, js_name = "f")]
    pub fn get_f(&self) -> Result<Vec<f64>> {
        Ok(self.core()?.f())
    }

    /// Per-port reference impedance (the single authority).
    #[napi(getter, js_name = "z0")]
    pub fn get_z0(&self) -> Result<Vec<f64>> {
        Ok(self.core()?.z0().to_vec())
    }

    /// Replace the reference impedance: len 1 (shared) or len `nports`;
    /// all-equal folds to the shared form. Values must be finite.
    #[napi(js_name = "setZ0")]
    pub fn set_z0(&mut self, values: Vec<f64>) -> Result<()> {
        self.core()?;
        self.0
            .set_z0(&values)
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// Replace one port's reference impedance (0-based index).
    #[napi(js_name = "setPortZ0")]
    pub fn set_port_z0(&mut self, index: u32, value: f64) -> Result<()> {
        self.core()?;
        self.0
            .set_port_z0(index as usize, value)
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// Port count.
    #[napi(getter)]
    pub fn nports(&self) -> Result<u32> {
        Ok(self.core()?.nports())
    }

    /// Number of frequency points. Throws after `drop` or on overflow.
    #[napi(getter)]
    pub fn npoints(&self) -> Result<u32> {
        self.core()?.npoints().map_err(npoints_err)
    }

    /// File stem without extension.
    #[napi(getter)]
    pub fn name(&self) -> Result<String> {
        Ok(self.core()?.name().to_owned())
    }

    /// Merged `!` comment text.
    #[napi(getter)]
    pub fn comments(&self) -> Result<String> {
        Ok(self.core()?.comments().to_owned())
    }

    /// File format version, `"1.0"` / `"1.1"`.
    #[napi(getter)]
    pub fn version(&self) -> Result<String> {
        Ok(self.core()?.version().to_owned())
    }

    /// Original parameter domain (metadata), canonical uppercase.
    #[napi(getter)]
    pub fn parameter(&self) -> Result<String> {
        Ok(self.core()?.parameter().as_ref().to_owned())
    }

    /// Unified accessor domain × format. JS has no complex type, so every
    /// format crosses as flat interleaved pairs and the shape always ends
    /// in `2` (`(nfreq,n,n,2)`): RI = re/im, MA/DB = (mag|db, deg). Both
    /// arguments are mandatory — use the `s` property for the zero-copy body.
    #[napi]
    pub fn data(&self, parameter: String, format: String) -> Result<TouchstoneData> {
        let p = resolve_ts_kw(&parameter)?;
        let f = resolve_ts_kw(&format)?;
        let core = self.core()?;
        let n = core.nports() as usize;
        let nf = core.npoints().map_err(npoints_err)? as usize;
        let cow = core
            .data(p, f)
            .map_err(|e| Error::from_reason(e.to_string()))?;
        Ok(TouchstoneData {
            values: Float64Array::from(cow.to_vec()),
            shape: vec![nf as u32, n as u32, n as u32, 2],
        })
    }

    /// Render Touchstone text in `parameter`/`format` (shortest-roundtrip
    /// numbers; `#` line uses the stored version). Async AsyncTask: the
    /// render runs off the event-loop thread.
    #[napi]
    pub async fn to_text(&self, parameter: String, format: String) -> Result<String> {
        let p = resolve_ts_kw(&parameter)?;
        let f = resolve_ts_kw(&format)?;
        self.core()?
            .to_text(p, f)
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// Render and encode to bytes (async AsyncTask; `Uint8Array`; Node hands
    /// back a `Buffer`, which is a `Uint8Array`). `encoding` whitelists
    /// `"UTF-8"` and `"ISO-8859-1"` (same aliases as `fromBytes`); default
    /// UTF-8. Chars beyond U+00FF throw under latin-1 instead of truncating.
    #[napi(js_name = "toBytes")]
    pub async fn to_bytes(
        &self,
        parameter: String,
        format: String,
        encoding: Option<String>,
    ) -> Result<Uint8Array> {
        let p = resolve_ts_kw(&parameter)?;
        let f = resolve_ts_kw(&format)?;
        let enc = match encoding.as_deref() {
            Some(s) => Some(resolve_ts_kw::<netwave::touchstone::TouchstoneEncoding>(s)?),
            None => None,
        };
        let bytes = self
            .core()?
            .to_bytes(p, f, enc)
            .map_err(|e| Error::from_reason(e.to_string()))?;
        Ok(Uint8Array::from(bytes))
    }

    /// Write to disk (async AsyncTask; the filename is corrected by core
    /// `write_path`, extension always `.{P}Np`). `parameter` and `format`
    /// are mandatory; `encoding` matches `toBytes` (default UTF-8).
    #[napi(js_name = "toFile")]
    pub async fn to_file(
        &self,
        path: String,
        parameter: String,
        format: String,
        encoding: Option<String>,
    ) -> Result<()> {
        let p = resolve_ts_kw(&parameter)?;
        let f = resolve_ts_kw(&format)?;
        let enc = match encoding.as_deref() {
            Some(s) => Some(resolve_ts_kw::<netwave::touchstone::TouchstoneEncoding>(s)?),
            None => None,
        };
        self.core()?
            .to_file(&path, p, f, enc)
            .map_err(|e| Error::from_reason(e.to_string()))
    }

    /// Path/URL → filename with extension.
    #[napi]
    pub fn filename_from_path(path: String) -> String {
        CoreTouchstone::filename_from_path(&path)
    }

    /// Filename → stem (Touchstone grammar; no match → whole string).
    #[napi]
    pub fn name_from_filename(filename: String) -> String {
        CoreTouchstone::name_from_filename(&filename)
    }

    /// Filename → port count (grammar `\.[ghsyz]\d+p`); no match throws
    /// guiding the caller to pass nports explicitly. A count that exceeds
    /// u32 throws (never silently truncated).
    #[napi]
    pub fn nports_from_filename(filename: String) -> Result<u32> {
        let n = CoreTouchstone::nports_from_filename(&filename)
            .map_err(|e| Error::from_reason(e.to_string()))?;
        u32::try_from(n).map_err(|_| {
            Error::from_reason(format!(
                "invalid nports {n} (from {filename:?}): exceeds the maximum port count"
            ))
        })
    }

    /// Deterministic manual reclamation (the unified cross-end verb).
    /// Idempotent; post-drop access throws. The napi
    /// cleanup finalizer runs the Rust `Drop` on GC as the fallback.
    // clippy's trait-suggestion cannot be honored without renaming the
    // unified verb; the wrapper has no `impl Drop`, so nothing is shadowed.
    #[allow(clippy::should_implement_trait)]
    #[napi]
    pub fn drop(&mut self) {
        self.1 = true;
    }
}
