"""Contract tests for the stale-reference gate (check_comments).

The gate scans comments in six source/config suffixes (rs, py, ts, yml, yaml,
toml) for a closed set of fixed-shape development markers and reports every
hit with its file and line. Fixtures here are real files written under a temp
root, so assertions pin the actual scan behaviour (suffix set, marker set,
file-level exemptions) rather than a mock.

Marker literals live in string literals or f-strings, never in this file's own
comments: this file is itself inside the gate's scan surface, so a marker in a
comment line would make the gate red on its own test suite.
"""

import os
import sys

import check_comments
import pytest


@pytest.fixture(autouse=True)
def _gate_argv(monkeypatch):
    """check_comments.main() reads sys.argv directly; give it an argv-based
    facade so tests call main([root]) without touching the process."""
    real_main = check_comments.main

    def main(argv: list[str]) -> int:
        monkeypatch.setattr(sys, "argv", ["check_comments.py", *argv])
        return real_main()

    monkeypatch.setattr(check_comments, "main", main)


def _write(root, relpath: str, *lines: str) -> str:
    path = os.path.join(str(root), relpath)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return relpath


def _scan(root) -> int:
    return check_comments.main([str(root)])


class TestFixedShapeMarkers:
    """Each marker of the closed set must be reported."""

    @pytest.mark.parametrize(
        "line",
        [
            "// " + "LL-011 windows path handling",
            "# " + "CI run 43603143333 shows the failure",
            "# " + "Re-enabled 2026-09-26 after review",
            "# " + "重新启用 2026-09-26 于评审之后",
            "# " + "已标定 coverage floor",
            "// " + "design decision 7 chose the debug build",
            "// " + "design D7 chose the debug build",
            "// " + "spec: ci-matrix defines this step",
            "// " + "see openspec/specs/ci-matrix/spec.md",
            "// " + "tracked in Plan/ notes",
            "// " + "铁律七 requires the exemption note",
        ],
    )
    def test_marker_in_rs_comment_is_red(self, tmp_path, capsys, line):
        _write(tmp_path, "core/src/lib.rs", line, "fn main() {}")
        assert _scan(tmp_path) == 1
        assert "core/src/lib.rs:1" in capsys.readouterr().out

    def test_all_markers_reported_in_one_run(self, tmp_path, capsys):
        lines = [
            "// " + "LL-047 cross-end check",
            "# " + "CI run 12345678901",
            "# " + "Re-enabled 2025-01-02",
            "// " + "design decision 12",
            "// " + "spec: workspace-layout",
        ]
        _write(tmp_path, "core/src/lib.rs", *lines)
        assert _scan(tmp_path) == 1
        out = capsys.readouterr().out
        assert "check_comments: 5 stale reference(s) found" in out

    @pytest.mark.parametrize(
        "line",
        [
            "// " + "replaces X in the old layout",
            "// " + "this is no longer the contract",
            "// " + "deviation filed with the arch group",
            "// " + "阶段 3 lands the parser",
            "// " + "stage 3 lands the parser",
            "// " + "phase-3 lands the parser",
            "// " + "phase 3 lands the parser",
            "// " + "skeleton wiring for later",
            "// " + "arrives with the compute verbs",
        ],
    )
    def test_archaeology_and_roadmap_marker_is_red(self, tmp_path, capsys, line):
        _write(tmp_path, "core/src/lib.rs", line, "fn main() {}")
        assert _scan(tmp_path) == 1
        assert "core/src/lib.rs:1" in capsys.readouterr().out


class TestConfigSuffixes:
    """The gate covers config comments, not only source comments."""

    @pytest.mark.parametrize(
        "relpath,prefix",
        [
            (".github/workflows/ci.yml", "#"),
            ("pnpm-workspace.yaml", "#"),
            ("rust-toolchain.toml", "#"),
        ],
    )
    def test_marker_in_config_comment_is_red(self, tmp_path, capsys, relpath, prefix):
        line = f"{prefix} " + "LL-034 dts glue typing"
        _write(tmp_path, relpath, line, "key: value")
        assert _scan(tmp_path) == 1
        assert f"{relpath}:1" in capsys.readouterr().out

    def test_marker_in_ts_comment_is_red(self, tmp_path, capsys):
        _write(tmp_path, "node/src/index.node.ts", "// " + "LL-050 glue link", "export {};")
        assert _scan(tmp_path) == 1
        assert "node/src/index.node.ts:1" in capsys.readouterr().out


class TestFileLevelExemptions:
    """Whitelisted files are skipped even when they carry markers."""

    @pytest.mark.parametrize(
        "relpath",
        [
            "pnpm-lock.yaml",
            "openspec/config.yaml",
            "openspec/changes/archive/2026-01-01-demo/.openspec.yaml",
            "target/generated/bindings.rs",
            "node_modules/pkg/index.ts",
        ],
    )
    def test_exempt_paths_are_not_scanned(self, tmp_path, capsys, relpath):
        prefix = "//" if relpath.endswith((".rs", ".ts")) else "#"
        _write(tmp_path, relpath, f"{prefix} " + "LL-011 spec: ci-matrix Plan/")
        assert _scan(tmp_path) == 0
        assert "OK" in capsys.readouterr().out

    def test_in_flight_change_manifest_is_scanned(self, tmp_path, capsys):
        relpath = "openspec/changes/demo-change/.openspec.yaml"
        _write(tmp_path, relpath, "# " + "LL-011 pointer")
        assert _scan(tmp_path) == 1
        assert relpath in capsys.readouterr().out

    def test_is_exempt_matches_path_components(self):
        # Direct unit test of the component rule: an exempt directory name as
        # a path component exempts the file, while `.github` (which merely
        # contains `.git` as a substring) stays on the scan surface.
        assert check_comments.is_exempt("node_modules/pkg/index.ts")
        assert check_comments.is_exempt("target/generated/bindings.rs")
        assert not check_comments.is_exempt(".github/workflows/ci.yml")

    def test_generated_directory_is_skipped(self, tmp_path, capsys):
        # Build output under a non-exempt parent still leaves the scan
        # surface via the generated-path rule.
        _write(tmp_path, "core/generated/bindings.rs", "// " + "LL-011 pointer")
        assert _scan(tmp_path) == 0
        assert "OK" in capsys.readouterr().out


class TestNoFalsePositives:
    """Current-contract wording and data values must stay green."""

    @pytest.mark.parametrize(
        "line",
        [
            "// version string carries a bare date: rustc 1.99.1 (abc1234 2026-10-13)",
            "# the floor is 100 on every platform cell",
            "// Deprecated: use from_text instead",
            "// the worker owns all computation on the main thread",
            "# instrumented build, test and report share one step",
        ],
    )
    def test_current_contract_wording_is_green(self, tmp_path, capsys, line):
        _write(tmp_path, "core/src/lib.rs", line, "fn main() {}")
        assert _scan(tmp_path) == 0
        assert "OK" in capsys.readouterr().out

    def test_bare_date_in_string_literal_is_green(self, tmp_path, capsys):
        fixture = 'V = "rustc 1.99.1 (abc1234 2026-10-13)"'
        _write(tmp_path, "scripts/tests/versions/lib/test_latest.py", fixture)
        assert _scan(tmp_path) == 0

    def test_preserved_judgments_are_green(self, tmp_path, capsys):
        """Preserved judgments (tasks 3.7): Chinese "no longer a legal option
        line" is input-behaviour description and "contract retirement" is a
        rule-lifecycle criterion -- both are current contract statements, so
        the mechanical gate must not flag them; the semantic layer (AI review)
        keeps them."""
        # Fixtures live under the gate's own whitelist path so the CJK gate
        # (which scans every line of English-zone files) stays silent while the
        # stale-reference layer -- which does not skip the whitelist -- is still
        # exercised on these Chinese wordings.
        for line in (
            "// encoding=ISO-8859-1 时 BOM 不剥，首行不再是合法选项行",
            "# 契约废止须附三类判据之一（覆盖对照 / 违规样例红 / 废止声明）",
        ):
            _write(tmp_path, "scripts/check_probe.py", line, "x = 1")
            assert _scan(tmp_path) == 0
        assert "OK" in capsys.readouterr().out

    def test_non_comment_lines_are_not_scanned(self, tmp_path, capsys):
        _write(tmp_path, "core/src/lib.rs", 'const S: &str = "LL-011";')
        assert _scan(tmp_path) == 0


class TestDynamicChangeNames:
    """Change directory names are generated from the filesystem; live spec
    capability names stay legal vocabulary."""

    def test_change_name_in_comment_is_red(self, tmp_path, capsys):
        os.makedirs(os.path.join(str(tmp_path), "openspec/changes/retire-old-widget"))
        _write(tmp_path, "core/src/lib.rs", "// " + "retire-old-widget dropped this path")
        assert _scan(tmp_path) == 1
        assert "core/src/lib.rs:1" in capsys.readouterr().out

    def test_live_spec_capability_name_is_green(self, tmp_path, capsys):
        os.makedirs(os.path.join(str(tmp_path), "openspec/specs/frequency-unit"))
        with open(
            os.path.join(str(tmp_path), "openspec/specs/frequency-unit/spec.md"),
            "w",
            encoding="utf-8",
        ) as fh:
            fh.write("# spec\n")
        os.makedirs(os.path.join(str(tmp_path), "openspec/changes/frequency-unit"))
        _write(tmp_path, "core/src/units.rs", "// frequency-unit conversion helper")
        assert _scan(tmp_path) == 0


class TestCjkArchaeology:
    """Chinese archaeology narration -- how the code got here instead of what
    it promises -- is reported. The fixed term 旧名清零 names a grading
    criterion, so it stays green, and the preserved judgments (不再 / 废止) stay
    green with it. Fixtures use the gate's own whitelist path so only the
    stale-reference layer can fire: the CJK layer skips those files."""

    @pytest.mark.parametrize(
        "line",
        [
            "# " + "该模块旧名为 legacy_parser",
            "# " + "这条通道曾用另一个动词名",
            "# " + "历史上该阈值由配置文件给出",
        ],
    )
    def test_chinese_archaeology_in_comment_is_red(self, tmp_path, capsys, line):
        _write(tmp_path, "scripts/check_probe.py", line, "x = 1")
        assert _scan(tmp_path) == 1
        assert "scripts/check_probe.py:1" in capsys.readouterr().out

    @pytest.mark.parametrize(
        "line",
        [
            "# " + "旧名清零 与 引用归位 都由机器派生判定",
            "# " + "本函数按当前契约返回错误码",
        ],
    )
    def test_current_contract_chinese_wording_is_green(self, tmp_path, capsys, line):
        _write(tmp_path, "scripts/check_probe.py", line, "x = 1")
        assert _scan(tmp_path) == 0
        assert "OK" in capsys.readouterr().out


class TestBacktickCodenames:
    """A backtick hyphenated token in a comment quotes a decision keyword from
    a proposal, so it is reported even when no change directory carries that
    name. A token that is a live spec capability name, an identifier in code,
    or part of a scanned path is ordinary vocabulary and stays green, and text
    under scripts/tests/ never legalizes a token: the self-tests quote the very
    markers the gate hunts."""

    def test_codename_in_comment_is_red(self, tmp_path, capsys):
        _write(tmp_path, "core/src/lib.rs", "// " + "`pool-threshold-1m` moved the floor")
        assert _scan(tmp_path) == 1
        out = capsys.readouterr().out
        assert "core/src/lib.rs:1" in out
        assert "STALE REF" in out

    def test_codename_and_marker_on_one_line_reports_once(self, tmp_path, capsys):
        _write(tmp_path, "core/src/lib.rs", "// " + "LL-011 `pool-threshold-1m` moved it")
        assert _scan(tmp_path) == 1
        assert "check_comments: 1 stale reference(s) found" in capsys.readouterr().out

    def test_codename_matching_live_spec_name_is_green(self, tmp_path, capsys):
        os.makedirs(os.path.join(str(tmp_path), "openspec/specs/project-governance"))
        with open(
            os.path.join(str(tmp_path), "openspec/specs/project-governance/spec.md"),
            "w",
            encoding="utf-8",
        ) as fh:
            fh.write("# spec\n")
        _write(tmp_path, "core/src/lib.rs", "// " + "`project-governance` owns this rule")
        assert _scan(tmp_path) == 0

    def test_codename_matching_code_identifier_is_green(self, tmp_path, capsys):
        _write(tmp_path, "core/Cargo.toml", 'pool-resident = ["dep:tokio"]')
        _write(
            tmp_path,
            "core/src/lib.rs",
            "/// enabled by `pool-resident` at build time",
            "fn main() {}",
        )
        assert _scan(tmp_path) == 0

    def test_codename_matching_scanned_path_is_green(self, tmp_path, capsys):
        _write(tmp_path, "core/src/mmap-reader/mod.rs", "fn main() {}")
        _write(tmp_path, "core/src/lib.rs", "// " + "`mmap-reader` owns the syscall path")
        assert _scan(tmp_path) == 0

    def test_self_test_text_does_not_legalize_a_codename(self, tmp_path, capsys):
        _write(tmp_path, "scripts/tests/test_bait.py", 'THRESHOLD = "pool-threshold-1m"')
        _write(tmp_path, "core/src/lib.rs", "// " + "`pool-threshold-1m` moved the floor")
        assert _scan(tmp_path) == 1

    @pytest.mark.parametrize(
        "line",
        [
            "// " + "`to_file.bin` holds the bytes",
            "// " + "`s_mut` borrows the slice",
            "// " + "`utf8`/`latin1` alias table",
        ],
    )
    def test_plain_backtick_names_are_green(self, tmp_path, capsys, line):
        _write(tmp_path, "core/src/lib.rs", line, "fn main() {}")
        assert _scan(tmp_path) == 0


class TestMainGuard:
    """The process exit code is what CI consumes; pin it through runpy so the
    `sys.exit(main())` line is covered and a regression that drops the exit code
    fails the gate."""

    def test_module_exit_code_is_one_on_hit(self, tmp_path, monkeypatch):
        import runpy
        import sys

        _write(tmp_path, "core/src/lib.rs", "// " + "LL-011 pointer")
        script = os.path.join(os.getcwd(), "scripts", "check_comments.py")
        monkeypatch.setattr(sys, "argv", [script, str(tmp_path)])
        with pytest.raises(SystemExit) as excinfo:
            runpy.run_path(script, run_name="__main__")
        assert excinfo.value.code == 1


class TestCjkGate:
    """The CJK gate scans every line (not only comments) of the six suffixes
    for CJK ideographs and reports each hit with the offending character and
    file:line. The only exemptions are the gate's own whitelist and the
    Chinese-zone directories; citing a spec title never exempts. Fixtures
    write real files under a temp root."""

    def test_cjk_in_run_step_body_is_red(self, tmp_path, capsys):
        # Non-comment line (a ci.yml run: step body) carrying an ideograph.
        _write(tmp_path, ".github/workflows/ci.yml", "  run: echo 搬运", "key: value")
        assert _scan(tmp_path) == 1
        out = capsys.readouterr().out
        assert ".github/workflows/ci.yml:1" in out
        assert "搬" in out

    def test_spec_title_reference_is_red(self, tmp_path, capsys):
        # Citing a spec title never earns Chinese in an English-zone file.
        line = 'V = "见「过期体检命令」(specs/dependency-upgrade/spec.md) 一节"'
        _write(tmp_path, "scripts/versions/check_outdated.py", line)
        assert _scan(tmp_path) == 1
        assert "scripts/versions/check_outdated.py:1" in capsys.readouterr().out

    def test_fake_spec_title_is_red(self, tmp_path, capsys):
        line = 'V = "见「不存在标题」(specs/dependency-upgrade/spec.md)"'
        _write(tmp_path, "core/src/lib.rs", line)
        assert _scan(tmp_path) == 1
        assert "core/src/lib.rs:1" in capsys.readouterr().out

    def test_missing_spec_file_is_red(self, tmp_path, capsys):
        line = 'V = "见「过期体检命令」(specs/no-such-cap/spec.md)"'
        _write(tmp_path, "core/src/lib.rs", line)
        assert _scan(tmp_path) == 1
        assert "core/src/lib.rs:1" in capsys.readouterr().out

    def test_half_shape_title_only_is_red(self, tmp_path, capsys):
        # A bare 「标题」 with no path is not a valid exemption.
        _write(tmp_path, "core/src/lib.rs", 'V = "见「过期体检命令」"')
        assert _scan(tmp_path) == 1

    def test_half_shape_path_only_is_red(self, tmp_path, capsys):
        # A bare (specs/.../spec.md) with no 「」 title is not a valid exemption.
        _write(tmp_path, "core/src/lib.rs", 'V = "见 (specs/dependency-upgrade/spec.md)"')
        assert _scan(tmp_path) == 1

    def test_gate_whitelist_files_are_green(self, tmp_path, capsys):
        # The gate's own sources and self-tests carry functional Chinese.
        _write(tmp_path, "scripts/check_vocab.py", 'STAGE = "阶段"')
        _write(tmp_path, "scripts/tests/test_gate.py", 'PROBE = "铁律七 诱饵"')
        assert _scan(tmp_path) == 0
        assert "OK" in capsys.readouterr().out

    def test_chinese_zone_dirs_are_green(self, tmp_path, capsys):
        _write(tmp_path, "openspec/specs/demo/spec.md", "本文件用中文书写")
        _write(tmp_path, "Plan/notes.md", "规划文档用中文")
        assert _scan(tmp_path) == 0
        assert "OK" in capsys.readouterr().out

    def test_fullwidth_punctuation_alone_is_green(self, tmp_path, capsys):
        # Fullwidth punctuation without an ideograph is not flagged.
        _write(tmp_path, "core/src/lib.rs", 'V = "ok，（）「」"')
        assert _scan(tmp_path) == 0


class TestEnglishRuleNumberPointers:
    """Iron-rule numbers written in English are development-document pointers
    and must be reported, alongside the existing Chinese form."""

    @pytest.mark.parametrize(
        "line",
        [
            "// " + "ironclad rule 15 construction only through fromX",
            "# " + "rule 2 tolerance manifest",
            "// " + "rule-15 forbids a bare constructor",
        ],
    )
    def test_english_rule_number_in_comment_is_red(self, tmp_path, capsys, line):
        _write(tmp_path, "core/src/lib.rs", line, "fn main() {}")
        assert _scan(tmp_path) == 1
        assert "core/src/lib.rs:1" in capsys.readouterr().out


class TestInlineHashAndQuotes:
    """For .py and allowlist .txt, an inline hash begins a comment; a hash
    inside a string literal (odd unescaped quote count before it) does not."""

    def test_inline_hash_comment_in_py_is_red(self, tmp_path, capsys):
        _write(tmp_path, "core/src/helper.py", "x = 1  # " + "rule 2 tolerance")
        assert _scan(tmp_path) == 1
        assert "core/src/helper.py:1" in capsys.readouterr().out

    def test_hash_inside_string_literal_is_green(self, tmp_path, capsys):
        _write(tmp_path, "core/src/helper.py", 'x = "' + chr(35) + " openspec/x" + '"')
        assert _scan(tmp_path) == 0
        assert "OK" in capsys.readouterr().out

    def test_escaped_quote_before_hash_is_green(self, tmp_path, capsys):
        # An escaped double quote before the hash must not flip the parity:
        # the hash still sits inside the string, so the line stays green.
        _write(tmp_path, "core/src/helper.py", 'x = "a \\" b ' + chr(35) + " rule 2")
        assert _scan(tmp_path) == 0
        assert "OK" in capsys.readouterr().out

    def test_allowlist_line_hash_comment_is_red(self, tmp_path, capsys):
        _write(
            tmp_path,
            "scripts/dead_symbols_allowlist.txt",
            "liveCount # " + "rule15 free verb witness",
        )
        assert _scan(tmp_path) == 1
        assert "scripts/dead_symbols_allowlist.txt:1" in capsys.readouterr().out


class TestTmpExemption:
    """The tmp build directory is exempt like the other build directories."""

    def test_marker_under_tmp_is_not_scanned(self, tmp_path, capsys):
        _write(tmp_path, "oracle/tmp/probe.py", "# " + "LL-011 pointer")
        assert _scan(tmp_path) == 0
        assert "OK" in capsys.readouterr().out
