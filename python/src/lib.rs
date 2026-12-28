//! netwave Python binding (borrowed-view form).
//!
//! Zero-copy end state: core allocates the memory; the `Touchstone` pyclass
//! is attached as the returned array's base object — the ndarray has
//! `owndata=False`, so Python writes land directly in core memory; the
//! pyclass drops (freeing the memory) when the array is garbage collected
//! (numpy's base reference guarantees the view never outlives the data).

use std::str::FromStr;

use netwave::frequency::Frequency as CoreFrequency;
use netwave::frequency::FrequencyUnit as CoreFrequencyUnit;
use netwave::frequency::WavelengthUnit as CoreWavelengthUnit;
use netwave::touchstone::Touchstone as CoreTouchstone;
use netwave::touchstone::TouchstoneEncoding;
use netwave::touchstone::TouchstoneFormat;
use netwave::touchstone::TouchstoneParameter;
use numpy::Complex64;
use numpy::ndarray;
use numpy::{IntoPyArray, PyArray1, PyArray3, PyReadonlyArray1};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyByteArray;
use pyo3::types::PyByteArrayMethods;
use pyo3::types::PyBytes;
use pyo3::types::PyMemoryView;

// Stub annotations ride the same item as the pyfunction/pyclass attribute
// (feature `stub-gen` implies it).
#[cfg(feature = "stub-gen")]
use pyo3_stub_gen::derive::gen_stub_pyfunction;

/// Map a core `TouchstoneError` to `PyValueError` quoting the offending
/// input verbatim (the error Display carries it, single-source in core).
fn ts_err(e: netwave::touchstone::TouchstoneError) -> PyErr {
    PyValueError::new_err(e.to_string())
}

/// Convert a core point-count error to the Python exception contract.
fn npoints_err(error: netwave::frequency::NpointsError) -> PyErr {
    PyValueError::new_err(error.to_string())
}

/// Read a `TouchstoneParameter` from a string (case-insensitive; the
/// offending token is quoted in the error).
fn arg_ts_str<T: FromStr>(s: &str) -> PyResult<T>
where
    T::Err: std::fmt::Display,
{
    T::from_str(s).map_err(|e| PyValueError::new_err(e.to_string()))
}

/// Read an optional `encoding` keyword: `None`/`str` (core `FromStr`
/// normalizes aliases and quotes the offending word in the error).
fn arg_opt_encoding(obj: Option<&str>) -> PyResult<Option<TouchstoneEncoding>> {
    obj.map(arg_ts_str::<TouchstoneEncoding>).transpose()
}

/// A borrowed `(ptr, len)` slice of an immutable `bytes` object plus the
/// strong reference keeping it alive across a GIL-released window.
struct BorrowedBytes {
    ptr: *const u8,
    len: usize,
    _keep: Py<PyBytes>,
}
// SAFETY: `bytes` objects are immutable and `_keep` holds a strong
// reference, so the data cannot change or be freed while another thread
// reads it.
unsafe impl Send for BorrowedBytes {}

impl BorrowedBytes {
    fn new(b: &Bound<'_, PyBytes>) -> Self {
        let data = b.as_bytes();
        Self {
            ptr: data.as_ptr(),
            len: data.len(),
            _keep: b.clone().unbind(),
        }
    }
    /// Rebuild the borrowed slice. Only called while `_keep` is alive.
    fn as_slice(&self) -> &[u8] {
        // SAFETY: the strong reference guarantees the bytes are alive and
        // immutable for as long as this struct exists.
        unsafe { std::slice::from_raw_parts(self.ptr, self.len) }
    }
}

/// Copy a mutable bytes-like argument (`bytearray`/`memoryview`) into an
/// owned buffer. Immutable `bytes` never reach here — `from_bytes` borrows
/// them in place (zero-copy) before this helper runs. A bare numpy array is
/// deliberately not accepted — callers pass `arr.tobytes()`). `memoryview`
/// is flattened via `.tobytes()`.
fn arg_bytes(obj: &Bound<'_, PyAny>) -> PyResult<Vec<u8>> {
    if let Ok(b) = obj.cast::<PyByteArray>() {
        return Ok(b.to_vec());
    }
    if obj.is_instance_of::<PyMemoryView>() {
        let bytes = obj.call_method0("tobytes")?;
        return Ok(bytes.cast::<PyBytes>()?.as_bytes().to_vec());
    }
    Err(PyValueError::new_err(
        "bytes must be bytes, bytearray, or memoryview",
    ))
}

/// Read a frequency/wavelength argument that may be an array OR a scalar
/// (a scalar is a single point). Tries the 1-D array first, falls back to
/// a scalar f64. The union lives here in the binding (the shell never
/// computes, the data movement is in the rust binding layer).
fn arg_f64_vec(obj: &Bound<'_, PyAny>) -> PyResult<Vec<f64>> {
    if let Ok(arr) = obj.extract::<PyReadonlyArray1<f64>>() {
        return Ok(arr.as_slice()?.to_vec());
    }
    if let Ok(v) = obj.extract::<Vec<f64>>() {
        return Ok(v);
    }
    Ok(vec![obj.extract::<f64>()?])
}

/// Read a frequency unit from an enum member OR a string, returning core's
/// `FrequencyUnit`. The enum arm maps through the infallible conversion; the
/// string arm goes to core `FromStr` (which carries the offending input in
/// the error — the binding's only fallible unit step).
fn arg_frequency_unit(obj: &Bound<'_, PyAny>) -> PyResult<CoreFrequencyUnit> {
    if let Ok(u) = obj.cast::<FrequencyUnit>() {
        return Ok(u.borrow().to_core());
    }
    CoreFrequencyUnit::from_str(&obj.extract::<String>()?)
        .map_err(|e| PyValueError::new_err(e.to_string()))
}

/// Read a wavelength unit from an enum member OR a string (same shape as
/// [`arg_frequency_unit`]), returning core's `WavelengthUnit`.
fn arg_wavelength_unit(obj: &Bound<'_, PyAny>) -> PyResult<CoreWavelengthUnit> {
    if let Ok(u) = obj.cast::<WavelengthUnit>() {
        return Ok(u.borrow().to_core());
    }
    CoreWavelengthUnit::from_str(&obj.extract::<String>()?)
        .map_err(|e| PyValueError::new_err(e.to_string()))
}

// Stub generation (feature `stub-gen` only): registers the public functions
// and classes with pyo3-stub-gen so `stub_gen` emits `netwave/_netwave.pyi`.
#[cfg(feature = "stub-gen")]
use pyo3_stub_gen::define_stub_info_gatherer;
#[cfg(feature = "stub-gen")]
use pyo3_stub_gen::derive::{gen_stub_pyclass, gen_stub_pymethods};

// The Python-side `FrequencyUnit`/`WavelengthUnit` pyclasses are generated at
// build time from core's enum definitions (see `build.rs`) — a mechanical
// extraction, never a hand-copied table (core is the single vocabulary source).
// They live in a dedicated module (`enums`) so the generated code's coverage
// attribution stays out of this file; the binding converts between them and
// core's enums through the infallible `to_core`/`From` mappings generated there.
mod enums;
use enums::{FrequencyUnit, WavelengthUnit};

/// A frequency sweep. `from_f`/`from_wavelength` are the data entries
/// (static factories, core names verbatim); the accessors are read-only
/// properties (`f` returns a COPY — scikit-rf `f` is a pure getter); `unit`
/// is a getter (returns the enum) + setter (enum | str); `drop` is the
/// deterministic manual reclamation shared with RAII. Post-drop access
/// raises `ValueError`.
#[cfg_attr(feature = "stub-gen", gen_stub_pyclass(module = "netwave._netwave"))]
#[pyclass]
pub struct Frequency(CoreFrequency);

#[cfg_attr(feature = "stub-gen", gen_stub_pymethods)]
#[pymethods]
impl Frequency {
    /// Build a sweep from points in `unit` (enum | str, required — never
    /// defaults to Hz) stored as f64 hertz. `f` accepts an array or a
    /// scalar (single point).
    #[staticmethod]
    fn from_f(f: &Bound<'_, PyAny>, unit: &Bound<'_, PyAny>) -> PyResult<Self> {
        let v = arg_f64_vec(f)?;
        let unit = arg_frequency_unit(unit)?;
        Ok(Self(CoreFrequency::from_f(v, unit)))
    }

    /// Build a sweep from wavelength points in `wl_unit` (enum | str) through
    /// a medium of phase index `n` (required): `f = c / (n × λ)`.
    #[staticmethod]
    fn from_wavelength(
        wl: &Bound<'_, PyAny>,
        wl_unit: &Bound<'_, PyAny>,
        n: f64,
    ) -> PyResult<Self> {
        let v = arg_f64_vec(wl)?;
        let wl_unit = arg_wavelength_unit(wl_unit)?;
        Ok(Self(CoreFrequency::from_wavelength(v, wl_unit, n)))
    }

    /// The frequency axis in hertz — a fresh COPY (read-only contract).
    #[getter]
    fn f<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyArray1<f64>>> {
        Ok(PyArray1::from_slice(
            py,
            &self
                .0
                .f()
                .map_err(|e| PyValueError::new_err(e.to_string()))?,
        ))
    }

    /// The axis in the current display unit (`f / multiplier`), derived.
    #[getter]
    fn f_scaled<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyArray1<f64>>> {
        Ok(PyArray1::from_slice(
            py,
            &self
                .0
                .f_scaled()
                .map_err(|e| PyValueError::new_err(e.to_string()))?,
        ))
    }

    /// Angular frequency ω = 2πf (rad/s), derived.
    #[getter]
    fn w<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyArray1<f64>>> {
        Ok(PyArray1::from_slice(
            py,
            &self
                .0
                .w()
                .map_err(|e| PyValueError::new_err(e.to_string()))?,
        ))
    }

    /// The display unit (getter returns the enum, not a string).
    #[getter]
    fn unit(&self) -> PyResult<FrequencyUnit> {
        let unit = self
            .0
            .unit()
            .map_err(|e| PyValueError::new_err(e.to_string()))?;
        Ok(unit.into())
    }

    /// Set the display unit (enum | str, case-insensitive; illegal string
    /// raises `ValueError` quoting the input). Only metadata changes.
    #[setter]
    fn set_unit(&mut self, unit: &Bound<'_, PyAny>) -> PyResult<()> {
        let unit = arg_frequency_unit(unit)?;
        self.0.set_unit(unit);
        Ok(())
    }

    /// Wavelength λ = c / (n × f) in `wl_unit` (enum | str); DC → inf.
    fn wavelength<'py>(
        &self,
        py: Python<'py>,
        wl_unit: &Bound<'_, PyAny>,
        n: f64,
    ) -> PyResult<Bound<'py, PyArray1<f64>>> {
        let wl_unit = arg_wavelength_unit(wl_unit)?;
        Ok(PyArray1::from_slice(
            py,
            &self
                .0
                .wavelength(wl_unit, n)
                .map_err(|e| PyValueError::new_err(e.to_string()))?,
        ))
    }

    /// An independent copy with the same axis and unit.
    fn copy(&self) -> PyResult<Self> {
        self.0
            .copy()
            .map(Self)
            .map_err(|e| PyValueError::new_err(e.to_string()))
    }

    /// Number of frequency points. Raises `ValueError` after `drop()` or on overflow.
    fn npoints(&self) -> PyResult<u32> {
        self.0.npoints().map_err(npoints_err)
    }

    /// `len(f)` — the protocol hook delegating one line to `npoints`.
    fn __len__(&self) -> PyResult<usize> {
        self.npoints().map(|n| n as usize)
    }

    /// The cross-end uniform display string (core `Display`, single source).
    fn __str__(&self) -> String {
        self.0.to_string()
    }

    /// `repr(f)` — same string as `__str__` (design.md D6).
    fn __repr__(&self) -> String {
        self.0.to_string()
    }

    /// Deterministic manual reclamation (the unified cross-end verb).
    /// Idempotent; post-drop access raises `ValueError`.
    fn drop(&mut self) {
        self.0.drop();
    }
}

/// A parsed Touchstone file / pure-data network: the state class holding the
/// frequency axis, interleaved S master data, per-port z0, and metadata.
/// Construction IS parsing — the factories (`from_text`/`from_file`/
/// `from_url`/`from_data`) return a fully validated object or raise
/// `ValueError` quoting the offending input (no bare
/// constructor on any end).
#[cfg_attr(feature = "stub-gen", gen_stub_pyclass(module = "netwave._netwave"))]
#[pyclass]
pub struct Touchstone(CoreTouchstone, bool);

impl Touchstone {
    /// Guard shared by every instance accessor: a dropped shell must not hand
    /// back stale data (memory-lifecycle spec — post-drop access raises
    /// `ValueError`). Already-acquired views stay valid (the buffer is never
    /// cleared; the pyclass owns it and numpy's base reference keeps it alive).
    fn core(&self) -> PyResult<&CoreTouchstone> {
        if self.1 {
            return Err(PyValueError::new_err("Touchstone is dropped"));
        }
        Ok(&self.0)
    }
}

#[cfg_attr(feature = "stub-gen", gen_stub_pymethods)]
#[pymethods]
impl Touchstone {
    /// Pure-data factory (construction only through
    /// `fromX` factories, never a bare constructor): `frequency` is a
    /// `Frequency` object (the axis authority); `data` is a flat interleaved
    /// re/im sequence in domain `parameter`; `z0` a scalar or per-port real;
    /// `parameter` (S/Z/Y/G/H) is required — a silent default S would store
    /// Z data as S.
    #[staticmethod]
    #[pyo3(signature = (frequency, data, z0, parameter, name = "", comments = ""))]
    fn from_data(
        frequency: &Frequency,
        data: &Bound<'_, PyAny>,
        z0: &Bound<'_, PyAny>,
        parameter: &str,
        name: &str,
        comments: &str,
    ) -> PyResult<Self> {
        let data = arg_f64_vec(data)?;
        let z0 = arg_f64_vec(z0)?;
        let parameter = arg_ts_str::<TouchstoneParameter>(parameter)?;
        CoreTouchstone::from_data(&frequency.0, &data, &z0, parameter, name, comments)
            .map(|t| Touchstone(t, false))
            .map_err(ts_err)
    }

    /// Parse Touchstone text. `nports` explicit, else inferred from the
    /// `path` filename grammar; `path`'s stem becomes `name`. The GIL is
    /// released during the parse (the text is moved into the detached
    /// window; a Python str's UTF-8 view needs the GIL to obtain, so it
    /// is owned once up front).
    #[staticmethod]
    #[pyo3(signature = (text, nports = None, path = None))]
    fn from_text(
        py: Python<'_>,
        text: &str,
        nports: Option<usize>,
        path: Option<&str>,
    ) -> PyResult<Self> {
        let owned = text.to_owned();
        let owned_path = path.map(str::to_owned);
        py.detach(move || {
            CoreTouchstone::from_text(&owned, nports, owned_path.as_deref())
                .map(|t| Touchstone(t, false))
                .map_err(ts_err)
        })
    }

    /// Parse raw bytes. `encoding` whitelists `"UTF-8"` and `"ISO-8859-1"`
    /// (case/hyphen-insensitive aliases `utf8`/`latin1`/`latin-1`/
    /// `iso88591`); omit it to guess: strict UTF-8 (BOM stripped) first,
    /// falling back to ISO-8859-1. An explicit `encoding` is an
    /// instruction — decode failures raise, never silently switch encoding.
    /// Accepts `bytes`/`bytearray`/`memoryview` (buffer protocol).
    /// Immutable `bytes` are borrowed in place (no input copy); the mutable
    /// members (`bytearray`/`memoryview`) are copied first — another thread
    /// could rewrite them while the GIL is released.
    #[staticmethod]
    #[pyo3(signature = (bytes, nports = None, path = None, encoding = None))]
    fn from_bytes(
        py: Python<'_>,
        bytes: &Bound<'_, PyAny>,
        nports: Option<usize>,
        path: Option<&str>,
        encoding: Option<&str>,
    ) -> PyResult<Self> {
        let enc = arg_opt_encoding(encoding)?;
        let owned_path = path.map(str::to_owned);
        if let Ok(b) = bytes.cast::<PyBytes>() {
            // Zero-copy borrow: the strong reference inside keeps the
            // immutable object alive across the GIL-released window, so
            // (ptr, len) stays valid and unmutated for the whole parse.
            let borrowed = BorrowedBytes::new(b);
            return py.detach(move || {
                CoreTouchstone::from_bytes(borrowed.as_slice(), nports, owned_path.as_deref(), enc)
                    .map(|t| Touchstone(t, false))
                    .map_err(ts_err)
            });
        }
        let owned = arg_bytes(bytes)?;
        py.detach(move || {
            CoreTouchstone::from_bytes(&owned, nports, owned_path.as_deref(), enc)
                .map(|t| Touchstone(t, false))
                .map_err(ts_err)
        })
    }

    /// Read and parse a file (sync; the GIL is released during I/O). Decoding
    /// follows the core `from_bytes` guess chain (UTF-8 → latin-1);
    /// `nports`/`encoding` behave exactly as in `from_bytes`.
    #[staticmethod]
    #[pyo3(signature = (path, nports = None, encoding = None))]
    fn from_file(
        py: Python<'_>,
        path: &str,
        nports: Option<usize>,
        encoding: Option<&str>,
    ) -> PyResult<Self> {
        let owned = path.to_owned();
        let enc = arg_opt_encoding(encoding)?;
        py.detach(move || {
            CoreTouchstone::from_file(&owned, nports, enc)
                .map(|t| Touchstone(t, false))
                .map_err(ts_err)
        })
    }

    /// Fetch over HTTP and parse (sync; the GIL is released during I/O;
    /// reqwest rustls backend in core). Decoding follows the core
    /// `from_bytes` guess chain — the HTTP `charset` header never
    /// participates; `nports`/`encoding` behave as in `from_bytes`.
    #[staticmethod]
    #[pyo3(signature = (url, nports = None, encoding = None))]
    fn from_url(
        py: Python<'_>,
        url: &str,
        nports: Option<usize>,
        encoding: Option<&str>,
    ) -> PyResult<Self> {
        let owned = url.to_owned();
        let enc = arg_opt_encoding(encoding)?;
        py.detach(move || {
            let rt = tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()
                .map_err(|e| PyValueError::new_err(e.to_string()))?;
            rt.block_on(CoreTouchstone::from_url(&owned, nports, enc))
                .map(|t| Touchstone(t, false))
                .map_err(ts_err)
        })
    }

    /// The stored S master data: zero-copy complex view
    /// `(nfreq, nports, nports)`, `owndata=False` (base = this object).
    #[getter]
    fn s<'py>(slf: PyRef<'py, Self>, py: Python<'py>) -> PyResult<Bound<'py, PyArray3<Complex64>>> {
        let core = slf.core()?;
        let n = core.nports() as usize;
        let nf = core.npoints().map_err(npoints_err)? as usize;
        let ptr = core.s().as_ptr();
        let len = core.s().len();
        // Move the pyclass into the container first, then rebuild the
        // slice from its raw parts: the bytes live exactly as long as
        // the container (the pyclass owns them).
        let obj: Bound<'py, PyAny> = Py::from(slf).into_bound(py).into_any();
        let c: &[Complex64] =
            unsafe { std::slice::from_raw_parts(ptr.cast::<Complex64>(), len / 2) };
        let view = ndarray::ArrayView3::from_shape((nf, n, n), c)
            .map_err(|e| PyValueError::new_err(e.to_string()))?;
        // SAFETY: the base object (the pyclass) outlives the view by
        // numpy's base reference; the frozen layout never reallocates.
        let arr = unsafe { PyArray3::borrow_from_array(&view, obj) };
        Ok(arr)
    }

    /// Z domain, computed fresh: complex `(nfreq, nports, nports)`.
    #[getter]
    fn z<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyArray3<Complex64>>> {
        let core = self.core()?;
        domain_array(py, &core.z(), core.nports() as usize)
    }

    /// Y domain, computed fresh.
    #[getter]
    fn y<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyArray3<Complex64>>> {
        let core = self.core()?;
        domain_array(py, &core.y(), core.nports() as usize)
    }

    /// G domain (2-port only), computed fresh.
    #[getter]
    fn g<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyArray3<Complex64>>> {
        let core = self.core()?;
        let v = core.g().map_err(ts_err)?;
        domain_array(py, &v, core.nports() as usize)
    }

    /// H domain (2-port only), computed fresh.
    #[getter]
    fn h<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyArray3<Complex64>>> {
        let core = self.core()?;
        let v = core.h().map_err(ts_err)?;
        domain_array(py, &v, core.nports() as usize)
    }

    /// The frequency axis in hertz — a fresh COPY (read-only contract).
    #[getter]
    fn f<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyArray1<f64>>> {
        Ok(PyArray1::from_slice(py, &self.core()?.f()))
    }

    /// Per-port reference impedance (the single authority).
    #[getter]
    fn z0<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyArray1<f64>>> {
        Ok(PyArray1::from_slice(py, &self.core()?.z0()))
    }

    /// Replace the reference impedance: len 1 (shared) or len `nports`;
    /// all-equal folds to the shared form. Values must be finite.
    fn set_z0(&mut self, values: Vec<f64>) -> PyResult<()> {
        if self.1 {
            return Err(PyValueError::new_err("Touchstone is dropped"));
        }
        self.0.set_z0(&values).map_err(ts_err)
    }

    /// Replace one port's reference impedance (0-based index).
    fn set_port_z0(&mut self, index: usize, value: f64) -> PyResult<()> {
        if self.1 {
            return Err(PyValueError::new_err("Touchstone is dropped"));
        }
        self.0.set_port_z0(index, value).map_err(ts_err)
    }

    /// Port count.
    #[getter]
    fn nports(&self) -> PyResult<u32> {
        Ok(self.core()?.nports())
    }

    /// Number of frequency points. Raises `ValueError` after `drop()` or on overflow.
    #[getter]
    fn npoints(&self) -> PyResult<u32> {
        self.core()?.npoints().map_err(npoints_err)
    }

    /// `len(ts)` — the protocol hook delegating one line to `npoints`.
    fn __len__(&self) -> PyResult<usize> {
        self.npoints().map(|n| n as usize)
    }

    /// File stem without extension.
    #[getter]
    fn name(&self) -> PyResult<String> {
        Ok(self.core()?.name().to_owned())
    }

    /// Merged `!` comment text.
    #[getter]
    fn comments(&self) -> PyResult<String> {
        Ok(self.core()?.comments().to_owned())
    }

    /// File format version, `"1.0"` / `"1.1"`.
    #[getter]
    fn version(&self) -> PyResult<String> {
        Ok(self.core()?.version().to_owned())
    }

    /// Original parameter domain (metadata), canonical uppercase.
    #[getter]
    fn parameter(&self) -> PyResult<String> {
        Ok(self.core()?.parameter().as_ref().to_owned())
    }

    /// Unified accessor domain × format: RI → complex `(nfreq,n,n)`;
    /// MA/DB → real pairs `(nfreq,n,n,2)` (mag|db, deg). Both arguments
    /// are mandatory — use the `s` property for the zero-copy default.
    fn data<'py>(
        slf: PyRef<'py, Self>,
        py: Python<'py>,
        parameter: &str,
        format: &str,
    ) -> PyResult<Bound<'py, PyAny>> {
        let p = arg_ts_str::<TouchstoneParameter>(parameter)?;
        let f = arg_ts_str::<TouchstoneFormat>(format)?;
        let core = slf.core()?;
        let n = core.nports() as usize;
        let nf = core.npoints().map_err(npoints_err)? as usize;
        if p == TouchstoneParameter::S && f == TouchstoneFormat::RI {
            // Zero-copy: raw parts of the stored body, taken before the
            // pyclass moves into the base object.
            let (ptr, len) = (core.s().as_ptr(), core.s().len());
            let obj: Bound<'py, PyAny> = Py::from(slf).into_bound(py).into_any();
            let c: &[Complex64] =
                unsafe { std::slice::from_raw_parts(ptr.cast::<Complex64>(), len / 2) };
            let view = ndarray::ArrayView3::from_shape((nf, n, n), c)
                .map_err(|e| PyValueError::new_err(e.to_string()))?;
            // SAFETY: the base object (the pyclass) owns the bytes and
            // outlives the view by numpy's base reference.
            let arr = unsafe { PyArray3::borrow_from_array(&view, obj) };
            return Ok(arr.into_any());
        }
        let v = core.data(p, f).map_err(ts_err)?.to_vec();
        match f {
            TouchstoneFormat::RI => domain_array(py, &v, n).map(|a| a.into_any()),
            TouchstoneFormat::MA | TouchstoneFormat::DB => {
                ndarray::Array4::from_shape_vec((nf, n, n, 2), v)
                    .map(|a| a.into_pyarray(py).into_any())
                    .map_err(|e| PyValueError::new_err(e.to_string()))
            }
        }
    }

    /// Render Touchstone text in `parameter`/`format` (shortest-roundtrip
    /// numbers; `#` line uses the stored version). The GIL is released
    /// during rendering (the pyclass borrow flag keeps the object safe from
    /// concurrent mutation for the whole window).
    fn to_text(&self, py: Python<'_>, parameter: &str, format: &str) -> PyResult<String> {
        let p = arg_ts_str::<TouchstoneParameter>(parameter)?;
        let f = arg_ts_str::<TouchstoneFormat>(format)?;
        let inner = self.core()?;
        py.detach(move || inner.to_text(p, f).map_err(ts_err))
    }

    /// Render and encode to `bytes`. `encoding` whitelists `"UTF-8"` and
    /// `"ISO-8859-1"` (same aliases as `from_bytes`); default UTF-8. Chars
    /// beyond U+00FF raise under latin-1 instead of truncating. The GIL is
    /// released during rendering; only the final wrap needs it back.
    #[pyo3(signature = (parameter, format, encoding = None))]
    fn to_bytes(
        &self,
        py: Python<'_>,
        parameter: &str,
        format: &str,
        encoding: Option<&str>,
    ) -> PyResult<Py<PyBytes>> {
        let p = arg_ts_str::<TouchstoneParameter>(parameter)?;
        let f = arg_ts_str::<TouchstoneFormat>(format)?;
        let enc = arg_opt_encoding(encoding)?;
        let inner = self.core()?;
        let bytes = py.detach(move || inner.to_bytes(p, f, enc).map_err(ts_err))?;
        Ok(PyBytes::new(py, &bytes).unbind())
    }

    /// Write to disk (native; GIL released). The filename is corrected by
    /// core `write_path` (extension always `.{P}Np`). `parameter` and
    /// `format` are mandatory; `encoding` matches `to_bytes` (default UTF-8).
    #[pyo3(signature = (path, parameter, format, encoding = None))]
    fn to_file(
        &self,
        py: Python<'_>,
        path: &str,
        parameter: &str,
        format: &str,
        encoding: Option<&str>,
    ) -> PyResult<()> {
        let p = arg_ts_str::<TouchstoneParameter>(parameter)?;
        let f = arg_ts_str::<TouchstoneFormat>(format)?;
        let enc = arg_opt_encoding(encoding)?;
        let owned = path.to_owned();
        let inner = self.core()?;
        py.detach(move || inner.to_file(&owned, p, f, enc).map_err(ts_err))
    }

    /// Path/URL → filename with extension.
    #[staticmethod]
    fn filename_from_path(path: &str) -> String {
        CoreTouchstone::filename_from_path(path)
    }

    /// Filename → stem (Touchstone grammar; no match → whole string).
    #[staticmethod]
    fn name_from_filename(filename: &str) -> String {
        CoreTouchstone::name_from_filename(filename)
    }

    /// Filename → port count (grammar `\.[ghsyz]\d+p`); no match raises
    /// `ValueError` guiding to pass nports explicitly.
    #[staticmethod]
    fn nports_from_filename(filename: &str) -> PyResult<usize> {
        CoreTouchstone::nports_from_filename(filename).map_err(ts_err)
    }

    /// Deterministic manual reclamation (the unified cross-end verb).
    /// Idempotent; post-drop access raises `ValueError`.
    /// RAII (reference counting) is the fallback.
    fn drop(&mut self) {
        self.1 = true;
    }
}

/// Build an owned complex `(nfreq, n, n)` array from interleaved re/im.
fn domain_array<'py>(
    py: Python<'py>,
    v: &[f64],
    n: usize,
) -> PyResult<Bound<'py, PyArray3<Complex64>>> {
    let c: Vec<Complex64> = v
        .as_chunks::<2>()
        .0
        .iter()
        .map(|p| Complex64::new(p[0], p[1]))
        .collect();
    let nf = c.len() / (n * n);
    ndarray::Array3::from_shape_vec((nf, n, n), c)
        .map(|a| a.into_pyarray(py))
        .map_err(|e| PyValueError::new_err(e.to_string()))
}

/// List every frequency unit in canonical spelling, definition order — a thin
/// wrapper over core's pure `frequency_units()` (the vocabulary single-source
/// lives in core; this carries only the binding registration).
#[cfg_attr(feature = "stub-gen", gen_stub_pyfunction(module = "netwave._netwave"))]
#[pyfunction]
fn frequency_units() -> Vec<String> {
    netwave::frequency::frequency_units()
}

/// How many `Frequency` instances are alive — a thin wrapper over core's pure
/// `live_count()` (test witness; logic lives in core).
#[cfg_attr(feature = "stub-gen", gen_stub_pyfunction(module = "netwave._netwave"))]
#[pyfunction]
fn live_count() -> u32 {
    netwave::frequency::live_count()
}

#[pymodule]
#[pyo3(name = "_netwave")]
fn netwave_module(m: &Bound<'_, PyModule>) -> PyResult<()> {
    // Physical constant re-exported from core (ironclad rules 11/12: the
    // value is defined once in core::constants, never hand-copied here).
    m.add("SPEED_OF_LIGHT", netwave::constants::SPEED_OF_LIGHT)?;
    m.add_class::<Frequency>()?;
    m.add_class::<Touchstone>()?;
    m.add_class::<FrequencyUnit>()?;
    m.add_class::<WavelengthUnit>()?;
    m.add_function(wrap_pyfunction!(frequency_units, m)?)?;
    m.add_function(wrap_pyfunction!(live_count, m)?)?;
    Ok(())
}

// Gatherer used by `src/bin/stub_gen.rs` to collect every registered stub
// item and emit `netwave/_netwave.pyi`.
#[cfg(feature = "stub-gen")]
define_stub_info_gatherer!(stub_info);
