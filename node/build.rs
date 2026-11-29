//! Build step: generate the node-side `#[napi]` unit enums from core's enum
//! definitions. Core is the single vocabulary source (workspace-layout spec);
//! this is a mechanical extraction at build time, never a hand-copied table —
//! the same pattern as `python/build.rs`. The generated enums live in this
//! crate (the orphan rule forbids attaching `#[napi]` to core's types from
//! here) and are export-only: the binding resolves a `number | string`
//! argument through core's `from_ordinal`/`FromStr`, so the enum members are
//! the numeric ordinals JS passes, matching core's declaration order.

use std::path::{Path, PathBuf};
use std::{env, fs};

/// Read the variant names (declaration order) of a `pub enum NAME { … }` block.
/// Only bare `Variant,` lines count: doc comments and attributes are skipped,
/// so the list tracks the enum body exactly as core declares it.
fn read_variants(src: &str, name: &str) -> Vec<String> {
    let open = format!("pub enum {name} {{");
    let start = src
        .find(&open)
        .unwrap_or_else(|| panic!("build.rs: enum {name} not found in core/src/frequency.rs"));
    let body = &src[start + open.len()..];
    let close = body.find('}').expect("build.rs: unterminated enum body");
    let block = &body[..close];
    let variants: Vec<String> = block
        .lines()
        .map(|line| line.trim())
        .filter_map(|line| {
            let head = line.trim_end_matches(',').trim();
            let is_ident = !head.is_empty()
                && head != line.trim_start_matches('/')
                && head.chars().all(|c| c.is_alphanumeric() || c == '_')
                && !head.starts_with('#')
                && !head.starts_with('/');
            if is_ident {
                Some(head.to_owned())
            } else {
                None
            }
        })
        .collect();
    assert!(
        !variants.is_empty(),
        "build.rs: enum {name} has no variants"
    );
    variants
}

/// Emit one `#[napi]` enum. napi numbers members by declaration order, so the
/// JS enum value equals core's `from_ordinal` index — the binding passes that
/// ordinal straight to core, no per-variant mapping table.
fn emit_enum(name: &str, variants: &[String]) -> String {
    let decl = variants
        .iter()
        .enumerate()
        .map(|(i, v)| format!("    {v} = {i},"))
        .collect::<Vec<_>>()
        .join("\n");
    format!("#[napi]\n#[allow(non_camel_case_types)]\npub enum {name} {{\n{decl}\n}}\n")
}

fn main() {
    println!("cargo:rerun-if-changed=../core/src/frequency.rs");
    napi_build::setup();

    let core_src = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../core/src/frequency.rs");
    let core_src = Path::new(&core_src);
    let src = fs::read_to_string(core_src)
        .unwrap_or_else(|e| panic!("build.rs: cannot read {}: {e}", core_src.display()));

    let frequency = emit_enum("FrequencyUnit", &read_variants(&src, "FrequencyUnit"));
    let wavelength = emit_enum("WavelengthUnit", &read_variants(&src, "WavelengthUnit"));

    let out = PathBuf::from(env::var_os("OUT_DIR").expect("OUT_DIR")).join("enums.rs");
    fs::write(
        &out,
        format!(
            "// GENERATED at build time from core/src/frequency.rs — do not edit.\n\
             // Included by `src/enums.rs`, which provides the imports.\n\n\
             {frequency}\n{wavelength}"
        ),
    )
    .expect("build.rs: cannot write enums.rs");
}
