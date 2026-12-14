"""Gate tests for check_verbs.py's napi integer-type rule: a `#[napi]`
signature using `usize`/`isize` maps to JS bigint while wasm/Python expose
number/int, breaking cross-end type parity — cross-end integers are u32.
Only the signature is graded; `as usize` casts inside bodies stay legal."""

from pathlib import Path

import check_verbs


def _mk_node(root: Path, text: str) -> None:
    d = root / "node" / "src"
    d.mkdir(parents=True)
    (d / "lib.rs").write_text(text, encoding="utf-8")


def test_usize_return_is_error(tmp_path: Path) -> None:
    _mk_node(tmp_path, "#[napi]\npub fn npoints(&self) -> usize {\n    1\n}\n")
    errs = check_verbs.check_napi_int_types(tmp_path)
    assert any("usize" in e for e in errs)


def test_isize_param_is_error(tmp_path: Path) -> None:
    _mk_node(tmp_path, "#[napi]\npub fn slice(&self, start: isize) -> u32 {\n    1\n}\n")
    assert any("isize" in e for e in check_verbs.check_napi_int_types(tmp_path))


def test_u32_signature_passes(tmp_path: Path) -> None:
    _mk_node(tmp_path, "#[napi]\npub fn npoints(&self) -> u32 {\n    1\n}\n")
    assert check_verbs.check_napi_int_types(tmp_path) == []


def test_body_cast_passes(tmp_path: Path) -> None:
    _mk_node(
        tmp_path,
        "#[napi]\npub fn npoints(&self) -> u32 {\n    self.core.npoints() as usize as u32\n}\n",
    )
    assert check_verbs.check_napi_int_types(tmp_path) == []


def test_comment_mention_passes(tmp_path: Path) -> None:
    _mk_node(
        tmp_path,
        "// `u32` not `usize`: napi maps usize to bigint.\n"
        "#[napi]\npub fn npoints(&self) -> u32 {\n    1\n}\n",
    )
    assert check_verbs.check_napi_int_types(tmp_path) == []


def test_missing_node_src_is_not_error(tmp_path: Path) -> None:
    assert check_verbs.check_napi_int_types(tmp_path) == []


def test_real_repo_is_clean() -> None:
    assert check_verbs.check_napi_int_types(check_verbs.ROOT) == []


def test_write_verb_is_flagged() -> None:
    # The output-verb family rule: a `write*` verb on any user-visible surface
    # is red (the family is unified on `to_*`).
    verbs = {"writeFile", "toText"}
    hits = [v for v in verbs if v.startswith(check_verbs.FORBIDDEN_OUTPUT_PREFIX)]
    assert hits == ["writeFile"]


def test_to_verb_passes() -> None:
    verbs = {"toText", "toBytes", "toFile"}
    hits = [v for v in verbs if v.startswith(check_verbs.FORBIDDEN_OUTPUT_PREFIX)]
    assert hits == []


def test_canonical_list_has_no_write_verb() -> None:
    # The canonical Touchstone verb list itself must carry no `write*` name.
    prefix = check_verbs.FORBIDDEN_OUTPUT_PREFIX
    assert not any(v.startswith(prefix) for v in check_verbs.TOUCHSTONE_VERBS)
    assert not any(v.startswith(prefix) for v in check_verbs.FREQUENCY_VERBS)
