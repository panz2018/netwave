//! z0 storage contract: two-state storage, derived version, mutation verbs.

use netwave::touchstone::{Touchstone, TouchstoneError, TouchstoneFormat, TouchstoneParameter};

fn two_port() -> Touchstone {
    Touchstone::from_text("# GHZ S RI R 50\n1.0 1 2 3 4 5 6 7 8", Some(2), None).unwrap()
}

#[test]
fn scalar_r_stays_scalar_version_10() {
    // Single R stores the scalar form; 3 ports -> stride 1+2·9 = 19.
    let row = format!("1.0{}", " 0.1".repeat(2 * 3 * 3));
    let ts = Touchstone::from_text(&format!("# GHZ S RI R 50\n{row}"), Some(3), None).unwrap();
    assert_eq!(ts.version(), "1.0");
    assert_eq!(ts.z0(), vec![50.0, 50.0, 50.0]);
}

#[test]
fn differing_r_stays_per_port_version_11() {
    let ts =
        Touchstone::from_text("# GHZ S RI R 50 45\n1.0 1 2 3 4 5 6 7 8", Some(2), None).unwrap();
    assert_eq!(ts.version(), "1.1");
    assert_eq!(ts.z0(), vec![50.0, 45.0]);
}

#[test]
fn set_z0_whole_group_flips_version_both_ways() {
    let mut ts = two_port();
    assert_eq!(ts.version(), "1.0");
    ts.set_z0(&[50.0, 25.0]).unwrap();
    assert_eq!(ts.version(), "1.1");
    assert_eq!(ts.z0(), vec![50.0, 25.0]);
    ts.set_z0(&[50.0, 50.0]).unwrap();
    assert_eq!(ts.version(), "1.0");
    ts.set_z0(&[75.0]).unwrap();
    assert_eq!(ts.z0(), vec![75.0, 75.0]);
    let err = ts.set_z0(&[1.0, 2.0, 3.0]).unwrap_err();
    assert!(
        matches!(err, TouchstoneError::Z0Shape { len: 3, nports: 2 }),
        "{err}"
    );
    assert!(ts.set_z0(&[f64::NAN, 50.0]).is_err());
    assert!(ts.set_z0(&[f64::INFINITY, 50.0]).is_err());
    assert!(ts.set_z0(&[]).is_err());
}

#[test]
fn set_port_z0_single_port_flips_version() {
    let mut ts = two_port();
    ts.set_port_z0(1, 25.0).unwrap();
    assert_eq!(ts.z0(), vec![50.0, 25.0]);
    assert_eq!(ts.version(), "1.1");
    ts.set_port_z0(1, 50.0).unwrap();
    assert_eq!(ts.version(), "1.0");
    let err = ts.set_port_z0(2, 25.0).unwrap_err();
    assert!(
        matches!(
            err,
            TouchstoneError::PortIndexOutOfRange {
                index: 2,
                nports: 2
            }
        ),
        "{err}"
    );
    assert!(ts.set_port_z0(0, f64::NAN).is_err());
}

#[test]
fn set_z0_does_not_renormalize_s() {
    let mut ts = two_port();
    let before = ts.s().to_vec();
    ts.set_z0(&[50.0, 25.0]).unwrap();
    assert_eq!(ts.s().to_vec(), before);
}

#[test]
fn z_property_follows_current_z0() {
    // 1-port Z file Z=100 with R 50 stores S = 1/3; z() uses the CURRENT z0.
    let mut ts = Touchstone::from_text("# GHZ Z RI R 50\n1.0 100 0", Some(1), None).unwrap();
    assert!((ts.z()[0] - 100.0).abs() < 1e-9);
    ts.set_z0(&[75.0]).unwrap();
    assert!((ts.z()[0] - 150.0).abs() < 1e-9);
}

#[test]
fn to_text_writes_current_z0() {
    let mut ts = Touchstone::from_text("# GHZ S RI R 50\n1.0 0.1 0.2", Some(1), None).unwrap();
    ts.set_port_z0(0, 25.0).unwrap();
    let out = ts
        .to_text(TouchstoneParameter::S, TouchstoneFormat::RI)
        .unwrap();
    assert!(
        out.contains("R 25.0\n"),
        "option line carries new z0: {out}"
    );
    assert_eq!(ts.version(), "1.0");
}

#[test]
fn to_text_writes_per_port_r_when_z0_differs() {
    let ts =
        Touchstone::from_text("# GHZ S RI R 50 45\n1.0 1 2 3 4 5 6 7 8", Some(2), None).unwrap();
    let out = ts
        .to_text(TouchstoneParameter::S, TouchstoneFormat::RI)
        .unwrap();
    assert!(
        out.contains("R 50.0 45.0\n"),
        "option line keeps both R values: {out}"
    );
    assert_eq!(ts.version(), "1.1");
}
