//! Chunk-fed parse driver: a browser streams a gigabyte `.sNp` through wasm
//! without holding its bytes — one pass over the source, no re-read.
//!
//! It runs the same two passes [`Touchstone::parse_body`] runs in one shot —
//! [`Scan`] forms the blocks, [`Touchstone::fill_rows`] fills their values in
//! parallel — over each chunk as it lands. A window is deferred only when the
//! answer is not yet known: bytes whose token split depends on an encoding
//! decision only EOF can make, rows above the option line that supplies their
//! value format, and documents whose port count never resolves. Deferred bytes
//! go through those same two passes at EOF, so no second parser exists and no
//! byte is read twice.
//!
//! `feed` is infallible: an explicit UTF-8 instruction validates the whole
//! document, so its error outranks every parse error and only EOF settles it.

use std::borrow::Cow;

use super::{
    Defer, Scan, Touchstone, TouchstoneEncoding, TouchstoneError, Ws, Z0, first_bad_token,
    render_bytes, render_latin1, tokens, trim_ws,
};

/// UTF-8 byte-order mark; stripped on UTF-8 paths, data on the latin-1 path.
const BOM: &[u8] = &[0xEF, 0xBB, 0xBF];

/// How raw bytes render into text for comments and error messages.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Encoding {
    /// Default: one invalid byte anywhere flips the whole document to latin-1.
    Guess { valid: bool },
    /// Explicit UTF-8 instruction: an invalid byte is an `EncodingDecode` error.
    Utf8,
    /// Explicit latin-1 instruction: byte↔char bijection, never fails.
    Latin1,
}

/// Incremental (`feed`/`finish`) entry into the byte-layer parse pipeline.
pub struct TouchstoneStreamParser {
    nports_arg: Option<usize>,
    path: Option<String>,
    /// `(stride, block)` once the port count resolves; `None` defers every data
    /// row to EOF, where the error that owns it is reported.
    geometry: Option<(usize, usize)>,
    encoding: Encoding,
    budget: Option<u64>,
    /// Trailing bytes of a multi-byte UTF-8 sequence split across chunks.
    utf8_tail: Vec<u8>,
    /// Bytes of the line currently being fed (never includes `\n`).
    carry: Vec<u8>,
    /// The first line is still pending its BOM decision.
    first_line: bool,
    /// Guess mode keeps a BOM line raw: a later invalid byte makes it data.
    bom_line: Option<Vec<u8>>,
    /// Bytes from the first line whose answer EOF still owes, to the document end.
    parked: Option<Vec<u8>>,
    /// Pass 1 state, carried across chunks: blocks, comments, option line, errors.
    scan: Scan,
    /// Raw bytes of each `!` line, rendered and trimmed at EOF.
    comments: Vec<Vec<u8>>,
    f: Vec<f64>,
    s: Vec<f64>,
    /// Blocks whose values are already in `f` and `s`.
    filled: usize,
    /// First bad data token, as bytes: rendered once EOF settles the encoding.
    bad_token: Option<Vec<u8>>,
    /// Which block that token sits in, against the option line's own error.
    token_row: Option<usize>,
    decode_error: bool,
    budget_over: bool,
}

impl TouchstoneStreamParser {
    /// Parser for a byte stream; `encoding`, `nports` and `path` behave
    /// exactly as in [`Touchstone::from_bytes`]. `budget` overrides the build's
    /// s-body ceiling: `None` keeps the build default
    /// (`constants::S_BODY_BUDGET_BYTES` — no ceiling on native, 2.5 GiB in a
    /// wasm32 build), so the guard's number is a runtime value at the call site
    /// rather than something only the compile-time constant can set.
    pub fn for_stream(
        nports: Option<usize>,
        path: Option<&str>,
        encoding: Option<TouchstoneEncoding>,
        budget: Option<u64>,
    ) -> Self {
        Self {
            nports_arg: nports,
            path: path.map(str::to_owned),
            geometry: Touchstone::resolve_geometry(nports, path),
            encoding: match encoding {
                None => Encoding::Guess { valid: true },
                Some(TouchstoneEncoding::Utf8) => Encoding::Utf8,
                Some(TouchstoneEncoding::Iso88591) => Encoding::Latin1,
            },
            budget: budget.or(crate::constants::S_BODY_BUDGET_BYTES),
            utf8_tail: Vec::new(),
            carry: Vec::new(),
            first_line: true,
            bom_line: None,
            parked: None,
            scan: Scan::default(),
            comments: Vec::new(),
            f: Vec::new(),
            s: Vec::new(),
            filled: 0,
            bad_token: None,
            token_row: None,
            decode_error: false,
            budget_over: false,
        }
    }

    /// Feeds the next bytes. Infallible by contract: see the module docs.
    pub fn feed(&mut self, chunk: &[u8]) {
        // Validity is a whole-document property, so deferred bytes track it too.
        self.track_encoding(chunk);
        if let Some(parked) = self.parked.as_mut() {
            // The carry is a line that was never scanned: it goes first.
            parked.append(&mut self.carry);
            parked.extend_from_slice(chunk);
            return;
        }
        // Only the carry has to move; a chunk that starts a line is scanned
        // where it lies.
        let buffer: Cow<'_, [u8]> = if self.carry.is_empty() {
            Cow::Borrowed(chunk)
        } else {
            let mut merged = std::mem::take(&mut self.carry);
            merged.extend_from_slice(chunk);
            Cow::Owned(merged)
        };
        // A partial line is never scanned: it would be counted twice.
        let cut = memchr::memrchr(b'\n', &buffer).map_or(0, |i| i + 1);
        self.consume(&buffer[..cut]);
        self.carry = buffer[cut..].to_vec();
    }

    /// Settles the encoding, runs the deferred bytes through the same two passes,
    /// then applies the whole-buffer path's error precedence.
    pub fn finish(mut self) -> Result<Touchstone, TouchstoneError> {
        let mut tail = std::mem::take(&mut self.carry);
        if let Some(parked) = self.parked.as_mut() {
            parked.append(&mut tail);
        } else {
            self.consume(&tail);
        }
        // Ending inside a multi-byte sequence means the bytes are not UTF-8.
        if !self.utf8_tail.is_empty() {
            match self.encoding {
                Encoding::Guess { valid: true } => self.encoding = Encoding::Guess { valid: false },
                Encoding::Utf8 => self.decode_error = true,
                _ => {}
            }
        }
        if let Some(parked) = self.parked.take() {
            self.run_deferred(&parked);
        }
        let resolved = self.resolve()?;
        self.build(resolved)
    }

    /// Scans, values and collects one window of complete lines.
    fn consume(&mut self, window: &[u8]) {
        if window.is_empty() {
            return;
        }
        let window = self.strip_bom(window);
        // What the scan must not answer for: an open encoding decision, an
        // option line that has not been read yet, an unresolved port count.
        let defer = Defer {
            // An invalid byte settles latin-1 for good; only a document still
            // readable either way owes an answer to EOF.
            encoding_open: matches!(self.encoding, Encoding::Guess { valid: true }),
            values_open: true,
        };
        let stride = self.geometry.map(|(stride, _)| stride);
        self.scan.next_buffer();
        let stopped = self.scan.lines(window, stride, self.ws(), defer);
        self.take_comments(window);
        self.fill(window, false);
        if stopped < window.len() {
            self.parked = Some(window[stopped..].to_vec());
        }
    }

    /// Runs deferred bytes through the passes they waited for.
    fn run_deferred(&mut self, bytes: &[u8]) {
        let stride = self.geometry.map(|(stride, _)| stride);
        self.scan.next_buffer();
        self.scan.lines(bytes, stride, self.ws(), Defer::default());
        if self.geometry.is_none() {
            // No block size means pass 2 cannot run, yet a bad token still
            // outranks the port-count error that owns this document.
            let above_option = self.scan.option_error.is_some();
            if let Some((start, len)) = first_bad_token(bytes, self.ws(), above_option) {
                self.bad_token
                    .get_or_insert_with(|| bytes[start..start + len].to_vec());
            }
        } else {
            self.take_comments(bytes);
            self.fill(bytes, true);
        }
    }

    /// Strips the BOM of the first line, keeping it raw while the encoding is a
    /// guess: bytes that turn out to be latin-1 make the mark data, not a mark.
    fn strip_bom<'a>(&mut self, window: &'a [u8]) -> &'a [u8] {
        if !self.first_line {
            return window;
        }
        self.first_line = false;
        if window.starts_with(BOM) && !matches!(self.encoding, Encoding::Latin1) {
            if matches!(self.encoding, Encoding::Guess { .. }) {
                self.bom_line = Some(window.to_vec());
            }
            return &window[BOM.len()..];
        }
        window
    }

    /// Moves the window's comment bodies out of the scan: they are rendered at
    /// EOF, by which time the window is gone.
    fn take_comments(&mut self, window: &[u8]) {
        for range in self.scan.comments.drain(..) {
            self.comments.push(window[range.0..range.1].to_vec());
        }
    }

    /// Values the blocks the scan formed against the window they came from.
    /// `at_eof` allows an unread option line: no later line can supply a format
    /// then, so any format surfaces a bad token, which outranks the missing
    /// option line the document fails with anyway.
    fn fill(&mut self, window: &[u8], at_eof: bool) {
        let Some((_, block)) = self.geometry else {
            return;
        };
        // The option line supplies the value format, so blocks wait for it.
        // Storing stops at the first bad token and at the budget crossing, while
        // the scan keeps counting: both errors' payloads stay the document total.
        if self.bad_token.is_some()
            || self.budget_over
            || (self.scan.option.is_none() && !at_eof)
            || self.scan.rows.len() == self.filled
        {
            return;
        }
        let ws = self.scan.rows_ws(self.ws());
        let filled = self.filled;
        let total = self.scan.rows.len();
        let (scan, f, s) = (&self.scan, &mut self.f, &mut self.s);
        let format = scan
            .option
            .as_ref()
            .map_or(super::TouchstoneFormat::RI, |option| option.format);
        let buffer = scan.rows_buffer(window);
        let bad =
            Touchstone::fill_rows(buffer, &scan.rows[filled..], block, format, ws, f, s).err();
        // Only ASCII reaches here unless the encoding is settled, so rendering
        // the token at EOF yields the same text either way. Its row decides
        // precedence against the option line's own error.
        let found = bad.map(|(start, len)| {
            let row = filled + scan.rows[filled..].partition_point(|&at| at <= start);
            (buffer[start..start + len].to_vec(), row - 1)
        });
        match found {
            Some((token, row)) => {
                self.bad_token = Some(token);
                self.token_row = Some(row);
            }
            None => {
                self.filled = total;
                self.blocks_checked(total, block);
            }
        }
    }

    /// Releases the values once the s body crosses the ceiling; counting goes on
    /// so the budget error's `points` stays the document total.
    fn blocks_checked(&mut self, blocks: usize, block: usize) {
        if Touchstone::check_budget(blocks, block, self.budget).is_err() {
            self.budget_over = true;
            self.f.clear();
            self.s.clear();
        }
    }

    /// The byte-layer whitespace matching the encoding decision so far.
    fn ws(&self) -> Ws {
        if self.latin1() { Ws::Latin1 } else { Ws::Utf8 }
    }

    /// Whether EOF settled on latin-1 (as [`Touchstone::byte_source`] would).
    fn latin1(&self) -> bool {
        match self.encoding {
            Encoding::Latin1 => true,
            Encoding::Utf8 => false,
            Encoding::Guess { valid } => !valid,
        }
    }

    /// Incremental UTF-8 validation: a sequence split across chunks is held
    /// until its continuation bytes arrive. Returns whether bytes so far hold.
    fn utf8_holds(&mut self, chunk: &[u8]) -> bool {
        let mut buffer = std::mem::take(&mut self.utf8_tail);
        buffer.extend_from_slice(chunk);
        match std::str::from_utf8(&buffer) {
            Ok(_) => true,
            Err(err) => match err.error_len() {
                Some(_) => {
                    self.utf8_tail.clear();
                    false
                }
                None => {
                    self.utf8_tail = buffer[err.valid_up_to()..].to_vec();
                    true
                }
            },
        }
    }

    fn track_encoding(&mut self, chunk: &[u8]) {
        match self.encoding {
            Encoding::Latin1 => {}
            Encoding::Utf8 => {
                if !self.utf8_holds(chunk) {
                    self.decode_error = true;
                }
            }
            Encoding::Guess { valid } => {
                if valid && !self.utf8_holds(chunk) {
                    self.encoding = Encoding::Guess { valid: false };
                }
            }
        }
    }

    /// Applies the whole-buffer path's error precedence, top to bottom.
    fn resolve(&mut self) -> Result<Resolved, TouchstoneError> {
        // A BOM is stripped only over valid UTF-8; otherwise it is data.
        if let Some(raw) = self.bom_line.as_deref().filter(|_| self.latin1()) {
            let line = trim_ws(raw, Ws::Latin1);
            let token = tokens(line, Ws::Latin1)
                .next()
                .map_or(String::new(), |(_, token)| render_latin1(token));
            return Err(TouchstoneError::Syntax { token });
        }
        if self.decode_error {
            return Err(TouchstoneError::EncodingDecode {
                encoding: TouchstoneEncoding::Utf8.as_ref().to_owned(),
            });
        }
        // A block the document ended mid-way is never valued, so its tokens are
        // checked here; it sits below every row, hence the last row number.
        if self.bad_token.is_none()
            && self.geometry.is_some()
            && let Some((start, len)) = self.scan.tail_bad_token(self.ws())
        {
            self.bad_token = Some(self.scan.tail()[start..start + len].to_vec());
            self.token_row = Some(usize::MAX);
        }
        // A bad data token outranks the option line's own error only from above
        // it; below it, that line speaks first, as the whole-buffer path does.
        let token_first = self.token_row.is_some_and(|row| {
            self.scan.option_error.is_none() || row < self.scan.rows_above_option
        });
        if token_first && let Some(token) = self.bad_token.take() {
            return Err(TouchstoneError::Syntax {
                token: self.render(&token),
            });
        }
        if let Some(err) = self.scan.option_error.take() {
            return Err(err);
        }
        if let Some(token) = self.bad_token.take() {
            return Err(TouchstoneError::Syntax {
                token: self.render(&token),
            });
        }
        let option = self
            .scan
            .option
            .take()
            .ok_or(TouchstoneError::MissingOptionLine)?;
        let (nports, stride, block) =
            Touchstone::resolve_layout(self.nports_arg, self.path.as_deref())?;
        if self.budget_over {
            return Err(
                Touchstone::check_budget(self.scan.rows.len(), block, self.budget)
                    .expect_err("over budget stays over"),
            );
        }
        let z0 = Touchstone::resolve_axis(&option, nports, self.scan.tokens, stride)?;
        Ok(Resolved {
            option,
            nports,
            block,
            z0,
        })
    }

    /// Renders bytes per the settled encoding, as [`Touchstone::from_bytes`] would.
    fn render(&self, bytes: &[u8]) -> String {
        render_bytes(bytes, self.latin1())
    }

    /// Renders the `!` bodies and hands everything to the shared construction tail.
    fn build(self, resolved: Resolved) -> Result<Touchstone, TouchstoneError> {
        let Resolved {
            option,
            nports,
            block,
            z0,
        } = resolved;
        let comments = self
            .comments
            .iter()
            .map(|raw| self.render(raw).trim().to_owned())
            .collect::<Vec<_>>()
            .join("\n");
        let mut f = self.f;
        let mut s = self.s;
        Touchstone::assemble(
            option,
            &mut f,
            &mut s,
            nports,
            block,
            z0,
            self.path.as_deref(),
            comments,
        )
    }
}

/// Everything `finish` resolves before the shared construction tail.
struct Resolved {
    option: super::OptionLine,
    nports: usize,
    block: usize,
    z0: Z0,
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Extracts the budget error's payload; any other error fails the test.
    fn budget_payload(err: TouchstoneError) -> (usize, u64) {
        match err {
            TouchstoneError::MemoryBudgetExceeded {
                points,
                budget_bytes,
            } => (points, budget_bytes),
            other => panic!("expected MemoryBudgetExceeded, got {other:?}"),
        }
    }

    #[test]
    #[should_panic(expected = "expected MemoryBudgetExceeded")]
    fn budget_payload_rejects_other_errors() {
        budget_payload(TouchstoneError::MissingOptionLine);
    }

    /// Chunked parsing has no pass-1 row count up front, so `points` is the
    /// document total — the number a whole-buffer parse reports too.
    #[test]
    fn stream_budget_reports_the_total_point_count() {
        let rows = 40usize;
        let mut text = String::from("# GHZ S RI R 50\n");
        for i in 0..rows {
            text.push_str(&format!("{:.1} 0.1 -0.2\n", i as f64 + 1.0));
        }
        // One row stores 3 values (1-port S block) = 24 bytes: a ceiling of
        // five rows crosses at the sixth while the document holds forty.
        let budget = (5 * 3 * 8) as u64;
        let mut parser = TouchstoneStreamParser::for_stream(Some(1), None, None, Some(budget));
        for chunk in text.as_bytes().chunks(7) {
            parser.feed(chunk);
        }
        let err = parser.finish().expect_err("budget expected");
        let message = err.to_string();
        let (points, budget_bytes) = budget_payload(err);
        assert_eq!(points, rows, "points must be the document total");
        assert_eq!(budget_bytes, budget);
        // The report names both numbers verbatim: the caller sees the exact
        // count, not "too large".
        assert!(
            message.contains(&format!("{rows} frequency points")),
            "{message}"
        );
        assert!(message.contains(&format!("{budget}-byte")), "{message}");
    }

    /// An over-budget document must not keep its collected values around.
    #[test]
    fn stream_budget_releases_values_at_the_crossing_point() {
        let mut text = String::from("# GHZ S RI R 50\n");
        for i in 0..200 {
            text.push_str(&format!("{i}.5 0.1 -0.2\n"));
        }
        let mut parser = TouchstoneStreamParser::for_stream(Some(1), None, None, Some(10 * 3 * 8));
        for chunk in text.as_bytes().chunks(64) {
            parser.feed(chunk);
        }
        assert!(parser.budget_over, "crossing detected during feed");
        assert!(parser.f.is_empty() && parser.s.is_empty(), "growth stopped");
        assert_eq!(parser.scan.rows.len(), 200, "counting continued to the end");
    }
}
