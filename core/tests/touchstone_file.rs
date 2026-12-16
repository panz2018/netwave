//! File-boundary contract: `from_file` reads bytes and decodes through the
//! same guess chain as `from_bytes` (UTF-8 strict → latin-1 fallback), so a
//! latin-1 file parses instead of erroring.

use netwave::touchstone::Touchstone;

/// Minimal 1-port body, ASCII only.
const BODY_1P: &[u8] = b"# GHZ S RI R 50\n1.0 0.1 -0.2\n2.0 0.3 -0.4\n";

fn latin1_bytes() -> Vec<u8> {
    // `! µ` — micro sign as the single byte 0xB5 (latin-1), NOT valid UTF-8.
    let mut v = vec![b'!', b' ', 0xB5, b'\n'];
    v.extend_from_slice(BODY_1P);
    v
}

fn utf8_bytes() -> Vec<u8> {
    // Same content encoded UTF-8: µ = 0xC2 0xB5.
    let mut v = b"! \xc2\xb5\n".to_vec();
    v.extend_from_slice(BODY_1P);
    v
}

#[test]
fn from_file_parses_utf8() {
    let dir = std::env::temp_dir().join("netwave_from_file_utf8");
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join("dut.s1p");
    std::fs::write(&path, utf8_bytes()).unwrap();
    let ts = Touchstone::from_file(path.to_str().unwrap(), None, None).unwrap();
    assert_eq!(ts.comments(), "\u{b5}");
    assert_eq!(ts.s(), vec![0.1, -0.2, 0.3, -0.4]);
    assert_eq!(ts.name(), "dut");
    std::fs::remove_dir_all(&dir).ok();
}

#[test]
fn from_file_guesses_latin1_when_utf8_invalid() {
    // The whole point of routing through from_bytes: a latin-1 file parses
    // via the guess chain instead of erroring on strict UTF-8.
    let dir = std::env::temp_dir().join("netwave_from_file_latin1");
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join("dut.s1p");
    std::fs::write(&path, latin1_bytes()).unwrap();
    let ts = Touchstone::from_file(path.to_str().unwrap(), None, None).unwrap();
    assert_eq!(ts.comments(), "\u{b5}");
    assert_eq!(ts.s(), vec![0.1, -0.2, 0.3, -0.4]);
    std::fs::remove_dir_all(&dir).ok();
}

#[test]
fn from_file_missing_path_errors() {
    let err =
        Touchstone::from_file("/nonexistent-netwave-dir-xyz/absent.s1p", None, None).unwrap_err();
    assert!(
        err.to_string().contains("absent.s1p"),
        "error must quote the failing path: {err}"
    );
}

#[test]
fn from_file_explicit_utf8_rejects_latin1_without_fallback() {
    // An explicit encoding is an instruction (same contract as from_bytes):
    // no silent latin-1 fallback.
    let dir = std::env::temp_dir().join("netwave_from_file_explicit_utf8");
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join("dut.s1p");
    std::fs::write(&path, latin1_bytes()).unwrap();
    let err = Touchstone::from_file(
        path.to_str().unwrap(),
        None,
        Some(netwave::touchstone::TouchstoneEncoding::Utf8),
    )
    .unwrap_err();
    assert!(
        err.to_string().contains("UTF-8"),
        "error must name the requested encoding: {err}"
    );
    std::fs::remove_dir_all(&dir).ok();
}

#[test]
fn from_file_explicit_nports_overrides_filename() {
    // The filename grammar says 2 ports; the explicit nports wins and the
    // 1-port body parses (same precedence as from_bytes).
    let dir = std::env::temp_dir().join("netwave_from_file_explicit_nports");
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join("dut.s2p");
    std::fs::write(&path, BODY_1P).unwrap();
    let ts = Touchstone::from_file(path.to_str().unwrap(), Some(1), None).unwrap();
    assert_eq!(ts.nports(), 1);
    assert_eq!(ts.name(), "dut");
    std::fs::remove_dir_all(&dir).ok();
}
