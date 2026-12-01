"""Tests for find_dead_symbols.py: AST candidate triage for symbol-level dead
code. Covers public-symbol extraction, __all__/entry/__init__ exemptions,
test-only vs dead classification, allowlist fallback, and CLI output."""

import runpy
import sys
from pathlib import Path

import find_dead_symbols as f
import pytest


def _write(root, rel: str, text: str):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# --- _is_test_file / _is_entry_file -------------------------------------------------


def test_is_test_file_by_dir_name_and_suffix(tmp_path):
    assert f._is_test_file(tmp_path / "tests" / "x.py")
    assert f._is_test_file(tmp_path / "test_x.py")
    assert f._is_test_file(tmp_path / "x_test.py")
    assert not f._is_test_file(tmp_path / "lib.py")


def test_is_entry_file(tmp_path):
    assert f._is_entry_file(tmp_path / "conftest.py")
    assert f._is_entry_file(tmp_path / "__main__.py")
    assert not f._is_entry_file(tmp_path / "app.py")


# --- _iter_source_files -------------------------------------------------------------


def test_iter_skips_skipdirs(tmp_path, monkeypatch):
    monkeypatch.setattr(f, "SKIP_DIRS", frozenset({"node_modules"}))
    _write(tmp_path, "pkg/a.py", "")
    _write(tmp_path, "node_modules/b.py", "")
    _write(tmp_path, "target-wasm/c.py", "")
    _write(tmp_path, "notes.txt", "")
    (tmp_path / "dir.py").mkdir()  # a directory named *.py is not a file
    found = {p.name for p in f._iter_source_files(tmp_path)}
    assert found == {"a.py"}


# --- _top_level_defs ----------------------------------------------------------------


def test_top_level_defs_public_and_decorated(tmp_path):
    src = (
        b"import os\n"
        b"def live():\n    return os\n"
        b"@deco\nclass Widget:\n    pass\n"
        b"def _priv():\n    pass\n"
        b"x = 1\n"
    )
    from tree_sitter import Parser

    tree = Parser(f._PY).parse(src)
    defs = f._top_level_defs(tree, src)
    names = [n for n, _ in defs]
    assert "live" in names and "Widget" in names
    assert "_priv" not in names  # private skipped
    assert "x" not in names  # non-def skipped


# --- _all_names ---------------------------------------------------------------------


def test_all_names_reads_strings(tmp_path):
    src = b'__all__ = ["foo", "bar"]\nother = 1\ny = ["z"]\n'
    from tree_sitter import Parser

    tree = Parser(f._PY).parse(src)
    assert f._all_names(tree, src) == {"foo", "bar"}


def test_all_names_skips_non_assignment_statement(tmp_path):
    # a bare call expression is an expression_statement whose first child is not
    # an assignment — must be skipped without error.
    src = b'print("hi")\n__all__ = ["keep"]\n'
    from tree_sitter import Parser

    tree = Parser(f._PY).parse(src)
    assert f._all_names(tree, src) == {"keep"}


# --- _extract_python ----------------------------------------------------------------


def test_extract_no_defs(tmp_path):
    assert f._extract_python(tmp_path / "m.py", b"x = 1\n") == []


def test_extract_init_exempt(tmp_path):
    p = tmp_path / "__init__.py"
    syms = f._extract_python(p, b"def helper():\n    pass\n")
    assert [s.name for s in syms] == ["helper"]
    assert all(s.exempt for s in syms)


def test_extract_all_excluded(tmp_path):
    p = tmp_path / "m.py"
    src = b'__all__ = ["keep"]\ndef keep():\n    pass\ndef drop():\n    pass\n'
    syms = f._extract_python(p, src)
    assert [s.name for s in syms] == ["drop"]  # keep is an intentional export


# --- _count_tokens ------------------------------------------------------------------


def test_count_tokens_counts_identifiers(tmp_path):
    c = f._count_tokens(tmp_path / "m.py", b"def foo():\n    return foo\n")
    assert c["foo"] == 2


def test_count_tokens_rust_counts_type_identifier(tmp_path):
    c = f._count_tokens(tmp_path / "m.rs", b"pub struct Foo;\nfn g(x: Foo) -> Foo { x }\n")
    assert c["Foo"] == 3


# --- _extract_rust ------------------------------------------------------------------


def test_extract_rust_public_and_ffi(tmp_path):
    p = tmp_path / "m.rs"
    src = (
        b"#[pyfunction]\nfn ffi_fn(){}\n"
        b"pub fn live(){}\npub struct S;\npub const MAX: u32 = 5;\n"
        b"fn private(){}\nmod x{ pub fn inner(){} }\n"
    )
    syms = f._extract_rust(p, src)
    by_name = {s.name: s for s in syms}
    assert "live" in by_name and "S" in by_name and "MAX" in by_name
    assert "private" not in by_name  # non-pub skipped
    assert "inner" not in by_name  # nested mod item not top-level scanned
    assert by_name["ffi_fn"].exempt is True  # FFI attribute exempts it
    assert by_name["live"].exempt is False


# --- _load_allowlist ----------------------------------------------------------------


def test_load_allowlist_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(f, "ALLOWLIST", tmp_path / "absent.txt")
    assert f._load_allowlist() == set()


def test_load_allowlist_parses(tmp_path, monkeypatch):
    al = _write(tmp_path, "al.txt", "# comment\nfoo # reason\n\n  bar  # r2\n")
    monkeypatch.setattr(f, "ALLOWLIST", al)
    assert f._load_allowlist() == {"foo", "bar"}


# --- find_candidates ----------------------------------------------------------------


def _names(findings):
    return {(s.name, kind) for s, kind in findings}


def test_dead_vs_live_vs_testonly(tmp_path):
    lib = "def live():\n    pass\n\ndef dead():\n    pass\n\ndef only_test():\n    pass\n"
    _write(tmp_path, "pkg/lib.py", lib)
    _write(tmp_path, "pkg/use.py", "from lib import live\nlive()\n")
    _write(tmp_path, "pkg/test_lib.py", "from lib import only_test\nonly_test()\n")
    assert _names(f.find_candidates(tmp_path)) == {("dead", "dead"), ("only_test", "test-only")}


def test_exempt_init_symbol_not_reported(tmp_path):
    _write(tmp_path, "pkg/__init__.py", "def reexported():\n    pass\n")
    assert f.find_candidates(tmp_path) == []


def test_rust_dead_and_ffi(tmp_path):
    _write(
        tmp_path,
        "src/lib.rs",
        "#[pyfunction]\nfn ffi_fn(){}\npub fn dead(){}\npub fn live(){}\n",
    )
    _write(tmp_path, "src/use.rs", "fn main(){ live(); }")
    names = {(s.name, kind) for s, kind in f.find_candidates(tmp_path)}
    assert names == {("dead", "dead")}  # ffi_fn exempt, live referenced


# --- _extract_typescript ------------------------------------------------------------


def test_extract_typescript_exports(tmp_path):
    p = tmp_path / "m.ts"
    src = (
        b"export function f(){}\nexport const c=2\nexport class K{}\n"
        b"export type T=number\nexport interface I{}\nfunction g(){}\nexport {renamed}\n"
    )
    names = {s.name for s in f._extract_typescript(p, src)}
    assert names == {"f", "c", "K", "T", "I"}  # g (non-export) and re-export skipped


def test_typescript_dead_and_dts_excluded(tmp_path):
    _write(tmp_path, "src/mod.ts", "export function dead(){}\nexport function live(){}\n")
    _write(tmp_path, "src/use.ts", "import {live} from './mod'; live();")
    _write(tmp_path, "src/mod.d.ts", "export function ghost(): void;")  # generated, excluded
    names = {(s.name, kind) for s, kind in f.find_candidates(tmp_path)}
    assert names == {("dead", "dead")}  # ghost lives only in .d.ts, never scanned


def test_allowlisted_symbol_not_reported(tmp_path, monkeypatch):
    al = _write(tmp_path, "al.txt", "ghost # dynamic dispatch\n")
    monkeypatch.setattr(f, "ALLOWLIST", al)
    _write(tmp_path, "pkg/lib.py", "def ghost():\n    pass\n")
    assert f.find_candidates(tmp_path) == []


# --- main ---------------------------------------------------------------------------


def test_main_no_findings(tmp_path, capsys):
    _write(tmp_path, "pkg/lib.py", "def live():\n    pass\n")
    _write(tmp_path, "pkg/use.py", "from lib import live\nlive()\n")
    assert f.main(["find_dead_symbols.py", str(tmp_path)]) == 0
    assert "no dead-symbol candidates" in capsys.readouterr().out


def test_main_prints_candidates(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(f, "ALLOWLIST", tmp_path / "absent.txt")
    _write(tmp_path, "pkg/lib.py", "def dead():\n    pass\n")
    assert f.main(["find_dead_symbols.py", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "dead\tdead\tpkg/lib.py:1" in out


def test_main_guard_runs_via_runpy(tmp_path, monkeypatch):
    script = str(Path(f.__file__).resolve())
    _write(tmp_path, "pkg/lib.py", "def dead():\n    pass\n")
    monkeypatch.setattr(f, "ALLOWLIST", tmp_path / "absent.txt")
    monkeypatch.setattr(sys, "argv", [script, str(tmp_path)])
    with pytest.raises(SystemExit) as excinfo:
        runpy.run_path(script, run_name="__main__")
    assert excinfo.value.code == 0
