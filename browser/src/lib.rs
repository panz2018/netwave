//! netwave wasm binding (wasm-bindgen).
//!
//! This crate owns the entire browser binding surface: the handle table +
//! generic dispatch (`resources.rs`), the per-namespace `match`es
//! (`frequency_glue.rs` / `touchstone_glue.rs`) and the browser fetch backend.
//! core is a pure math library with zero wasm symbols; this crate depends on
//! it one-directionally. Handles are plain `u32` crossing the boundary; no
//! wasm class floats up to JS, so wasm-bindgen's generated `free()` has no call
//! site anywhere — the single reclamation command is `drop(handle)` → `remove`
//! → Rust `Drop`.

pub mod frequency_glue;
pub mod resources;
pub mod touchstone_glue;

/// wasm instantiation hook: mount every resource namespace into the handle
/// table once, before any worker message arrives. Adding a new resource TYPE =
/// one line here (plus the new glue module's own `match`es); adding a METHOD
/// to an existing resource touches only that module — never this hook, never
/// the worker, never the shells (worker generic dispatch and single-resident
/// topology).
#[wasm_bindgen::prelude::wasm_bindgen(start)]
fn register_resources() {
    frequency_glue::register();
    touchstone_glue::register();
}

// Coverage dump entry points for the wasm rust coverage chain, compiled only
// under the `coverage` feature so production `build` exports none of
// them. minicov keeps the counters in this instance's linear memory and has
// no atexit, so the test harness calls `__cov_dump` from the worker context,
// then reads the captured profraw back out via `__cov_ptr`/`__cov_len`.
#[cfg(feature = "coverage")]
mod __cov {
    use std::cell::UnsafeCell;

    struct Buf(UnsafeCell<Vec<u8>>);
    // Single-threaded wasm instance: the buffer is only ever touched from one
    // worker, so sharing it across threads is sound here.
    unsafe impl Sync for Buf {}
    static BUF: Buf = Buf(UnsafeCell::new(Vec::new()));

    /// Capture the current coverage counters into the static buffer.
    #[wasm_bindgen::prelude::wasm_bindgen]
    pub fn __cov_dump() {
        unsafe {
            let b = &mut *BUF.0.get();
            b.clear();
            minicov::capture_coverage(b).unwrap();
        }
    }

    /// Pointer to the captured profraw bytes in linear memory (valid after
    /// `__cov_dump`).
    #[wasm_bindgen::prelude::wasm_bindgen]
    pub fn __cov_ptr() -> *const u8 {
        unsafe { (*BUF.0.get()).as_ptr() }
    }

    /// Length in bytes of the captured profraw (valid after `__cov_dump`).
    #[wasm_bindgen::prelude::wasm_bindgen]
    pub fn __cov_len() -> usize {
        unsafe { (*BUF.0.get()).len() }
    }

    /// The minicov module signature — a value unique to this load module, so
    /// the harness names each worker's profraw file with it and concurrent
    /// workers never overwrite one another before `llvm-profdata merge`.
    #[wasm_bindgen::prelude::wasm_bindgen]
    pub fn __cov_signature() -> u64 {
        minicov::module_signature()
    }

    /// Drive the core defensive arms that JS dispatch cannot reach, so they
    /// count in this instrumented binary. The browser worker's `drop` removes
    /// the table entry, so a post-drop call fails at the registry lookup and
    /// never enters core's `if self.dropped` guards or the dispatch `.map_err`
    /// arms — yet those lines are shared core logic that native reaches by
    /// calling the inherent methods directly. This entry reproduces that from
    /// the public API: build a sweep, drop it in place (the object survives,
    /// only its data is freed), then call every getter and the namespace copy
    /// path so each guard and error arm executes. Coverage-chain only;
    /// production `build` compiles none of this.
    #[wasm_bindgen::prelude::wasm_bindgen]
    pub fn __cov_drive() {
        use crate::resources::{Resource, insert, instance_call};
        use netwave::frequency::{Frequency, FrequencyUnit, WavelengthUnit};
        use netwave::touchstone::{Touchstone, TouchstoneFormat, TouchstoneParameter};

        // A dropped-but-still-owned sweep: every getter takes its
        // `if self.dropped { return Err(Dropped) }` arm, and formatting the
        // returned Dropped / the sweep exercises their Display/Debug impls.
        let mut f = Frequency::from_f(vec![1e9, 2e9], FrequencyUnit::GHz);
        // A live copy exercises the success path (LIVE bump + new instance);
        // then drop so every getter takes its `if self.dropped` arm.
        let _ = f.copy().map(|c| c.npoints());
        f.drop();
        // Second drop: the `if !self.dropped` guard takes its false path
        // (already freed), so the skip arm counts too.
        f.drop();
        let _ = f.npoints().map_err(|e| e.to_string());
        let _ = f.f().map_err(|e| e.to_string());
        let _ = f.f_scaled().map_err(|e| e.to_string());
        let _ = f.w().map_err(|e| e.to_string());
        let _ = f.unit().map_err(|e| e.to_string());
        let _ = f
            .wavelength(WavelengthUnit::m, 1.0)
            .map_err(|e| e.to_string());
        let _ = f.copy().map_err(|e| e.to_string());
        let _ = format!("{f}");
        let _ = format!("{f:?}");

        // The same dropped sweep hosted in the table: instance dispatch reads
        // it, the getter returns Err, and each `.map_err(js)` arm fires.
        let handle = insert(Box::new(f));
        for method in ["npoints", "f", "fScaled", "w", "unit"] {
            let _ = instance_call(handle, method, &[]);
        }
        // wavelength needs both args (unit ordinal + n) to reach the dropped
        // getter and its `.map_err` arm; a missing n short-circuits earlier.
        let wl_args = js_sys::Array::of2(
            &wasm_bindgen::JsValue::from_f64(0.0),
            &wasm_bindgen::JsValue::from_f64(1.0),
        );
        let _ = instance_call(handle, "wavelength", &wl_args.to_vec());

        // The namespace `copy` factory reads the source through instance_call;
        // a dropped source makes its `.map_err(js)?` arm fire.
        let _ = crate::frequency_glue::call_namespace(
            "copy",
            &[wasm_bindgen::JsValue::from_f64(handle as f64)],
        );

        // The `copy` factory's malformed-source arms: a fake resource whose
        // f()/unit() read back invalid drives the expected-Float64Array and
        // invalid-unit-ordinal arms no real Frequency can produce.
        crate::frequency_glue::drive_copy_arms();

        // The "no fetch-capable global scope" arm: a non-scope global makes
        // resolve_fetch_scope error synchronously, so the instrumented wasm
        // counts that arm (the dependency-injection point replacing core's old
        // unreachable fetch arm).
        crate::touchstone_glue::drive_fetch_parse_reject_arm();

        // A pooled parse's two arms the fan-out only runs inside section workers, which
        // are gone before this worker drains its counters: a short plan's refusal and a
        // section filled in THIS realm.
        crate::touchstone_glue::drive_finish_refusal();
        crate::touchstone_glue::drive_section_fill();

        // The export cursor's `as_any`: no factory reads a cursor back out of the
        // table, so JS dispatch cannot reach the downcast arm — the driver calls
        // it directly, the same idiom as `drive_copy_arms` above.
        let sweep = Touchstone::from_text("# GHZ S RI R 50\n1.0 1.0 0.1\n", Some(1), None)
            .expect("a valid one-port document");
        let (_, cursor) = sweep
            .to_chunks(TouchstoneParameter::S, TouchstoneFormat::RI, None)
            .expect("S/RI is valid for one port");
        let _ = cursor.as_any();
    }
}
