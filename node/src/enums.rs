//! Node-side unit enums, mechanically generated at build time from core's
//! enum definitions by `build.rs` (core is the single vocabulary source — never
//! a hand-copied table). The generated bodies live in `OUT_DIR/enums.rs` and
//! are included here; this module owns the imports they reference. These enums
//! are export-only: the binding resolves a `number | string` argument through
//! core's `from_ordinal`/`FromStr`, so the numeric members match core's
//! declaration order (the ordinal JS passes).

use napi_derive::napi;

include!(concat!(env!("OUT_DIR"), "/enums.rs"));
