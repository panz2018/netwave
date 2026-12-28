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
        matches!(&err, netwave::touchstone::TouchstoneError::Io { context, .. }
            if context.contains("absent.s1p")),
        "a missing path is an IO error quoting the failing path: {err}"
    );
}

#[test]
fn from_file_empty_file_reports_missing_option_line() {
    // An empty file has no `#` option line: a parse error, never a panic.
    let dir = std::env::temp_dir().join("netwave_from_file_empty");
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join("empty.s1p");
    std::fs::write(&path, b"").unwrap();
    let err = Touchstone::from_file(path.to_str().unwrap(), None, None).unwrap_err();
    assert!(
        matches!(err, netwave::touchstone::TouchstoneError::MissingOptionLine),
        "empty file must report MissingOptionLine, got: {err}"
    );
    std::fs::remove_dir_all(&dir).ok();
}

#[test]
fn from_file_releases_the_file_after_parsing() {
    // After `from_file` returns no handle may remain: the same path deletes
    // immediately (on Windows a live mmap would block the delete).
    let dir = std::env::temp_dir().join("netwave_from_file_release");
    std::fs::create_dir_all(&dir).unwrap();
    let path = dir.join("dut.s1p");
    std::fs::write(&path, utf8_bytes()).unwrap();
    let ts = Touchstone::from_file(path.to_str().unwrap(), None, None).unwrap();
    assert_eq!(ts.npoints().unwrap(), 2);
    std::fs::remove_file(&path).expect("file must be deletable right after parsing");
    std::fs::write(&path, utf8_bytes()).expect("the same path must be writable again");
    std::fs::remove_dir_all(&dir).ok();
}

/// A sweep well above the parallel threshold, shuffled so the sort path
/// runs too. Deterministic LCG + Fisher-Yates: every frequency exactly once.
fn big_shuffled_sweep(n: usize) -> Vec<u8> {
    let mut out = b"# GHZ S RI R 50\n".to_vec();
    let mut state = 0x2545F4914F6CDD1Du64;
    let mut next = move || {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        state
    };
    let mut order: Vec<usize> = (0..n).collect();
    for i in (1..n).rev() {
        let j = (next() % (i as u64 + 1)) as usize;
        order.swap(i, j);
    }
    for i in order {
        out.extend_from_slice(format!("{i} {i} -{i}\n").as_bytes());
    }
    out
}

fn parse_digest(bytes: &[u8]) -> String {
    let ts = Touchstone::from_bytes(bytes, Some(1), None, None).unwrap();
    let mut h: u64 = 0xcbf29ce484222325;
    for v in ts.f().iter().chain(ts.s()) {
        h ^= v.to_bits();
        h = h.wrapping_mul(0x100000001b3);
    }
    format!("{h:016x}")
}

#[test]
fn parse_parallel_matches_narrowed_affinity_bit_exact() {
    // The thread count comes from the hardware: re-run this exact test
    // narrowed to one CPU with `taskset`; the parse digest must match.
    // Skips when `taskset` is unavailable (non-Linux dev boxes).
    const N: usize = 20_000;
    let corpus = big_shuffled_sweep(N);
    let wide = parse_digest(&corpus);
    if std::env::var_os("NETWAVE_NARROWED_PARSE").is_some() {
        // Child process (already narrowed): report the digest.
        println!("NETWAVE_PARSE_DIGEST {wide}");
        return;
    }
    let probe = std::process::Command::new("taskset")
        .arg("-c")
        .arg("0")
        .arg("--version")
        .output();
    if probe.is_err() {
        eprintln!("taskset unavailable, skipping the narrowed-affinity comparison");
        return;
    }
    // The child re-runs this test pinned to one CPU (narrowed
    // available_parallelism); its digest must equal the wide digest.
    let exe = std::env::current_exe().unwrap();
    let out = std::process::Command::new("taskset")
        .arg("-c")
        .arg("0")
        .arg(&exe)
        .args([
            "parse_parallel_matches_narrowed_affinity_bit_exact",
            "--exact",
            "--nocapture",
        ])
        .env("NETWAVE_NARROWED_PARSE", "1")
        .output()
        .expect("narrowed re-run");
    let stdout = String::from_utf8_lossy(&out.stdout).into_owned();
    let stderr = String::from_utf8_lossy(&out.stderr).into_owned();
    // The digest lands on the libtest status line, not at a line start.
    let narrow = stdout
        .split_whitespace()
        .skip_while(|t| *t != "NETWAVE_PARSE_DIGEST")
        .nth(1)
        .unwrap_or_else(|| {
            panic!(
                "child printed no digest (status {:?}): stdout={stdout:?} stderr={stderr:?}",
                out.status
            )
        })
        .to_owned();
    assert_eq!(
        wide, narrow,
        "one-CPU parse must match the wide parse bit-exactly"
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
