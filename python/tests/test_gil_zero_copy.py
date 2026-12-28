"""GIL release and bytes zero-copy contract (change io-engines-parallel-streaming).

The parse/format verbs MUST release the GIL (`py.detach`): while a big
document parses or renders, another Python thread keeps making progress.
`from_bytes` borrows immutable `bytes` (no input copy) and copies the
mutable buffer members (`bytearray`/`memoryview`) — mutating a bytearray
after parsing MUST NOT change the parsed object (borrowing a mutable
buffer across a GIL-released parse is the silent-wrong-numbers door).
"""

import sys
import threading
import time

import netwave


def _big_text(n: int) -> str:
    return "# GHZ S RI R 50\n" + "".join(f"{i}.0 0.1 -0.2\n" for i in range(n))


def _ticker(stop: threading.Event, ticks: list[int]) -> None:
    # sleep(0) yields the GIL every tick: without a Rust-side detach the
    # main thread never releases it and this loop cannot run at all; with
    # one, each yield window lets the counter advance. The yield also keeps
    # thread join fast under a huge switch interval.
    while not stop.is_set():
        ticks[0] += 1
        time.sleep(0)


def _assert_gil_released(work) -> None:
    """Run `work` while a background thread counts ticks; the count must
    advance well past noise, which only happens if the GIL is released.

    The switch interval is pushed far above the call duration so the
    interpreter NEVER yields the GIL on its own: a tick can then only come
    from an explicit `py.detach` inside the Rust verb. A pure-Python busy
    loop under the same setting counts ~0 ticks (the calibration that makes
    a non-zero count meaningful)."""
    old = sys.getswitchinterval()
    sys.setswitchinterval(10.0)
    try:
        stop = threading.Event()
        ticks = [0]
        t = threading.Thread(target=_ticker, args=(stop, ticks), daemon=True)
        t.start()
        try:
            time.sleep(0.02)
            base = ticks[0]
            work()
            delta = ticks[0] - base
        finally:
            stop.set()
            t.join()
        assert delta > 10, f"other threads made only {delta} ticks during the call"
    finally:
        sys.setswitchinterval(old)


def test_from_text_releases_gil() -> None:
    text = _big_text(400_000)
    _assert_gil_released(lambda: netwave.Touchstone.from_text(text, 1))


def test_to_text_releases_gil() -> None:
    ts = netwave.Touchstone.from_text(_big_text(400_000), 1)
    _assert_gil_released(lambda: ts.to_text("S", "RI"))


def test_to_bytes_releases_gil() -> None:
    ts = netwave.Touchstone.from_text(_big_text(400_000), 1)
    _assert_gil_released(lambda: ts.to_bytes("S", "RI"))


def test_from_bytes_bytearray_is_copied() -> None:
    # bytearray is copied at the boundary: mutating it after parsing must
    # not change the parsed object.
    ba = bytearray(_big_text(10).encode())
    ts = netwave.Touchstone.from_bytes(ba, 1)
    first_before = ts.s[0][0][0]
    ba[:] = b" " * len(ba)
    assert ts.s[0][0][0] == first_before


def test_from_bytes_memoryview_is_copied() -> None:
    ba = bytearray(_big_text(10).encode())
    ts = netwave.Touchstone.from_bytes(memoryview(ba), 1)
    first_before = ts.s[0][0][0]
    ba[:] = b" " * len(ba)
    assert ts.s[0][0][0] == first_before


def test_from_bytes_immutable_bytes_matches_copy() -> None:
    # The zero-copy borrow path returns exactly the numbers the copy path
    # would produce.
    raw = _big_text(1000).encode()
    ts = netwave.Touchstone.from_bytes(raw, 1)
    assert ts.npoints == 1000
    assert ts.s[999][0][0] == complex(0.1, -0.2)
