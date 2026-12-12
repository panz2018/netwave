"""Gate tests for check_ci.py's all-package rule: every `test:*` script in the
root and each workspace package.json must be wired into ci.yml — either its exact
command value appears as a CI step, or it is invoked (transitively) by a command
that does. The retired typescript-literal rule must not misfire once the node job
calls node/scripts/test.sh instead of inlining `typescript test:<name>`."""

import json
import runpy
import sys
from pathlib import Path

import check_ci
import pytest


def _write_pkg(dir_path: Path, scripts: dict[str, str]) -> None:
    dir_path.mkdir(parents=True, exist_ok=True)
    (dir_path / "package.json").write_text(json.dumps({"scripts": scripts}), encoding="utf-8")


def _root(tmp_path: Path, scripts: dict[str, str], ci: str) -> Path:
    (tmp_path / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    _write_pkg(tmp_path, scripts)
    (tmp_path / ".github" / "workflows" / "ci.yml").write_text(ci, encoding="utf-8")
    return tmp_path


def _missing_names(result: list[dict[str, str]]) -> list[str]:
    return [item["name"] for item in result]


def test_missing_run_script_is_reported(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        {"test:node": "bash node/scripts/test.sh"},
        "jobs:\n  lint:\n    steps: []\n",
    )
    assert _missing_names(check_ci.check(root)) == ["test:node"]


def test_wired_run_script_passes(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        {"test:node": "bash node/scripts/test.sh"},
        "jobs:\n  node:\n    steps:\n      - run: bash node/scripts/test.sh\n",
    )
    assert check_ci.check(root) == []


def test_typescript_literal_absence_does_not_misfire(tmp_path: Path) -> None:
    # The retired rule required the literal `typescript test:native` in ci.yml.
    # Once the node job calls node/scripts/test.sh, that literal is gone; the new
    # all-package rule must pass on the script path alone.
    root = _root(
        tmp_path,
        {"test:node": "bash node/scripts/test.sh"},
        "jobs:\n  node:\n    steps:\n      - run: bash node/scripts/test.sh\n",
    )
    assert "typescript test:native" not in (root / ".github" / "workflows" / "ci.yml").read_text(
        encoding="utf-8"
    )
    assert check_ci.check(root) == []


def test_cross_entry_wired_in_real_repo() -> None:
    # The cross gate must be wired through scripts/run/test_cross.sh in the real
    # repo, not just in fixtures.
    pkg = json.loads((check_ci.ROOT / "package.json").read_text(encoding="utf-8"))
    assert pkg["scripts"]["test:cross"] == "bash scripts/run/test_cross.sh"
    ci = (check_ci.ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "bash scripts/run/test_cross.sh" in ci


def test_node_entry_wired_in_real_repo() -> None:
    # The renamed node gate (test:ts -> test:node) delegates to node/scripts/
    # test.sh, which the real ci.yml's node job runs.
    pkg = json.loads((check_ci.ROOT / "package.json").read_text(encoding="utf-8"))
    assert pkg["scripts"]["test:node"] == "bash node/scripts/test.sh"
    ci = (check_ci.ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "bash node/scripts/test.sh" in ci


def test_multi_segment_name_maps_by_first_segment(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        {"test:rs:cov": "bash scripts/run/test_rs.sh"},
        "jobs:\n  rust:\n    steps:\n      - run: bash scripts/run/test_rs.sh\n",
    )
    assert check_ci.check(root) == []


def test_subproject_bash_script_wired_passes(tmp_path: Path) -> None:
    # A root `test:<seg>` whose value is a `bash <path>.sh` at a subproject path
    # must be wired by its exact command string appearing in ci.yml.
    root = _root(
        tmp_path,
        {"test:py": "bash python/scripts/test.sh"},
        "jobs:\n  python:\n    steps:\n      - run: bash python/scripts/test.sh\n",
    )
    assert check_ci.check(root) == []


def test_subproject_bash_script_missing_is_reported(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        {"test:py": "bash python/scripts/test.sh"},
        "jobs:\n  lint:\n    steps: []\n",
    )
    assert _missing_names(check_ci.check(root)) == ["test:py"]


def test_delegated_pnpm_command_wired_passes(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        {"test:browser": "pnpm -C browser test"},
        "jobs:\n  browser:\n    steps:\n      - run: pnpm -C browser test\n",
    )
    assert check_ci.check(root) == []


def test_delegated_pnpm_command_missing_is_reported(tmp_path: Path) -> None:
    root = _root(
        tmp_path,
        {"test:browser": "pnpm -C browser test"},
        "jobs:\n  lint:\n    steps: []\n",
    )
    assert _missing_names(check_ci.check(root)) == ["test:browser"]


def test_subpackage_test_script_wired_via_package_test(tmp_path: Path) -> None:
    # A subpackage's own `test:*` (not in the root) is wired when a CI-wired
    # command invokes it transitively: ci.yml runs `pnpm -C browser test`, whose
    # value is `bash scripts/test.sh` (resolved under browser/), which calls
    # `pnpm -C browser test:unit`. The gate must follow that chain.
    root = _root(tmp_path, {}, "jobs:\n  browser:\n    steps:\n      - run: pnpm -C browser test\n")
    _write_pkg(root / "browser", {"test": "bash scripts/test.sh", "test:unit": "vitest run"})
    (root / "browser" / "scripts").mkdir()
    (root / "browser" / "scripts" / "test.sh").write_text(
        "pnpm -C browser test:unit\n", encoding="utf-8"
    )
    assert check_ci.check(root) == []


def test_subpackage_test_script_detached_is_reported(tmp_path: Path) -> None:
    # The same subpackage `test:unit` is reported when nothing wired into ci.yml
    # reaches it (the package `test` entry never calls it).
    root = _root(tmp_path, {}, "jobs:\n  browser:\n    steps:\n      - run: pnpm -C browser test\n")
    _write_pkg(root / "browser", {"test": "echo noop", "test:unit": "vitest run"})
    assert _missing_names(check_ci.check(root)) == ["test:unit"]


def test_typescript_shell_qc_wired_via_package_test(tmp_path: Path) -> None:
    # The publish shell's QC lives in its own package `test` (build + test:unit +
    # typecheck); ci.yml calling `pnpm -C typescript test` wires its test:unit.
    root = _root(tmp_path, {}, "jobs:\n  node:\n    steps:\n      - run: pnpm -C typescript test\n")
    _write_pkg(
        root / "typescript",
        {"test": "pnpm build && pnpm test:unit && pnpm typecheck", "test:unit": "vitest run"},
    )
    assert check_ci.check(root) == []


def test_package_script_delegating_cross_package_is_followed(tmp_path: Path) -> None:
    # A package script whose VALUE delegates to another package via `pnpm -C`
    # (not a bare same-package call) must be followed too: ci.yml runs
    # `pnpm -C shell test`, whose value calls `pnpm -C lib test:unit`.
    root = _root(tmp_path, {}, "jobs:\n  node:\n    steps:\n      - run: pnpm -C shell test\n")
    _write_pkg(root / "shell", {"test": "pnpm -C lib test:unit"})
    _write_pkg(root / "lib", {"test:unit": "vitest run"})
    assert check_ci.check(root) == []


def test_non_test_scripts_ignored(tmp_path: Path) -> None:
    # Human-tool keys stay ungoverned even though their names carry check/type
    # semantics; only `test:*` and the exact name `typecheck` are wired gates.
    root = _root(
        tmp_path,
        {"check:ts": "biome check .", "build": "tsc", "fix:ts": "biome fix .", "dev": "vite"},
        "jobs:\n  lint:\n    steps: []\n",
    )
    assert check_ci.check(root) == []


def test_typecheck_detached_is_reported(tmp_path: Path) -> None:
    # A subpackage `typecheck` that neither appears in ci.yml nor is invoked by
    # any CI-wired command is a false gate: the docs claim a type gate that never
    # runs. The gate governs the exact name `typecheck`.
    root = _root(tmp_path, {}, "jobs:\n  browser:\n    steps: []\n")
    _write_pkg(root / "browser", {"typecheck": "tsc --noEmit"})
    assert _missing_names(check_ci.check(root)) == ["typecheck"]


def test_typecheck_wired_via_caller_passes(tmp_path: Path) -> None:
    # The same `typecheck` passes once a CI-wired command reaches it: ci.yml runs
    # the package `test`, whose value calls `pnpm typecheck` (bare same-package).
    root = _root(tmp_path, {}, "jobs:\n  browser:\n    steps:\n      - run: pnpm -C browser test\n")
    _write_pkg(
        root / "browser",
        {"test": "pnpm test:unit && pnpm typecheck", "typecheck": "tsc --noEmit"},
    )
    assert check_ci.check(root) == []


def test_typechecks_substring_lookalike_not_governed(tmp_path: Path) -> None:
    # Exact-name match, not substring: a lookalike key `typechecks` (or
    # `typecheck:all`) is NOT governed and must not turn red when unwired.
    root = _root(
        tmp_path,
        {"typechecks": "echo noop", "typecheck:all": "echo noop"},
        "jobs:\n  lint:\n    steps: []\n",
    )
    assert check_ci.check(root) == []


def test_malformed_subpackage_json_does_not_crash(tmp_path: Path) -> None:
    # A CI-wired `pnpm -C foo test` whose package.json is invalid JSON must not
    # crash the gate: _scripts_of swallows the decode error and treats it as no
    # scripts, so the chain simply stops there.
    root = _root(tmp_path, {}, "jobs:\n  foo:\n    steps:\n      - run: pnpm -C foo test\n")
    (root / "foo").mkdir()
    (root / "foo" / "package.json").write_text("{not json", encoding="utf-8")
    assert check_ci.check(root) == []


def test_delegation_to_missing_script_does_not_crash(tmp_path: Path) -> None:
    # A CI-wired `pnpm -C foo test` where foo/package.json has no `test` script:
    # _expand records the pair then returns (value is None) without crashing.
    root = _root(tmp_path, {}, "jobs:\n  foo:\n    steps:\n      - run: pnpm -C foo test\n")
    _write_pkg(root / "foo", {"build": "echo noop"})
    assert check_ci.check(root) == []


def test_main_reports_missing_and_exits_1(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(check_ci, "ROOT", tmp_path)
    _root(
        tmp_path,
        {"test:node": "bash node/scripts/test.sh"},
        "jobs:\n  lint:\n    steps: []\n",
    )
    assert check_ci.main() == 1
    assert "node/scripts/test.sh" in capsys.readouterr().err


def test_main_reports_missing_delegation_and_exits_1(tmp_path: Path, monkeypatch, capsys) -> None:
    # main()'s delegation branch: a `pnpm -C` root script absent from ci.yml must
    # print the delegated command (not a run-script path) and exit 1.
    monkeypatch.setattr(check_ci, "ROOT", tmp_path)
    _root(
        tmp_path,
        {"test:browser": "pnpm -C browser test"},
        "jobs:\n  lint:\n    steps: []\n",
    )
    assert check_ci.main() == 1
    err = capsys.readouterr().err
    assert "pnpm -C browser test" in err
    assert "scripts/run/test_browser.sh" not in err


def test_main_reports_missing_subpackage_and_exits_1(tmp_path: Path, monkeypatch, capsys) -> None:
    # A subpackage test:* detached from CI names the package in the error.
    monkeypatch.setattr(check_ci, "ROOT", tmp_path)
    root = _root(tmp_path, {}, "jobs:\n  lint:\n    steps: []\n")
    _write_pkg(root / "browser", {"test:unit": "vitest run"})
    assert check_ci.main() == 1
    err = capsys.readouterr().err
    assert "`browser` package" in err
    assert "test:unit" in err


def test_main_all_wired_exits_0(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(check_ci, "ROOT", tmp_path)
    _root(
        tmp_path,
        {"test:node": "bash node/scripts/test.sh"},
        "jobs:\n  node:\n    steps:\n      - run: bash node/scripts/test.sh\n",
    )
    assert check_ci.main() == 0
    assert "wired into ci.yml" in capsys.readouterr().out


class TestMainGuard:
    """The process exit code is what CI consumes; pin it through runpy so the
    `sys.exit(main())` line is covered and a regression that drops the exit code
    fails the gate. The real repo has every test wired, so the guard exits 0."""

    def test_module_exit_code_is_zero_on_real_repo(self, monkeypatch):
        script = str(Path(check_ci.__file__).resolve())
        monkeypatch.setattr(sys, "argv", [script])
        with pytest.raises(SystemExit) as excinfo:
            runpy.run_path(script, run_name="__main__")
        assert excinfo.value.code == 0


# --- step-level pattern checks (bash-only, mkdir, token, path regex) --------


def _patterns(ci: str, tmp_path: Path) -> list[str]:
    root = _root(tmp_path, {}, ci)
    return check_ci.check_step_patterns(root)


def test_bash_only_subshell_without_shell_is_error(tmp_path: Path) -> None:
    ci = (
        "jobs:\n  n:\n    steps:\n      - name: s\n        run: |\n"
        "          (cd python && pnpm test)\n"
    )
    errs = _patterns(ci, tmp_path)
    assert any("shell: bash" in e for e in errs)


def test_bash_only_with_shell_bash_passes(tmp_path: Path) -> None:
    ci = (
        "jobs:\n  n:\n    steps:\n      - name: s\n        shell: bash\n"
        "        run: |\n          (cd python && pnpm test)\n"
    )
    assert _patterns(ci, tmp_path) == []


def test_double_bracket_without_shell_is_error(tmp_path: Path) -> None:
    ci = "jobs:\n  n:\n    steps:\n      - run: |\n          if [[ -f x ]]; then echo y; fi\n"
    assert any("shell: bash" in e for e in _patterns(ci, tmp_path))


def test_plain_run_without_bash_only_passes(tmp_path: Path) -> None:
    ci = "jobs:\n  n:\n    steps:\n      - run: pnpm test\n"
    assert _patterns(ci, tmp_path) == []


def test_coverage_write_without_mkdir_is_error(tmp_path: Path) -> None:
    ci = (
        "jobs:\n  n:\n    steps:\n      - run: |\n"
        "          cargo llvm-cov report --output-path coverage/x.json\n"
    )
    errs = _patterns(ci, tmp_path)
    assert any("mkdir -p coverage" in e for e in errs)


def test_coverage_write_with_mkdir_passes(tmp_path: Path) -> None:
    ci = (
        "jobs:\n  n:\n    steps:\n      - run: |\n"
        "          mkdir -p coverage\n"
        "          cargo llvm-cov report --output-path coverage/x.json\n"
    )
    assert _patterns(ci, tmp_path) == []


def test_api_query_without_token_is_error(tmp_path: Path) -> None:
    ci = (
        "jobs:\n  n:\n    steps:\n      - run: |\n"
        "          curl https://api.github.com/repos/x/y/releases\n"
    )
    errs = _patterns(ci, tmp_path)
    assert any("GITHUB_TOKEN" in e for e in errs)


def test_api_query_with_token_passes(tmp_path: Path) -> None:
    ci = (
        "jobs:\n  n:\n    steps:\n      - run: |\n"
        '          curl -H "Authorization: Bearer ${{ secrets.GITHUB_TOKEN }}" '
        "https://api.github.com/repos/x/y/releases\n"
    )
    assert _patterns(ci, tmp_path) == []


def test_single_separator_path_regex_is_error(tmp_path: Path) -> None:
    ci = (
        "jobs:\n  n:\n    steps:\n      - run: |\n"
        "          cargo llvm-cov report --ignore-filename-regex '[\\\\/]core[\\\\/]'\n"
    )
    errs = _patterns(ci, tmp_path)
    assert any("regex" in e for e in errs)


def test_multi_separator_path_regex_passes(tmp_path: Path) -> None:
    ci = (
        "jobs:\n  n:\n    steps:\n      - run: |\n"
        "          cargo llvm-cov report --ignore-filename-regex '[\\\\/]+core[\\\\/]+'\n"
    )
    assert _patterns(ci, tmp_path) == []


def test_non_regex_line_with_slashes_passes(tmp_path: Path) -> None:
    ci = "jobs:\n  n:\n    steps:\n      - run: pnpm -C browser test\n"
    assert _patterns(ci, tmp_path) == []


def test_patterns_main_exits_1(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(check_ci, "ROOT", tmp_path)
    _root(
        tmp_path,
        {},
        "jobs:\n  n:\n    steps:\n      - run: |\n          if [[ -f x ]]; then echo y; fi\n",
    )
    assert check_ci.main() == 1
    assert "shell: bash" in capsys.readouterr().err


def test_step_patterns_real_repo_is_clean() -> None:
    assert check_ci.check_step_patterns(check_ci.ROOT) == []
