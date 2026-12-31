#!/usr/bin/env python3
"""Horizontal-axis grading: four-end binary dumps -> this script compares them.

Inputs (layered layout, oracle/tmp/): <dir>/<end>/freq.bin and
<dir>/<end>/<sample>/s.bin (+ z0.bin, version.txt) per end — raw little-endian
f64 bytes, re/im interleaved. `sample` is the sample file name with spaces
sanitized to underscores (the files keep their own names). Binary not JSON:
JSON.stringify writes -0 as 0, losing the sign bit bit-exact grading needs.

Rules (oracle-harness / zero-copy-roundtrip specs):
  - the three native ends (core/python/node) match bit-exactly
  - browser (the wasm implementation) within relative tolerance <
    oracle/manifest.json core_tol
  - `to_file.bin` (the `from_*` -> `to_*` render of the same sample) is
    byte-identical on core/python/node; browser: tokens verbatim, numbers in tol
  - anti-tautology self-check: every run perturbs an in-memory copy of
    each non-reference end's Touchstone data and requires the comparator to
    detect it (undetected -> fail); .bin files on disk are never modified

Usage: python3 oracle/compare_cross.py <dir>   (dir = oracle/tmp)
"""

import json
import random
import struct
import sys
from pathlib import Path

ENDS = ("core", "python", "node", "browser")
# Input samples, as file names under oracle/samples/: the clean benchmark corpus
# the four ends must agree on and that golden grading is defined against. The
# list is explicit on purpose — a glob would let any file dropped into the
# directory silently change what this gate grades. Dirty shapes (CRLF, comment
# interleaving, tabs, dB, row order) are unit-test content, not corpus. Dump
# directories use the sample name with spaces sanitized to underscores.
SAMPLES = ("dut.s1p", "dut.s2p", "dut.s4p")


def sanitize(sample: str) -> str:
    return sample.replace(" ", "_")


def load_f64s(path: Path) -> list:
    data = path.read_bytes()
    if len(data) % 8:
        raise ValueError(f"{path} size {len(data)} not multiple of 8")
    return list(struct.unpack(f"<{len(data) // 8}d", data))


def bits(x: float) -> int:
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def as_float(token: str):
    try:
        return float(token)
    except ValueError:
        return None


def compare(ref: list, ends: dict, tol: float):
    """None when consistent, else (end, idx, message) — the real comparison and
    the anti-tautology self-check share this exact decision path."""
    # Native ends: bit-exact.
    for name in ("python", "node"):
        for i, (a, b) in enumerate(zip(ref, ends[name], strict=True)):
            if bits(a) != bits(b):
                return (name, i, f"bit-exact core vs {name} idx {i}: {a!r} vs {b!r}")
    # browser (wasm implementation): relative tolerance.
    for i, (a, b) in enumerate(zip(ref, ends["browser"], strict=True)):
        denom = abs(a) if a != 0 else 1.0
        if abs(a - b) / denom >= tol:
            return ("browser", i, f"tol core vs browser idx {i}: {a!r} vs {b!r}")
    return None


def compare_exact(ref: str, ends: dict):
    """Exact string metadata, through the same decision path as the self-check."""
    for name in ENDS:
        if ends[name] != ref:
            return (name, f"core vs {name}: {ref!r} vs {ends[name]!r}")
    return None


def render_lines(text: str) -> list:
    return [line.split() for line in text.splitlines()]


def compare_render(ref: list, browser: list, tol: float):
    """Browser render vs core render: line count, token count and every
    non-numeric token (order, header, comments, units) must match core
    verbatim; numeric tokens use compare()'s relative rule. Returns None or
    ("browser", token idx, message)."""
    if len(ref) != len(browser):
        return ("browser", 0, f"render line count {len(ref)} vs {len(browser)}")
    a = [token for line in ref for token in line]
    b = [token for line in browser for token in line]
    if len(a) != len(b):
        return ("browser", len(a), f"render token count {len(a)} vs {len(b)}")
    for i, (x, y) in enumerate(zip(a, b, strict=True)):
        if x == y:
            continue
        fa, fb = as_float(x), as_float(y)
        if fa is None or fb is None:
            return ("browser", i, f"render token {i}: {x!r} vs {y!r}")
        denom = abs(fa) if fa != 0 else 1.0
        if abs(fa - fb) / denom >= tol:
            return ("browser", i, f"render tol core vs browser token {i}: {x!r} vs {y!r}")
    return None


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(sys.argv[1])
    # encoding="utf-8": manifest carries CJK notes; Windows cp1252 default fails
    manifest = Path(__file__).resolve().parent / "manifest.json"
    tol = json.loads(manifest.read_text(encoding="utf-8"))["core_tol"]["relative"]

    # λ↔f round-trip axis: each end dumps its f -> wavelength -> f axis; native
    # ends must match core bit-exact, browser within tol (same path as S data).
    freq = {name: load_f64s(root / name / "freq.bin") for name in ENDS}
    if len(freq["core"]) != 3:
        print(f"FAIL: core freq axis {len(freq['core'])} != 3 points")
        return 1
    fresult = compare(freq["core"], freq, tol)
    if fresult is not None:
        print(f"FAIL freq round-trip: {fresult[2]}")
        return 1
    print("FREQ ROUND-TRIP PASS: core==python==node bit-exact, browser within tol")

    # Touchstone cross-compare: each end parses the same shared samples and dumps
    # the S master data (interleaved f64) + z0 + version. Native ends must match
    # core bit-exact, browser within tol; version is a string compared verbatim.
    ts_s = {}
    for sample in SAMPLES:
        name = sanitize(sample)
        s = {end: load_f64s(root / end / name / "s.bin") for end in ENDS}
        if len(s["core"]) != len(s["python"]):
            print(f"FAIL ts {sample}: core len {len(s['core'])} != python len")
            return 1
        sresult = compare(s["core"], s, tol)
        if sresult is not None:
            print(f"FAIL ts {sample} s: {sresult[2]}")
            return 1
        z0 = {end: load_f64s(root / end / name / "z0.bin") for end in ENDS}
        zresult = compare(z0["core"], z0, tol)
        if zresult is not None:
            print(f"FAIL ts {sample} z0: {zresult[2]}")
            return 1
        vers = {
            end: (root / end / name / "version.txt").read_text(encoding="utf-8").strip()
            for end in ENDS
        }
        if len(set(vers.values())) != 1:
            print(f"FAIL ts {sample} version: {vers}")
            return 1
        npoints = {
            end: (root / end / name / "npoints.txt").read_text(encoding="utf-8").strip()
            for end in ENDS
        }
        npoints_result = compare_exact(npoints["core"], npoints)
        if npoints_result is not None:
            print(f"FAIL ts {sample} npoints: {npoints_result[1]}")
            return 1
        # to_file: native ends byte-identical; browser render token-wise within
        # tol (errors="replace" makes bad bytes a token mismatch, not a traceback).
        to_file = {end: (root / end / name / "to_file.bin").read_bytes() for end in ENDS}
        if len({to_file[end] for end in ("core", "python", "node")}) != 1:
            print(f"FAIL ts {sample} to_file bytes differ across native ends")
            return 1
        rresult = compare_render(
            render_lines(to_file["core"].decode("utf-8", "replace")),
            render_lines(to_file["browser"].decode("utf-8", "replace")),
            tol,
        )
        if rresult is not None:
            print(f"FAIL ts {sample} to_file render: {rresult[2]}")
            return 1
        ts_s[sample] = s
    print("TOUCHSTONE PASS: core==python==node bit-exact, browser within tol")

    # The integer metadata comparison must also be able to fail: a wrong
    # npoints value is a contract violation, not a tolerance case.
    sample = SAMPLES[0]
    name = sanitize(sample)
    npoints = {
        end: (root / end / name / "npoints.txt").read_text(encoding="utf-8").strip()
        for end in ENDS
    }
    tampered = dict(npoints)
    tampered["python"] = str(int(tampered["python"]) + 1)
    result = compare_exact(npoints["core"], tampered)
    if result is None or result[0] != "python":
        print("SELF-CHECK FAIL: npoints perturbation was not detected at python")
        return 1
    print("SELF-CHECK PASS: npoints perturbation detected at python")

    # The numeric render comparison must also be able to fail: a browser token
    # pushed past tol is detected at the browser end and at that token.
    rendered = {
        end: (root / end / name / "to_file.bin").read_text(encoding="utf-8", errors="replace")
        for end in ("core", "browser")
    }
    ref_lines = render_lines(rendered["core"])
    tokens = [token for line in ref_lines for token in line]
    idx = random.choice([i for i, token in enumerate(tokens) if as_float(token) is not None])
    value = as_float(tokens[idx])
    tampered = render_lines(rendered["browser"])
    row, col = 0, idx
    while col >= len(tampered[row]):
        col -= len(tampered[row])
        row += 1
    tampered[row][col] = repr(value + (abs(value) if value != 0 else 1.0) * tol * 2)
    result = compare_render(ref_lines, tampered, tol)
    if result is None or result[0] != "browser" or result[1] != idx:
        print(f"SELF-CHECK FAIL: render tamper=browser token {idx} not detected (tautology!)")
        return 1
    print(f"SELF-CHECK PASS: render tamper=browser token {idx} detected at that token")

    # Anti-tautology self-check: perturb an in-memory copy of each non-reference
    # end's Touchstone S data at a RANDOM sample and RANDOM index and require
    # detection AT THE INJECTED END AND INDEX (proves each dumped file
    # participates, the comparator is not blind, scans beyond element 0, and
    # localizes correctly — a hit elsewhere would mean the perturbation was not
    # what tripped it). core is never a target: tampering the reference is
    # indistinguishable from tampering any native end.
    for end in ("python", "node", "browser"):
        sample = random.choice(SAMPLES)
        ref = ts_s[sample]["core"]
        idx = random.randrange(len(ref))
        tampered = {k: list(v) for k, v in ts_s[sample].items()}
        # Scale the perturbation to the element's magnitude so it exceeds the
        # RELATIVE tolerance anywhere (a fixed tol*2 hides when |value| > 2).
        v = tampered[end][idx]
        tampered[end][idx] = v + (abs(v) if v != 0 else 1.0) * tol * 2
        result = compare(ref, tampered, tol)
        if result is None:
            print(f"SELF-CHECK FAIL: tamper={end} {sample} not detected (tautology!)")
            return 1
        if result[0] != end or result[1] != idx:
            print(
                f"SELF-CHECK FAIL: tamper={end} {sample} idx {idx}, but "
                f"comparator localized it to {result[0]} idx {result[1]}"
            )
            return 1
        print(
            f"SELF-CHECK PASS: tamper={end} {sample} idx {idx} "
            "detected at the injected end and index"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
