"""Gate tests for check_verbs.py's napi integer-type rule: a `#[napi]`
signature using `usize`/`isize` maps to JS bigint while wasm/Python expose
number/int, breaking cross-end type parity — cross-end integers are u32.
Only the signature is graded; `as usize` casts inside bodies stay legal."""

import os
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


def _touch(path: Path, mtime: float) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x", encoding="utf-8")
    os.utime(path, (mtime, mtime))


def test_fresh_artifact_passes(tmp_path: Path) -> None:
    _touch(tmp_path / "browser/src/index.browser.ts", 1_000)
    _touch(tmp_path / "browser/dist/index.browser.d.mts", 2_000)
    assert check_verbs.check_artifact_freshness(tmp_path) == []


def test_stale_artifact_names_source_and_builder(tmp_path: Path) -> None:
    # The escape this pin closes: a verb added to the TS shell, declaration never
    # rebuilt, and the gate silently grades the previous surface.
    _touch(tmp_path / "browser/src/index.browser.ts", 2_000)
    _touch(tmp_path / "browser/dist/index.browser.d.mts", 1_000)
    errors = check_verbs.check_artifact_freshness(tmp_path)
    assert len(errors) == 1
    assert "index.browser.ts" in errors[0]
    assert "pnpm -C browser build" in errors[0]


def test_missing_artifact_is_left_to_main(tmp_path: Path) -> None:
    # A missing artifact has its own message (with its builder command); the
    # freshness pass must not add a second one for the same file.
    _touch(tmp_path / "node/src/lib.rs", 1_000)
    assert check_verbs.check_artifact_freshness(tmp_path) == []


def test_artifact_without_sources_is_skipped(tmp_path: Path) -> None:
    _touch(tmp_path / "python/netwave/_netwave.pyi", 1_000)
    assert check_verbs.check_artifact_freshness(tmp_path) == []


def _glue(*arms: str) -> str:
    return "".join(f'        "{name}" => {{}}\n' for name in arms)


def _full_glue(*extra: str) -> str:
    """A glue source carrying every registered wire arm, plus any extra name the
    test wants to grade (so only the tested arm is out of place)."""
    return _glue(*sorted(check_verbs.WORKER_ONLY_ARMS | set(extra)))


def test_browser_set_is_canonical_plus_registered_list() -> None:
    want = check_verbs.TOUCHSTONE_VERBS | check_verbs.BROWSER_ONLY_TOUCHSTONE_VERBS
    assert check_verbs.expected_touchstone("browser") == want
    assert check_verbs.touchstone_drift("browser", want) == []


def test_browser_missing_a_registered_verb_is_red() -> None:
    # The registered list is load-bearing: dropping `toWritable` from the browser's
    # surface is drift, not a smaller-but-fine set.
    got = set(check_verbs.TOUCHSTONE_VERBS)
    assert check_verbs.touchstone_drift("browser", got) != []


def test_browser_extra_verb_is_red() -> None:
    got = check_verbs.expected_touchstone("browser") | {"toReadable"}
    errors = check_verbs.touchstone_drift("browser", got)
    assert len(errors) == 1 and "toReadable" in errors[0]


def test_exemption_does_not_leak_to_the_other_ends() -> None:
    canonical = set(check_verbs.TOUCHSTONE_VERBS)
    assert check_verbs.touchstone_drift("python", canonical) == []
    assert check_verbs.touchstone_drift("node", canonical | {"toWritable"}) != []


def test_wire_agrees_in_the_real_repo() -> None:
    glue = [
        path.read_text(encoding="utf-8")
        for path in (check_verbs.TOUCHSTONE_GLUE, check_verbs.FREQUENCY_GLUE)
    ]
    shell = [check_verbs.BROWSER_SHELL.read_text(encoding="utf-8")]
    assert check_verbs.check_worker_wiring(glue, shell) == []


def test_unregistered_glue_arm_is_red() -> None:
    errors = check_verbs.check_worker_wiring([_full_glue("exportBegin")], [])
    assert any("exportBegin" in e and "no verb list" in e for e in errors)


def test_renamed_arm_disconnects_the_shell_literal() -> None:
    # The relapse this pin exists for: the Rust arm is renamed, the shell keeps
    # sending the old literal. Both sides are hand-written, so only a pin on both
    # sets can see it — and it must show up on BOTH sides of the message.
    renamed = _full_glue().replace('"toChunks"', '"toChunksBegin"')
    errors = check_verbs.check_worker_wiring([renamed], ['call(h, "toChunks", [p]);\n'])
    assert any("toChunksBegin" in e for e in errors)
    assert any("toChunks" in e for e in errors)


def test_stale_registered_wire_arm_is_red() -> None:
    gone = _full_glue().replace('"parseFinish"', '"toText"')
    assert any("parseFinish" in e for e in check_verbs.check_worker_wiring([gone], []))


def test_shell_verb_without_an_arm_is_red() -> None:
    errors = check_verbs.check_worker_wiring([_full_glue()], ['call(h, "toReadable", []);\n'])
    assert any("toReadable" in e for e in errors)


def test_drop_needs_no_glue_arm() -> None:
    # `drop` is answered by the handle table before any arm runs.
    assert check_verbs.check_worker_wiring([_full_glue()], ['call(h, "drop", []);\n']) == []


def test_commented_arm_is_not_an_arm() -> None:
    assert check_verbs.glue_arms('// "gone" =>\n"s" => {}') == {"s"}


def test_commented_shell_literal_is_not_a_call() -> None:
    assert check_verbs.shell_call_verbs('// call(h, "gone", []);\ncall(h, "s", []);') == {"s"}
