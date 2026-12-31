//! Pins the exact behaviour of every document shape the parser must keep, for
//! the whole-buffer and the chunk-fed path alike: values, and the precise error
//! (variant and payload) for every malformed shape. Values are compared as
//! `f64` debug text, so a one-ULP move fails here too.
//!
//! These shapes are the ones that do not deliver one block per line, whose
//! tokens depend on how bytes render as text, or whose error wins over another
//! by document order: every one of them is owned by the byte-layer scan itself.
use netwave::touchstone::{Touchstone, TouchstoneEncoding as Encoding, TouchstoneStreamParser};

mod pins;
use pins::{Grade, TABLES};

fn whole(doc: &[u8], encoding: Option<Encoding>, path: &str, grade: Grade) -> String {
    grade(Touchstone::from_bytes(doc, None, Some(path), encoding))
}

fn streamed(
    doc: &[u8],
    encoding: Option<Encoding>,
    path: &str,
    chunk: usize,
    grade: Grade,
) -> String {
    let mut parser = TouchstoneStreamParser::for_stream(None, Some(path), encoding, None);
    for piece in doc.chunks(chunk) {
        parser.feed(piece);
    }
    grade(parser.finish())
}

/// How a document reaches the parser after the whole buffer: the same bytes fed
/// in chunks of these sizes. Chunked feeds are the browser's contract — a shape
/// MUST yield the identical result, error payload included, however the source
/// happens to batch the bytes.
const FEEDS: &[(&str, usize)] = &[
    ("1-byte chunks", 1),
    ("2-byte chunks", 2),
    ("3-byte chunks", 3),
    ("7-byte chunks", 7),
    ("64-byte chunks", 64),
    ("4096-byte chunks", 4096),
];

#[test]
fn every_shape_holds_whole_and_streamed() {
    for (shapes, grade) in TABLES {
        for (what, path, bytes, encoding, expected) in *shapes {
            assert_eq!(
                whole(bytes, *encoding, path, *grade),
                *expected,
                "whole-buffer: {what}"
            );
            for (feed, chunk) in FEEDS {
                assert_eq!(
                    streamed(bytes, *encoding, path, *chunk, *grade),
                    *expected,
                    "{feed}: {what}"
                );
            }
        }
    }
}

/// A comment's padding is trimmed with the same whitespace as its content, and
/// what survives is the text the model renders: `comments()` is public output,
/// so a padding rule that drifted would show here and not in the row summary.
#[test]
fn comment_padding_trims_to_the_same_text() {
    let docs = [
        (
            "unicode padding",
            "# GHZ S RI R 50\n! \u{2000}note\u{3000}\n1.0 0.1 -0.2\n".as_bytes(),
            "note",
        ),
        (
            "raw 0xA0 padding",
            b"# GHZ S RI R 50\n!\xA0note\xA0\n1.0 0.1 -0.2\n",
            "note",
        ),
        (
            "only whitespace",
            "# GHZ S RI R 50\n! \u{205f}\n1.0 0.1 -0.2\n".as_bytes(),
            "",
        ),
    ];
    for (what, bytes, expected) in docs {
        let parsed = Touchstone::from_bytes(bytes, Some(1), Some("dut.s1p"), None)
            .unwrap_or_else(|err| panic!("{what}: {err}"));
        assert_eq!(parsed.comments(), expected, "whole-buffer: {what}");
        for (_, chunk) in FEEDS {
            let mut parser =
                TouchstoneStreamParser::for_stream(Some(1), Some("dut.s1p"), None, None);
            for part in bytes.chunks(*chunk) {
                parser.feed(part);
            }
            let streamed = parser
                .finish()
                .unwrap_or_else(|err| panic!("{what} at {chunk}-byte chunks: {err}"));
            assert_eq!(streamed.comments(), expected, "{chunk}-byte chunks: {what}");
        }
    }
}
