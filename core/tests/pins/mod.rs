//! The shared pin tables for the parse paths: every document shape the parser
//! must keep, with the result (values or error variant and payload) as `f64`
//! debug text, so a one-ULP move fails. The whole-buffer, chunk-fed and pooled
//! drivers all grade against [`TABLES`].
use netwave::touchstone::{Touchstone, TouchstoneEncoding as Encoding};

/// What every parse path answers for a shape: a model or the one error due.
pub type Summary = Result<Touchstone, netwave::touchstone::TouchstoneError>;

/// Renders a parse result into pin text.
pub type Grade = fn(Summary) -> String;

/// Pin text as `f64` debug output: a one-ULP move fails.
pub fn summary(result: Summary) -> String {
    render(result, false)
}

/// Pin text with every value at 15 significant digits (see [`LIBM_SHAPES`]).
pub fn summary_15(result: Summary) -> String {
    render(result, true)
}

/// MA and DB values are computed through the host libm (`cos`/`sin`/`powf` in
/// `Complex64::from_polar`) and the Windows CRT rounds 1 ULP away from glibc and
/// wasm (measured), so these rows grade 15 significant digits: a real change of
/// the conversion moves far more digits.
pub const LIBM_SHAPES: &[Shape] = &[(
    "MA format, two blocks on one line",
    "dut.s1p",
    b"# GHZ S MA R 50\n1.0 0.5 90 2.0 0.7 45\n",
    None,
    "OK n=2 f=[1.00000000000000e9, 2.00000000000000e9] s=[3.06161699786838e-17, 5.00000000000000e-1, 4.94974746830583e-1, 4.94974746830583e-1]",
)];

/// Every pin table with the grader its values need.
pub const TABLES: &[(&[Shape], Grade)] = &[(SHAPES, summary), (LIBM_SHAPES, summary_15)];

fn render(result: Summary, digits: bool) -> String {
    match result {
        Ok(model) => {
            // `{:?}` of a slice is already `[a, b]`, so both forms match shape.
            let list = |values: &[f64]| {
                if digits {
                    format!(
                        "[{}]",
                        values
                            .iter()
                            .map(|v| format!("{v:.14e}"))
                            .collect::<Vec<_>>()
                            .join(", ")
                    )
                } else {
                    format!("{values:?}")
                }
            };
            format!(
                "OK n={} f={} s={}",
                model.npoints().unwrap_or(u32::MAX),
                list(model.f().as_slice()),
                list(model.s())
            )
        }
        Err(err) => format!("ERR {err:?}"),
    }
}

/// Shape, filename, bytes, encoding instruction, expected result.
pub type Shape = (
    &'static str,
    &'static str,
    &'static [u8],
    Option<Encoding>,
    &'static str,
);

/// Rows of the pin table: shape, filename, bytes, encoding instruction, result.
pub const SHAPES: &[Shape] = &[
    (
        "clean rows",
        "dut.s1p",
        concat!("# GHZ S RI R 50\n", "1.0 0.1 0.2\n2.0 0.3 0.4\n").as_bytes(),
        None,
        "OK n=2 f=[1000000000.0, 2000000000.0] s=[0.1, 0.2, 0.3, 0.4]",
    ),
    (
        "two blocks on one line",
        "dut.s1p",
        concat!("# GHZ S RI R 50\n", "1.0 0.1 0.2 2.0 0.3 0.4\n").as_bytes(),
        None,
        "OK n=2 f=[1000000000.0, 2000000000.0] s=[0.1, 0.2, 0.3, 0.4]",
    ),
    (
        "block split across lines",
        "dut.s1p",
        concat!("# GHZ S RI R 50\n", "1.0 0.1\n0.2\n").as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, 0.2]",
    ),
    (
        "block split across a comment line",
        "dut.s1p",
        concat!("# GHZ S RI R 50\n", "1.0 0.1\n! mid\n0.2\n").as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, 0.2]",
    ),
    (
        "block split across a second option line",
        "dut.s1p",
        concat!("# GHZ S RI R 50\n", "1.0 0.1\n# GHZ S MA R 50\n0.2\n").as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, 0.2]",
    ),
    (
        "two blocks on a line, then a normal row",
        "dut.s1p",
        concat!(
            "# GHZ S RI R 50\n",
            "1.0 0.1 0.2 2.0 0.3 0.4\n3.0 0.5 0.6\n"
        )
        .as_bytes(),
        None,
        "OK n=3 f=[1000000000.0, 2000000000.0, 3000000000.0] s=[0.1, 0.2, 0.3, 0.4, 0.5, 0.6]",
    ),
    (
        "trailing token",
        "dut.s1p",
        concat!("# GHZ S RI R 50\n", "1.0 0.1 0.2\n3.0\n").as_bytes(),
        None,
        "ERR StrideDivisibility { len: 4, stride: 3 }",
    ),
    (
        "trailing token after a ragged line",
        "dut.s1p",
        concat!("# GHZ S RI R 50\n", "1.0 0.1 0.2 2.0\n").as_bytes(),
        None,
        "ERR StrideDivisibility { len: 4, stride: 3 }",
    ),
    (
        "option line after data rows",
        "dut.s1p",
        b"1.0 0.1 0.2\n# GHZ S RI R 50\n2.0 0.3 0.4\n",
        None,
        "OK n=2 f=[1000000000.0, 2000000000.0] s=[0.1, 0.2, 0.3, 0.4]",
    ),
    (
        "malformed option line, then a good one",
        "dut.s1p",
        b"# GHZ Q RI R 50\n# GHZ S RI R 50\n1.0 0.1 0.2\n",
        None,
        "ERR Syntax { token: \"Q\" }",
    ),
    (
        "bad token before a malformed option line",
        "dut.s1p",
        b"x 0.1 0.2\n# GHZ Q RI R 50\n",
        None,
        "ERR Syntax { token: \"x\" }",
    ),
    (
        "later option lines are skipped whole",
        "dut.s1p",
        concat!("# GHZ S RI R 50\n", "# junk\n1.0 0.1 0.2\n").as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, 0.2]",
    ),
    (
        "CRLF line ends and tab separators",
        "dut.s1p",
        "# GHZ S RI R 50\r\n1.0 0.1\t0.2\r\n2.0 0.3 0.4\r\n".as_bytes(),
        None,
        "OK n=2 f=[1000000000.0, 2000000000.0] s=[0.1, 0.2, 0.3, 0.4]",
    ),
    (
        "comments only",
        "dut.s1p",
        b"! a\n! b\n",
        None,
        "ERR MissingOptionLine",
    ),
    (
        "empty document",
        "dut.s1p",
        b"",
        None,
        "ERR MissingOptionLine",
    ),
    (
        "option line only",
        "dut.s1p",
        b"# GHZ S RI R 50\n",
        None,
        "OK n=0 f=[] s=[]",
    ),
    (
        "DB format, block split across lines",
        "dut.s1p",
        b"# GHZ S DB R 50\n-3.0 45\n-6.0 90\n",
        None,
        "ERR StrideDivisibility { len: 4, stride: 3 }",
    ),
    (
        "2-port row keeps v1.x column order",
        "dut.s2p",
        b"# GHZ S RI R 50\n1.0 1 2 3 4 5 6 7 8\n",
        None,
        "OK n=1 f=[1000000000.0] s=[1.0, 2.0, 5.0, 6.0, 3.0, 4.0, 7.0, 8.0]",
    ),
    (
        "U+3000 separates tokens in a UTF-8 row",
        "dut.s1p",
        concat!("# GHZ S RI R 50\n", "1.0\u{3000}0.1 0.2\n").as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, 0.2]",
    ),
    (
        "U+00A0 separates tokens in a UTF-8 row",
        "dut.s1p",
        concat!("# GHZ S RI R 50\n", "1.0\u{a0}0.1 0.2\n").as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, 0.2]",
    ),
    (
        "byte 0xA0 separates tokens in a latin-1 row",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0\xA00.1 0.2\n",
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, 0.2]",
    ),
    (
        "byte 0xA0 separates tokens, latin-1 forced",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0\xA00.1 0.2\n",
        Some(Encoding::Iso88591),
        "OK n=1 f=[1000000000.0] s=[0.1, 0.2]",
    ),
    (
        "latin-1 row holding a UTF-8 NBSP sequence",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0\xC2\xA00.1 0.2\n\xFF\xFE\n",
        Some(Encoding::Iso88591),
        "ERR Syntax { token: \"1.0\u{c2}\" }",
    ),
    (
        "same bytes, latin-1 reached by guessing",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0\xC2\xA00.1 0.2\n\xFF\xFE\n",
        None,
        "ERR Syntax { token: \"1.0\u{c2}\" }",
    ),
    (
        "bad token whose bytes are not UTF-8",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0 0.1 0.2\n2.0 x\xFFy 0.4\n",
        None,
        "ERR Syntax { token: \"x\u{ff}y\" }",
    ),
    (
        "bad token whose bytes are not UTF-8, latin-1 forced",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0 0.1 0.2\n2.0 x\xFFy 0.4\n",
        Some(Encoding::Iso88591),
        "ERR Syntax { token: \"x\u{ff}y\" }",
    ),
    (
        "BOM bytes that are not a BOM",
        "dut.s1p",
        b"\xEF\xBB\xA0# GHZ S RI R 50\n1.0 0.1 0.2\n",
        None,
        "ERR Syntax { token: \"\u{fee0}#\" }",
    ),
    (
        "one z0 per port required",
        "dut.s1p",
        b"# GHZ S RI R 50 60\n1.0 0.1 0.2\n",
        None,
        "ERR Z0Shape { len: 2, nports: 1 }",
    ),
    (
        "bad token outranks an unresolvable port count",
        "no-match.txt",
        b"# GHZ S RI R 50\nx 0.1 0.2\n",
        None,
        "ERR Syntax { token: \"x\" }",
    ),
    (
        "unresolvable port count",
        "no-match.txt",
        concat!("# GHZ S RI R 50\n", "1.0 0.1 0.2\n").as_bytes(),
        None,
        "ERR NportsNoMatch { filename: \"no-match.txt\" }",
    ),
    (
        "explicit UTF-8 rejects an invalid byte anywhere",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0 0.1 0.2\n\xFF\n",
        Some(Encoding::Utf8),
        "ERR EncodingDecode { encoding: \"UTF-8\" }",
    ),
    (
        "CJK comment above an incomplete row",
        "dut.s1p",
        "# GHZ S RI R 50\n! \u{4e2d}\u{6587}\u{6ce8}\u{91ca}\n1.0 0.1\n".as_bytes(),
        None,
        "ERR StrideDivisibility { len: 2, stride: 3 }",
    ),
    // Raw high bytes are separators only under a latin-1 reading, which the
    // document's own bytes decide; these pin that split and the errors below it.
    (
        "raw 0xA0 separator",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0\xA00.1 0.2\n",
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, 0.2]",
    ),
    (
        "raw 0xA0 separator then an invalid byte",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0\xA00.1 0.2\n\xFF\n",
        None,
        "ERR Syntax { token: \"\u{ff}\" }",
    ),
    (
        "raw 0xA0 separator then a bad row",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0\xA00.1 0.2\nz y\n",
        None,
        "ERR Syntax { token: \"z\" }",
    ),
    (
        "raw 0x85 separator then an invalid byte",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0\x850.1 0.2\n\xFF\n",
        None,
        "ERR Syntax { token: \"\u{ff}\" }",
    ),
    (
        "invalid byte before a raw 0xA0 separator",
        "dut.s1p",
        b"# GHZ S RI R 50\n\xFF\n1.0\xA00.1 0.2\n",
        None,
        "ERR Syntax { token: \"\u{ff}\" }",
    ),
    // A block the document ends mid-way is never valued, yet its tokens still
    // answer for themselves: a bad one outranks the divisibility it causes.
    (
        "bad token in the block left incomplete",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0 0.1\nzz\n",
        None,
        "ERR Syntax { token: \"zz\" }",
    ),
    (
        "bad token in a block split across a comment",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0 0.1\n! c\nzz\n",
        None,
        "ERR Syntax { token: \"zz\" }",
    ),
    (
        "no option line and a bad token in an incomplete block",
        "dut.s1p",
        b"! c\n1.0 0.1\nzz\n",
        None,
        "ERR Syntax { token: \"zz\" }",
    ),
    (
        "a failed option line silences a bad token below it",
        "dut.s1p",
        b"# GHZ S XX R 50\n1.0 zzz 0.2\n",
        None,
        "ERR Syntax { token: \"XX\" }",
    ),
    (
        "a failed option line silences an incomplete block below it",
        "dut.s1p",
        b"# GHZ S XX R 50\n1.0 0.1\nzz\n",
        None,
        "ERR Syntax { token: \"XX\" }",
    ),
    // Multi-byte separators are whitespace only for the UTF-8 reading, and an
    // option line's own bytes are rendered per the settled encoding: both must
    // split exactly as `str::split_whitespace` would after decoding.
    (
        "U+2000 separators in a row",
        "dut.s1p",
        "# GHZ S RI R 50\n1.0\u{2000}0.1\u{2000}-0.2\n".as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "U+3000 separator in a row",
        "dut.s1p",
        "# GHZ S RI R 50\n1.0\u{3000}0.1 -0.2\n".as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "U+1680 separator in a row",
        "dut.s1p",
        "# GHZ S RI R 50\n1.0\u{1680}0.1 -0.2\n".as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "U+0085 separator in a row",
        "dut.s1p",
        "# GHZ S RI R 50\n1.0\u{85}0.1 -0.2\n".as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "U+00A0 separator in a row",
        "dut.s1p",
        "# GHZ S RI R 50\n1.0\u{a0}0.1 -0.2\n".as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "U+2028 separator in a row",
        "dut.s1p",
        "# GHZ S RI R 50\n1.0\u{2028}0.1 -0.2\n".as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "U+205F separator beside a tab",
        "dut.s1p",
        "# GHZ S RI R 50\n1.0\u{205f}0.1\t-0.2\n".as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "U+2000 separator inside the option line",
        "dut.s1p",
        "# GHZ\u{2000}S RI R 50\n1.0 0.1 -0.2\n".as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "invalid byte after the option line",
        "dut.s1p",
        b"# GHZ S RI R 50 \xFF\n1.0 0.1 -0.2\n",
        None,
        "ERR Syntax { token: \"\u{ff}\" }",
    ),
    (
        "invalid byte inside an option token",
        "dut.s1p",
        b"# GHZ\xFFS RI R 50\n1.0 0.1 -0.2\n",
        None,
        "ERR Syntax { token: \"GHZ\u{ff}S\" }",
    ), // The option line's own bytes follow the settled encoding: raw high bytes
    // are latin-1 separators or latin-1 data, and an explicit UTF-8 instruction
    // outranks whatever the line would otherwise say.
    (
        "raw 0xA0 trailing an option line",
        "dut.s1p",
        b"# GHZ S RI R 50\xA0\n1.0 0.1 -0.2\n",
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "raw 0xA0 trailing an option line, read as ISO-8859-1",
        "dut.s1p",
        b"# GHZ S RI R 50\xA0\n1.0 0.1 -0.2\n",
        Some(Encoding::Iso88591),
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "raw 0xFF trailing an option line, read as ISO-8859-1",
        "dut.s1p",
        b"# GHZ S RI R 50\xFF\n1.0 0.1 -0.2\n",
        Some(Encoding::Iso88591),
        "ERR Syntax { token: \"50\u{ff}\" }",
    ),
    (
        "raw 0xFF inside an option token, read as ISO-8859-1",
        "dut.s1p",
        b"# GHZ\xFFS RI R 50\n1.0 0.1 -0.2\n",
        Some(Encoding::Iso88591),
        "ERR Syntax { token: \"GHZ\u{ff}S\" }",
    ),
    (
        "raw 0xFF inside an option token, read as UTF-8",
        "dut.s1p",
        b"# GHZ\xFFS RI R 50\n1.0 0.1 -0.2\n",
        Some(Encoding::Utf8),
        "ERR EncodingDecode { encoding: \"UTF-8\" }",
    ),
    (
        "raw 0xFF trailing an option line, read as UTF-8",
        "dut.s1p",
        b"# GHZ S RI R 50 \xFF\n1.0 0.1 -0.2\n",
        Some(Encoding::Utf8),
        "ERR EncodingDecode { encoding: \"UTF-8\" }",
    ),
    (
        "raw 0xA0 inside an option token",
        "dut.s1p",
        b"# GHZ\xA0S RI R 50\n1.0 0.1 -0.2\n",
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "a failed option line with a raw 0xA0 separator",
        "dut.s1p",
        b"# GHZ S XX R 50\xA0\n1.0 0.1 -0.2\n",
        None,
        "ERR Syntax { token: \"XX\" }",
    ), // Whitespace trimmed off a row's ends is still inside the bytes pass 2
    // re-reads, so non-ASCII padding MUST keep the row on the wide split;
    // a comment's own padding is trimmed to the text it renders.
    (
        "row padded with a leading U+2000",
        "dut.s1p",
        "# GHZ S RI R 50\n\u{2000}1.0 0.1 -0.2\n".as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "row padded with a trailing U+3000",
        "dut.s1p",
        "# GHZ S RI R 50\n1.0 0.1 -0.2\u{3000}\n".as_bytes(),
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "row padded with a leading raw 0xA0",
        "dut.s1p",
        b"# GHZ S RI R 50\n\xA01.0 0.1 -0.2\n",
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "row padded with a trailing raw 0xA0",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0 0.1 -0.2\xA0\n",
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "row padded with a trailing tab and CR",
        "dut.s1p",
        b"# GHZ S RI R 50\n1.0 0.1 -0.2\t \r\n",
        None,
        "OK n=1 f=[1000000000.0] s=[0.1, -0.2]",
    ),
    (
        "row whose trailing padding hides a fourth token",
        "dut.s1p",
        "# GHZ S RI R 50\n1.0 0.1 0.3 -0.2\u{3000}\n".as_bytes(),
        None,
        "ERR StrideDivisibility { len: 4, stride: 3 }",
    ),
];
