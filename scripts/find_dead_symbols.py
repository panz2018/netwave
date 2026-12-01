#!/usr/bin/env python3
"""Triage tool: list public symbols that appear to have zero references.

This is a *candidate finder*, not a verdict gate. It parses source with
tree-sitter, collects every public symbol definition, counts identifier
occurrences across the repo, and reports symbols whose only occurrence is the
definition itself (dead) or whose references live only in test files
(test-only). The archive-state health check confirms each candidate with an LSP
reference query before writing a finding; this script never decides "delete".

Design (see openspec change add-dead-symbol-detection):
- Two-stage: AST narrows candidates, LSP confirms. This script is stage one.
- Candidates are public symbols only (Rust `pub`, TS `export`, Python top-level
  non-underscore names). Private symbols are left to ruff/clippy.
- Auto-exempt: FFI export attributes (`#[pyfunction]`/`#[napi]`/`#[wasm_bindgen]`),
  `__all__` re-exports, `__init__.py`, `conftest.py`, `__main__` — their real
  consumers sit outside the reference query's view.
- `scripts/dead_symbols_allowlist.txt` is the manual fallback for dynamic calls.

Read-only: never writes or mutates scanned files. Not wired into `pnpm check`
or CI — invoked only by the archive-state health check.

Usage: uv run python scripts/find_dead_symbols.py [repo_root]
"""

from __future__ import annotations

import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import tree_sitter_python as tspython
import tree_sitter_rust as tsrust
import tree_sitter_typescript as tsts
from tree_sitter import Language, Parser

sys.path.insert(0, str(Path(__file__).resolve().parent / "versions"))
from lib.repository import SKIP_DIRS  # noqa: E402 — single source, LL-076

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = Path(__file__).resolve().parent / "dead_symbols_allowlist.txt"

_PY = Language(tspython.language())
_RS = Language(tsrust.language())
_TS = Language(tsts.language_typescript())
# Identifier-like node types counted as references, per language. Rust/TS name a
# type `type_identifier` at use sites, so both node types count.
_ID = {"identifier", "type_identifier"}
_TOKEN_TYPES = {".py": {"identifier"}, ".rs": _ID, ".ts": _ID}
# Rust attribute macros that export a symbol across the FFI boundary; such
# symbols are exempt — their real consumers live outside the reference query.
_FFI_ATTRS = ("pyfunction", "pymethod", "pyclass", "wasm_bindgen", "napi")


@dataclass(frozen=True)
class Symbol:
    name: str
    path: Path
    line: int
    exempt: bool = False


def _is_test_file(path: Path) -> bool:
    name = path.name
    in_test_dir = any(part in {"tests", "test"} for part in path.parts)
    return in_test_dir or name.startswith("test_") or name.endswith("_test.py")


def _is_entry_file(path: Path) -> bool:
    return path.name in {"conftest.py", "__main__.py"}


def _iter_source_files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in _TOKEN_TYPES:
            continue
        if path.name.endswith(".d.ts"):  # generated type declarations, not source
            continue
        rel = path.relative_to(root)
        if any(part in SKIP_DIRS or part.startswith("target") for part in rel.parts):
            continue
        yield path


def _top_level_defs(tree, src: bytes) -> list[tuple[str, int]]:
    """Top-level public Python defs/classes: name + 1-based line."""
    out: list[tuple[str, int]] = []
    for node in tree.root_node.children:
        if node.type == "decorated_definition":
            kinds = {"function_definition", "class_definition"}
            node = next(c for c in node.children if c.type in kinds)
        if node.type not in {"function_definition", "class_definition"}:
            continue
        name_node = node.child_by_field_name("name")
        name = src[name_node.start_byte : name_node.end_byte].decode()
        if name.startswith("_"):
            continue
        out.append((name, node.start_point[0] + 1))
    return out


def _all_names(tree, src: bytes) -> set[str]:
    """Names listed in any module-level `__all__` (intentional public exports)."""
    names: set[str] = set()
    for node in tree.root_node.children:
        if node.type != "expression_statement":
            continue
        assign = node.children[0] if node.children else None
        if assign is None or assign.type != "assignment":
            continue
        target = assign.children[0] if assign.children else None
        if target is None or src[target.start_byte : target.end_byte].decode() != "__all__":
            continue
        stack = [assign]
        while stack:
            tok = stack.pop()
            if tok.type == "string":
                names.add(src[tok.start_byte : tok.end_byte].decode().strip("\"'"))
            stack.extend(tok.children)
    return names


def _extract_python(path: Path, src: bytes) -> list[Symbol]:
    """Public top-level defs/classes. Whole-file exemptions (`__init__.py`, entry
    files) mark every symbol exempt; `__all__` members are intentional exports."""
    tree = Parser(_PY).parse(src)
    defs = _top_level_defs(tree, src)
    exempt = path.name == "__init__.py" or _is_entry_file(path)
    all_names = _all_names(tree, src)
    return [Symbol(name, path, line, exempt) for name, line in defs if name not in all_names]


def _extract_rust(path: Path, src: bytes) -> list[Symbol]:
    """Public Rust items (fn/struct/enum/trait/const). A symbol is exempt when a
    preceding `#[...]` attribute names an FFI export macro."""
    tree = Parser(_RS).parse(src)
    symbols: list[Symbol] = []
    kinds = {"function_item", "struct_item", "enum_item", "trait_item", "const_item"}
    prev = None
    for node in tree.root_node.children:
        if node.type in kinds:
            name_node = node.child_by_field_name("name")
            exempt = _rust_attr_ffi(prev, src)
            is_pub = any(c.type == "visibility_modifier" for c in node.children)
            if name_node is not None and (is_pub or exempt):
                name = src[name_node.start_byte : name_node.end_byte].decode()
                symbols.append(Symbol(name, path, node.start_point[0] + 1, exempt))
        prev = node
    return symbols


def _rust_attr_ffi(prev, src: bytes) -> bool:
    if prev is None or prev.type != "attribute_item":
        return False
    text = src[prev.start_byte : prev.end_byte].decode()
    return any(attr in text for attr in _FFI_ATTRS)


_TS_DECL = {
    "function_declaration",
    "class_declaration",
    "abstract_class_declaration",
    "type_alias_declaration",
    "interface_declaration",
    "enum_declaration",
}


def _extract_typescript(path: Path, src: bytes) -> list[Symbol]:
    """Top-level `export`ed declarations. Re-export clauses (`export {x}`) are
    skipped — they re-export another module's name, not a local definition."""
    tree = Parser(_TS).parse(src)
    symbols: list[Symbol] = []
    for node in tree.root_node.children:
        if node.type != "export_statement":
            continue
        for child in node.children:
            if child.type in _TS_DECL:
                name_node = child.child_by_field_name("name")
                if name_node is not None:
                    name = src[name_node.start_byte : name_node.end_byte].decode()
                    symbols.append(Symbol(name, path, child.start_point[0] + 1))
            elif child.type == "lexical_declaration":
                for decl in _walk(child, "variable_declarator"):
                    name_node = decl.child_by_field_name("name")
                    if name_node is not None:
                        name = src[name_node.start_byte : name_node.end_byte].decode()
                        symbols.append(Symbol(name, path, decl.start_point[0] + 1))
    return symbols


def _walk(node, want: str):
    stack = [node]
    while stack:
        n = stack.pop()
        if n.type == want:
            yield n
        stack.extend(n.children)


_EXTRACTORS = {".py": _extract_python, ".rs": _extract_rust, ".ts": _extract_typescript}


def _count_tokens(path: Path, src: bytes) -> Counter[str]:
    token_types = _TOKEN_TYPES[path.suffix]
    lang = {".py": _PY, ".rs": _RS, ".ts": _TS}[path.suffix]
    counter: Counter[str] = Counter()
    stack = [Parser(lang).parse(src).root_node]
    while stack:
        node = stack.pop()
        if node.type in token_types:
            counter[src[node.start_byte : node.end_byte].decode()] += 1
        stack.extend(node.children)
    return counter


def _load_allowlist() -> set[str]:
    if not ALLOWLIST.exists():
        return set()
    names: set[str] = set()
    for line in ALLOWLIST.read_text(encoding="utf-8").splitlines():
        stripped = line.split("#", 1)[0].strip()
        if stripped:
            names.add(stripped)
    return names


def find_candidates(root: Path) -> list[tuple[Symbol, str]]:
    """Return (symbol, kind) for dead / test-only candidates. kind is 'dead' or
    'test-only'. Exempt and allowlisted symbols are never returned."""
    allow = _load_allowlist()
    file_tokens: dict[Path, Counter[str]] = {}
    symbols: list[Symbol] = []
    for path in _iter_source_files(root):
        src = path.read_bytes()
        file_tokens[path] = _count_tokens(path, src)
        if _is_test_file(path):
            continue
        symbols.extend(_EXTRACTORS[path.suffix](path, src))

    def_count: Counter[str] = Counter(s.name for s in symbols)
    prod_occ: Counter[str] = Counter()
    test_occ: Counter[str] = Counter()
    for path, tokens in file_tokens.items():
        target = test_occ if _is_test_file(path) else prod_occ
        target.update(tokens)

    findings: list[tuple[Symbol, str]] = []
    for sym in symbols:
        if sym.exempt or sym.name in allow:
            continue
        prod_refs = prod_occ[sym.name] - def_count[sym.name]
        test_refs = test_occ[sym.name]
        if prod_refs > 0:
            continue
        findings.append((sym, "test-only" if test_refs > 0 else "dead"))
    return findings


def main(argv: list[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else ROOT
    findings = find_candidates(root)
    if not findings:
        print("no dead-symbol candidates")
        return 0
    for sym, kind in sorted(findings, key=lambda f: (f[1], str(f[0].path), f[0].line)):
        rel = sym.path.relative_to(root) if sym.path.is_relative_to(root) else sym.path
        print(f"{kind}\t{sym.name}\t{rel}:{sym.line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
