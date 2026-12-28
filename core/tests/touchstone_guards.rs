//! nports guard contract: `nports >= 1` everywhere, checked stride,
//! no value cap, empty-data files accepted.

use netwave::touchstone::{Touchstone, TouchstoneError, TouchstoneFormat, TouchstoneParameter};

fn rows(nports: usize, npoints: usize) -> String {
    // Minimal RI body: one frequency token + 2·nports² value tokens per row.
    let mut out = String::new();
    for i in 0..npoints {
        out.push_str(&format!("{}.0", i + 1));
        for _ in 0..(2 * nports * nports) {
            out.push_str(" 0.1");
        }
        out.push('\n');
    }
    out
}

#[test]
fn zero_port_filename_is_invalid_not_unmatched() {
    // `.s0p` matches the grammar but the value is illegal.
    let err = Touchstone::from_text("# GHZ S RI R 50\n", None, Some("x.s0p")).unwrap_err();
    match err {
        TouchstoneError::NportsInvalid { filename, nports } => {
            assert_eq!(filename, "x.s0p");
            assert_eq!(nports, 0);
        }
        other => panic!("expected NportsInvalid, got {other}"),
    }
}

#[test]
fn explicit_zero_nports_is_invalid() {
    let err = Touchstone::from_text("# GHZ S RI R 50\n", Some(0), None).unwrap_err();
    match err {
        TouchstoneError::NportsInvalid { filename, nports } => {
            assert_eq!(filename, "");
            assert_eq!(nports, 0);
        }
        other => panic!("expected NportsInvalid, got {other}"),
    }
}

#[test]
fn static_verb_rejects_zero() {
    let err = Touchstone::nports_from_filename("x.s0p").unwrap_err();
    assert!(
        matches!(err, TouchstoneError::NportsInvalid { .. }),
        "{err}"
    );
}

#[test]
fn overflow_filename_errors_without_allocating() {
    // `.s4294967296p`: the stride used to wrap to 1 and accept anything.
    let err = Touchstone::from_text("# GHZ S RI R 50\n", None, Some("x.s4294967296p")).unwrap_err();
    match err {
        TouchstoneError::NportsTooLarge { filename, value } => {
            assert_eq!(filename, "x.s4294967296p");
            assert_eq!(value, "4294967296");
        }
        other => panic!("expected NportsTooLarge, got {other}"),
    }
}

#[test]
fn large_but_representable_nports_with_data_succeeds() {
    // No value cap: 1000 ports with data must parse.
    let text = format!("# GHZ S RI R 50\n{}", rows(1000, 1));
    let ts = Touchstone::from_text(&text, Some(1000), None).unwrap();
    assert_eq!(ts.nports(), 1000);
    assert_eq!(ts.npoints().unwrap(), 1);
}

#[test]
fn filename_inference_accepts_large_port_counts() {
    let text = format!("# GHZ S RI R 50\n{}", rows(1000, 1));
    let ts = Touchstone::from_text(&text, None, Some("/d/x.s1000p")).unwrap();
    assert_eq!(ts.nports(), 1000);
}

#[test]
fn empty_data_file_stays_accepted_on_both_paths() {
    // An option-line-only file is legal on the explicit and inferred paths.
    let explicit = Touchstone::from_text("# GHZ S RI R 50\n", Some(1), None).unwrap();
    assert_eq!(explicit.nports(), 1);
    assert_eq!(explicit.npoints().unwrap(), 0);
    let inferred = Touchstone::from_text("# GHZ S RI R 50\n", None, Some("x.s2p")).unwrap();
    assert_eq!(inferred.nports(), 2);
    assert!(inferred.s().is_empty());
    let out = inferred
        .to_text(TouchstoneParameter::S, TouchstoneFormat::RI)
        .unwrap();
    assert_eq!(out, "# GHZ S RI R 50.0\n");
}

#[test]
fn to_text_rejects_unrepresentable_nports() {
    // The parse side already refuses an overflowing count (same helper).
    let err = Touchstone::from_text(
        &format!("# GHZ S RI R 50\n{}", rows(2, 1)),
        Some(4294967296),
        None,
    )
    .unwrap_err();
    assert!(
        matches!(&err, TouchstoneError::NportsTooLarge { value, .. } if value == "4294967296"),
        "{err}"
    );
}
