//! Chunked-input parse contract: the incremental parser MUST reproduce
//! [`Touchstone::from_bytes`] bit-for-bit for every document shape — the ragged
//! rows pass 1 rewrites (several blocks on one row, one block across rows) and
//! the wide ones whose bytes force the encoding-aware split — at every chunk
//! boundary. No restart, no fallback. The oracle is `from_bytes` on the whole
//! buffer, so error variants and precedence are compared too, not only good ones.

use netwave::touchstone::{Touchstone, TouchstoneEncoding, TouchstoneStreamParser};

struct Case {
    /// What the corpus is, for assertion messages.
    what: &'static str,
    bytes: &'static [u8],
    nports: Option<usize>,
    path: Option<&'static str>,
}

const CLEAN_1P: &[u8] = b"# GHZ S RI R 50\n1.0 0.1 -0.2\n2.0 0.3 -0.4";
const TWO_BLOCKS_ONE_ROW: &[u8] = b"# GHZ S RI R 50\n1.0 0.1 -0.2 2.0 0.3 -0.4";
const ONE_BLOCK_THREE_ROWS: &[u8] = b"# GHZ S MA R 50\n1.0 0.5 -30 0.6\n-40 0.7\n-50";
const COMMENTS_INTERLEAVED: &[u8] =
    b"! head\n# GHZ S RI R 50\n!\n1.0 0.1 -0.2\n! mid\n2.0 0.3 -0.4\n";
const CRLF_AND_TABS: &[u8] = b"# GHZ\tS RI R 50\r\n1.0\t0.1 -0.2 \r\n2.0 0.3\t-0.4\r\n";
const SCIENTIFIC_AND_ODD_NUMBERS: &[u8] =
    b"# MHZ S RI R 50\n1.5e-3 +0.25 -0.5E-1\n-inf 1 -1\nNaN 0 0\n";
const LATIN1_COMMENT: &[u8] = b"# GHZ S RI R 50\n! caf\xe9 r\xe9sum\xe9\n1.0 0.1 -0.2";
const UTF8_COMMENT: &[u8] =
    b"# GHZ S RI R 50\n! caf\xC3\xA9 \xE6\xB8\xA9\xE5\xBA\xA6 20\xC2\xB0C\n1.0 0.1 -0.2";
const BOM_CLEAN: &[u8] = b"\xEF\xBB\xBF# GHZ S RI R 50\n1.0 0.1 -0.2";
const BOM_LATE_INVALID: &[u8] = b"\xEF\xBB\xBF# GHZ S RI R 50\n! ok\n1.0 0.1 -0.2\n! \xFF tail";
const LATE_INVALID_BYTE: &[u8] =
    b"# GHZ S RI R 50\n! early caf\xc3\xa9\n1.0 0.1 -0.2\n! late \xE9 end";
const NO_OPTION_LINE: &[u8] = b"1.0 0.1 -0.2\n2.0 0.3 -0.4";
const BAD_OPTION_LINE: &[u8] = b"# GHZ S RI R abc\n1.0 0.1 -0.2";
const BAD_DATA_TOKEN: &[u8] = b"# GHZ S RI R 50\n1.0 x -0.2\n3.0 0.5 -0.6";
const NON_ASCII_DATA_ROW: &[u8] = b"# GHZ S RI R 50\n1.0 0,1 -0.2\xc3\xa9\n";
const NOT_DIVISIBLE: &[u8] = b"# GHZ S RI R 50\n1.0 0.1 -0.2\n2.0 0.3\n";
const LATER_OPTION_LINES_IGNORED: &[u8] = b"# GHZ S RI R 50\n# MHZ Y MA R 75\n1.0 0.1 -0.2";
const DATA_BEFORE_OPTION: &[u8] = b"1.0 0.1 -0.2\n# GHZ S RI R 50\n2.0 0.3 -0.4";
const BLANK_AND_WS_LINES: &[u8] = b"\n# GHZ S RI R 50\n   \n1.0 0.1 -0.2\n\t\n";
const DB_2P_PER_PORT_R: &[u8] =
    b"# GHZ S DB R 50 45\n1.0 -6.020599913279624 45 0 0 -3 90\n2.0 1 10 2 20 3 30";
const EMPTY: &[u8] = b"";
const DUPLICATE_FREQUENCY: &[u8] = b"# GHZ S RI R 50\n1.0 0.1 -0.2\n1.0 0.3 -0.4";
/// Ends inside a multi-byte sequence: the held bytes never complete, so the
/// document is not valid UTF-8 (latin-1 by guess, an error when instructed).
const TRUNCATED_UTF8: &[u8] = b"# GHZ S RI R 50\n! caf\xC3";
/// Final line without a newline, and not renderable until EOF settles.
const NO_NEWLINE_INVALID_ROW: &[u8] = b"# GHZ S RI R 50\n1.0 0.1 -0.2\n2.0 0.3 \xFF";
/// Two independent parse errors: only the document-order first may surface.
const OPTION_AND_DATA_ERRORS: &[u8] = b"# GHZ S RI R abc\n1.0 x -0.2";
/// A parse error before the park point, another one after it.
const PARKED_AFTER_ERROR: &[u8] = b"# GHZ S RI R abc\n2.0 \xFF 0.4";
/// ASCII comments while rows move into the scan's own buffer (two blocks on one
/// row): the comment ranges are still offsets into the original document bytes.
const COMMENTS_ON_RAGGED_ROW: &[u8] = b"! head\n# GHZ S RI R 50\n1.0 0.1 -0.2 2.0 0.3 -0.4\n! tail";
/// Valid UTF-8 in a data row: parked under the guess, replayed as UTF-8.
const VALID_UTF8_DATA_ROW: &[u8] = b"# GHZ S RI R 50\n2.0 0.3 \xE6\xB8\xA9";
/// UTF-8 comments the fast leg adopts, then an invalid byte in a data row: the
/// document ends up latin-1 and driver-owned, so every comment — including the
/// ones already taken from a window — MUST render and trim as the whole parse does.
const UTF8_COMMENTS_LATE_INVALID: &[u8] =
    b"! \xE6\xB8\xA9 \xC2\xA0\n# GHZ S RI R 50\n1.0 0.1 -0.2\n! \xE6\xB8\xA9\n2.0 0.3 -0.4 \xFF\n";
/// Comment edge whitespace that is multi-byte UTF-8: the scan trims it at the
/// byte layer, the chunk-fed finish trims decoded text; both report one body.
const UTF8_COMMENT_UNICODE_SPACE: &[u8] =
    b"! \xE6\xB8\xA9\xE3\x80\x80\n# GHZ S RI R 50\n1.0 0.1 -0.2\n";
/// The witness that keeps `parked` load-bearing: U+1680 is whitespace, so this
/// data row splits into two tokens rendered as UTF-8 and one token rendered as
/// latin-1 — and the trailing invalid byte makes latin-1 the right rendering,
/// a decision only EOF can make. A byte-only streaming parse cannot know it.
const UNICODE_WS_ROW_FORCED_LATIN1: &[u8] =
    b"# GHZ S RI R 50\n1.0\xE1\x9A\x800.1 0.5 -0.6\n! x\xFF\n";

fn cases() -> Vec<Case> {
    let one = |what, bytes, path| Case {
        what,
        bytes,
        nports: Some(1),
        path,
    };
    let ports = |what, bytes, nports, path| Case {
        what,
        bytes,
        nports: Some(nports),
        path,
    };
    let by_name = |what, bytes, path| Case {
        what,
        bytes,
        nports: None,
        path,
    };
    vec![
        one("clean 1p", CLEAN_1P, None),
        one("two blocks one row", TWO_BLOCKS_ONE_ROW, None),
        ports("one block three rows", ONE_BLOCK_THREE_ROWS, 2, None),
        one("interleaved comments", COMMENTS_INTERLEAVED, None),
        one("crlf and tabs", CRLF_AND_TABS, None),
        one(
            "scientific and odd numbers",
            SCIENTIFIC_AND_ODD_NUMBERS,
            Some("odd.s1p"),
        ),
        one("latin-1 comment", LATIN1_COMMENT, None),
        one("utf-8 comment", UTF8_COMMENT, None),
        one("bom clean", BOM_CLEAN, None),
        one("bom then invalid byte", BOM_LATE_INVALID, None),
        one("late invalid byte", LATE_INVALID_BYTE, None),
        one("no option line", NO_OPTION_LINE, None),
        one("bad option line", BAD_OPTION_LINE, None),
        one("bad data token", BAD_DATA_TOKEN, None),
        one("non-ascii data row", NON_ASCII_DATA_ROW, None),
        one("not divisible", NOT_DIVISIBLE, None),
        one(
            "later option lines ignored",
            LATER_OPTION_LINES_IGNORED,
            None,
        ),
        one("data before option", DATA_BEFORE_OPTION, None),
        one("blank and ws lines", BLANK_AND_WS_LINES, None),
        ports("db 2p per-port R", DB_2P_PER_PORT_R, 2, None),
        by_name(
            "nports from filename",
            DB_2P_PER_PORT_R,
            Some("dir/filter.s2p"),
        ),
        by_name(
            "filename grammar mismatch",
            DB_2P_PER_PORT_R,
            Some("filter.s3p"),
        ),
        ports("explicit zero ports", CLEAN_1P, 0, None),
        one("duplicate frequency", DUPLICATE_FREQUENCY, None),
        one("truncated multi-byte sequence", TRUNCATED_UTF8, None),
        one("final line parked", NO_NEWLINE_INVALID_ROW, None),
        one("option and data errors", OPTION_AND_DATA_ERRORS, None),
        one("error before the park point", PARKED_AFTER_ERROR, None),
        one("comments on a ragged row", COMMENTS_ON_RAGGED_ROW, None),
        one("valid utf-8 data row parked", VALID_UTF8_DATA_ROW, None),
        one(
            "utf-8 comments then invalid byte",
            UTF8_COMMENTS_LATE_INVALID,
            None,
        ),
        one(
            "utf-8 comment with unicode space",
            UTF8_COMMENT_UNICODE_SPACE,
            None,
        ),
        one(
            "unicode ws row forced latin-1",
            UNICODE_WS_ROW_FORCED_LATIN1,
            None,
        ),
        one("empty document", EMPTY, None),
    ]
}

/// Every encoding the byte entry accepts; the streaming entry MUST honour the
/// same contract (guess chain, explicit instructions).
const ENCODINGS: [Option<TouchstoneEncoding>; 3] = [
    None,
    Some(TouchstoneEncoding::Utf8),
    Some(TouchstoneEncoding::Iso88591),
];

/// Bit-level snapshot of a parsed document: the numeric bodies as raw bits
/// (so `-0.0` vs `0.0` and NaN payloads cannot hide) plus every metadata field.
fn snapshot(ts: &Touchstone) -> String {
    let bits = |values: &[f64]| -> Vec<u64> { values.iter().map(|v| v.to_bits()).collect() };
    format!(
        "f={:?} s={:?} z0={:?} nports={} parameter={} version={} name={} comments={:?}",
        bits(ts.f().as_slice()),
        bits(ts.s()),
        bits(&ts.z0()),
        ts.nports(),
        ts.parameter().as_ref(),
        ts.version(),
        ts.name(),
        ts.comments(),
    )
}

/// Parses `bytes` through the streaming entry in fixed-size chunks (a size of
/// 0 or more than the document feeds it in one piece). Errors compare by
/// `Debug`: same enum, so variants and payloads are compared, not prose.
fn parse_streamed(
    case: &Case,
    encoding: Option<TouchstoneEncoding>,
    size: usize,
) -> Result<String, String> {
    let mut parser = TouchstoneStreamParser::for_stream(case.nports, case.path, encoding, None);
    for chunk in case.bytes.chunks(size.max(1)) {
        // `feed` is infallible by contract: every error waits for `finish`,
        // because an explicit UTF-8 decode error can sit anywhere in the rest
        // of the stream and outranks all parse errors.
        parser.feed(chunk);
    }
    match parser.finish() {
        Ok(ts) => Ok(snapshot(&ts)),
        Err(err) => Err(format!("{err:?}")),
    }
}

/// Parses `bytes` as exactly two chunks split at `split`: every interior
/// boundary, including the middle of the BOM and of multi-byte sequences.
fn parse_streamed_split(
    case: &Case,
    encoding: Option<TouchstoneEncoding>,
    split: usize,
) -> Result<String, String> {
    let mut parser = TouchstoneStreamParser::for_stream(case.nports, case.path, encoding, None);
    let split = split.min(case.bytes.len());
    parser.feed(&case.bytes[..split]);
    parser.feed(&case.bytes[split..]);
    match parser.finish() {
        Ok(ts) => Ok(snapshot(&ts)),
        Err(err) => Err(format!("{err:?}")),
    }
}

fn parse_whole(case: &Case, encoding: Option<TouchstoneEncoding>) -> Result<String, String> {
    let parsed = Touchstone::from_bytes(case.bytes, case.nports, case.path, encoding);
    match parsed {
        Ok(ts) => Ok(snapshot(&ts)),
        Err(err) => Err(format!("{err:?}")),
    }
}

/// Chunk sizes to sweep: whole buffer first, then small fixed sizes that cut
/// the 3-byte BOM and multi-byte UTF-8 sequences in half.
const CHUNK_SIZES: [usize; 7] = [usize::MAX, 1, 2, 3, 5, 7, 11];

#[test]
fn stream_matches_from_bytes_for_every_chunk_boundary() {
    let mut successes = 0usize;
    let mut failures = 0usize;
    let mut variants: Vec<String> = Vec::new();
    for case in cases() {
        for encoding in ENCODINGS {
            let whole = parse_whole(&case, encoding);
            if let Err(rejected) = &whole {
                failures += 1;
                if encoding.is_none() {
                    let variant = rejected.split(['{', '(']).next().unwrap_or_default();
                    if !variants.contains(&variant.to_owned()) {
                        variants.push(variant.to_owned());
                    }
                }
            } else {
                successes += 1;
            }
            for size in CHUNK_SIZES {
                assert_eq!(
                    parse_streamed(&case, encoding, size),
                    whole,
                    "{} (encoding {encoding:?}, chunk {size})",
                    case.what
                );
            }
            for split in 0..=case.bytes.len() {
                assert_eq!(
                    parse_streamed_split(&case, encoding, split),
                    whole,
                    "{} (encoding {encoding:?}, split at {split})",
                    case.what
                );
            }
        }
    }
    // Guard against a vacuous suite: the corpus MUST exercise both arms.
    assert!(
        successes >= 20,
        "expected successful parses, got {successes}"
    );
    assert!(failures >= 8, "expected rejected parses, got {failures}");
    // Several distinct variants, not one repeated: the corpus must reach every
    // error arm the whole-buffer driver has.
    assert!(
        variants.len() >= 5,
        "expected distinct error variants, got {variants:?}"
    );
}

#[test]
fn stream_late_invalid_byte_still_renders_comments_as_latin1() {
    // The guess chain validates the WHOLE document, so a late invalid byte
    // makes even the earlier clean comment render as latin-1. The streaming
    // parser defers comment rendering to finish to keep that bit-verbatim.
    let case = Case {
        what: "late invalid byte",
        bytes: LATE_INVALID_BYTE,
        nports: Some(1),
        path: None,
    };
    let streamed = parse_streamed(&case, None, 4).expect("parses");
    let whole = parse_whole(&case, None).expect("parses");
    assert_eq!(streamed, whole);
    // Witness that the latin-1 arm really fired: the early comment's UTF-8
    // bytes (C3 A9) render as two latin-1 chars because of the late byte.
    assert!(
        streamed.contains('\u{e9}'),
        "latin-1 comment expected: {streamed}"
    );
    assert!(
        streamed.contains("early caf\u{c3}\u{a9}"),
        "the late invalid byte must flip the whole document: {streamed}"
    );
}

#[test]
fn stream_explicit_utf8_decode_error_outranks_an_earlier_syntax_error() {
    // from_bytes validates the whole buffer before parsing, so an explicit
    // UTF-8 instruction reports EncodingDecode even though a bad data token
    // appears earlier in the document. The streaming entry MUST agree.
    let bytes: &[u8] = b"# GHZ S RI R 50\n1.0 x -0.2\n! \xFF invalid\n";
    let case = Case {
        what: "explicit utf-8, bad token then invalid byte",
        bytes,
        nports: Some(1),
        path: None,
    };
    let whole = parse_whole(&case, Some(TouchstoneEncoding::Utf8)).expect_err("rejected");
    assert!(
        whole.contains("EncodingDecode"),
        "oracle expected EncodingDecode: {whole}"
    );
    for size in [1usize, 3, 5, usize::MAX] {
        let streamed = parse_streamed(&case, Some(TouchstoneEncoding::Utf8), size);
        assert_eq!(streamed, Err(whole.clone()), "chunk size {size}");
    }
}
