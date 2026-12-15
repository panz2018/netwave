"""Gate tests for check_vocab.py's code-pattern rules (three greps that used
to live only as review prose): `web_sys::window()` in wasm-facing Rust (workers
have no window, go through js_sys::global()), `#[coverage(off)]` on a stable
toolchain (nightly-only, breaks the pinned stable build), and criterion bench
bodies without `black_box` (the optimizer folds the measured work away).
Fixtures build tmp trees; the real repo must stay clean."""

from pathlib import Path

import check_vocab


def _mk(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_window_call_in_core_is_error(tmp_path: Path) -> None:
    _mk(tmp_path, "core/src/x.rs", "let w = web_sys::window().unwrap();\n")
    errs = check_vocab.check_code_patterns(tmp_path)
    assert any("web_sys::window" in e for e in errs)


def test_window_call_in_browser_glue_is_error(tmp_path: Path) -> None:
    _mk(tmp_path, "browser/src/g.rs", "if let Some(w) = web_sys::window() {\n")
    assert any("web_sys::window" in e for e in check_vocab.check_code_patterns(tmp_path))


def test_global_scope_passes(tmp_path: Path) -> None:
    _mk(tmp_path, "browser/src/g.rs", "let global = js_sys::global();\n")
    assert check_vocab.check_code_patterns(tmp_path) == []


def test_coverage_off_is_error(tmp_path: Path) -> None:
    _mk(tmp_path, "core/src/x.rs", "#[coverage(off)]\nfn f() {}\n")
    errs = check_vocab.check_code_patterns(tmp_path)
    assert any("coverage(off)" in e for e in errs)


def test_bench_without_black_box_is_error(tmp_path: Path) -> None:
    _mk(
        tmp_path,
        "core/benches/s.rs",
        "fn real(c: &mut Criterion) {\n"
        '    c.bench_function("parse", |b| b.iter(|| parse(x)));\n'
        "}\n",
    )
    errs = check_vocab.check_code_patterns(tmp_path)
    assert any("black_box" in e for e in errs)


def test_bench_with_black_box_passes(tmp_path: Path) -> None:
    _mk(
        tmp_path,
        "core/benches/s.rs",
        "fn real(c: &mut Criterion) {\n"
        '    c.bench_function("parse", |b| b.iter(|| parse(black_box(x))));\n'
        "}\n",
    )
    assert check_vocab.check_code_patterns(tmp_path) == []


def test_scaffold_noop_bench_exempt(tmp_path: Path) -> None:
    _mk(
        tmp_path,
        "core/benches/scaffold.rs",
        "fn placeholder(c: &mut Criterion) {\n"
        '    c.bench_function("scaffold_noop", |b| b.iter(|| 1 + 1));\n'
        "}\n",
    )
    assert check_vocab.check_code_patterns(tmp_path) == []


def test_missing_scan_dirs_are_not_errors(tmp_path: Path) -> None:
    assert check_vocab.check_code_patterns(tmp_path) == []


def test_platform_cfg_in_core_src_is_error(tmp_path: Path) -> None:
    _mk(tmp_path, "core/Cargo.toml", '[package]\nname = "netwave"\n')
    _mk(tmp_path, "core/src/x.rs", '#[cfg(target_arch = "wasm32")]\nfn f() {}\n')
    errs = check_vocab.check_core_purity(tmp_path)
    assert any("target_arch" in e for e in errs)


def test_platform_cfg_in_core_manifest_is_error(tmp_path: Path) -> None:
    _mk(tmp_path, "core/src/x.rs", "pub fn f() {}\n")
    _mk(tmp_path, "core/Cargo.toml", "[target.'cfg(not(target_os = \"none\"))'.dependencies]\n")
    errs = check_vocab.check_core_purity(tmp_path)
    assert any("target_os" in e for e in errs)


def test_platform_free_core_src_passes(tmp_path: Path) -> None:
    _mk(tmp_path, "core/src/x.rs", "pub fn f() -> u32 {\n    1\n}\n")
    _mk(tmp_path, "core/Cargo.toml", '[package]\nname = "netwave"\n')
    assert check_vocab.check_core_purity(tmp_path) == []


def test_real_repo_is_clean() -> None:
    assert check_vocab.check_code_patterns(check_vocab.ROOT) == []


def test_main_exits_0_on_real_repo(capsys) -> None:
    assert check_vocab.main() == 0
    assert "OK" in capsys.readouterr().out


def test_exit_code_through_main() -> None:
    # runpy pins the `sys.exit(main())` line; real repo is green.
    import runpy

    try:
        runpy.run_path(check_vocab.__file__, run_name="__main__")
    except SystemExit as exit_code:
        assert exit_code.code == 0
    else:
        raise AssertionError("check_vocab.py did not sys.exit")
