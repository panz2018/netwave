#!/usr/bin/env python3
"""Criterion regression gate (ci-matrix spec: >20% regression MUST fail).

Reads target/criterion/<bench>/change/estimates.json written by
`cargo bench -- --baseline=<name>` and fails if any benchmark's mean
estimate of change exceeds the threshold.

A local run measures this machine's thermal state, not the code: unchanged code
drifts every bench together (a pure getter included) by run order alone, so a
local red is reference only — pass `--advisory` to report it without failing.
The ceiling that binds a parse or a transform is the e2e wall-clock pin in
`browser/test/e2e/browser-simd-bench.test.ts`; re-pinning any ceiling needs a
controlled environment (pinned cores, fixed governor, min-of-N) and its baseline
source named.

Usage: python3 scripts/bench_gate.py <criterion_dir> [threshold=0.20] [--advisory]
"""

import json
import sys
from pathlib import Path


def main() -> int:
    args = [arg for arg in sys.argv[1:] if arg != "--advisory"]
    advisory = len(args) < len(sys.argv) - 1
    if not args:
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(args[0])
    threshold = float(args[1]) if len(args) > 1 else 0.20
    found = False
    for est in root.glob("*/change/estimates.json"):
        found = True
        mean = json.loads(est.read_text(encoding="utf-8"))["mean"]["point_estimate"]
        name = est.parents[1].name
        if mean > threshold:
            if advisory:
                print(
                    f"BENCH ADVISORY: {name} +{mean:.1%} > {threshold:.0%} — this machine's "
                    "state, not a verdict; the ceiling is the e2e wall-clock pin"
                )
                continue
            print(f"BENCH REGRESSION: {name} +{mean:.1%} > {threshold:.0%}")
            return 1
        print(f"bench OK: {name} {mean:+.1%}")
    if not found:
        print("bench gate: no baseline comparison data (first run?) — OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
