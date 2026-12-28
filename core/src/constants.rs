//! Physical constants: the single definition site, shared by every binding.
//!
//! Bindings re-export these names (Python `netwave.constants`, TS named
//! export) and MUST NOT copy the numeric literals (ironclad rules 11/12:
//! one definition, one name).

/// Speed of light in vacuum, metres per second.
///
/// Exact by SI definition: the metre is defined by fixing the speed of
/// light at exactly 299 792 458 m/s (SI Brochure, 9th edition). Being an
/// integer below 2^53, the value is representable bit-exactly in f64, so
/// every cross-end comparison of this constant is `==`, never a tolerance.
pub const SPEED_OF_LIGHT: f64 = 299_792_458.0;

/// s-body byte budget for the parse guard, or `None` for no budget. The
/// single definition site: wasm32 builds (feature `wasm-budget`, enabled by
/// the browser crate) cap the s body at 2.5 GiB inside the 4 GiB linear
/// memory; native builds carry no ceiling and never raise
/// [`TouchstoneError::MemoryBudgetExceeded`](crate::touchstone::TouchstoneError::MemoryBudgetExceeded).
/// Raise the constant when wasm64 matures (ruling).
pub const S_BODY_BUDGET_BYTES: Option<u64> = if cfg!(feature = "wasm-budget") {
    Some(2_500_000_000)
} else {
    None
};
