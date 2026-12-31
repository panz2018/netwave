//! Touchstone file model: the `Touchstone` class, its vocabulary enums, and
//! its error type.
//!
//! This module is the single source of truth for the Touchstone vocabulary
//! (parameter domains, text formats, and byte-boundary encodings) and for
//! every parse/construct error.
//! Bindings expose the enums by reflection, never by copying a name list.
//!
//! # Storage model
//!
//! A `Touchstone` owns a [`crate::frequency::Frequency`] axis, one interleaved
//! f64 S matrix, a per-port real reference impedance
//! `z0`, and metadata (`name`/`comments`/`version`/`parameter`). Parsing,
//! domain conversion, and text rendering are all private helpers; the public
//! data surface is the domain shortcut properties plus the unified accessor
//! [`Touchstone::data`].

use std::str::FromStr;
use std::sync::Arc;

use num_complex::Complex64;
use strum::{AsRefStr, EnumIter};

/// Re-exported so callers can invoke `iter()` without adding a direct
/// `strum` dependency (the trait must be in scope for method call syntax).
pub use strum::IntoEnumIterator;

mod stream;

pub use stream::TouchstoneStreamParser;

/// A Touchstone parameter domain: the `#` option-line keyword.
///
/// The variant name IS the canonical spelling. This enum is the only place
/// any domain name appears in the repository; bindings expose it by
/// reflection. Data read in any domain is converted to S at ingestion; the
/// domain is kept only as metadata ([`Touchstone::parameter`]).
#[derive(Debug, Clone, Copy, PartialEq, Eq, AsRefStr, EnumIter)]
pub enum TouchstoneParameter {
    /// Scattering parameters.
    S,
    /// Admittance parameters.
    Y,
    /// Impedance parameters.
    Z,
    /// Inverse hybrid parameters (2-port only).
    G,
    /// Hybrid parameters (2-port only).
    H,
}

impl TouchstoneParameter {
    /// Whether the domain is defined only for 2-port networks (G/H).
    pub fn requires_two_ports(self) -> bool {
        matches!(self, TouchstoneParameter::G | TouchstoneParameter::H)
    }
}

impl FromStr for TouchstoneParameter {
    type Err = TouchstoneError;

    /// Parse a domain keyword case-insensitively (`"s"`/`"S"`/`"z"` all
    /// match). The offending token is carried in the error.
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        TouchstoneParameter::iter()
            .find(|p| p.as_ref().eq_ignore_ascii_case(s))
            .ok_or_else(|| TouchstoneError::Syntax {
                token: s.to_owned(),
            })
    }
}

/// A Touchstone text data format: how complex numbers are written in the
/// file. Memory always holds complex numbers; this enum only matters at the
/// two text boundaries (parsing a `#` line, rendering with `toText`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, AsRefStr, EnumIter)]
pub enum TouchstoneFormat {
    /// Real / Imaginary.
    RI,
    /// Magnitude / Angle (degrees).
    MA,
    /// Decibel (20·log₁₀ magnitude) / Angle (degrees).
    DB,
}

impl FromStr for TouchstoneFormat {
    type Err = TouchstoneError;

    /// Parse a format keyword case-insensitively. The offending token is
    /// carried in the error.
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        TouchstoneFormat::iter()
            .find(|f| f.as_ref().eq_ignore_ascii_case(s))
            .ok_or_else(|| TouchstoneError::Syntax {
                token: s.to_owned(),
            })
    }
}

/// A byte-boundary text encoding: the `encoding` argument of
/// [`Touchstone::from_bytes`] / [`Touchstone::to_bytes`].
///
/// The canonical spelling comes from the strum serialize attribute
/// (`"UTF-8"` / `"ISO-8859-1"`).
/// This enum is the only place any encoding name appears in the repository;
/// bindings expose it by reflection. The whitelist is deliberately narrow:
/// an intentional subset of Python `codecs.lookup`'s full alias set — only
/// the spellings below resolve, everything else errors.
#[derive(Debug, Clone, Copy, PartialEq, Eq, AsRefStr, EnumIter)]
pub enum TouchstoneEncoding {
    /// UTF-8 (the write default; BOM stripped on the read path).
    #[strum(serialize = "UTF-8")]
    Utf8,
    /// ISO/IEC 8859-1 (latin-1): the byte↔U+0000–U+00FF one-to-one mapping.
    #[strum(serialize = "ISO-8859-1")]
    Iso88591,
}

impl FromStr for TouchstoneEncoding {
    type Err = TouchstoneError;

    /// Parse an encoding name: trim, lowercase, and strip `-`/`_`/space,
    /// then match against the canonical spellings and the alias set
    /// `{utf8, iso88591, latin1}`. Anything else — `utf16`, `ascii`,
    /// `latin`, `l1`, `cp819`, gibberish — is rejected quoting the
    /// original token.
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        let key: String = s
            .trim()
            .chars()
            .filter(|c| !matches!(c, '-' | '_' | ' '))
            .flat_map(|c| c.to_lowercase())
            .collect();
        match key.as_str() {
            "utf8" => Ok(TouchstoneEncoding::Utf8),
            "iso88591" | "latin1" => Ok(TouchstoneEncoding::Iso88591),
            _ => Err(TouchstoneError::EncodingUnsupported { name: s.to_owned() }),
        }
    }
}

/// Core parse/construction errors.
///
/// Every variant carries the offending input verbatim so every binding
/// surface can quote it in its raised message (Python ValueError / JS Error).
/// No `Clone`/`PartialEq`: [`TouchstoneError::Io`] holds an `io::Error`.
#[derive(Debug, thiserror::Error)]
pub enum TouchstoneError {
    /// Two data rows share the same frequency point — a genuine ambiguity.
    #[error("duplicate frequency point: {f}")]
    DuplicateFrequency {
        /// The repeated frequency in hertz.
        f: f64,
    },
    /// `data.len()` disagrees with `npoints × nports² × 2` (the ×2 is the
    /// interleaved real+imag pair).
    #[error("dimension mismatch: data length {data_len} != npoints {npoints} × nports² {nports_sq} × 2", nports_sq = nports * nports)]
    DimensionMismatch {
        data_len: usize,
        /// Expected frequency point count.
        npoints: usize,
        nports: usize,
    },
    /// A numeric token stream is not divisible by the stride `1 + 2×nports²`
    /// (noise rows mixed in break divisibility → hard error).
    #[error("token count {len} is not divisible by stride {stride} (1 + 2×nports²)")]
    StrideDivisibility {
        len: usize,
        /// Expected stride `1 + 2×nports²`.
        stride: usize,
    },
    /// `z0` length is neither 1 (shared) nor `nports` (per-port).
    #[error("invalid z0 length {len}: must be 1 or nports {nports}")]
    Z0Shape { len: usize, nports: usize },
    /// A malformed token on a `#` option line or data section.
    #[error("syntax error: invalid token {token:?}")]
    Syntax {
        /// The offending token, verbatim.
        token: String,
    },
    /// An `encoding` name outside the whitelist `{UTF-8, ISO-8859-1}` (plus
    /// the alias set). The original word is quoted so every binding surface
    /// can show what the caller passed.
    #[error("unsupported encoding {name:?}: whitelist is UTF-8 / ISO-8859-1")]
    EncodingUnsupported {
        /// The offending encoding name, verbatim as passed.
        name: String,
    },
    /// An explicit `encoding="UTF-8"` whose bytes are not valid UTF-8.
    /// Explicit encodings are instructions: no silent latin-1 fallback.
    #[error("{encoding} decode failed: bytes are not valid {encoding}")]
    EncodingDecode {
        /// The encoding that was requested, canonical spelling.
        encoding: String,
    },
    /// A character beyond U+00FF cannot be encoded as ISO-8859-1 (latin-1
    /// covers only U+0000–U+00FF). The offending character is quoted.
    #[error("character {ch:?} cannot be encoded as ISO-8859-1 (beyond U+00FF)")]
    CharNotLatin1 {
        /// The offending character, verbatim.
        ch: char,
    },
    /// An HTTP fetch failed; the failure reason is quoted verbatim.
    #[error("fetch failed for {url}: {reason}")]
    Fetch {
        url: String,
        /// The transport/status failure, verbatim.
        reason: String,
    },
    /// A filesystem operation on a file boundary (`from_file` / `to_file`) failed.
    #[error("IO error: {context}: {source}")]
    Io {
        /// What was attempted, with the path quoted.
        context: String,
        /// The OS error, verbatim.
        #[source]
        source: std::io::Error,
    },
    /// A parse would allocate an S body larger than the build's memory
    /// budget. Fires only where a hard ceiling exists (wasm32 linear
    /// memory); native builds carry no budget and never raise this.
    #[error(
        "{points} frequency points exceed the {budget_bytes}-byte memory budget: \
         parse this file with the native (python/node) build instead"
    )]
    MemoryBudgetExceeded {
        /// Data rows counted in pass 1 (the would-be point count).
        points: usize,
        /// The s-body byte budget the count would overflow.
        budget_bytes: u64,
    },
    /// G/H parameters are defined only for 2-port networks.
    #[error("{domain} parameters are defined only for 2-port networks, got {nports} ports")]
    DomainPortCount {
        /// The offending domain, canonical uppercase.
        domain: String,
        /// Actual port count.
        nports: usize,
    },
    /// A filename did not match the Touchstone extension grammar and no
    /// explicit nports was supplied.
    #[error("filename {filename:?} has no .[szygh]Np extension: pass nports explicitly")]
    NportsNoMatch { filename: String },
    /// The extension grammar matched but the declared port count is illegal
    /// (a network has at least one port).
    #[error(
        "invalid port count {nports} in {filename:?}: Touchstone files declare at least one port"
    )]
    NportsInvalid {
        /// Empty for an explicit argument.
        filename: String,
        nports: usize,
    },
    /// Grammatical count whose stride `1 + 2×nports²` overflows `usize`.
    #[error("invalid nports {value} (from {filename:?}): 1 + 2×nports² overflows")]
    NportsTooLarge {
        /// Empty for an explicit argument.
        filename: String,
        /// Verbatim as written (it may exceed `usize`).
        value: String,
    },
    /// [`Touchstone::set_port_z0`] got a port index outside `0..nports`.
    #[error("port index {index} out of range: nports is {nports}")]
    PortIndexOutOfRange { index: usize, nports: usize },
    /// A reference impedance is NaN or infinite.
    #[error(
        "z0 value at index {index} is not finite: reference impedances are finite real numbers"
    )]
    Z0NotFinite { index: usize },
    /// The file has no `#` option line. The spec requires one ("each
    /// Touchstone data file shall contain an option line"); individual
    /// keywords inside it may be omitted (spec defaults GHz / S / MA /
    /// R 50), but the line itself is mandatory.
    #[error("missing # option line: Touchstone files shall contain one")]
    MissingOptionLine,
    /// The master S buffer is shared by a live zero-copy view, so an
    /// in-place `s_mut` write is refused: write through the borrowed view
    /// instead (same memory), or drop the view first.
    #[error(
        "S buffer is shared by a live zero-copy view: write through the view, or drop it first"
    )]
    BufferShared,
    /// A domain reached a conversion path that cannot handle it — an
    /// internal dispatch bug, not user input (public surfaces answer S
    /// from storage before calling the conversion helpers).
    #[error("internal dispatch violation: {domain} reached an unsupported path")]
    DispatchViolation {
        /// The offending domain, canonical uppercase.
        domain: String,
    },
}

/// A parsed Touchstone file: the state class holding the frequency axis,
/// interleaved S data, per-port reference impedance, and metadata.
///
/// Construction IS parsing: every factory ([`Touchstone::from_text`] and the
/// binding-side file/URL factories) returns a fully validated object or a
/// [`TouchstoneError`]. There is no two-phase load.
// The Rust type is plain (no binding attributes): the class wrappers live
// in the glue crates (same pattern as `Frequency`).
#[derive(Debug)]
pub struct Touchstone {
    /// Frequency axis, canonical Hz, ascending (the single authority).
    frequency: crate::frequency::Frequency,
    /// Interleaved re/im flat S data. `Arc` so the
    /// node binding can hand out a zero-copy external `ArrayBuffer` view
    /// whose finalizer drops one clone (the buffer outlives the JS view
    /// and every other holder). `s_mut` writes in place while this is the
    /// unique owner; shared views write through their own pointer instead.
    s: Arc<Vec<f64>>,
    /// Reference impedance: scalar (shared) or per-port (spec forbids
    /// complex); the variant alone determines [`Touchstone::version`].
    z0: Z0,
    /// Port count (the stride guard keeps `2×nports²` representable).
    nports: u32,
    /// File stem without extension (empty when unnamed).
    name: String,
    /// Merged `!` comment text.
    comments: String,
    /// Original parameter domain of the data (metadata; storage is S).
    parameter: TouchstoneParameter,
}

/// Parsed `#` option-line state.
pub(crate) struct OptionLine {
    unit: crate::frequency::FrequencyUnit,
    parameter: TouchstoneParameter,
    format: TouchstoneFormat,
    /// Reference impedances as written: 1 token (scalar) or `nports` tokens
    /// (per-port); folding happens at construction.
    r: Vec<f64>,
}

/// Reference impedance storage: `Scalar` is one shared R (version `"1.0"`),
/// `Ports` is per-port R with a differing value (version `"1.1"`).
/// All-equal input folds into `Scalar` at construction.
#[derive(Debug, Clone)]
enum Z0 {
    Scalar(f64),
    Ports(Vec<f64>),
}

impl Z0 {
    /// The single construction point: len 1 (shared) or len `nports`, else
    /// `Z0Shape`. All-equal lists fold to `Scalar`.
    fn from_values(values: &[f64], nports: usize) -> Result<Self, TouchstoneError> {
        if values.is_empty() || (values.len() != 1 && values.len() != nports) {
            return Err(TouchstoneError::Z0Shape {
                len: values.len(),
                nports,
            });
        }
        if values.len() == 1 {
            return Ok(Self::Scalar(values[0]));
        }
        if values.windows(2).all(|w| w[0] == w[1]) {
            Ok(Self::Scalar(values[0]))
        } else {
            Ok(Self::Ports(values.to_vec()))
        }
    }

    fn get(&self, i: usize) -> f64 {
        match self {
            Self::Scalar(v) => *v,
            Self::Ports(v) => v[i],
        }
    }

    fn to_vec(&self, nports: usize) -> Vec<f64> {
        match self {
            Self::Scalar(v) => vec![*v; nports],
            Self::Ports(v) => v.clone(),
        }
    }

    fn cow(&self, nports: usize) -> std::borrow::Cow<'_, [f64]> {
        match self {
            Self::Ports(v) => std::borrow::Cow::Borrowed(v),
            Self::Scalar(v) => std::borrow::Cow::Owned(vec![*v; nports]),
        }
    }

    fn version(&self) -> &'static str {
        match self {
            Self::Scalar(_) => "1.0",
            Self::Ports(_) => "1.1",
        }
    }
}

/// The byte view feeding [`Touchstone::parse_body`]: data rows are pure
/// ASCII and parse at the byte layer; only comments decode.
enum ByteSource<'a> {
    /// Valid UTF-8 bytes (from `&str`, or from `&[u8]` after validation).
    Utf8(&'a [u8]),
    /// Raw bytes to render as ISO-8859-1 (byte↔U+0000–U+00FF bijection).
    Latin1(&'a [u8]),
}

impl<'a> ByteSource<'a> {
    fn bytes(&self) -> &'a [u8] {
        match self {
            Self::Utf8(b) | Self::Latin1(b) => b,
        }
    }

    /// Bytes as text, per this source's encoding.
    fn render_text(&self, bytes: &[u8]) -> String {
        render_bytes(bytes, matches!(self, Self::Latin1(_)))
    }

    /// The byte-layer whitespace matching this source's encoding.
    fn ws(&self) -> Ws {
        match self {
            Self::Utf8(_) => Ws::Utf8,
            Self::Latin1(_) => Ws::Latin1,
        }
    }

    /// Join the `!` comment bodies with `\n`, decoding per the source encoding.
    fn join_comments(&self, ranges: &[(usize, usize)]) -> String {
        let bytes = self.bytes();
        ranges
            .iter()
            .map(|&(lo, hi)| self.render_text(&bytes[lo..hi]))
            .collect::<Vec<_>>()
            .join("\n")
    }
}

/// Which whitespace a byte-layer split applies: `char::is_whitespace` read as
/// bytes, so splitting bytes agrees with rendering-then-splitting whenever the
/// document is valid in the encoding it claims.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Ws {
    /// The whole Unicode set, as UTF-8 sequences.
    Utf8,
    /// Latin-1's two whitespace bytes (0x85, 0xA0); multi-byte sequences are text.
    Latin1,
    /// ASCII separators only: identical to either reading over all-ASCII bytes,
    /// which every row a VNA writes is, so pass 2 skips the multi-byte tests.
    Ascii,
}

impl Ws {
    /// Width of the whitespace starting at `bytes[i]`, 0 where there is none.
    #[inline]
    fn len(self, bytes: &[u8], i: usize) -> usize {
        let byte = bytes[i];
        if byte < 0x80 {
            return (byte == b' ' || (0x09..=0x0d).contains(&byte)) as usize;
        }
        match self {
            Ws::Ascii => 0,
            Ws::Latin1 => (byte == 0x85 || byte == 0xa0) as usize,
            Ws::Utf8 => match byte {
                0xc2 if matches!(bytes.get(i + 1), Some(0x85 | 0xa0)) => 2,
                0xe1 if matches!(bytes.get(i + 1..i + 3), Some(&[0x9a, 0x80])) => 3,
                0xe2 if matches!(
                    bytes.get(i + 1..i + 3),
                    Some(&[0x80, 0x80..=0x8a | 0xa8 | 0xa9 | 0xaf]) | Some(&[0x81, 0x9f])
                ) =>
                {
                    3
                }
                0xe3 if matches!(bytes.get(i + 1..i + 3), Some(&[0x80, 0x80])) => 3,
                _ => 0,
            },
        }
    }
}

/// Whitespace-separated tokens with their offsets: the byte-layer twin of
/// `str::split_whitespace`. Rows split byte by byte in both passes, so
/// [`Ws::Ascii`] serves them and the aware one runs only where a high byte sits.
fn tokens(bytes: &[u8], ws: Ws) -> impl Iterator<Item = (usize, &[u8])> {
    let mut at = 0usize;
    let ascii = matches!(ws, Ws::Ascii);
    std::iter::from_fn(move || {
        while at < bytes.len() {
            let gap = if ascii {
                (bytes[at] == b' ' || (0x09..=0x0d).contains(&bytes[at])) as usize
            } else {
                ws.len(bytes, at)
            };
            if gap == 0 {
                break;
            }
            at += gap;
        }
        if at >= bytes.len() {
            return None;
        }
        let start = at;
        while at < bytes.len() {
            let gap = if ascii {
                (bytes[at] == b' ' || (0x09..=0x0d).contains(&bytes[at])) as usize
            } else {
                ws.len(bytes, at)
            };
            if gap != 0 {
                break;
            }
            at += 1;
        }
        Some((start, &bytes[start..at]))
    })
}

/// Tokens on a line: pass 1 counts and pass 2 values every data line here, so
/// ASCII rows take the plain byte scan, bailing to the aware one on a high byte.
fn count_tokens(line: &[u8], ws: Ws) -> (usize, bool) {
    let mut count = 0usize;
    let mut wide = false;
    // A token starts where a separator stops: counting transitions avoids the
    // per-row token slices that a `tokens()` split would allocate.
    let mut before = true;
    for &byte in line {
        wide |= byte >= 0x80;
        let sep = byte == b' ' || (0x09..=0x0d).contains(&byte);
        count += (!sep && before) as usize;
        before = sep;
    }
    if wide {
        return (tokens(line, ws).count(), true);
    }
    (count, false)
}

/// Both ends trimmed: the byte-layer twin of `str::trim`. Every line passes
/// through it, so a row of numbers leaves after one test per end.
fn trim_ws(bytes: &[u8], ws: Ws) -> &[u8] {
    let mut start = 0usize;
    while start < bytes.len() {
        let gap = ws.len(bytes, start);
        if gap == 0 {
            break;
        }
        start += gap;
    }
    let mut end = bytes.len();
    while end > start {
        // A printable byte ends the scan at once; otherwise try each width a
        // whitespace sequence could have, longest last so multi-byte runs end.
        let last = bytes[end - 1];
        if (0x21..0x80).contains(&last) {
            break;
        }
        let mut trimmed = false;
        for width in 1..=4 {
            if end >= start + width && ws.len(bytes, end - width) == width {
                end -= width;
                trimmed = true;
                break;
            }
        }
        if !trimmed {
            break;
        }
    }
    &bytes[start..end]
}

/// Bytes as ISO-8859-1 text: the byte-to-char bijection over U+0000..=U+00FF.
pub(crate) fn render_latin1(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| *byte as char).collect()
}

/// Bytes as text in the encoding a read path settled on: latin-1's byte↔char
/// bijection, else UTF-8 with invalid sequences replaced.
pub(crate) fn render_bytes(bytes: &[u8], latin1: bool) -> String {
    if latin1 {
        render_latin1(bytes)
    } else {
        String::from_utf8_lossy(bytes).into_owned()
    }
}

/// The block starting at byte `start`, up to and excluding its line end.
pub(crate) fn row_at(bytes: &[u8], start: usize, ws: Ws) -> &[u8] {
    let end = memchr::memchr(b'\n', &bytes[start..])
        .map(|i| start + i)
        .unwrap_or(bytes.len());
    trim_ws(&bytes[start..end], ws)
}

/// What makes [`Scan::lines`] stop before a line, so the streaming driver can
/// defer it to a point where the answer is known.
#[derive(Clone, Copy, Default)]
pub(crate) struct Defer {
    /// Encoding undecided: non-ASCII bytes outside comments split either way.
    pub(crate) encoding_open: bool,
    /// Data rows cannot be valued yet: an unread option line or unresolved port
    /// count leaves their format or block size unknown.
    pub(crate) values_open: bool,
}

/// The first non-numeric token on a data line, as `(start, len)`, for documents
/// whose port count never resolves: pass 2 cannot run there, yet a bad token
/// still outranks that error. `above_option` stops at the first `#` line.
fn first_bad_token(bytes: &[u8], ws: Ws, above_option: bool) -> Option<(usize, usize)> {
    let mut at = 0usize;
    while at < bytes.len() {
        let end = memchr::memchr(b'\n', &bytes[at..])
            .map(|i| at + i)
            .unwrap_or(bytes.len());
        let line = trim_ws(&bytes[at..end], ws);
        let lo = line.as_ptr() as usize - bytes.as_ptr() as usize;
        at = end + 1;
        match line.first() {
            None | Some(b'!') => continue,
            Some(b'#') if above_option => break,
            Some(b'#') => continue,
            Some(_) => {}
        }
        if let Some((off, token)) = tokens(line, ws).find(|(_, token)| !is_number(token)) {
            return Some((lo + off, token.len()));
        }
    }
    None
}

/// Whether a token is a number: the test pass 2 applies, for the documents where
/// pass 2 cannot run.
fn is_number(token: &[u8]) -> bool {
    std::str::from_utf8(token).is_ok_and(|text| text.parse::<f64>().is_ok())
}

/// What every worker of a pooled parse needs beyond its own bytes: the block
/// size, the value format, and how tokens split. The byte form is what a shell
/// moves to each worker without reading it, so that decision stays in core.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ParseSpec {
    block: usize,
    format: TouchstoneFormat,
    /// Some row held a byte above ASCII: those need the encoding-aware split.
    wide: bool,
    /// The source is ISO-8859-1 rather than UTF-8.
    latin1: bool,
}

impl ParseSpec {
    /// The fixed-size byte form a worker request carries.
    pub fn to_bytes(&self) -> [u8; 6] {
        let format = match self.format {
            TouchstoneFormat::RI => 0,
            TouchstoneFormat::MA => 1,
            TouchstoneFormat::DB => 2,
        };
        let mut out = [0u8; 6];
        // Lossless: `stride_block` bounds the block below u32::MAX.
        out[..4].copy_from_slice(&(self.block as u32).to_le_bytes());
        out[4] = format;
        out[5] = (self.wide as u8) | ((self.latin1 as u8) << 1);
        out
    }

    /// `None` on a wrong length or unknown tag: the caller then parses inline, so a
    /// foreign spec never mis-values a document.
    pub fn from_bytes(bytes: &[u8]) -> Option<Self> {
        let head = <[u8; 6]>::try_from(bytes).ok()?;
        let block = u32::from_le_bytes([head[0], head[1], head[2], head[3]]) as usize;
        let format = match head[4] {
            0 => TouchstoneFormat::RI,
            1 => TouchstoneFormat::MA,
            2 => TouchstoneFormat::DB,
            _ => return None,
        };
        if head[5] & !0b11 != 0 {
            return None;
        }
        Some(Self {
            block,
            format,
            wide: head[5] & 1 != 0,
            latin1: head[5] & 2 != 0,
        })
    }

    /// The whitespace this plan's rows split with.
    fn rows_ws(&self) -> Ws {
        match (self.wide, self.latin1) {
            (false, _) => Ws::Ascii,
            (true, false) => Ws::Utf8,
            (true, true) => Ws::Latin1,
        }
    }
}

/// One worker's slice of a planned parse: its byte range and the rows it owns. A
/// worker never counts lines itself — pass 1 decided where rows begin, and the cut
/// sits on one of those boundaries.
pub struct ParseSegment {
    /// First byte of the range.
    pub start: usize,
    /// One past its last byte.
    pub end: usize,
    /// Row starts, relative to `start`.
    pub rows: Vec<u32>,
}

/// What a planned parse keeps between pass 1 and the finish: everything the inline
/// driver derives before pass 2, so [`PendingParse::finish`] lands the same values
/// and the same error in the same order.
pub struct PendingParse {
    option: OptionLine,
    /// `!` comment bodies as offsets into the document.
    comments: Vec<(usize, usize)>,
    latin1: bool,
    nports: usize,
    block: usize,
    path: Option<String>,
}

impl PendingParse {
    /// Assemble the parts of a planned parse, in file order. `errors` are byte
    /// ranges in `bytes` — each worker's bad token, globalized by its segment's
    /// start — the lowest being where a sequential pass 2 would have stopped.
    pub fn finish(
        self,
        bytes: &[u8],
        parts: Vec<(Vec<f64>, Vec<f64>)>,
        errors: &[(usize, usize)],
    ) -> Result<Touchstone, TouchstoneError> {
        let render = |text: &[u8]| -> String {
            if self.latin1 {
                render_latin1(text)
            } else {
                String::from_utf8_lossy(text).into_owned()
            }
        };
        if let Some((start, len)) = errors.iter().min().copied() {
            return Err(TouchstoneError::Syntax {
                token: render(&bytes[start..start + len]),
            });
        }
        let z0 = Z0::from_values(&self.option.r, self.nports)?;
        let rows: usize = parts.iter().map(|(f, _)| f.len()).sum();
        let mut f_raw = Vec::with_capacity(rows);
        let mut s = Vec::with_capacity(rows * self.block);
        for (f, body) in parts {
            f_raw.extend(f);
            s.extend(body);
        }
        let mut comments = String::new();
        for (i, &(lo, hi)) in self.comments.iter().enumerate() {
            if i > 0 {
                comments.push('\n');
            }
            comments.push_str(&render(&bytes[lo..hi]));
        }
        Touchstone::assemble(
            self.option,
            &mut f_raw,
            &mut s,
            self.nports,
            self.block,
            z0,
            self.path.as_deref(),
            comments,
        )
    }
}

/// Pass 1 for every read path: classifies lines, forms blocks, keeps the first
/// error in document order. A document delivering whole blocks per line yields
/// offsets into itself; one that does not is rewritten into `joined`, so pass 2
/// is the same fill either way.
#[derive(Default)]
pub(crate) struct Scan {
    /// The first `#` option line; later ones are skipped whole.
    pub(crate) option: Option<OptionLine>,
    /// Set once a `#` line has been read, whether it parsed or not: a failed one
    /// is never retried against a later line.
    option_seen: bool,
    /// Its parse error, if any.
    pub(crate) option_error: Option<TouchstoneError>,
    /// Blocks completed above the first `#` line: only these outrank its error.
    pub(crate) rows_above_option: usize,
    /// `!` comment bodies, from after the `!` to the line's last token.
    pub(crate) comments: Vec<(usize, usize)>,
    /// Start offset of every complete block, inside [`Scan::rows_buffer`].
    pub(crate) rows: Vec<usize>,
    /// Every data token seen: the divisibility error's payload.
    pub(crate) tokens: usize,
    /// Blocks rewritten one per line; stays empty while the document cooperates.
    joined: Vec<u8>,
    /// The block being formed, and how many tokens it holds.
    pending: Vec<u8>,
    held: usize,
    /// Set once a line failed to deliver whole blocks: from there every block is
    /// rewritten, so `rows` never mixes two buffers.
    ragged: bool,
    /// How many of `rows` sit in a buffer scanned earlier, which the rewrite
    /// must leave alone: the streaming driver feeds one buffer per window.
    elsewhere: usize,
    /// Whether any data row held a byte above ASCII: rows without one split the
    /// same either way, which is what lets pass 2 use [`Ws::Ascii`].
    wide_rows: bool,
}

impl Scan {
    /// Marks that the next [`Scan::lines`] call reads a new buffer: rows recorded
    /// so far stay where they are (the driver has already valued them).
    pub(crate) fn next_buffer(&mut self) {
        self.elsewhere = self.rows.len();
    }

    /// The bytes of the block EOF left incomplete, one space between tokens.
    pub(crate) fn tail(&self) -> &[u8] {
        &self.pending
    }

    /// The first token of that incomplete block which is not a number: pass 2
    /// never values it, so a caller that must report a bad token in document
    /// order asks here. Offsets are into [`Scan::tail`].
    pub(crate) fn tail_bad_token(&self, ws: Ws) -> Option<(usize, usize)> {
        first_bad_token(&self.pending, ws, false)
    }

    /// The whitespace pass 2 splits rows with: ASCII whenever no row holds a
    /// byte above ASCII, whatever the document's encoding turned out to be.
    pub(crate) fn rows_ws(&self, ws: Ws) -> Ws {
        if self.wide_rows { ws } else { Ws::Ascii }
    }

    /// The buffer [`Scan::rows`] points into — not the parsed values a caller
    /// reads out with the `data` verb.
    pub(crate) fn rows_buffer<'a>(&'a self, bytes: &'a [u8]) -> &'a [u8] {
        if self.ragged { &self.joined } else { bytes }
    }

    /// Classifies the complete lines of `bytes`; `stride` is the tokens per block
    /// (`None` while the port count is unresolved, so no blocks form). Returns the
    /// offset of the first line `defer` says it must not answer for, or
    /// `bytes.len()` when it consumed everything.
    pub(crate) fn lines(
        &mut self,
        bytes: &[u8],
        stride: Option<usize>,
        ws: Ws,
        defer: Defer,
    ) -> usize {
        let mut at = 0usize;
        while at < bytes.len() {
            let end = memchr::memchr(b'\n', &bytes[at..])
                .map(|i| at + i)
                .unwrap_or(bytes.len());
            let line = trim_ws(&bytes[at..end], ws);
            at = end + 1;
            let Some(first) = line.first() else { continue };
            let lo = line.as_ptr() as usize - bytes.as_ptr() as usize;
            if defer.encoding_open && *first != b'!' && !line.is_ascii() {
                return lo;
            }
            match *first {
                b'!' => {
                    let body = trim_ws(&line[1..], ws);
                    let body_lo = lo + body.as_ptr() as usize - line.as_ptr() as usize;
                    self.comments.push((body_lo, body_lo + body.len()));
                }
                b'#' if !self.option_seen => {
                    self.option_seen = true;
                    self.rows_above_option = self.rows.len();
                    let body = &line[1..];
                    let text = match std::str::from_utf8(body) {
                        Ok(text) => text,
                        Err(_) if matches!(ws, Ws::Latin1) => {
                            // Reached only with the decision settled, where the
                            // bytes are latin-1 by definition.
                            self.read_option(&render_latin1(body));
                            continue;
                        }
                        // Bytes only latin-1 can read, with the decision still
                        // open: `stop_wide` never fired, so this is the whole
                        // buffer and the caller has already settled on latin-1.
                        Err(_) => continue,
                    };
                    self.read_option(text);
                }
                b'#' => {}
                // Rows wait for the format the option line supplies, and for the
                // block size the port count supplies; either being unknown means
                // the streaming driver must defer this line.
                _ if defer.values_open && (stride.is_none() || self.option.is_none()) => {
                    return lo;
                }
                _ => {
                    // Pass 2 re-reads a row from its own bytes, so padding trimmed
                    // off the line's end still sits inside the last token it splits:
                    // non-ASCII padding means that row needs the encoding-aware split.
                    self.wide_rows |= !bytes[lo + line.len()..end].is_ascii();
                    self.data_line(bytes, line, lo, stride, ws)
                }
            }
        }
        bytes.len()
    }

    /// Adopts or rejects the option line.
    fn read_option(&mut self, text: &str) {
        if let Err(err) = Touchstone::parse_option_line(text) {
            self.option_error = Some(err);
        } else {
            self.option = Touchstone::parse_option_line(text).ok();
        }
    }

    /// One data line: its tokens continue the block being formed, and every
    /// `stride` of them become a row.
    fn data_line(&mut self, bytes: &[u8], line: &[u8], at: usize, stride: Option<usize>, ws: Ws) {
        let (count, wide) = count_tokens(line, ws);
        self.wide_rows |= wide;
        self.tokens += count;
        let Some(stride) = stride else { return };
        if self.held == 0 && !self.ragged && count == stride {
            self.rows.push(at);
            return;
        }
        // From here on every block is rewritten, so `rows` keeps one buffer:
        // the rows recorded from the document move into the rewrite with it.
        if !self.ragged {
            self.ragged = true;
            let recorded: Vec<usize> = self.rows.drain(self.elsewhere..).collect();
            for &start in &recorded {
                let row = row_at(bytes, start, ws);
                self.rows.push(self.joined.len());
                self.joined.extend_from_slice(row);
                self.joined.push(b'\n');
            }
        }
        for (_, token) in tokens(line, ws) {
            if !self.pending.is_empty() {
                self.pending.push(b' ');
            }
            self.pending.extend_from_slice(token);
            self.held += 1;
            if self.held == stride {
                self.rows.push(self.joined.len());
                self.joined.extend_from_slice(&self.pending);
                self.joined.push(b'\n');
                self.pending.clear();
                self.held = 0;
            }
        }
    }
}

/// Parse one data row into the frequency slot and interleaved S block; errors
/// quote the offending token as its byte range, rendered once the encoding is
/// settled.
fn fill_one_row(
    line: &[u8],
    at: usize,
    format: TouchstoneFormat,
    ws: Ws,
    f_out: &mut std::mem::MaybeUninit<f64>,
    s_out: &mut [std::mem::MaybeUninit<f64>],
) -> Result<(), (usize, usize)> {
    let mut freq = 0f64;
    let mut pairs = [0f64; 2];
    for (i, (off, token)) in tokens(line, ws).enumerate() {
        let Ok(text) = std::str::from_utf8(token) else {
            return Err((at + off, token.len()));
        };
        let Ok(v) = text.parse::<f64>() else {
            return Err((at + off, token.len()));
        };
        if i == 0 {
            freq = v;
        } else {
            pairs[(i - 1) % 2] = v;
            if i.is_multiple_of(2) {
                let k = (i - 2) / 2;
                let c = pair_to_complex(pairs[0], pairs[1], format);
                s_out[k * 2].write(c.re);
                s_out[k * 2 + 1].write(c.im);
            }
        }
    }
    // Touchstone v1.x 2-port files use N11, N21, N12, N22 column order;
    // swap off-diagonals to keep storage row-major.
    if s_out.len() == 8 {
        s_out.swap(2, 4);
        s_out.swap(3, 5);
    }
    f_out.write(freq);
    Ok(())
}

/// One (a, b) value pair in `format` → complex number: how a row's token pairs
/// become the interleaved S body. The 2-port column order is fixed by the row.
fn pair_to_complex(a: f64, b: f64, format: TouchstoneFormat) -> num_complex::Complex64 {
    match format {
        TouchstoneFormat::RI => num_complex::Complex64::new(a, b),
        TouchstoneFormat::MA => num_complex::Complex64::from_polar(a, b.to_radians()),
        TouchstoneFormat::DB => {
            num_complex::Complex64::from_polar(10f64.powf(a / 20.0), b.to_radians())
        }
    }
}

/// Total-order key for f64: monotone under `total_cmp` (negative bits
/// flipped, positive sign bit set), so LSD radix on these keys reproduces
/// `sort_by(total_cmp)` exactly — NaN edges and -0.0 < +0.0 included.
fn sort_key(v: f64) -> u64 {
    let b = v.to_bits();
    if b >> 63 == 1 { !b } else { b | (1 << 63) }
}

/// A `Cell` shared across scoped threads. Sound only when every write hits
/// a slot no other thread touches (the radix scatter's disjoint
/// (thread, digit) output ranges).
struct SyncCell<T>(std::cell::Cell<T>);
// SAFETY: callers guarantee pairwise-disjoint writes per slot.
unsafe impl<T: Copy> Sync for SyncCell<T> {}

impl<T: Copy> SyncCell<T> {
    fn new(v: T) -> Self {
        Self(std::cell::Cell::new(v))
    }
    fn get(&self) -> T {
        self.0.get()
    }
    fn set(&self, v: T) {
        self.0.set(v);
    }
}

/// Worker count for the parallel passes (fill and write): 1 below the 8k-point
/// spawn threshold, else hardware parallelism capped at >=1024 rows each.
/// Single-CPU and wasm builds report 1 and run inline.
fn parse_workers(n: usize) -> usize {
    if n < 8192 {
        return 1;
    }
    std::thread::available_parallelism()
        .map(|n| n.get())
        .unwrap_or(1)
        .min(n.div_ceil(1024))
}

/// Rows per rendered chunk: both write drivers slice rows with this bound.
const ROW_CHUNK: usize = 32_768;

/// Rows below which a parse is never planned across workers: a spawn costs more
/// than a small document's whole parse (65k rows parse in 4 ms). The bound the
/// browser shell passes to [`Touchstone::parse_plan`]; a test passes its own.
pub const POOL_MIN_ROWS: usize = 1_048_576;

/// Per-request render context shared across write workers (all fields Copy).
#[derive(Clone, Copy)]
struct RowCtx<'a> {
    parameter: TouchstoneParameter,
    format: TouchstoneFormat,
    n: usize,
    z0: &'a Z0,
}

/// Per-worker render buffers: the ryu scratch, the chunk output, and the
/// one-row domain scratch reused across rows.
struct RowBuf<'a> {
    ryu_buf: &'a mut ryu::Buffer,
    out: &'a mut Vec<u8>,
    scratch: &'a mut Vec<f64>,
    math: &'a mut DomainScratch,
}

/// The one sequential row-chunk driver: renders the body in `ROW_CHUNK`-row
/// blocks, in order. Both single-threaded export paths consume it —
/// [`Touchstone::write_rows`] drives it to a sink it owns, [`Touchstone::to_chunks`]
/// hands the same cursor to a caller pumping one chunk per call — so an
/// incremental export cannot drift from a one-shot one. It owns the render
/// context, the z0 snapshot (a later `set_z0` cannot make rows disagree with a
/// header already handed out), the scaled axis and one `Arc` clone of the body,
/// so it stands alone in a binding's handle table.
#[derive(Debug)]
pub struct TouchstoneChunks {
    parameter: TouchstoneParameter,
    format: TouchstoneFormat,
    n: usize,
    z0: Z0,
    /// Frequencies in the axis' display unit — what the rows print.
    f: Vec<f64>,
    s: Arc<Vec<f64>>,
    block: usize,
    chunk_index: usize,
    nchunks: usize,
}

impl TouchstoneChunks {
    /// How many row chunks this export renders: the denominator a pumping caller
    /// reports progress against (byte counts would need a render to know).
    pub fn nchunks(&self) -> usize {
        self.nchunks
    }

    /// Frequency points the chunks cover, used to size the parallel row pool.
    fn npoints(&self) -> usize {
        self.f.len()
    }

    /// Render the next row chunk, `None` after the last one. Infallible: every
    /// logic error surfaced when the cursor was built.
    pub fn next_chunk(&mut self) -> Option<Vec<u8>> {
        if self.chunk_index >= self.nchunks {
            return None;
        }
        let rows = Touchstone::chunk_rows(self.chunk_index, self.f.len());
        self.chunk_index += 1;
        let ctx = RowCtx {
            parameter: self.parameter,
            format: self.format,
            n: self.n,
            z0: &self.z0,
        };
        Some(Touchstone::render_chunk(
            &ctx, &self.f, &self.s, rows, self.block,
        ))
    }
}

/// Row-sized scratch for one domain transform: every matrix has the same shape
/// for a given port count, so one set serves every frequency point — allocating
/// per point costs more than the arithmetic itself.
#[derive(Default)]
struct DomainScratch {
    /// `I + S`, `I − S` (inverted), its inverse, and the `[m | I]` working matrix.
    a: Vec<Complex64>,
    b: Vec<Complex64>,
    aug: Vec<Complex64>,
    inv: Vec<Complex64>,
    /// The Z matrix, then the converted row for every other domain.
    z: Vec<Complex64>,
    d: Vec<Complex64>,
}

impl Touchstone {
    /// Stride arithmetic shared by every `2×nports²` site: returns
    /// `(stride, block)` or `NportsTooLarge` on `usize` overflow.
    fn stride_block(nports: usize, filename: &str) -> Result<(usize, usize), TouchstoneError> {
        let block = nports
            .checked_mul(nports)
            .and_then(|sq| sq.checked_mul(2))
            .and_then(|block| block.checked_add(1).map(|stride| (stride, block)))
            .ok_or_else(|| TouchstoneError::NportsTooLarge {
                filename: filename.to_owned(),
                value: nports.to_string(),
            })?;
        Ok(block)
    }
    /// Parse Touchstone text. `nports` is the explicit port count; when
    /// absent it is inferred from the `path` filename grammar (the name
    /// pipeline). `path`'s directory part is ignored; its stem becomes
    /// [`Touchstone::name`]. A `&str` is valid UTF-8, so this borrows into
    /// [`Touchstone::parse_body`].
    pub fn from_text(
        text: &str,
        nports: Option<usize>,
        path: Option<&str>,
    ) -> Result<Self, TouchstoneError> {
        Self::parse_body(ByteSource::Utf8(text.as_bytes()), nports, path)
    }

    /// `(stride, block)` once the port count resolves; `None` means the count
    /// itself is a parse error, which the incremental driver reports.
    fn resolve_geometry(nports_arg: Option<usize>, path: Option<&str>) -> Option<(usize, usize)> {
        let (_, stride, block) = Self::resolve_layout(nports_arg, path).ok()?;
        Some((stride, block))
    }

    /// The port count and its geometry, read the one way every path reads them:
    /// the caller's override or the filename grammar, `NportsInvalid` at zero,
    /// `NportsTooLarge` when the stride arithmetic overflows. Errors name the
    /// filename they used, so both read paths report the same payload.
    fn resolve_layout(
        nports_arg: Option<usize>,
        path: Option<&str>,
    ) -> Result<(usize, usize, usize), TouchstoneError> {
        let (nports, filename) = match nports_arg {
            Some(nports) => (nports, String::new()),
            None => {
                let filename = path.map(Self::filename_from_path).unwrap_or_default();
                (Self::nports_from_filename(&filename)?, filename)
            }
        };
        if nports == 0 {
            return Err(TouchstoneError::NportsInvalid { filename, nports });
        }
        let (stride, block) = Self::stride_block(nports, &filename)?;
        Ok((nports, stride, block))
    }

    /// The axis both read paths resolve after their geometry: `R` values become
    /// z0, then the token count must be a multiple of the stride.
    fn resolve_axis(
        option: &OptionLine,
        nports: usize,
        tokens: usize,
        stride: usize,
    ) -> Result<Z0, TouchstoneError> {
        let z0 = Z0::from_values(&option.r, nports)?;
        if !tokens.is_multiple_of(stride) {
            return Err(TouchstoneError::StrideDivisibility {
                len: tokens,
                stride,
            });
        }
        Ok(z0)
    }

    /// Byte-layer input engine: pass 1 scans lines and forms blocks, pass 2 fills
    /// the f/s buffers in parallel. One driver reads every document shape, for
    /// `from_text` and `from_bytes` alike; the streaming driver runs these same
    /// two passes one window at a time.
    fn parse_body(
        src: ByteSource<'_>,
        nports_arg: Option<usize>,
        path: Option<&str>,
    ) -> Result<Self, TouchstoneError> {
        let bytes = src.bytes();
        let ws = src.ws();
        let geometry = Self::resolve_geometry(nports_arg, path);
        let mut scan = Scan::default();
        scan.lines(
            bytes,
            geometry.map(|geometry| geometry.0),
            ws,
            Defer::default(),
        );
        // Memory guard: the pass-1 block count is checked against the build's
        // s-body budget before any allocation (None on native = no guard).
        if let Some((_, block)) = geometry {
            Self::check_budget(
                scan.rows.len(),
                block,
                crate::constants::S_BODY_BUDGET_BYTES,
            )?;
        }
        // A bad data token outranks every structural error, but only one above
        // the option line: that line's own error outranks anything below it.
        let above_option = scan.option_error.is_some();
        let limit = if above_option {
            scan.rows_above_option
        } else {
            scan.rows.len()
        };
        let mut f_raw = Vec::new();
        let mut s = Vec::new();
        let bad_token = match geometry {
            // The format is irrelevant for finding a bad token.
            Some((_, block)) => {
                let format = scan
                    .option
                    .as_ref()
                    .map_or(TouchstoneFormat::RI, |option| option.format);
                Self::fill_rows(
                    scan.rows_buffer(bytes),
                    &scan.rows[..limit],
                    block,
                    format,
                    scan.rows_ws(ws),
                    &mut f_raw,
                    &mut s,
                )
                .err()
            }
            // Without a block size pass 2 cannot run, so the scan of pass 1
            // finds the token itself.
            None => first_bad_token(bytes, ws, above_option),
        };
        if let Some((start, len)) = bad_token {
            // The token is quoted from the buffer pass 2 read, which is the scan's
            // rewrite whenever lines did not deliver whole blocks.
            let buffer = scan.rows_buffer(bytes);
            return Err(TouchstoneError::Syntax {
                token: src.render_text(&buffer[start..start + len]),
            });
        }
        // An option line that failed silences everything below it, rows included,
        // so the leftover block speaks only when that line is sound.
        if scan.option_error.is_none()
            && geometry.is_some()
            && let Some((start, len)) = scan.tail_bad_token(ws)
        {
            return Err(TouchstoneError::Syntax {
                token: src.render_text(&scan.tail()[start..start + len]),
            });
        }
        if let Some(err) = scan.option_error {
            return Err(err);
        }
        let option = scan.option.ok_or(TouchstoneError::MissingOptionLine)?;
        // Geometry resolves the way `resolve_geometry` already decided it, so an
        // unresolved count owes its error here rather than a second ladder.
        let (nports, stride, block) = Self::resolve_layout(nports_arg, path)?;
        let z0 = Self::resolve_axis(&option, nports, scan.tokens, stride)?;
        let comments = src.join_comments(&scan.comments);
        Self::assemble(
            option, &mut f_raw, &mut s, nports, block, z0, path, comments,
        )
    }

    /// Pass-1 guard: reject a row count whose s body (`rows × block × 8`
    /// bytes) would exceed `budget_bytes`; no budget (native builds carry no
    /// memory wall) accepts any row count. Checked arithmetic: a product that
    /// overflows any width is by definition over budget.
    fn check_budget(
        rows: usize,
        block: usize,
        budget_bytes: Option<u64>,
    ) -> Result<(), TouchstoneError> {
        let Some(budget) = budget_bytes else {
            return Ok(());
        };
        let over = (rows as u128)
            .checked_mul(block as u128)
            .and_then(|r| r.checked_mul(8))
            .is_none_or(|need| need > budget as u128);
        if over {
            return Err(TouchstoneError::MemoryBudgetExceeded {
                points: rows,
                budget_bytes: budget,
            });
        }
        Ok(())
    }

    /// Plan a parse across several workers: run pass 1 once and cut the document at
    /// row boundaries. `None` means run inline — fewer than two workers, an empty
    /// document or one below `min_rows`, rows pass 1 had to rewrite (they live in
    /// its own buffer), an unresolved geometry, a missing or failed option line, or
    /// a range too wide for a `u32` row offset. Since the scan is the same pass 1
    /// the inline driver runs, a plan cannot disagree with it about rows or comments.
    pub fn parse_plan(
        bytes: &[u8],
        nports: Option<usize>,
        path: Option<&str>,
        encoding: Option<TouchstoneEncoding>,
        workers: usize,
        min_rows: usize,
    ) -> Option<(PendingParse, ParseSpec, Vec<ParseSegment>)> {
        let src = Self::byte_source(bytes, encoding).ok()?;
        if workers < 2 {
            return None;
        }
        let (stride, block) = Self::resolve_geometry(nports, path)?;
        let ws = src.ws();
        let mut scan = Scan::default();
        scan.lines(bytes, Some(stride), ws, Defer::default());
        // Rows only split whole: a ragged scan rewrites lines into its own buffer,
        // and whole rows alone keep the token count a multiple of `stride`.
        if scan.ragged || scan.option_error.is_some() {
            return None;
        }
        let option = scan.option.take()?;
        let rows = scan.rows.len();
        if rows == 0 || rows < min_rows {
            return None;
        }
        Self::check_budget(rows, block, crate::constants::S_BODY_BUDGET_BYTES).ok()?;
        let spec = ParseSpec {
            block,
            format: option.format,
            wide: scan.wide_rows,
            latin1: matches!(src, ByteSource::Latin1(_)),
        };
        let per = rows.div_ceil(workers);
        let mut segments = Vec::with_capacity(rows.div_ceil(per));
        let mut lo = 0usize;
        while lo < rows {
            let hi = (lo + per).min(rows);
            let start = scan.rows[lo];
            // A segment runs to the next one's first row: whatever sits between
            // (comments, blank lines) belongs to no worker, and rows are read
            // from their own start, so the cut cannot change a value.
            let end = if hi < rows {
                scan.rows[hi]
            } else {
                bytes.len()
            };
            let mut offsets = Vec::with_capacity(hi - lo);
            for &row in &scan.rows[lo..hi] {
                offsets.push(u32::try_from(row - start).ok()?);
            }
            segments.push(ParseSegment {
                start,
                end,
                rows: offsets,
            });
            lo = hi;
        }
        let nports = nports.unwrap_or_else(|| {
            Self::nports_from_filename(&path.map(Self::filename_from_path).unwrap_or_default())
                .expect("resolve_geometry used the same grammar")
        });
        Some((
            PendingParse {
                option,
                comments: scan.comments,
                latin1: spec.latin1,
                nports,
                block,
                path: path.map(str::to_owned),
            },
            spec,
            segments,
        ))
    }

    /// One segment of a planned parse: the values of `rows` (offsets into `bytes`)
    /// as the interleaved buffers a document would hold. A bad token comes back as
    /// its byte range in `bytes`.
    pub fn parse_fill(
        bytes: &[u8],
        rows: &[u32],
        spec: &ParseSpec,
    ) -> Result<(Vec<f64>, Vec<f64>), (usize, usize)> {
        let starts: Vec<usize> = rows.iter().map(|&row| row as usize).collect();
        let (mut f, mut s) = (Vec::new(), Vec::new());
        Self::fill_rows(
            bytes,
            &starts,
            spec.block,
            spec.format,
            spec.rows_ws(),
            &mut f,
            &mut s,
        )?;
        Ok((f, s))
    }

    /// Pass 2: fill f/s buffers in parallel row ranges; single worker inline.
    /// Values are appended to the given buffers, so a caller that feeds windows
    /// never copies an already filled buffer.
    fn fill_rows(
        bytes: &[u8],
        row_starts: &[usize],
        block: usize,
        format: TouchstoneFormat,
        ws: Ws,
        f_out: &mut Vec<f64>,
        s_out: &mut Vec<f64>,
    ) -> Result<(), (usize, usize)> {
        let nrows = row_starts.len();
        if nrows == 0 {
            return Ok(());
        }
        let f_base = f_out.len();
        let s_base = s_out.len();
        f_out.reserve(nrows);
        s_out.reserve(nrows * block);
        let workers = parse_workers(nrows);
        let rows_per = nrows.div_ceil(workers);
        // The offending token's byte range per worker; the lowest offset is the
        // document-order first, matching a sequential parse.
        let mut errors: Vec<(usize, usize)> = Vec::new();
        {
            let f_cap = &mut f_out.spare_capacity_mut()[..nrows];
            let s_cap = &mut s_out.spare_capacity_mut()[..nrows * block];
            let fill_chunk = |lo: usize,
                              fc: &mut [std::mem::MaybeUninit<f64>],
                              sc_chunk: &mut [std::mem::MaybeUninit<f64>]|
             -> Option<(usize, usize)> {
                let starts = &row_starts[lo..lo + fc.len()];
                for (j, &start) in starts.iter().enumerate() {
                    let line = row_at(bytes, start, ws);
                    if let Err(token) = fill_one_row(
                        line,
                        start,
                        format,
                        ws,
                        &mut fc[j],
                        &mut sc_chunk[j * block..(j + 1) * block],
                    ) {
                        return Some(token);
                    }
                }
                None
            };
            if workers == 1 {
                if let Some(e) = fill_chunk(0, f_cap, s_cap) {
                    errors.push(e);
                }
            } else {
                std::thread::scope(|sc| {
                    let mut handles = Vec::new();
                    for (wi, (fc, sc_chunk)) in f_cap
                        .chunks_mut(rows_per)
                        .zip(s_cap.chunks_mut(rows_per * block))
                        .enumerate()
                    {
                        let lo = wi * rows_per;
                        let h = sc.spawn(move || fill_chunk(lo, fc, sc_chunk));
                        handles.push(h);
                    }
                    for h in handles {
                        if let Some(e) = h.join().expect("parse worker panicked") {
                            errors.push(e);
                        }
                    }
                });
            }
        }
        if let Some(token) = errors.into_iter().min() {
            return Err(token);
        }
        // SAFETY: every slot was written by `fill_one_row` (the error path
        // above returns first), so the buffers are fully initialized.
        unsafe {
            f_out.set_len(f_base + nrows);
            s_out.set_len(s_base + nrows * block);
        }
        Ok(())
    }

    /// Shared construction tail of both parse paths: sort + duplicate check,
    /// domain conversion to S, and the Hz master axis. `f_raw`/`s` are moved out.
    #[allow(clippy::too_many_arguments)]
    fn assemble(
        option: OptionLine,
        f_raw: &mut Vec<f64>,
        s: &mut Vec<f64>,
        nports: usize,
        block: usize,
        z0: Z0,
        path: Option<&str>,
        comments: String,
    ) -> Result<Self, TouchstoneError> {
        Self::sort_and_check_f(f_raw, s, block)?;
        // S is the stored domain: the parsed buffer is kept as-is (no
        // copy — the hot ingestion path); every other domain converts
        // through the shared helper.
        let s = if option.parameter == TouchstoneParameter::S {
            std::mem::take(s)
        } else {
            Self::convert_to_s(s, option.parameter, nports, &z0)?
        };
        let name = path
            .map(|p| Self::name_from_filename(&Self::filename_from_path(p)))
            .unwrap_or_default();
        Ok(Self {
            // from_f converts raw (in option.unit) to the Hz master axis and
            // keeps the unit as display metadata (write re-emits it).
            frequency: crate::frequency::Frequency::from_f(std::mem::take(f_raw), option.unit),
            s: Arc::new(s),
            z0,
            // Lossless: `stride_block` bounds nports below u32::MAX.
            nports: nports as u32,
            name,
            comments,
            parameter: option.parameter,
        })
    }

    /// Parse Touchstone from raw bytes. The encoding contract (whitelist
    /// `{UTF-8, ISO-8859-1}`; default = guess UTF-8 → latin-1; explicit =
    /// instruction) decides the [`ByteSource`]; UTF-8 is only *validated*.
    /// `nports` and `path` behave as in [`Touchstone::from_text`].
    pub fn from_bytes(
        bytes: &[u8],
        nports: Option<usize>,
        path: Option<&str>,
        encoding: Option<TouchstoneEncoding>,
    ) -> Result<Self, TouchstoneError> {
        let src = Self::byte_source(bytes, encoding)?;
        Self::parse_body(src, nports, path)
    }

    /// Apply the encoding contract to raw bytes and return the [`ByteSource`]
    /// for [`Touchstone::parse_body`]. UTF-8 is only *validated*; latin-1
    /// needs no validation.
    fn byte_source(
        bytes: &[u8],
        encoding: Option<TouchstoneEncoding>,
    ) -> Result<ByteSource<'_>, TouchstoneError> {
        /// UTF-8 byte-order mark; stripped on every UTF-8 read path.
        const BOM: &[u8] = &[0xEF, 0xBB, 0xBF];
        match encoding {
            None => match std::str::from_utf8(bytes.strip_prefix(BOM).unwrap_or(bytes)) {
                Ok(_) => Ok(ByteSource::Utf8(bytes.strip_prefix(BOM).unwrap_or(bytes))),
                // Latin-1 over the ORIGINAL bytes: BOM stripping belongs to
                // the UTF-8 path (default and explicit must agree).
                Err(_) => Ok(ByteSource::Latin1(bytes)),
            },
            Some(TouchstoneEncoding::Utf8) => {
                let body = bytes.strip_prefix(BOM).unwrap_or(bytes);
                std::str::from_utf8(body).map_err(|_| TouchstoneError::EncodingDecode {
                    encoding: TouchstoneEncoding::Utf8.as_ref().to_owned(),
                })?;
                Ok(ByteSource::Utf8(body))
            }
            // byte↔char bijection, never fails; BOM NOT stripped (UTF-8 path only).
            Some(TouchstoneEncoding::Iso88591) => Ok(ByteSource::Latin1(bytes)),
        }
    }

    /// Encode one char as ISO-8859-1 (the U+0000–U+00FF bijection). A char
    /// beyond U+00FF has no latin-1 byte and errors quoting it.
    fn encode_latin1(ch: char) -> Result<u8, TouchstoneError> {
        u8::try_from(u32::from(ch)).map_err(|_| TouchstoneError::CharNotLatin1 { ch })
    }

    /// Render Touchstone text (as [`Touchstone::to_text`]) and encode it to
    /// bytes. Default encoding = UTF-8 (deliberate deviation from
    /// scikit-rf's latin-1 write default, recorded in the spec); explicit
    /// latin-1 errors on any char beyond U+00FF rather than truncating.
    pub fn to_bytes(
        &self,
        parameter: TouchstoneParameter,
        format: TouchstoneFormat,
        encoding: Option<TouchstoneEncoding>,
    ) -> Result<Vec<u8>, TouchstoneError> {
        let mut out = Vec::new();
        self.write_body(parameter, format, encoding, &mut out)?;
        Ok(out)
    }

    /// Fetch Touchstone bytes over HTTP and parse them via
    /// [`Touchstone::from_bytes`]: the guess chain (UTF-8 → latin-1) or an
    /// explicit `encoding` instruction — the HTTP `charset` header never
    /// participates. Enabled by `native-http` (reqwest/rustls); the browser
    /// reaches `from_url` through its own fetch glue and calls core's
    /// `from_bytes`, so it never enables this feature. The URL's last path
    /// segment feeds the name pipeline; explicit `nports` overrides the
    /// filename inference (as in [`Touchstone::from_bytes`]).
    #[cfg(feature = "native-http")]
    pub async fn from_url(
        url: &str,
        nports: Option<usize>,
        encoding: Option<TouchstoneEncoding>,
    ) -> Result<Self, TouchstoneError> {
        let bytes = Self::fetch_bytes(url).await?;
        let path = Self::url_filename(url);
        Self::from_bytes(&bytes, nports, path.as_deref(), encoding)
    }

    /// URL → name-pipeline filename: strip any query/fragment so
    /// `https://host/d/filter.s1p?v=2` still names `filter` / infers 1,
    /// then take the last path segment. A bare path (`/`) or empty URL has
    /// no filename — `None`, so nports cannot be inferred from it.
    ///
    /// Pure string logic with no I/O, so it is public and unconditional: both
    /// core's native `from_url` and the browser fetch glue reuse it.
    pub fn url_filename(url: &str) -> Option<String> {
        let clean = url.split(['?', '#']).next().unwrap_or(url);
        let name = Self::filename_from_path(clean);
        if name.is_empty() { None } else { Some(name) }
    }

    /// Native HTTP backend: reqwest (rustls). Body delivered as raw bytes —
    /// decoding is the caller's contract. Non-2xx surfaces verbatim.
    #[cfg(feature = "native-http")]
    async fn fetch_bytes(url: &str) -> Result<Vec<u8>, TouchstoneError> {
        let resp = reqwest::get(url)
            .await
            .map_err(|e| TouchstoneError::Fetch {
                url: url.to_owned(),
                reason: e.to_string(),
            })?;
        let status = resp.status();
        if !status.is_success() {
            return Err(TouchstoneError::Fetch {
                url: url.to_owned(),
                reason: status.as_str().to_owned(),
            });
        }
        resp.bytes()
            .await
            .map(|b| b.to_vec())
            .map_err(|e| TouchstoneError::Fetch {
                url: url.to_owned(),
                reason: e.to_string(),
            })
    }

    /// Parse the body of a `#` option line (after the `#`): unit / domain /
    /// format / R (scalar or per-port). Keywords are case-insensitive;
    /// missing keywords fall back to the spec defaults (GHz / S / MA /
    /// R 50 — spec v2.1 Option Line section).
    fn parse_option_line(line: &str) -> Result<OptionLine, TouchstoneError> {
        let mut unit = crate::frequency::FrequencyUnit::GHz;
        let mut parameter = TouchstoneParameter::S;
        let mut format = TouchstoneFormat::MA;
        let mut r: Vec<f64> = Vec::new();
        let mut tokens = line.split_whitespace().peekable();
        while let Some(tok) = tokens.next() {
            if tok.eq_ignore_ascii_case("R") {
                while let Some(v) = tokens.peek() {
                    if v.eq_ignore_ascii_case("R") {
                        break;
                    }
                    let parsed = v.parse::<f64>().map_err(|_| TouchstoneError::Syntax {
                        token: (*v).to_owned(),
                    })?;
                    r.push(parsed);
                    tokens.next();
                }
                continue;
            }
            if let Ok(u) = tok.parse::<crate::frequency::FrequencyUnit>() {
                unit = u;
                continue;
            }
            if let Ok(p) = tok.parse::<TouchstoneParameter>() {
                parameter = p;
                continue;
            }
            if let Ok(f) = tok.parse::<TouchstoneFormat>() {
                format = f;
                continue;
            }
            return Err(TouchstoneError::Syntax {
                token: tok.to_owned(),
            });
        }
        if r.is_empty() {
            r.push(50.0);
        }
        Ok(OptionLine {
            unit,
            parameter,
            format,
            r,
        })
    }

    /// Sort ascending + permute S blocks; duplicate frequency errors.
    /// Ascending axis skips reorder; otherwise radix + in-place cycle permutation.
    fn sort_and_check_f(
        f_hz: &mut [f64],
        s: &mut [f64],
        block: usize,
    ) -> Result<(), TouchstoneError> {
        if f_hz.len() >= 2 && !Self::axis_sorted(f_hz) {
            let order = Self::radix_order(f_hz);
            // Duplicates in sorted order: the first `==` pair is the
            // smallest duplicate (total_cmp keeps ±0 adjacent, so `==`
            // catches them; NaN never equals itself).
            for w in order.windows(2) {
                let (a, b) = (f_hz[w[0] as usize], f_hz[w[1] as usize]);
                if a == b {
                    return Err(TouchstoneError::DuplicateFrequency { f: a });
                }
            }
            Self::permute_blocks(f_hz, s, block, &order);
        }
        Ok(())
    }

    /// True when the axis is strictly ascending with no duplicates — the
    /// whole reorder step is then skipped. Scanned in parallel above the
    /// spawn threshold.
    fn axis_sorted(f_hz: &[f64]) -> bool {
        let n = f_hz.len();
        let npairs = n - 1;
        let clean = |i: usize| {
            f_hz[i] != f_hz[i + 1] && f_hz[i].total_cmp(&f_hz[i + 1]) == std::cmp::Ordering::Less
        };
        let workers = parse_workers(n);
        if workers == 1 {
            return (0..npairs).all(clean);
        }
        let per = npairs.div_ceil(workers);
        std::thread::scope(|sc| {
            let hs: Vec<_> = (0..workers)
                .map(|t| {
                    sc.spawn(move || {
                        let a = t * per;
                        (a..(a + per).min(npairs)).all(clean)
                    })
                })
                .collect();
            hs.into_iter().all(|h| h.join().unwrap_or(false))
        })
    }

    /// Ascending index order by [`sort_key`] (identical to a stable
    /// `total_cmp` sort): parallel 4×16-bit LSD radix above the spawn
    /// threshold, stable std sort below.
    fn radix_order(f_hz: &[f64]) -> Vec<u32> {
        let n = f_hz.len();
        let mut src: Vec<(u64, u32)> = f_hz
            .iter()
            .enumerate()
            .map(|(i, x)| (sort_key(*x), i as u32))
            .collect();
        let workers = parse_workers(n);
        if workers == 1 {
            src.sort_by_key(|a| a.0);
            return src.into_iter().map(|(_, i)| i).collect();
        }
        let per = n.div_ceil(workers);
        let mut cells: Vec<SyncCell<(u64, u32)>> = src.into_iter().map(SyncCell::new).collect();
        let mut scratch: Vec<SyncCell<(u64, u32)>> =
            (0..n).map(|_| SyncCell::new((0, 0))).collect();
        for pass in 0..4u32 {
            let sh = pass * 16;
            let hists: Vec<Vec<u32>> = {
                let sref = &cells;
                std::thread::scope(|sc| {
                    let hs: Vec<_> = (0..workers)
                        .map(|t| {
                            sc.spawn(move || {
                                let mut h = vec![0u32; 65536];
                                let a = t * per;
                                for x in &sref[a..(a + per).min(n)] {
                                    h[((x.get().0 >> sh) & 0xFFFF) as usize] += 1;
                                }
                                h
                            })
                        })
                        .collect();
                    hs.into_iter()
                        .map(|h| h.join().expect("radix worker panicked"))
                        .collect()
                })
            };
            // Digit-major offsets across threads keep the scatter stable;
            // (thread, digit) slots are pairwise disjoint.
            let mut cursors: Vec<Vec<usize>> =
                (0..workers).map(|_| Vec::with_capacity(65536)).collect();
            let mut run = 0usize;
            #[allow(clippy::needless_range_loop)] // digit-major over thread-major hists
            for d in 0..65536 {
                for t in 0..workers {
                    cursors[t].push(run);
                    run += hists[t][d] as usize;
                }
            }
            {
                let sref = &cells;
                let dref = &scratch;
                std::thread::scope(|sc| {
                    for (t, cur) in cursors.iter_mut().enumerate() {
                        sc.spawn(move || {
                            let a = t * per;
                            for x in &sref[a..(a + per).min(n)] {
                                let d = ((x.get().0 >> sh) & 0xFFFF) as usize;
                                dref[cur[d]].set(x.get());
                                cur[d] += 1;
                            }
                        });
                    }
                });
            }
            std::mem::swap(&mut cells, &mut scratch);
        }
        cells.into_iter().map(|c| c.get().1).collect()
    }

    /// Apply `order` to `f_hz` and its S blocks in place by walking the
    /// permutation cycles (one block staged on a scratch buffer).
    fn permute_blocks(f_hz: &mut [f64], s: &mut [f64], block: usize, order: &[u32]) {
        let n = f_hz.len();
        let mut pos: Vec<u32> = vec![0; n];
        for (j, &i) in order.iter().enumerate() {
            pos[i as usize] = j as u32;
        }
        let mut done = vec![0u8; n];
        let mut tmp_s = vec![0f64; block];
        for start in 0..n {
            if done[start] != 0 {
                continue;
            }
            let mut tmp_f = f_hz[start];
            tmp_s.copy_from_slice(&s[start * block..(start + 1) * block]);
            let mut j = start;
            loop {
                let k = pos[j] as usize;
                done[j] = 1;
                if k == start {
                    f_hz[k] = tmp_f;
                    s[k * block..(k + 1) * block].copy_from_slice(&tmp_s);
                    break;
                }
                std::mem::swap(&mut f_hz[k], &mut tmp_f);
                let slot = &mut s[k * block..(k + 1) * block];
                for q in 0..block {
                    std::mem::swap(&mut slot[q], &mut tmp_s[q]);
                }
                j = k;
            }
        }
    }

    /// Convert non-S domain data into S (the only stored domain). Shared by
    /// the parser and the data constructor — single implementation. Callers
    /// answer S themselves (storage passthrough, no copy) before calling,
    /// so `parameter` is always one of Z/Y/G/H here.
    ///
    /// Real reference impedances only (spec forbids complex), so the
    /// power-wave and traveling-wave definitions coincide:
    /// `S = √Z0⁻¹ (Z − Z0)(Z + Z0)⁻¹ √Z0` (and the Y-dual
    /// `S = √Z0⁻¹ (I − Z0·Y)(I + Z0·Y)⁻¹ √Z0`). G/H convert to Y/Z first
    /// (2-port closed form; other port counts error).
    fn convert_to_s(
        data: &[f64],
        parameter: TouchstoneParameter,
        nports: usize,
        z0: &Z0,
    ) -> Result<Vec<f64>, TouchstoneError> {
        if parameter.requires_two_ports() && nports != 2 {
            return Err(TouchstoneError::DomainPortCount {
                domain: parameter.as_ref().to_owned(),
                nports,
            });
        }
        let (_, block) = Self::stride_block(nports, "")?;
        let mut out = Vec::with_capacity(data.len());
        for freq_data in data.chunks(block) {
            let m = Self::matrix_from_interleaved(freq_data);
            // Exhaustive match, no wildcard: adding a TouchstoneParameter
            // variant is a compile error here until it is handled — a new
            // domain can never silently fall into another domain's math.
            // S is answered from storage by the callers; reaching the S
            // arm is a dispatch bug (direct-tested below).
            let s_matrix = match parameter {
                TouchstoneParameter::S => {
                    return Err(TouchstoneError::DispatchViolation {
                        domain: parameter.as_ref().to_owned(),
                    });
                }
                TouchstoneParameter::Z => Self::z_to_s(&m, z0, nports),
                TouchstoneParameter::Y => Self::y_to_s(&m, z0, nports),
                TouchstoneParameter::H => Self::z_to_s(&Self::h_to_z(&m), z0, nports),
                TouchstoneParameter::G => Self::y_to_s(&Self::g_to_y(&m), z0, nports),
            };
            Self::push_interleaved(&s_matrix, &mut out);
        }
        Ok(out)
    }

    /// Row-major complex matrix from an interleaved f64 block (one-shot form for
    /// the read path, which converts a row once and hands the matrix back).
    fn matrix_from_interleaved(data: &[f64]) -> Vec<Complex64> {
        let mut out = Vec::with_capacity(data.len() / 2);
        Self::push_complex_matrix(data, &mut out);
        out
    }

    /// Append the interleaved block as a row-major matrix; flat storage needs none.
    fn push_complex_matrix(data: &[f64], out: &mut Vec<Complex64>) {
        out.clear();
        out.extend(data.chunks(2).map(|p| Complex64::new(p[0], p[1])));
    }

    /// Append a row-major complex matrix to an interleaved f64 buffer.
    fn push_interleaved(m: &[Complex64], out: &mut Vec<f64>) {
        for c in m {
            out.push(c.re);
            out.push(c.im);
        }
    }

    /// H → Z (2-port): `Z = [[Δh/h22, h12/h22], [-h21/h22, 1/h22]]`.
    fn h_to_z(h: &[Complex64]) -> Vec<Complex64> {
        let (h11, h12, h21, h22) = (h[0], h[1], h[2], h[3]);
        let dh = h11 * h22 - h12 * h21;
        vec![
            dh / h22,
            h12 / h22,
            -h21 / h22,
            Complex64::new(1.0, 0.0) / h22,
        ]
    }

    /// G → Y (2-port): `Y = [[Δg/g22, g12/g22], [-g21/g22, 1/g22]]`.
    fn g_to_y(g: &[Complex64]) -> Vec<Complex64> {
        let (g11, g12, g21, g22) = (g[0], g[1], g[2], g[3]);
        let dg = g11 * g22 - g12 * g21;
        vec![
            dg / g22,
            g12 / g22,
            -g21 / g22,
            Complex64::new(1.0, 0.0) / g22,
        ]
    }

    /// Z → S with real per-port z0: `S = √Z0⁻¹ (Z − Z0)(Z + Z0)⁻¹ √Z0`.
    fn z_to_s(z: &[Complex64], z0: &Z0, n: usize) -> Vec<Complex64> {
        let mut a = z.to_vec();
        let mut b = z.to_vec();
        for i in 0..n {
            for j in 0..n {
                if i == j {
                    a[i * n + j] -= Complex64::new(z0.get(i), 0.0);
                    b[i * n + j] += Complex64::new(z0.get(i), 0.0);
                }
            }
        }
        let inv = Self::invert(&b, n);
        let m = Self::mat_mul(&a, &inv, n);
        let mut s = m;
        for i in 0..n {
            for j in 0..n {
                s[i * n + j] *= z0.get(j).sqrt() / z0.get(i).sqrt();
            }
        }
        s
    }

    /// Y → S with real per-port z0: `S = √Z0⁻¹ (I − Z0·Y)(I + Z0·Y)⁻¹ √Z0`.
    fn y_to_s(y: &[Complex64], z0: &Z0, n: usize) -> Vec<Complex64> {
        let mut a = Vec::with_capacity(n * n);
        let mut b = Vec::with_capacity(n * n);
        for i in 0..n {
            for j in 0..n {
                let zy = Complex64::new(z0.get(i), 0.0) * y[i * n + j];
                let id = if i == j {
                    Complex64::new(1.0, 0.0)
                } else {
                    Complex64::new(0.0, 0.0)
                };
                a.push(id - zy);
                b.push(id + zy);
            }
        }
        let inv = Self::invert(&b, n);
        let m = Self::mat_mul(&a, &inv, n);
        let mut s = m;
        for i in 0..n {
            for j in 0..n {
                s[i * n + j] *= z0.get(j).sqrt() / z0.get(i).sqrt();
            }
        }
        s
    }

    /// Product of two row-major complex matrices (one-shot form for the read path).
    fn mat_mul(a: &[Complex64], b: &[Complex64], n: usize) -> Vec<Complex64> {
        let mut out = vec![Complex64::new(0.0, 0.0); n * n];
        Self::mat_mul_into(a, b, n, &mut out);
        out
    }

    /// Accumulate `a × b` into `c`, which the caller owns.
    fn mat_mul_into(a: &[Complex64], b: &[Complex64], n: usize, c: &mut Vec<Complex64>) {
        c.clear();
        c.resize(n * n, Complex64::new(0.0, 0.0));
        for i in 0..n {
            for k in 0..n {
                let aik = a[i * n + k];
                if aik == Complex64::new(0.0, 0.0) {
                    continue;
                }
                for j in 0..n {
                    c[i * n + j] += aik * b[k * n + j];
                }
            }
        }
    }

    /// Gauss–Jordan inverse, one-shot form for the read path.
    fn invert(m: &[Complex64], n: usize) -> Vec<Complex64> {
        let mut aug = Vec::with_capacity(n * 2 * n);
        let mut out = Vec::with_capacity(n * n);
        Self::invert_into(m, n, &mut aug, &mut out);
        out
    }

    /// Invert `m` into `out` through `a`, the `[m | I]` working matrix; both
    /// buffers belong to the caller, so a document reuses them row to row.
    fn invert_into(m: &[Complex64], n: usize, a: &mut Vec<Complex64>, out: &mut Vec<Complex64>) {
        a.clear();
        a.reserve(n * 2 * n);
        for i in 0..n {
            for j in 0..n {
                a.push(m[i * n + j]);
            }
            for j in 0..n {
                a.push(if i == j {
                    Complex64::new(1.0, 0.0)
                } else {
                    Complex64::new(0.0, 0.0)
                });
            }
        }
        let w = 2 * n;
        for col in 0..n {
            let pivot = (col..n)
                .find(|&r| a[r * w + col] != Complex64::new(0.0, 0.0))
                .unwrap_or(col);
            if pivot != col {
                for j in 0..w {
                    a.swap(col * w + j, pivot * w + j);
                }
            }
            let p = a[col * w + col];
            for j in 0..w {
                a[col * w + j] /= p;
            }
            for r in 0..n {
                if r == col {
                    continue;
                }
                let f = a[r * w + col];
                if f == Complex64::new(0.0, 0.0) {
                    continue;
                }
                for j in 0..w {
                    let pivot_val = a[col * w + j];
                    a[r * w + j] -= f * pivot_val;
                }
            }
        }
        out.clear();
        out.reserve(n * n);
        for i in 0..n {
            for j in n..2 * n {
                out.push(a[i * w + j]);
            }
        }
    }

    /// The frequency axis in hertz (forwarded from the inner [`Frequency`]).
    pub fn f(&self) -> Vec<f64> {
        self.frequency.f().expect("live object")
    }

    /// Number of frequency points, read directly from the owned axis.
    ///
    /// The axis is owned by this object and cannot be dropped independently,
    /// so this accessor only reports a point-count overflow and does not copy
    /// the axis.
    pub fn npoints(&self) -> Result<u32, crate::frequency::NpointsError> {
        self.frequency.npoints()
    }

    /// The interleaved S data (the stored master copy, borrowed).
    pub fn s(&self) -> &[f64] {
        &self.s
    }

    /// Clone the reference-counted master buffer for a binding that must
    /// keep the memory alive independently of this object — the node
    /// external `ArrayBuffer` whose GC finalizer drops one `Arc` clone
    /// (zero-copy: the JS view points at this very buffer). Not a
    /// user-facing surface (users read/write through `s`); the `Arc` type
    /// never crosses an FFI boundary, so it cannot surface by construction.
    /// The browser worker returns a structured-clone copy, never an `Arc`.
    pub fn s_arc(&self) -> Arc<Vec<f64>> {
        Arc::clone(&self.s)
    }

    /// The interleaved S data, writable in place. The shape is fixed by
    /// the type system (`&mut [f64]` is a fixed-length slice): callers can
    /// change element values, never the length — `npoints`/`nports` stay
    /// consistent with the axis and z0 by construction, no runtime check.
    /// Errors while a zero-copy view is shared out (`Arc` strong count > 1):
    /// during that window the data is written through the borrowed view
    /// (`s()`), not through here. It backs the node zero-copy write path.
    pub fn s_mut(&mut self) -> Result<&mut [f64], TouchstoneError> {
        Arc::get_mut(&mut self.s)
            .map(Vec::as_mut_slice)
            .ok_or(TouchstoneError::BufferShared)
    }

    /// Build from pure data (no file): frequency axis, interleaved data in
    /// domain `parameter`, scalar-or-per-port real `z0`. The data converts
    /// to S at construction (shared [`Touchstone::convert_to_s`]); version
    /// derives from the z0 VALUES here (all-equal → `"1.0"`, differing →
    /// `"1.1"`) — unlike parsing, which records the version from the file.
    ///
    /// This is the single data entry on every platform (`fromX` factories,
    /// no bare constructor): the bindings expose it as
    /// `from_data`/`fromData` alongside `fromText`/`fromFile`/`fromUrl`.
    ///
    /// Validation: `data.len() == npoints × nports² × 2`; `z0` length 1 or
    /// nports; no duplicate frequencies (shuffled input sorts ascending);
    /// G/H only for 2 ports. Empty semantics: an empty axis with empty data
    /// builds an empty object — nports comes from the z0 shape (len 1 → 1,
    /// len ≥ 2 → len, len 0 → `Z0Shape`) and the axis keeps the passed
    /// display unit, so `to_text` round-trips like a `from_text` zero-row
    /// object; an empty axis carrying data, or a non-empty axis without
    /// data, is `DimensionMismatch`.
    pub fn from_data(
        frequency: &crate::frequency::Frequency,
        data: &[f64],
        z0: &[f64],
        parameter: TouchstoneParameter,
        name: &str,
        comments: &str,
    ) -> Result<Self, TouchstoneError> {
        // nports is inferred from the data shape (npoints known from the
        // axis); z0 must then be scalar or match it. The public count is
        // u32, while shape arithmetic uses usize; this conversion is checked
        // and cannot truncate on the supported 32-bit and 64-bit targets.
        let npoints = usize::try_from(frequency.npoints().expect("live frequency"))
            .expect("u32 fits usize on supported targets");
        if npoints == 0 && data.is_empty() {
            // Empty axis + empty data: an empty object. Nothing else
            // carries the port count, so nports comes from the z0 shape;
            // the passed axis's display unit is preserved (the axis is
            // rebuilt here because `Frequency` is not `Clone` — the LIVE
            // count is per-owner).
            let nports = match z0.len() {
                0 => return Err(TouchstoneError::Z0Shape { len: 0, nports: 0 }),
                1 => 1,
                len => len,
            };
            // Same domain port check the (empty) conversion loop would
            // never reach: mirrors from_text on zero-row G/H files.
            if parameter.requires_two_ports() && nports != 2 {
                return Err(TouchstoneError::DomainPortCount {
                    domain: parameter.as_ref().to_owned(),
                    nports,
                });
            }
            let z0 = Z0::from_values(z0, nports)?;
            let unit = frequency.unit().expect("live frequency");
            return Ok(Self {
                frequency: crate::frequency::Frequency::from_f(vec![], unit),
                s: Arc::new(Vec::new()),
                z0,
                nports: nports as u32,
                name: name.to_owned(),
                comments: comments.to_owned(),
                parameter,
            });
        }
        // Exactly one side empty: no port count can be derived, and the
        // shape math below would build a broken nports=0 object.
        if npoints == 0 || data.is_empty() {
            return Err(TouchstoneError::DimensionMismatch {
                data_len: data.len(),
                npoints,
                nports: 0,
            });
        }
        if !data.len().is_multiple_of(npoints * 2) {
            return Err(TouchstoneError::DimensionMismatch {
                data_len: data.len(),
                npoints,
                nports: 0,
            });
        }
        let cells = data.len() / (npoints * 2);
        let nports = (cells as f64).sqrt().round() as usize;
        if nports * nports != cells {
            return Err(TouchstoneError::DimensionMismatch {
                data_len: data.len(),
                npoints,
                nports,
            });
        }
        let z0 = Z0::from_values(z0, nports)?;
        let mut f_hz = frequency.f().expect("live frequency");
        let mut s = data.to_vec();
        Self::sort_and_check_f(&mut f_hz, &mut s, 2 * nports * nports)?;
        // S is the stored domain: the sorted buffer is kept as-is (no
        // second copy); every other domain converts via the shared helper.
        let s = if parameter == TouchstoneParameter::S {
            s
        } else {
            Self::convert_to_s(&s, parameter, nports, &z0)?
        };
        Ok(Self {
            frequency: crate::frequency::Frequency::from_f(
                f_hz,
                crate::frequency::FrequencyUnit::Hz,
            ),
            s: Arc::new(s),
            z0,
            nports: nports as u32,
            name: name.to_owned(),
            comments: comments.to_owned(),
            parameter,
        })
    }

    /// Unified data accessor: domain × format. `RI` returns interleaved
    /// re/im; `MA`/`DB` return interleaved (mag|db, deg) real pairs.
    /// `(S, RI)` borrows the stored body (zero copy); everything else is
    /// computed fresh.
    pub fn data(
        &self,
        parameter: TouchstoneParameter,
        format: TouchstoneFormat,
    ) -> Result<std::borrow::Cow<'_, [f64]>, TouchstoneError> {
        use std::borrow::Cow;
        if parameter == TouchstoneParameter::S {
            return match format {
                TouchstoneFormat::RI => Ok(Cow::Borrowed(&self.s)),
                TouchstoneFormat::MA => Ok(Cow::Owned(Self::to_ma(&self.s))),
                TouchstoneFormat::DB => Ok(Cow::Owned(Self::to_db(&self.s))),
            };
        }
        let domain = Self::s_to_domain(&self.s, parameter, self.nports as usize, &self.z0)?;
        Ok(match format {
            TouchstoneFormat::RI => Cow::Owned(domain),
            TouchstoneFormat::MA => Cow::Owned(Self::to_ma(&domain)),
            TouchstoneFormat::DB => Cow::Owned(Self::to_db(&domain)),
        })
    }

    /// Z property: interleaved re/im (computed, not cached).
    pub fn z(&self) -> Vec<f64> {
        Self::s_to_domain(
            &self.s,
            TouchstoneParameter::Z,
            self.nports as usize,
            &self.z0,
        )
        .expect("Z valid for any port count")
    }

    pub fn y(&self) -> Vec<f64> {
        Self::s_to_domain(
            &self.s,
            TouchstoneParameter::Y,
            self.nports as usize,
            &self.z0,
        )
        .expect("Y valid for any port count")
    }

    /// G property (2-port only).
    pub fn g(&self) -> Result<Vec<f64>, TouchstoneError> {
        if self.nports != 2 {
            return Err(TouchstoneError::DomainPortCount {
                domain: "G".to_owned(),
                nports: self.nports as usize,
            });
        }
        Ok(
            Self::s_to_domain(&self.s, TouchstoneParameter::G, 2, &self.z0)
                .expect("2-port checked"),
        )
    }

    /// H property (2-port only).
    pub fn h(&self) -> Result<Vec<f64>, TouchstoneError> {
        if self.nports != 2 {
            return Err(TouchstoneError::DomainPortCount {
                domain: "H".to_owned(),
                nports: self.nports as usize,
            });
        }
        Ok(
            Self::s_to_domain(&self.s, TouchstoneParameter::H, 2, &self.z0)
                .expect("2-port checked"),
        )
    }

    /// S → Z/Y/G/H (the backend of the domain shortcut properties and the
    /// non-S branch of [`Touchstone::data`]). S is answered from storage by
    /// the public accessor before this call; the S arm is a defensive error
    /// (direct-tested below), never a silent fallback.
    fn s_to_domain(
        s: &[f64],
        domain: TouchstoneParameter,
        nports: usize,
        z0: &Z0,
    ) -> Result<Vec<f64>, TouchstoneError> {
        if matches!(domain, TouchstoneParameter::G | TouchstoneParameter::H) && nports != 2 {
            return Err(TouchstoneError::DomainPortCount {
                domain: domain.as_ref().to_owned(),
                nports,
            });
        }
        let (_, block) = Self::stride_block(nports, "")?;
        let mut out = Vec::with_capacity(s.len());
        let mut sc = DomainScratch::default();
        for freq_s in s.chunks(block) {
            // S is answered from storage before this call; the check stays in the
            // loop so an empty document still yields an empty body (tested below).
            if matches!(domain, TouchstoneParameter::S) {
                return Err(TouchstoneError::DispatchViolation {
                    domain: domain.as_ref().to_owned(),
                });
            }
            Self::push_interleaved(
                Self::convert_row(domain, freq_s, nports, z0, &mut sc),
                &mut out,
            );
        }
        Ok(out)
    }

    /// One S row → one domain block, held in `sc` and returned as the block to
    /// store: the accessors and the fused writer run this one dispatch. The match
    /// is exhaustive, so a new `TouchstoneParameter` variant is a compile error
    /// rather than a domain computing as another. Callers answer S beforehand.
    fn convert_row<'s>(
        domain: TouchstoneParameter,
        s_row: &[f64],
        n: usize,
        z0: &Z0,
        sc: &'s mut DomainScratch,
    ) -> &'s [Complex64] {
        Self::s_to_z(z0, n, s_row, sc);
        let DomainScratch { z, aug, d, .. } = &mut *sc;
        match domain {
            // Z is already the answer; every other domain converts into `d`.
            TouchstoneParameter::Z => return z,
            TouchstoneParameter::Y => Self::invert_into(z, n, aug, d),
            TouchstoneParameter::G => Self::z_to_g_into(z, d),
            TouchstoneParameter::H => Self::z_to_h_into(z, d),
            TouchstoneParameter::S => unreachable!("S is answered before this call"),
        }
        d
    }

    /// S → Z with real per-port z0: `Z = √z0 (I+S)(I−S)⁻¹ √z0` (the exact inverse
    /// of [`Touchstone::z_to_s`]). Reads the interleaved row, writes `sc.z`, and
    /// borrows every temporary from the caller.
    fn s_to_z(z0: &Z0, n: usize, s_row: &[f64], sc: &mut DomainScratch) {
        let DomainScratch {
            a, b, aug, inv, z, ..
        } = sc;
        a.clear();
        b.clear();
        for i in 0..n {
            for j in 0..n {
                let s = Complex64::new(s_row[2 * (i * n + j)], s_row[2 * (i * n + j) + 1]);
                let id = if i == j {
                    Complex64::new(1.0, 0.0)
                } else {
                    Complex64::new(0.0, 0.0)
                };
                a.push(id + s);
                b.push(id - s);
            }
        }
        Self::invert_into(b, n, aug, inv);
        Self::mat_mul_into(a, inv, n, z);
        for i in 0..n {
            for j in 0..n {
                z[i * n + j] *= (z0.get(i) * z0.get(j)).sqrt();
            }
        }
    }

    /// Z → G (2-port) into `out`, from the port definitions
    /// (`I1 = G11·V1 + G12·I2`, `V2 = G21·V1 + G22·I2`):
    /// `G = [[1/z11, -z12/z11],[z21/z11, Δz/z11]]`.
    fn z_to_g_into(z: &[Complex64], out: &mut Vec<Complex64>) {
        let (z11, z12, z21, z22) = (z[0], z[1], z[2], z[3]);
        let dz = z11 * z22 - z12 * z21;
        out.clear();
        out.extend_from_slice(&[
            Complex64::new(1.0, 0.0) / z11,
            -z12 / z11,
            z21 / z11,
            dz / z11,
        ]);
    }

    /// Z → H (2-port) into `out`, from the port definitions
    /// (`V1 = H11·I1 + H12·V2`, `I2 = H21·I1 + H22·V2`):
    /// `H = [[Δz/z22, z12/z22],[-z21/z22, 1/z22]]`.
    fn z_to_h_into(z: &[Complex64], out: &mut Vec<Complex64>) {
        let (z11, z12, z21, z22) = (z[0], z[1], z[2], z[3]);
        let dz = z11 * z22 - z12 * z21;
        out.clear();
        out.extend_from_slice(&[
            dz / z22,
            z12 / z22,
            -z21 / z22,
            Complex64::new(1.0, 0.0) / z22,
        ]);
    }

    /// Complex interleaved → (mag, deg) pairs. Angles in degrees (spec).
    fn to_ma(data: &[f64]) -> Vec<f64> {
        data.chunks(2)
            .flat_map(|p| {
                let c = Complex64::new(p[0], p[1]);
                [c.norm(), c.arg().to_degrees()]
            })
            .collect()
    }

    /// Complex interleaved → (db, deg) pairs. dB = 20·log₁₀|c| (spec:
    /// S-parameters are amplitude ratios).
    fn to_db(data: &[f64]) -> Vec<f64> {
        data.chunks(2)
            .flat_map(|p| {
                let c = Complex64::new(p[0], p[1]);
                [20.0 * c.norm().log10(), c.arg().to_degrees()]
            })
            .collect()
    }

    /// Per-port reference impedance (the scalar form expands on demand).
    pub fn z0(&self) -> std::borrow::Cow<'_, [f64]> {
        self.z0.cow(self.nports as usize)
    }

    /// Replace the reference impedance: len 1 (shared) or len `nports`;
    /// all-equal folds to the scalar form, so [`Touchstone::version`] flips
    /// both ways. Values must be finite; stored S is NOT renormalized.
    pub fn set_z0(&mut self, values: &[f64]) -> Result<(), TouchstoneError> {
        if let Some(i) = values.iter().position(|v| !v.is_finite()) {
            return Err(TouchstoneError::Z0NotFinite { index: i });
        }
        self.z0 = Z0::from_values(values, self.nports as usize)?;
        Ok(())
    }

    /// Replace one port's reference impedance; version follows the result.
    pub fn set_port_z0(&mut self, index: usize, value: f64) -> Result<(), TouchstoneError> {
        if !value.is_finite() {
            return Err(TouchstoneError::Z0NotFinite { index });
        }
        let n = self.nports as usize;
        if index >= n {
            return Err(TouchstoneError::PortIndexOutOfRange { index, nports: n });
        }
        let mut values = self.z0.to_vec(n);
        values[index] = value;
        self.z0 = Z0::from_values(&values, n)?;
        Ok(())
    }

    /// Build the full write path: a property cannot take a parameter, so this
    /// composes the output filename from `name`/`parameter`/`nports`.
    /// `parameter` is the domain actually being written (the write verb's
    /// argument), so the extension always matches the file's real content.
    /// Four shapes:
    /// - empty → `name.{P}Np`
    /// - directory → `dir/name.{P}Np` (native `is_dir()` probe)
    /// - dir+name → append `.{P}Np`
    /// - dir+name+extension → grammar-strip, rebuild the correct extension
    ///   (domain letter = real written parameter, n = real nports — a wrong
    ///   extension is mechanically impossible).
    ///
    /// Pure string logic with one optional native `is_dir()` probe (harmless on
    /// wasm, where a trailing slash is the directory signal), so it is public
    /// and unconditional: both core's native `to_file` and the browser
    /// `toFile` glue reuse it.
    pub fn write_path(&self, path: Option<&str>, parameter: TouchstoneParameter) -> String {
        // Lowercase extension (`.z2p`): the closed grammar `\.[ghsyz]\d+p`
        // in its canonical written form, matching the spec scenarios.
        let ext = format!(
            ".{}{}p",
            parameter.as_ref().to_ascii_lowercase(),
            self.nports
        );
        let name_ext = format!("{}{}", self.name, ext);
        let Some(path) = path else {
            return name_ext;
        };
        if path.is_empty() {
            return name_ext;
        }
        // Native: an existing directory segment gets the default name.
        // A trailing slash is the portable directory signal (the browser
        // has no filesystem to probe with `is_dir`).
        if path.ends_with('/') || std::path::Path::new(path).is_dir() {
            return format!("{}/{}", path.trim_end_matches('/'), name_ext);
        }
        let filename = Self::filename_from_path(path);
        let stem = Self::name_from_filename(&filename);
        let parent = &path[..path.len() - filename.len()];
        format!("{parent}{stem}{ext}")
    }

    /// Render Touchstone text: `#` option line (R shape = stored z0 variant),
    /// comments and data rows in `parameter`/`format`. Numbers use
    /// shortest-roundtrip formatting (write→read bit-exact). UTF-8 bytes.
    pub fn to_text(
        &self,
        parameter: TouchstoneParameter,
        format: TouchstoneFormat,
    ) -> Result<String, TouchstoneError> {
        let mut out = Vec::new();
        self.write_body(parameter, format, Some(TouchstoneEncoding::Utf8), &mut out)?;
        Ok(String::from_utf8(out).expect("UTF-8 encoding is valid UTF-8 by construction"))
    }

    /// Begin an incremental export for a caller whose sink sits across an FFI
    /// boundary (the browser's `toWritable` pump): validate the request, encode
    /// the header, hand back a cursor over the row chunks. Concatenating the
    /// header with every chunk yields exactly [`Touchstone::to_bytes`]' bytes —
    /// both walk this one chunk loop, so an incremental export cannot drift from
    /// a one-shot one. Every logic error surfaces here, before the sink sees a
    /// byte. `parameter`/`format`/`encoding` behave as in [`Touchstone::to_bytes`].
    pub fn to_chunks(
        &self,
        parameter: TouchstoneParameter,
        format: TouchstoneFormat,
        encoding: Option<TouchstoneEncoding>,
    ) -> Result<(Vec<u8>, TouchstoneChunks), TouchstoneError> {
        let header = self.write_header(parameter, format, encoding)?;
        let n = self.nports as usize;
        let (_, block) = Self::stride_block(n, "")?;
        Ok((header, self.row_chunks(parameter, format, block)))
    }

    /// Build the sequential cursor over the scaled axis: the shared tail of the
    /// one-shot row loop and [`Touchstone::to_chunks`].
    fn row_chunks(
        &self,
        parameter: TouchstoneParameter,
        format: TouchstoneFormat,
        block: usize,
    ) -> TouchstoneChunks {
        // Frequencies are written in the display unit carried by the axis.
        let f = self
            .frequency
            .f_scaled()
            .expect("owned axis, never dropped");
        TouchstoneChunks {
            parameter,
            format,
            n: self.nports as usize,
            // The z0 snapshot keeps the body consistent with the header a
            // caller already holds, whatever `set_z0` does afterwards.
            z0: self.z0.clone(),
            nchunks: f.len().div_ceil(ROW_CHUNK),
            f,
            // One `Arc` clone of the stored body: a refcount bump, never a copy.
            s: Arc::clone(&self.s),
            block,
            chunk_index: 0,
        }
    }

    /// Byte-layer output engine: header encodes first, then rows render as
    /// ryu bytes; parallel steal + reorder above the spawn threshold.
    fn write_body<W: std::io::Write>(
        &self,
        parameter: TouchstoneParameter,
        format: TouchstoneFormat,
        encoding: Option<TouchstoneEncoding>,
        mut sink: W,
    ) -> Result<(), TouchstoneError> {
        let header = self.write_header(parameter, format, encoding)?;
        sink.write_all(&header).map_err(Self::write_io_err)?;
        self.write_rows(parameter, format, &mut sink)
    }

    /// Validate the request and build the header bytes (comments + option
    /// line) without touching any sink: every logic error (rejected domain,
    /// beyond-latin-1 comment) surfaces here, before a file is created.
    fn write_header(
        &self,
        parameter: TouchstoneParameter,
        format: TouchstoneFormat,
        encoding: Option<TouchstoneEncoding>,
    ) -> Result<Vec<u8>, TouchstoneError> {
        let encoding = encoding.unwrap_or(TouchstoneEncoding::Utf8);
        let n = self.nports as usize;
        // A rejected domain (G/H on a wrong port count) touches nothing.
        if parameter.requires_two_ports() && n != 2 {
            return Err(TouchstoneError::DomainPortCount {
                domain: parameter.as_ref().to_owned(),
                nports: n,
            });
        }
        let mut header = String::new();
        for c in self.comments.lines() {
            header.push_str("! ");
            header.push_str(c);
            header.push('\n');
        }
        header.push_str(&format!(
            "# {} {} {} R {}",
            // Option-line keywords are canonical uppercase (spec spelling:
            // GHZ/MA/RI...), matching the write-uppercase ruling.
            self.frequency
                .unit()
                .expect("owned axis, never dropped")
                .as_ref()
                .to_ascii_uppercase(),
            parameter.as_ref(),
            format.as_ref(),
            // The stored shape decides the R column count.
            match &self.z0 {
                Z0::Scalar(v) => Self::format_number(*v),
                Z0::Ports(v) => v
                    .iter()
                    .map(|v| Self::format_number(*v))
                    .collect::<Vec<_>>()
                    .join(" "),
            }
        ));
        header.push('\n');
        // A beyond-latin-1 comment fails here, before any sink write.
        Ok(match encoding {
            TouchstoneEncoding::Utf8 => header.into_bytes(),
            TouchstoneEncoding::Iso88591 => header
                .chars()
                .map(Self::encode_latin1)
                .collect::<Result<Vec<u8>, _>>()?,
        })
    }

    /// Stream rows: fused transform + ryu per row, parallel steal above threshold.
    fn write_rows<W: std::io::Write>(
        &self,
        parameter: TouchstoneParameter,
        format: TouchstoneFormat,
        mut sink: W,
    ) -> Result<(), TouchstoneError> {
        let n = self.nports as usize;
        let (_, block) = Self::stride_block(n, "")?;
        // One builder scales the axis and counts chunks for both drivers.
        let mut chunks = self.row_chunks(parameter, format, block);
        let (npoints, nchunks) = (chunks.npoints(), chunks.nchunks());
        let workers = parse_workers(npoints).min(nchunks.max(1));
        if workers == 1 {
            // The same cursor an incremental export hands out: one sequential
            // chunk loop behind every single-threaded export.
            while let Some(bytes) = chunks.next_chunk() {
                sink.write_all(&bytes).map_err(Self::write_io_err)?;
            }
            return Ok(());
        }
        let ctx = RowCtx {
            parameter,
            format,
            n,
            z0: &self.z0,
        };
        let mut staged: std::collections::BTreeMap<usize, Vec<u8>> =
            std::collections::BTreeMap::new();
        let mut expect = 0usize;
        let next = std::sync::atomic::AtomicUsize::new(0);
        let (f, s) = (&chunks.f, chunks.s.as_slice());
        std::thread::scope(|sc| -> Result<(), TouchstoneError> {
            // Channel built inside the scope body: an early `?` below then
            // drops the receiver before join, waking a blocked worker.
            let (tx, rx) = std::sync::mpsc::sync_channel::<(usize, Vec<u8>)>(8);
            for _ in 0..workers {
                let tx = tx.clone();
                let next = &next;
                sc.spawn(move || {
                    loop {
                        let ci = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                        if ci >= nchunks {
                            break;
                        }
                        let rows = Self::chunk_rows(ci, npoints);
                        let bytes = Self::render_chunk(&ctx, f, s, rows, block);
                        // A failed send means the receiver is gone: stop.
                        if tx.send((ci, bytes)).is_err() {
                            break;
                        }
                    }
                });
            }
            drop(tx);
            while expect < nchunks {
                // Workers send every chunk they take or stop on a closed
                // channel, so the receiver cannot drain early.
                let (ci, bytes) = rx.recv().expect("one chunk per row block");
                staged.insert(ci, bytes);
                Self::flush_prefix(&mut sink, &mut staged, &mut expect)?;
            }
            Ok(())
        })?;
        Ok(())
    }

    /// Row range owned by chunk `ci`: the one source of chunk boundaries.
    fn chunk_rows(ci: usize, npoints: usize) -> std::ops::Range<usize> {
        let lo = ci * ROW_CHUNK;
        lo..(lo + ROW_CHUNK).min(npoints)
    }

    /// Render `rows` into bytes; both write drivers call only this renderer.
    fn render_chunk(
        ctx: &RowCtx<'_>,
        f: &[f64],
        s: &[f64],
        rows: std::ops::Range<usize>,
        block: usize,
    ) -> Vec<u8> {
        let mut out = Vec::with_capacity(rows.len() * (block + 1) * 8);
        let mut buf = ryu::Buffer::new();
        let mut scratch = Vec::with_capacity(block);
        let mut math = DomainScratch::default();
        for i in rows {
            let row = &mut RowBuf {
                ryu_buf: &mut buf,
                out: &mut out,
                scratch: &mut scratch,
                math: &mut math,
            };
            Self::render_row_fused(ctx, row, f[i], &s[i * block..(i + 1) * block]);
        }
        out
    }

    /// Hand staged chunks to the sink: only the contiguous index prefix
    /// advances, so out-of-order rendering changes nothing.
    fn flush_prefix<W: std::io::Write>(
        sink: &mut W,
        staged: &mut std::collections::BTreeMap<usize, Vec<u8>>,
        expect: &mut usize,
    ) -> Result<(), TouchstoneError> {
        while let Some(bytes) = staged.remove(expect) {
            sink.write_all(&bytes).map_err(Self::write_io_err)?;
            *expect += 1;
        }
        Ok(())
    }

    fn write_io_err(source: std::io::Error) -> TouchstoneError {
        TouchstoneError::Io {
            context: "writing touchstone output".to_owned(),
            source,
        }
    }

    /// One row: fused domain transform + format conversion, zero intermediate buffer.
    fn render_row_fused(ctx: &RowCtx<'_>, row: &mut RowBuf, freq: f64, s_row: &[f64]) {
        let RowCtx {
            parameter,
            format,
            n,
            z0,
        } = *ctx;
        let RowBuf {
            ryu_buf,
            out,
            scratch,
            math,
        } = row;
        scratch.clear();
        if parameter == TouchstoneParameter::S {
            scratch.extend_from_slice(s_row);
        } else {
            Self::push_interleaved(Self::convert_row(parameter, s_row, n, z0, math), scratch);
        }
        // Internal storage is row-major (N11, N12, N21, N22); v1.x 2-port
        // files use N11, N21, N12, N22 — swap off-diagonals back at the
        // I/O boundary so consumers never see a special 2-port order.
        if n == 2 {
            scratch.swap(2, 4);
            scratch.swap(3, 5);
        }
        out.extend_from_slice(ryu_buf.format(freq).as_bytes());
        match format {
            TouchstoneFormat::RI => {
                for v in scratch.iter() {
                    out.push(b' ');
                    out.extend_from_slice(ryu_buf.format(*v).as_bytes());
                }
            }
            TouchstoneFormat::MA | TouchstoneFormat::DB => {
                let db = format == TouchstoneFormat::DB;
                for p in scratch.chunks(2) {
                    let c = Complex64::new(p[0], p[1]);
                    let mag = if db {
                        20.0 * c.norm().log10()
                    } else {
                        c.norm()
                    };
                    out.push(b' ');
                    out.extend_from_slice(ryu_buf.format(mag).as_bytes());
                    out.push(b' ');
                    out.extend_from_slice(ryu_buf.format(c.arg().to_degrees()).as_bytes());
                }
            }
        }
        out.push(b'\n');
    }

    /// Shortest-roundtrip decimal via `ryu`: byte-identical to std
    /// `to_string` across the normal range, scientific notation at extreme
    /// exponents (which the parser reads back bit-exactly), and non-finite
    /// values render as `inf` / `-inf` / `NaN` without panicking.
    fn format_number(v: f64) -> String {
        let mut buf = ryu::Buffer::new();
        buf.format(v).to_owned()
    }

    /// Streaming `BufWriter<File>` sink; header errors surface before file
    /// creation. Handle drops on both paths (rewritable after failure).
    pub fn to_file(
        &self,
        path: &str,
        parameter: TouchstoneParameter,
        format: TouchstoneFormat,
        encoding: Option<TouchstoneEncoding>,
    ) -> Result<(), TouchstoneError> {
        let full = self.write_path(Some(path), parameter);
        let header = self.write_header(parameter, format, encoding)?;
        let file = std::fs::File::create(&full).map_err(|e| TouchstoneError::Io {
            context: format!("creating {full:?}"),
            source: e,
        })?;
        use std::io::Write as _;
        let mut sink = std::io::BufWriter::with_capacity(1 << 20, file);
        let r = (|| -> Result<(), TouchstoneError> {
            sink.write_all(&header).map_err(Self::write_io_err)?;
            self.write_rows(parameter, format, &mut sink)?;
            sink.flush().map_err(Self::write_io_err)
        })();
        // `sink` (and its File) drops here on both paths: the handle is
        // closed before this call returns, success or failure.
        r
    }

    /// mmap → [`Touchstone::parse_body`]; map drops on return (path deletable).
    /// Zero-length file → `MissingOptionLine`. Falls back to `fs::read` without mmap.
    pub fn from_file(
        path: &str,
        nports: Option<usize>,
        encoding: Option<TouchstoneEncoding>,
    ) -> Result<Self, TouchstoneError> {
        #[cfg(feature = "native-mmap")]
        // SAFETY: opened read-only and held for the whole parse; an external
        // truncate mid-parse surfaces as SIGBUS.
        return Self::map_file(path, nports, encoding, |file| unsafe {
            memmap2::Mmap::map(file)
        });
        #[cfg(not(feature = "native-mmap"))]
        return Self::read_file(path, nports, encoding);
    }

    /// `from_file` with the mapping step supplied by the caller.
    #[cfg(feature = "native-mmap")]
    fn map_file<M>(
        path: &str,
        nports: Option<usize>,
        encoding: Option<TouchstoneEncoding>,
        map: M,
    ) -> Result<Self, TouchstoneError>
    where
        M: FnOnce(&std::fs::File) -> Result<memmap2::Mmap, std::io::Error>,
    {
        let io_err =
            |context: String, source: std::io::Error| TouchstoneError::Io { context, source };
        let file = std::fs::File::open(path).map_err(|e| io_err(format!("opening {path:?}"), e))?;
        let mapped = if file.metadata().map(|m| m.len() == 0).unwrap_or(false) {
            None
        } else {
            let mm = map(&file).map_err(|e| io_err(format!("mapping {path:?}"), e))?;
            Some(mm)
        };
        let bytes: &[u8] = mapped.as_deref().unwrap_or(&[]);
        let src = Self::byte_source(bytes, encoding)?;
        Self::parse_body(src, nports, Some(path))
    }

    #[cfg(not(feature = "native-mmap"))]
    fn read_file(
        path: &str,
        nports: Option<usize>,
        encoding: Option<TouchstoneEncoding>,
    ) -> Result<Self, TouchstoneError> {
        let io_err =
            |context: String, source: std::io::Error| TouchstoneError::Io { context, source };
        let bytes = std::fs::read(path).map_err(|e| io_err(format!("reading {path:?}"), e))?;
        let src = Self::byte_source(&bytes, encoding)?;
        Self::parse_body(src, nports, Some(path))
    }

    pub fn nports(&self) -> u32 {
        self.nports
    }

    pub fn name(&self) -> &str {
        &self.name
    }

    pub fn comments(&self) -> &str {
        &self.comments
    }

    /// File format version, derived from the stored z0 shape.
    pub fn version(&self) -> &'static str {
        self.z0.version()
    }

    pub fn parameter(&self) -> TouchstoneParameter {
        self.parameter
    }

    pub fn filename_from_path(path: &str) -> String {
        std::path::Path::new(path)
            .file_name()
            .map(|n| n.to_string_lossy().into_owned())
            .unwrap_or_default()
    }

    /// Filename → stem: strip a trailing Touchstone extension
    /// (`.s2p`/`.Z4p`…, grammar `\.[ghsyz]\d+p`, case-insensitive). On no
    /// match the whole string is returned unstripped — never a
    /// "last dot" guess (`2026.10.09` keeps `.09`).
    pub fn name_from_filename(filename: &str) -> String {
        match Self::ext_match(filename) {
            Some(start) => filename[..start].to_owned(),
            None => filename.to_owned(),
        }
    }

    /// Grammar match returns the declared count; no match is an error
    /// guiding the caller to pass nports explicitly. A matched count of 0 is
    /// `NportsInvalid`; digits overflowing `usize` are `NportsTooLarge`.
    pub fn nports_from_filename(filename: &str) -> Result<usize, TouchstoneError> {
        match Self::ext_match(filename) {
            Some(start) => {
                // grammar: '.' + domain letter + digits + 'p'
                let digits = &filename[start + 2..filename.len() - 1];
                let n = digits
                    .parse::<usize>()
                    .map_err(|_| TouchstoneError::NportsTooLarge {
                        filename: filename.to_owned(),
                        value: digits.to_owned(),
                    })?;
                if n == 0 {
                    return Err(TouchstoneError::NportsInvalid {
                        filename: filename.to_owned(),
                        nports: 0,
                    });
                }
                Ok(n)
            }
            None => Err(TouchstoneError::NportsNoMatch {
                filename: filename.to_owned(),
            }),
        }
    }

    /// Byte offset where the trailing Touchstone extension grammar
    /// (`\.[ghsyz]\d+p$`, case-insensitive) begins, or `None` when the
    /// filename does not match. Only the LAST dot is considered, and the
    /// grammar must run to the end of the string.
    fn ext_match(filename: &str) -> Option<usize> {
        let i = filename.rfind('.')?;
        // need at least: '.' + domain + digit(s) + 'p'
        let bytes = filename.as_bytes();
        if i + 3 > bytes.len() {
            return None;
        }
        let domain = bytes[i + 1];
        if !matches!(
            domain.to_ascii_lowercase(),
            b'g' | b'h' | b's' | b'y' | b'z'
        ) {
            return None;
        }
        if !bytes[bytes.len() - 1].eq_ignore_ascii_case(&b'p') {
            return None;
        }
        let digits = &bytes[i + 2..bytes.len() - 1];
        if digits.is_empty() || !digits.iter().all(u8::is_ascii_digit) {
            return None;
        }
        Some(i)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn two_port_z() -> Touchstone {
        let text = "# GHZ Z RI R 50\n1.0 50 0 0 0 0 0 50 0";
        Touchstone::from_text(text, Some(2), Some("/tmp/dir/x.s2p")).unwrap()
    }

    #[test]
    fn budget_guard_accepts_within_and_rejects_over() {
        // 100 rows × block 2 × 8 bytes = 1600 needed.
        assert!(
            Touchstone::check_budget(100, 2, Some(1600)).is_ok(),
            "exact fit"
        );
        let err = Touchstone::check_budget(101, 2, Some(1600)).unwrap_err();
        let msg = err.to_string();
        assert!(msg.contains("101"), "error quotes the exact points: {msg}");
        assert!(msg.contains("1600"), "error quotes the budget: {msg}");
        assert!(
            msg.contains("native") && msg.contains("python/node"),
            "error points at the native builds: {msg}"
        );
    }

    #[cfg(feature = "native-mmap")]
    #[test]
    fn from_file_reports_a_refused_mapping() {
        // No platform can make the OS refuse a mapping from a test.
        let dir = std::env::temp_dir().join("netwave_map_refused");
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join("dut.s1p");
        std::fs::write(&path, b"# GHZ S RI R 50\n1.0 0.1 0.2\n").unwrap();
        let err = Touchstone::map_file(path.to_str().unwrap(), None, None, |_| {
            Err(std::io::Error::other("refused"))
        })
        .unwrap_err();
        assert!(
            matches!(&err, TouchstoneError::Io { context, .. }
                if context.contains("mapping") && context.contains("dut.s1p")),
            "a refused mapping is an IO error naming the path: {err}"
        );
        std::fs::remove_dir_all(&dir).ok();
    }

    #[test]
    fn budget_guard_without_budget_accepts_every_row_count() {
        // Native builds hand the guard `None`: no ceiling, not even overflow.
        assert!(Touchstone::check_budget(usize::MAX, usize::MAX, None).is_ok());
    }

    #[test]
    fn budget_guard_multiply_never_overflows() {
        // rows × block × 8 overflows u64; the guard must reject, not panic.
        let err =
            Touchstone::check_budget(usize::MAX, usize::MAX, Some(2_500_000_000)).unwrap_err();
        assert!(matches!(
            err,
            TouchstoneError::MemoryBudgetExceeded {
                points: usize::MAX,
                ..
            }
        ));
    }

    #[cfg(not(feature = "wasm-budget"))]
    #[test]
    fn native_build_carries_no_budget() {
        // The default (native) build has no ceiling: the guard constant is
        // None, so parse_body can never raise MemoryBudgetExceeded here.
        assert_eq!(crate::constants::S_BODY_BUDGET_BYTES, None);
    }

    #[cfg(feature = "wasm-budget")]
    #[test]
    fn wasm_budget_build_caps_at_2_5_gib() {
        assert_eq!(crate::constants::S_BODY_BUDGET_BYTES, Some(2_500_000_000));
    }

    /// Sink whose first `ok_writes` calls succeed; every call after that fails.
    struct FailAfterWrites {
        ok_writes: usize,
        written: usize,
    }

    impl std::io::Write for FailAfterWrites {
        fn write(&mut self, buf: &[u8]) -> std::io::Result<usize> {
            if self.ok_writes == 0 {
                return Err(std::io::Error::from(std::io::ErrorKind::WriteZero));
            }
            self.ok_writes -= 1;
            self.written += buf.len();
            Ok(buf.len())
        }

        fn flush(&mut self) -> std::io::Result<()> {
            Ok(())
        }
    }

    fn one_port_sweep(npoints: usize) -> Touchstone {
        let f = crate::frequency::Frequency::from_f(
            (0..npoints).map(|i| i as f64).collect(),
            crate::frequency::FrequencyUnit::Hz,
        );
        let s = vec![0.25; npoints * 2];
        Touchstone::from_data(&f, &s, &[50.0], TouchstoneParameter::S, "", "").unwrap()
    }

    #[test]
    fn inline_write_reports_a_failing_sink() {
        // Rows render on the calling thread: a failing sink surfaces as Io.
        let mut sink = FailAfterWrites {
            ok_writes: 1,
            written: 0,
        };
        let err = two_port_z()
            .write_body(
                TouchstoneParameter::S,
                TouchstoneFormat::RI,
                Some(TouchstoneEncoding::Utf8),
                &mut sink,
            )
            .unwrap_err();
        let msg = err.to_string();
        assert!(msg.contains("writing touchstone"), "{msg}");
        assert!(sink.written > 0, "the header must reach the sink first");
        // A failed export must leave the sink itself usable, not poisoned.
        std::io::Write::flush(&mut sink).expect("flush after a failed export");
    }

    #[test]
    fn pooled_write_reports_a_failing_sink_without_deadlocking() {
        // More chunks than the channel holds (8): a worker is still waiting to
        // hand off when the failing sink ends this call.
        const CHUNKS: usize = 12;
        let mut sink = FailAfterWrites {
            ok_writes: 1,
            written: 0,
        };
        let err = one_port_sweep(CHUNKS * ROW_CHUNK)
            .write_body(
                TouchstoneParameter::S,
                TouchstoneFormat::RI,
                Some(TouchstoneEncoding::Utf8),
                &mut sink,
            )
            .unwrap_err();
        let msg = err.to_string();
        assert!(msg.contains("writing touchstone"), "{msg}");
        assert!(sink.written > 0, "the header must reach the sink first");
    }

    #[test]
    fn chunked_export_concatenates_to_the_one_shot_bytes() {
        // The cursor an FFI pump drives (browser `toWritable`) yields what the
        // one-shot export yields: header first, then every row chunk in order.
        // The one-shot here runs on the write pool (2 chunks), so equality also
        // proves the two drivers cannot drift on boundaries or ordering.
        let ts = one_port_sweep(ROW_CHUNK + 5);
        let (header, mut chunks) = ts
            .to_chunks(TouchstoneParameter::S, TouchstoneFormat::RI, None)
            .unwrap();
        assert_eq!(chunks.nchunks(), 2, "one full chunk plus the tail");
        let mut out = header;
        let mut rendered = 0;
        while let Some(bytes) = chunks.next_chunk() {
            out.extend_from_slice(&bytes);
            rendered += 1;
        }
        assert_eq!(rendered, chunks.nchunks(), "one chunk per counted chunk");
        assert_eq!(
            out,
            ts.to_bytes(TouchstoneParameter::S, TouchstoneFormat::RI, None)
                .unwrap(),
            "an incremental export must be the one-shot bytes"
        );
        assert!(chunks.next_chunk().is_none(), "a spent cursor stays spent");
    }

    #[test]
    fn chunked_export_counts_nothing_and_errors_before_any_chunk() {
        // An empty axis has no row chunks, yet the header alone is a valid
        // export; a rejected request errors before a caller's sink exists.
        let empty = one_port_sweep(0);
        let (header, mut chunks) = empty
            .to_chunks(TouchstoneParameter::S, TouchstoneFormat::MA, None)
            .unwrap();
        assert_eq!(chunks.nchunks(), 0);
        assert!(chunks.next_chunk().is_none());
        assert_eq!(
            header,
            empty
                .to_bytes(TouchstoneParameter::S, TouchstoneFormat::MA, None)
                .unwrap(),
            "an empty body is just the header"
        );
        // G/H need two ports: to_chunks rejects before handing out a chunk.
        let err = one_port_sweep(3)
            .to_chunks(TouchstoneParameter::G, TouchstoneFormat::RI, None)
            .unwrap_err();
        assert!(err.to_string().contains("only for 2-port"), "{err}");
    }

    #[test]
    fn write_path_empty_uses_name() {
        assert_eq!(
            two_port_z().write_path(None, TouchstoneParameter::Z),
            "x.z2p"
        );
    }

    #[test]
    fn write_path_directory_appends_name() {
        let dir = std::env::temp_dir().join("netwave_wp_dir");
        std::fs::create_dir_all(&dir).unwrap();
        let p = two_port_z().write_path(Some(dir.to_str().unwrap()), TouchstoneParameter::Z);
        assert_eq!(p, format!("{}/x.z2p", dir.to_str().unwrap()));
        std::fs::remove_dir_all(&dir).ok();
    }

    #[test]
    fn write_path_dir_plus_name_appends_extension() {
        let p = two_port_z().write_path(Some("/tmp/outdir/renamed"), TouchstoneParameter::Z);
        assert_eq!(p, "/tmp/outdir/renamed.z2p");
    }

    #[test]
    fn write_path_wrong_extension_rebuilt() {
        let p = two_port_z().write_path(Some("/tmp/outdir/renamed.s3p"), TouchstoneParameter::Z);
        assert_eq!(p, "/tmp/outdir/renamed.z2p");
    }

    #[test]
    fn write_path_written_domain_not_stored_domain() {
        // S-domain object writing Z data: extension follows the WRITTEN
        // domain (the verb argument), keeping name and content consistent.
        let text = "# GHZ S RI R 50\n1.0 0.5 0.25";
        let ts = Touchstone::from_text(text, Some(1), Some("/tmp/d/a.s1p")).unwrap();
        assert_eq!(
            ts.write_path(Some("/tmp/d/a.s1p"), TouchstoneParameter::Z),
            "/tmp/d/a.z1p"
        );
    }

    #[test]
    fn write_path_empty_string_uses_name() {
        assert_eq!(
            two_port_z().write_path(Some(""), TouchstoneParameter::Z),
            "x.z2p"
        );
    }

    #[test]
    fn latin1_roundtrip_covers_all_256_bytes() {
        // Write boundary: every byte round-trips through encode_latin1.
        // Read boundary: every byte survives a latin-1 comment except 0x0A.
        for b in 0u8..=255 {
            let encoded = Touchstone::encode_latin1(b as char).unwrap();
            assert_eq!(encoded, b, "byte {b} must round-trip latin-1");
        }
        let body = b"# GHZ S RI R 50\n1.0 0.1 0.2\n";
        for b in 0u8..=255 {
            let mut bytes = vec![b'!', b' ', b'x'];
            if b == b'\n' {
                bytes.push(b'\n');
            } else {
                bytes.push(b);
                bytes.extend_from_slice(b"x\n");
            }
            bytes.extend_from_slice(body);
            let ts =
                Touchstone::from_bytes(&bytes, Some(1), None, Some(TouchstoneEncoding::Iso88591))
                    .unwrap();
            let want: String = if b == b'\n' {
                "x".into()
            } else {
                ['x', b as char, 'x'].into_iter().collect()
            };
            assert_eq!(ts.comments(), want, "byte {b} must decode latin-1");
        }
    }

    #[test]
    fn url_filename_strips_query_and_detects_empty() {
        assert_eq!(
            Touchstone::url_filename("http://h/d/filter.s1p?v=2").as_deref(),
            Some("filter.s1p")
        );
        // A bare path has no filename: nports cannot be inferred from it.
        assert_eq!(Touchstone::url_filename(""), None);
    }

    #[test]
    fn s_to_domain_rejects_s_as_dispatch_violation() {
        // Private helper: public surfaces answer S from storage before
        // calling, so S here is a dispatch bug and must error, never
        // silently compute as another domain.
        let err =
            Touchstone::s_to_domain(&[0.0, 0.0], TouchstoneParameter::S, 1, &Z0::Scalar(50.0))
                .unwrap_err();
        // to_string() also exercises the Display arm of the error variant.
        assert!(
            err.to_string().contains("internal dispatch violation: S"),
            "{err}"
        );
    }

    #[test]
    fn convert_to_s_rejects_s_as_dispatch_violation() {
        // Private helper: callers pass S through untouched, so S here is a
        // dispatch bug and must error, never silently copy or convert.
        let err = Touchstone::convert_to_s(&[0.0; 8], TouchstoneParameter::S, 2, &Z0::Scalar(50.0))
            .unwrap_err();
        assert!(
            err.to_string().contains("internal dispatch violation: S"),
            "{err}"
        );
    }
}
