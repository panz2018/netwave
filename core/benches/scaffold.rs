//! criterion benchmarks for the Touchstone data plane.
use criterion::{Criterion, criterion_group, criterion_main};
use netwave::frequency::{Frequency, FrequencyUnit};
use netwave::touchstone::{Touchstone, TouchstoneParameter};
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

criterion_group!(benches, touchstone_npoints);
criterion_main!(benches);
