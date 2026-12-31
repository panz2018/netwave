//! criterion benchmarks for the Touchstone data plane.
use criterion::{Criterion, criterion_group, criterion_main};
use netwave::frequency::{Frequency, FrequencyUnit};

use netwave::touchstone::{Touchstone, TouchstoneParameter, TouchstoneStreamParser};
use std::hint::black_box;

fn touchstone_npoints(c: &mut Criterion) {
    let frequency = Frequency::from_f(
        black_box((0..1_000_000).map(|i| i as f64).collect()),
        FrequencyUnit::Hz,
    );
    let network = Touchstone::from_data(
        &frequency,
        black_box(&vec![0.0; 2_000_000]),
        black_box(&[50.0]),
        TouchstoneParameter::S,
        "",
        "",
    )
    .unwrap();
    let network = black_box(network);
    c.bench_function("npoints", |b| b.iter(|| black_box(network.npoints())));
}

/// `z()` at the browser bench's shape (4-port x 2000-point): the core-compute
/// segment of a browser `ts.z`, isolated from the wasm copy and worker hop.
fn z_domain(c: &mut Criterion) {
    let npoints = 2_000usize;
    let nports = 4usize;
    let frequency = Frequency::from_f(
        black_box((0..npoints).map(|i| 1e6 + i as f64 * 1e5).collect()),
        FrequencyUnit::Hz,
    );
    let data: Vec<f64> = black_box(
        (0..npoints * 2 * nports * nports)
            .map(|i| ((i % 17) as f64) / 34.0 - 0.25)
            .collect(),
    );
    let network = Touchstone::from_data(
        &frequency,
        &data,
        black_box(&[50.0]),
        TouchstoneParameter::S,
        "",
        "",
    )
    .unwrap();
    let network = black_box(network);
    c.bench_function("z_domain_4p_2000pt", |b| b.iter(|| black_box(network.z())));
}

/// A clean 1-port document of `rows` rows: the shape both legs must own fast.
fn clean_document(rows: usize) -> Vec<u8> {
    let mut text = String::with_capacity(rows * 24);
    text.push_str("# GHZ S RI R 50\n");
    for i in 0..rows {
        text.push_str(&format!("{:.1} 0.1 -0.2\n", i as f64 + 1.0));
    }
    text.into_bytes()
}

/// The browser contract: the same document fed in 1 MiB pieces, the way the
/// glue's window feeds the parser.
fn parse_streamed(c: &mut Criterion) {
    let bytes = clean_document(200_000);
    let parse = || {
        let mut parser = TouchstoneStreamParser::for_stream(Some(1), None, None, None);
        for chunk in bytes.chunks(1 << 20) {
            parser.feed(chunk);
        }
        black_box(parser.finish().unwrap())
    };
    c.bench_function("parse_streamed_1p_200k", |b| b.iter(|| black_box(parse())));
}

/// Whole-buffer parse of a clean 1-port document: the cost a streamed parse
/// MUST NOT exceed by design.
fn parse_whole(c: &mut Criterion) {
    let bytes = clean_document(200_000);
    let parse = || black_box(Touchstone::from_bytes(&bytes, Some(1), None, None).unwrap());
    c.bench_function("parse_whole_1p_200k", |b| b.iter(|| black_box(parse())));
}

criterion_group!(
    benches,
    touchstone_npoints,
    z_domain,
    parse_whole,
    parse_streamed
);
criterion_main!(benches,);
