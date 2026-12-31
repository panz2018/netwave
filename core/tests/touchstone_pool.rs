//! The pooled parse path against the same pin table as the whole-buffer and
//! chunk-fed paths: plan a split, fill the segments independently, finish, and
//! land what a single-threaded parse lands — same values, same error variant and
//! payload, same document order. `min_rows` is 0 here so every fixture plans;
//! production passes `netwave::touchstone::POOL_MIN_ROWS`.
use netwave::touchstone::{
    ParseSpec, Touchstone, TouchstoneEncoding as Encoding, TouchstoneFormat, TouchstoneParameter,
};

/// Every parse path answers the same question: a model or the one error due.
type Summary = Result<Touchstone, netwave::touchstone::TouchstoneError>;

mod pins;
use pins::{TABLES, summary};

/// What the browser shell does with a plan: fill each segment on its own bytes,
/// parts back in file order, bad-token offsets globalizing by segment start.
fn pooled(doc: &[u8], encoding: Option<Encoding>, path: &str, workers: usize) -> Summary {
    let plan = Touchstone::parse_plan(doc, None, Some(path), encoding, workers, 0);
    let Some((pending, spec, segments)) = plan else {
        return Touchstone::from_bytes(doc, None, Some(path), encoding);
    };
    // The spec crosses to each worker as bytes a shell never reads: lossless.
    let spec = ParseSpec::from_bytes(&spec.to_bytes()).expect("a spec round-trips losslessly");
    let mut parts = Vec::new();
    let mut errors = Vec::new();
    for segment in &segments {
        let slice = &doc[segment.start..segment.end];
        match Touchstone::parse_fill(slice, &segment.rows, &spec) {
            Ok((f, s)) => parts.push((f, s)),
            Err((offset, len)) => errors.push((segment.start + offset, len)),
        }
    }
    pending.finish(doc, parts, &errors)
}

/// Values, comments (which a plan leaves behind in the main worker), the name and
/// the rendered bytes: nothing a caller can see differs from a sequential parse.
#[test]
fn every_shape_pools_to_the_same_answer_as_one_worker() {
    let mut planned = 0usize;
    let mut rows = 0usize;
    for (shapes, grade) in TABLES {
        for (shape, path, doc, encoding, expected) in *shapes {
            rows += 1;
            let got = pooled(doc, *encoding, path, 4);
            assert_eq!(
                grade(got),
                *expected,
                "shape {shape:?} pooled over 4 workers"
            );
            if Touchstone::parse_plan(doc, None, Some(path), *encoding, 4, 0).is_some() {
                planned += 1;
            }
            let inline = Touchstone::from_bytes(doc, None, Some(path), *encoding);
            let got = pooled(doc, *encoding, path, 4);
            if let (Ok(model), Ok(pooled_model)) = (&inline, &got) {
                assert_eq!(
                    model.comments(),
                    pooled_model.comments(),
                    "shape {shape:?} keeps its comments through a split"
                );
                assert_eq!(
                    format!(
                        "{:?}",
                        model.to_bytes(TouchstoneParameter::S, TouchstoneFormat::RI, None)
                    ),
                    format!(
                        "{:?}",
                        pooled_model.to_bytes(TouchstoneParameter::S, TouchstoneFormat::RI, None)
                    ),
                    "shape {shape:?} renders the same bytes"
                );
            }
        }
    }
    // The tables must exercise both branches: enough shapes plan, and the ones
    // that decline (ragged lines, no option line, unresolved geometry) still land
    // the pinned answer inline from the same call site.
    assert!(
        planned >= 20,
        "only {planned} shapes took the pooled branch"
    );
    assert!(planned < rows, "nothing declined the plan");
}

#[test]
fn one_worker_and_a_row_count_below_the_threshold_never_split() {
    let doc = concat!("# GHZ S RI R 50\n", "1.0 0.1 0.2\n2.0 0.3 0.4\n").as_bytes();
    assert!(
        Touchstone::parse_plan(doc, None, Some("dut.s1p"), None, 1, 0).is_none(),
        "one worker must never fan out"
    );
    assert!(Touchstone::parse_plan(doc, None, Some("dut.s1p"), None, 4, 3).is_none());
    assert!(Touchstone::parse_plan(doc, None, Some("dut.s1p"), None, 4, 2).is_some());
}

#[test]
fn segments_cover_every_row_once_and_start_at_a_row() {
    let mut doc = String::from("# GHZ S RI R 50\n");
    for i in 1..=40 {
        doc.push_str(&format!("{:.1} 0.{} 0.{}\n", i as f64 * 0.1, i, i + 1));
    }
    let doc = doc.into_bytes();
    let (_, _, segments) = Touchstone::parse_plan(&doc, None, Some("dut.s1p"), None, 4, 0)
        .expect("40 rows split across 4 workers");
    assert_eq!(segments.len(), 4);
    let mut seen = Vec::new();
    for segment in &segments {
        assert!(
            doc[segment.start] != b'\n' && doc[segment.start] != b' ',
            "a segment must start at a row"
        );
        for &row in &segment.rows {
            seen.push(segment.start + row as usize);
        }
    }
    seen.sort_unstable();
    let expected: Vec<usize> = String::from_utf8(doc.clone())
        .unwrap()
        .match_indices('\n')
        .map(|(i, _)| i + 1)
        .filter(|&at| at < doc.len() && doc[at] != b'#' && doc[at] != b'!')
        .collect();
    assert_eq!(seen, expected, "every row exactly once");
}

#[test]
fn a_bad_token_in_a_later_segment_outranks_the_errors_below_it() {
    // One row per segment here, and the bad token sits in a full-width row: a row
    // with the wrong token count would make pass 1 ragged and decline the plan.
    let doc = concat!(
        "# GHZ S RI R 50\n",
        "1.0 0.1 0.2\n",
        "2.0 0.3 0.4\n",
        "3.0 0.5 oops\n",
    )
    .as_bytes();
    assert!(
        Touchstone::parse_plan(doc, None, Some("dut.s1p"), None, 4, 0).is_some(),
        "this fixture must reach the pooled branch, not the inline fallback"
    );
    assert_eq!(
        summary(pooled(doc, None, "dut.s1p", 4)),
        "ERR Syntax { token: \"oops\" }",
        "the lowest bad token wins, wherever its segment sits"
    );
}

/// A worker that cannot read the spec parses inline rather than guessing: a foreign
/// tag, a reserved flag or a wrong length is refused outright.
#[test]
fn a_spec_that_is_not_ones_own_is_refused() {
    let readable = [12, 0, 0, 0, 1, 0b11];
    assert_eq!(
        ParseSpec::from_bytes(&readable).map(|spec| spec.to_bytes()),
        Some(readable),
        "a spec a worker can read is the spec it was sent as"
    );
    assert!(
        ParseSpec::from_bytes(&[12, 0, 0, 0, 3, 0]).is_none(),
        "no such format"
    );
    assert!(
        ParseSpec::from_bytes(&[12, 0, 0, 0, 1, 0b100]).is_none(),
        "a flag core never writes is not a spec"
    );
    assert!(
        ParseSpec::from_bytes(&[12, 0, 0, 0, 1]).is_none(),
        "a short read"
    );
}

/// `!` comment bodies stay in the main worker (only row offsets are sent out), so
/// a split parse renders them in document order exactly as a sequential one does.
#[test]
fn comments_keep_their_order_through_a_split() {
    let doc = concat!(
        "# GHZ S RI R 50\n",
        "1.0 0.1 0.2\n",
        "! first\n",
        "2.0 0.3 0.4\n",
        "! second\n",
        "3.0 0.5 0.6\n",
    )
    .as_bytes();
    let pooled = pooled(doc, None, "dut.s1p", 4).expect("a comment cannot split a row");
    let inline = Touchstone::from_bytes(doc, None, Some("dut.s1p"), None).expect("parses");
    assert_eq!(pooled.comments(), inline.comments());
    assert_eq!(pooled.comments(), "first\nsecond", "both bodies, in order");
}

#[test]
fn an_incomplete_last_block_reports_after_the_filled_rows() {
    let doc = concat!(
        "# GHZ S RI R 50\n",
        "1.0 0.1 0.2\n",
        "2.0 0.3 0.4\n",
        "3.0 0.5\n",
    )
    .as_bytes();
    assert_eq!(
        summary(pooled(doc, None, "dut.s1p", 4)),
        summary(Touchstone::from_bytes(doc, None, Some("dut.s1p"), None)),
        "a trailing partial block reports the same answer pooled as inline"
    );
}
