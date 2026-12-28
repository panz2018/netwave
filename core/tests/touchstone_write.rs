//! Write-out contract: `write_path` four shapes, `to_text`
//! roundtrip bit-exactness, stored-version metadata preservation, and
//! native `to_file` landing.

use netwave::touchstone::{Touchstone, TouchstoneEncoding, TouchstoneFormat, TouchstoneParameter};

fn two_port_z() -> Touchstone {
    let text = "# GHZ Z RI R 50\n1.0 50 0 0 0 0 0 50 0";
    Touchstone::from_text(text, Some(2), Some("/tmp/dir/x.s2p")).unwrap()
}

#[test]
fn write_two_port_emits_legacy_order() {
    // Internal storage is row-major (S11, S12, S21, S22); v1.x 2-port
    // files must be written in legacy order (S11, S21, S12, S22).
    // Construct with non-symmetric off-diagonals: S12=5+6j, S21=3+4j.
    let text = "# GHZ S RI R 50\n1.0 1 2 3 4 5 6 7 8";
    let ts = Touchstone::from_text(text, Some(2), None).unwrap();
    // Row-major storage: S11=1+2j, S12=5+6j, S21=3+4j, S22=7+8j.
    assert_eq!(ts.s(), vec![1.0, 2.0, 5.0, 6.0, 3.0, 4.0, 7.0, 8.0]);
    let out = ts
        .to_text(TouchstoneParameter::S, TouchstoneFormat::RI)
        .unwrap();
    // Written data row must be legacy order: S11, S21, S12, S22
    // (ryu renders integer values with a `.0` suffix).
    assert!(
        out.contains("1.0 1.0 2.0 3.0 4.0 5.0 6.0 7.0 8.0"),
        "written 2-port row must be legacy order: {out}"
    );
    // Roundtrip: re-parsing the written text restores row-major storage.
    let back = Touchstone::from_text(&out, Some(2), None).unwrap();
    assert_eq!(ts.s(), back.s(), "roundtrip must be bit-exact");
}

#[test]
fn to_text_roundtrip_bit_exact() {
    let ts = two_port_z();
    let text = ts
        .to_text(TouchstoneParameter::Z, TouchstoneFormat::RI)
        .unwrap();
    let back = Touchstone::from_text(&text, Some(2), None).unwrap();
    assert_eq!(ts.s(), back.s(), "roundtrip must be bit-exact");
    assert_eq!(ts.z0(), back.z0());
    assert_eq!(ts.parameter(), back.parameter());
    assert_eq!(ts.version(), back.version());
}

#[test]
fn to_text_ma_db_roundtrip_within_tol() {
    // RI roundtrips bit-exact (shortest-roundtrip decimal); MA/DB pass
    // through polar<->rectangular transcendental functions, so the bound
    // is a test-local tolerance.
    const TOL: f64 = 1e-12;
    let text = "# GHZ S MA R 50\n1.0 0.5 -30 0.1 170 0.1 170 0.8 -45";
    let ts = Touchstone::from_text(text, Some(2), None).unwrap();
    let ri = ts
        .to_text(TouchstoneParameter::S, TouchstoneFormat::RI)
        .unwrap();
    let back = Touchstone::from_text(&ri, Some(2), None).unwrap();
    assert_eq!(ts.s(), back.s(), "RI roundtrip must be bit-exact");
    for f in [TouchstoneFormat::MA, TouchstoneFormat::DB] {
        let out = ts.to_text(TouchstoneParameter::S, f).unwrap();
        let back = Touchstone::from_text(&out, Some(2), None).unwrap();
        for (a, b) in ts.s().iter().zip(back.s()) {
            assert!(
                (a - b).abs() <= TOL * a.abs().max(1.0),
                "roundtrip via {f:?} within core_tol: {a} vs {b}"
            );
        }
    }
}

#[test]
fn write_folds_all_equal_per_port_r_to_single_r() {
    // Per-port R all equal 50: folds to the scalar form on read, so the
    // written option line carries a single R and version is "1.0";
    // re-parsing is idempotent.
    let text = "# GHZ S MA R 50 50\n1.0 0.5 -30 0.1 170 0.1 170 0.8 -45";
    let ts = Touchstone::from_text(text, Some(2), None).unwrap();
    assert_eq!(ts.version(), "1.0");
    let out = ts
        .to_text(TouchstoneParameter::S, TouchstoneFormat::MA)
        .unwrap();
    assert!(
        out.contains("# GHZ S MA R 50.0\n"),
        "option line must fold to a single R: {out}"
    );
    let back = Touchstone::from_text(&out, Some(2), None).unwrap();
    assert_eq!(back.version(), "1.0");
    assert_eq!(back.z0(), ts.z0());
}

#[test]
fn to_text_domain_conversion_matches_properties() {
    let ts = two_port_z();
    let z_text = ts
        .to_text(TouchstoneParameter::Z, TouchstoneFormat::RI)
        .unwrap();
    // The written Z data must match the z property (both from stored S).
    let back = Touchstone::from_text(&z_text, Some(2), None).unwrap();
    assert_eq!(back.z(), ts.z());
}

#[test]
fn format_number_shortest_roundtrip_extremes() {
    // Values incl. 0, negatives, extremes must roundtrip bit-exact.
    // nports=1 stride=3: freq + re + im per point; distinct frequencies.
    let vals = [0.0, -0.0, 1.0, -1.0, 0.1, 1e-300, 1e300, f64::MIN_POSITIVE];
    let mut text = String::from("# HZ S RI R 50\n");
    for (i, v) in vals.iter().enumerate() {
        text.push_str(&format!("{} {v} {v}\n", i + 1));
    }
    let ts = Touchstone::from_text(&text, Some(1), None).unwrap();
    let out = ts
        .to_text(TouchstoneParameter::S, TouchstoneFormat::RI)
        .unwrap();
    let back = Touchstone::from_text(&out, Some(1), None).unwrap();
    assert_eq!(ts.s(), back.s(), "extreme values must roundtrip bit-exact");
    assert_eq!(ts.f(), back.f());
}

#[test]
fn to_file_lands_with_corrected_name() {
    let dir = std::env::temp_dir().join("netwave_wfile");
    std::fs::create_dir_all(&dir).unwrap();
    let ts = two_port_z();
    ts.to_file(
        dir.join("renamed.s3p").to_str().unwrap(),
        TouchstoneParameter::Z,
        TouchstoneFormat::RI,
        None,
    )
    .unwrap();
    let landed = dir.join("renamed.z2p");
    assert!(landed.exists(), "file must land as renamed.z2p, not .s3p");
    let content = std::fs::read_to_string(&landed).unwrap();
    let back = Touchstone::from_text(&content, Some(2), None).unwrap();
    assert_eq!(ts.s(), back.s());
    std::fs::remove_dir_all(&dir).ok();
}

#[test]
fn to_file_directory_form() {
    let dir = std::env::temp_dir().join("netwave_wfile_dir");
    std::fs::create_dir_all(&dir).unwrap();
    let ts = two_port_z();
    ts.to_file(
        dir.to_str().unwrap(),
        TouchstoneParameter::Z,
        TouchstoneFormat::RI,
        None,
    )
    .unwrap();
    // Extension letter = the object's parameter domain.
    assert!(dir.join("x.z2p").exists());
    std::fs::remove_dir_all(&dir).ok();
}

#[test]
fn to_file_bytes_match_to_bytes() {
    let dir = std::env::temp_dir().join("netwave_tofile_bytes");
    std::fs::create_dir_all(&dir).unwrap();
    let ts = two_port_z();
    let path = dir.join("out.s2p").to_str().unwrap().to_owned();
    ts.to_file(&path, TouchstoneParameter::Z, TouchstoneFormat::RI, None)
        .unwrap();
    let landed = std::fs::read(dir.join("out.z2p")).unwrap();
    let expected = ts
        .to_bytes(TouchstoneParameter::Z, TouchstoneFormat::RI, None)
        .unwrap();
    assert_eq!(landed, expected, "to_file bytes must equal to_bytes");
    std::fs::remove_dir_all(&dir).ok();
}

#[test]
fn to_file_latin1_encoding_alias() {
    let dir = std::env::temp_dir().join("netwave_tofile_latin1");
    std::fs::create_dir_all(&dir).unwrap();
    let text = "! \u{b5}\n# GHZ S RI R 50\n1.0 0.1 -0.2";
    let ts = Touchstone::from_text(text, Some(1), None).unwrap();
    let path = dir.join("out.s1p").to_str().unwrap().to_owned();
    ts.to_file(
        &path,
        TouchstoneParameter::S,
        TouchstoneFormat::RI,
        Some(TouchstoneEncoding::Iso88591),
    )
    .unwrap();
    let landed = std::fs::read(dir.join("out.s1p")).unwrap();
    // µ as single byte 0xB5 (latin-1), not the two-byte UTF-8 sequence.
    assert!(landed.contains(&0xB5), "latin-1 must emit 0xB5 for µ");
    assert!(
        !landed.windows(2).any(|w| w == [0xC2, 0xB5]),
        "must not be UTF-8"
    );
    std::fs::remove_dir_all(&dir).ok();
}

#[test]
fn to_file_char_beyond_latin1_errors() {
    let text = "! \u{4e2d}\n# GHZ S RI R 50\n1.0 0.1 -0.2";
    let ts = Touchstone::from_text(text, Some(1), None).unwrap();
    let err = ts
        .to_file(
            "/tmp/netwave_latin1_fail.s1p",
            TouchstoneParameter::S,
            TouchstoneFormat::RI,
            Some(TouchstoneEncoding::Iso88591),
        )
        .unwrap_err();
    assert!(
        err.to_string().contains("ISO-8859-1"),
        "must quote the encoding: {err}"
    );
}

#[test]
fn to_text_emits_comments() {
    let text = "! first\n! second\n# GHZ S RI R 50\n1.0 0.1 0.2";
    let ts = Touchstone::from_text(text, Some(1), None).unwrap();
    let out = ts
        .to_text(TouchstoneParameter::S, TouchstoneFormat::RI)
        .unwrap();
    assert!(out.starts_with("! first\n! second\n"), "got: {out}");
}

#[test]
fn to_text_gh_on_non_two_port_errors() {
    let text = "# GHZ S RI R 50\n1.0 0.1 0.2";
    let ts = Touchstone::from_text(text, Some(1), None).unwrap();
    let err = ts
        .to_text(TouchstoneParameter::H, TouchstoneFormat::RI)
        .unwrap_err();
    assert!(
        err.to_string().contains('H'),
        "must quote the offending domain: {err}"
    );
}

#[test]
fn to_file_h_on_non_two_port_errors() {
    // The domain/port-count rejection happens inside to_text via
    // the data accessor, so to_file surfaces it before touching disk.
    let text = "# GHZ S RI R 50\n1.0 0.1 0.2";
    let ts = Touchstone::from_text(text, Some(1), None).unwrap();
    let err = ts
        .to_file(
            "/tmp/netwave_h1p.s1p",
            TouchstoneParameter::H,
            TouchstoneFormat::RI,
            None,
        )
        .unwrap_err();
    assert!(
        err.to_string().contains('H'),
        "must quote the offending domain: {err}"
    );
}

#[test]
fn to_file_unwritable_path_errors() {
    // A path whose parent directory does not exist fails at the fs layer
    // and surfaces as a Syntax error quoting the full path.
    let ts = two_port_z();
    let err = ts
        .to_file(
            "/nonexistent-netwave-dir-xyz/out.s2p",
            TouchstoneParameter::Z,
            TouchstoneFormat::RI,
            None,
        )
        .unwrap_err();
    assert!(
        err.to_string().contains("nonexistent-netwave-dir-xyz"),
        "error must quote the failing path: {err}"
    );
}
// ---- write_body engine contract (ryu literals, non-finite, parallel steal) ----

fn text_digest(text: &str) -> String {
    let mut h: u64 = 0xcbf29ce484222325;
    for &b in text.as_bytes() {
        h ^= b as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    format!("{h:016x}")
}

/// A 2-port sweep above the parallel-write threshold.
fn big_sweep_text(n: usize) -> String {
    let mut out = String::from("# GHZ S RI R 50\n");
    for i in 0..n {
        out.push_str(&format!("{i} {i}.5 -{i}.25 0.1 0.2 0.3 0.4 0.5 0.6\n"));
    }
    out
}

#[test]
fn to_text_uses_ryu_literals() {
    // The write engine standardises on ryu shortest-roundtrip: integer-valued
    // numbers carry `.0` and signed zero is `-0.0` (std `to_string` writes
    // `1` / `-0`), so every binding emits byte-identical output.
    let text = "# GHZ S RI R 50\n1.0 -0.0 2.0";
    let ts = Touchstone::from_text(text, Some(1), None).unwrap();
    let out = ts
        .to_text(TouchstoneParameter::S, TouchstoneFormat::RI)
        .unwrap();
    assert!(
        out.contains("-0.0"),
        "negative zero must render `-0.0`: {out}"
    );
    assert!(
        out.contains(" 2.0"),
        "integer data must render `2.0`: {out}"
    );
    assert!(
        out.contains("R 50.0"),
        "option-line R must render `50.0`: {out}"
    );
}

#[test]
fn to_text_nonfinite_roundtrip() {
    // inf/-inf/NaN survive the write engine (ryu `format`, not
    // `format_finite`) and re-parse to the same bits.
    let text = "# GHZ S RI R 50\n1.0 inf -inf\n2.0 NaN 0.5";
    let ts = Touchstone::from_text(text, Some(1), None).unwrap();
    let out = ts
        .to_text(TouchstoneParameter::S, TouchstoneFormat::RI)
        .unwrap();
    assert!(
        out.contains("inf") && out.contains("-inf") && out.contains("NaN"),
        "non-finite literals must survive: {out}"
    );
    let back = Touchstone::from_text(&out, Some(1), None).unwrap();
    let bits = |v: &[f64]| v.iter().map(|x| x.to_bits()).collect::<Vec<_>>();
    assert_eq!(
        bits(ts.s()),
        bits(back.s()),
        "non-finite roundtrip bit-exact"
    );
}

#[test]
fn to_text_parallel_matches_narrowed_affinity_bit_exact() {
    // Above the spawn threshold the write engine steals row blocks across
    // threads; re-run narrowed to one CPU and the rendered bytes must be
    // identical (steal/reorder never changes output order). Skips when
    // `taskset` is unavailable.
    const N: usize = 20_000;
    let corpus = big_sweep_text(N);
    let ts = Touchstone::from_text(&corpus, Some(2), None).unwrap();
    let render = || {
        text_digest(
            &ts.to_text(TouchstoneParameter::S, TouchstoneFormat::RI)
                .unwrap(),
        )
    };
    let wide = render();
    if std::env::var_os("NETWAVE_NARROWED_WRITE").is_some() {
        println!("NETWAVE_WRITE_DIGEST {wide}");
        return;
    }
    let probe = std::process::Command::new("taskset")
        .arg("-c")
        .arg("0")
        .arg("--version")
        .output();
    if probe.is_err() {
        eprintln!("taskset unavailable, skipping the narrowed-write comparison");
        return;
    }
    let exe = std::env::current_exe().unwrap();
    let out = std::process::Command::new("taskset")
        .arg("-c")
        .arg("0")
        .arg(&exe)
        .args([
            "to_text_parallel_matches_narrowed_affinity_bit_exact",
            "--exact",
            "--nocapture",
        ])
        .env("NETWAVE_NARROWED_WRITE", "1")
        .output()
        .expect("narrowed re-run");
    let stdout = String::from_utf8_lossy(&out.stdout).into_owned();
    let narrow = stdout
        .split_whitespace()
        .skip_while(|t| *t != "NETWAVE_WRITE_DIGEST")
        .nth(1)
        .unwrap_or_else(|| panic!("child printed no digest: {stdout:?}"))
        .to_owned();
    assert_eq!(
        wide, narrow,
        "one-CPU write must match the wide write bit-exactly"
    );
}

#[test]
fn to_text_domain_format_matrix_deterministic() {
    // Every (domain, format) renders deterministically; RI re-parses to the
    // same stored body (MA/DB pass through transcendentals, tolerance-tested
    // elsewhere).
    let ts = two_port_z();
    for p in [
        TouchstoneParameter::S,
        TouchstoneParameter::Z,
        TouchstoneParameter::Y,
        TouchstoneParameter::G,
        TouchstoneParameter::H,
    ] {
        for f in [
            TouchstoneFormat::RI,
            TouchstoneFormat::MA,
            TouchstoneFormat::DB,
        ] {
            let a = ts
                .to_text(p, f)
                .unwrap_or_else(|e| panic!("{p:?}/{f:?}: {e}"));
            let b = ts.to_text(p, f).unwrap();
            assert_eq!(a, b, "{p:?}/{f:?} must be deterministic");
        }
        let ri = ts.to_text(p, TouchstoneFormat::RI).unwrap();
        let back = Touchstone::from_text(&ri, Some(2), None).unwrap();
        assert_eq!(
            back.data(p, TouchstoneFormat::RI).unwrap().as_ref(),
            ts.data(p, TouchstoneFormat::RI).unwrap().as_ref(),
            "{p:?} RI roundtrip must be lossless"
        );
    }
}

// ---- to_file streaming contract (fused transform, handle close on error) ----

#[test]
fn to_file_z_domain_matches_full_path_bytes() {
    // fused-transform: to_file(Z) bytes must equal the full-materialization
    // path (to_text(Z)) byte-for-byte, above the parallel-write threshold.
    let dir = std::env::temp_dir().join("netwave_tofile_fused");
    std::fs::create_dir_all(&dir).unwrap();
    let ts = Touchstone::from_text(&big_sweep_text(20_000), Some(2), None).unwrap();
    let path = dir.join("out.s2p").to_str().unwrap().to_owned();
    ts.to_file(&path, TouchstoneParameter::Z, TouchstoneFormat::RI, None)
        .unwrap();
    let landed = std::fs::read(dir.join("out.z2p")).unwrap();
    let expected = ts
        .to_text(TouchstoneParameter::Z, TouchstoneFormat::RI)
        .unwrap();
    assert_eq!(
        landed,
        expected.as_bytes(),
        "fused write must match the full path byte-for-byte"
    );
    std::fs::remove_dir_all(&dir).ok();
}

#[test]
fn fused_rows_match_data_accessor_bit_exact_all_domains_formats() {
    // The fused per-row transform must produce exactly the numbers the
    // full-materialization `data()` path yields (after the 2-port written
    // order swap), for every domain × format above the parallel threshold.
    let ts = Touchstone::from_text(&big_sweep_text(20_000), Some(2), None).unwrap();
    for p in [
        TouchstoneParameter::S,
        TouchstoneParameter::Z,
        TouchstoneParameter::Y,
        TouchstoneParameter::G,
        TouchstoneParameter::H,
    ] {
        for f in [
            TouchstoneFormat::RI,
            TouchstoneFormat::MA,
            TouchstoneFormat::DB,
        ] {
            let mut expected = ts.data(p, f).unwrap().into_owned();
            for blk in expected.chunks_mut(8) {
                blk.swap(2, 4);
                blk.swap(3, 5);
            }
            let out = ts.to_text(p, f).unwrap();
            let got: Vec<f64> = out
                .lines()
                .skip_while(|l| !l.starts_with("#"))
                .skip(1)
                .flat_map(|l| {
                    l.split_whitespace()
                        .skip(1)
                        .map(|t| t.parse::<f64>().unwrap())
                })
                .collect();
            assert_eq!(got.len(), expected.len(), "{p:?}/{f:?}: row count");
            for (i, (g, e)) in got.iter().zip(&expected).enumerate() {
                assert_eq!(
                    g.to_bits(),
                    e.to_bits(),
                    "{p:?}/{f:?} value {i}: fused render must be bit-exact vs data()"
                );
            }
        }
    }
}

#[cfg(unix)]
#[test]
fn to_file_error_in_readonly_dir_leaves_path_reusable() {
    use std::os::unix::fs::PermissionsExt;
    // handle-close-on-error: after a write error the handle must be closed
    // (RAII), so restoring writability lets the same path be rewritten.
    let dir = std::env::temp_dir().join("netwave_tofile_ro");
    std::fs::create_dir_all(&dir).unwrap();
    std::fs::set_permissions(&dir, std::fs::Permissions::from_mode(0o500)).unwrap();
    let ts = Touchstone::from_text("# GHZ S RI R 50\n1.0 0.1 0.2", Some(1), None).unwrap();
    let path = dir.join("out.s1p").to_str().unwrap().to_owned();
    let err = ts
        .to_file(&path, TouchstoneParameter::S, TouchstoneFormat::RI, None)
        .unwrap_err();
    assert!(
        err.to_string().contains("out"),
        "error quotes the path: {err}"
    );
    std::fs::set_permissions(&dir, std::fs::Permissions::from_mode(0o700)).unwrap();
    ts.to_file(&path, TouchstoneParameter::S, TouchstoneFormat::RI, None)
        .expect("rewrite after the error must succeed");
    std::fs::remove_file(dir.join("out.s1p")).expect("delete after rewrite must succeed");
    std::fs::remove_dir_all(&dir).ok();
}

#[test]
fn to_file_latin1_error_leaves_path_reusable() {
    // CharNotLatin1 fires before the first data byte; the same path must be
    // immediately rewritable and deletable afterwards (no handle lingers).
    let dir = std::env::temp_dir().join("netwave_tofile_latin1_reuse");
    std::fs::create_dir_all(&dir).unwrap();
    let bad =
        Touchstone::from_text("! \u{4e2d}\n# GHZ S RI R 50\n1.0 0.1 0.2", Some(1), None).unwrap();
    let path = dir.join("out.s1p").to_str().unwrap().to_owned();
    bad.to_file(
        &path,
        TouchstoneParameter::S,
        TouchstoneFormat::RI,
        Some(TouchstoneEncoding::Iso88591),
    )
    .unwrap_err();
    let good = Touchstone::from_text("# GHZ S RI R 50\n1.0 0.1 0.2", Some(1), None).unwrap();
    good.to_file(
        &path,
        TouchstoneParameter::S,
        TouchstoneFormat::RI,
        Some(TouchstoneEncoding::Iso88591),
    )
    .expect("rewrite after the latin1 error must succeed");
    std::fs::remove_file(dir.join("out.s1p")).expect("delete must succeed");
    std::fs::remove_dir_all(&dir).ok();
}
