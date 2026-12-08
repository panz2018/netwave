"""Gate tests for check_commands.py: every pnpm script a live doc, Plan/,
AGENTS.md, config.yaml or code comment cites must exist either as a pnpm
built-in (parsed from `pnpm help` at runtime, never a repo-side list) or as a
scripts key of the resolved package.json; every repo path token inside a
command span must exist on disk. Plan/ may cite planned scripts; the ledger
and openspec/changes/** are exempt."""

import json
import runpy
from pathlib import Path

import check_commands as g
import pytest

BUILTINS = {"install", "add", "test", "run", "exec", "dlx", "list", "help"}


def _write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _fixture_root(tmp_path: Path) -> Path:
    _write(
        tmp_path,
        "package.json",
        json.dumps({"scripts": {"check:md": "x", "test": "y", "build": "z"}}),
    )
    _write(tmp_path, "pkg/package.json", json.dumps({"scripts": {"build:release": "w"}}))
    _write(tmp_path, "scripts/real.py", "")
    return tmp_path


def _check(root: Path, builtins=BUILTINS, ever=None):
    return g.check(root, builtins=builtins, ever=ever)


# --- pnpm script existence ---------------------------------------------------------


def test_fake_script_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm fake:cmd` first.\n")
    errors = _check(root)
    assert len(errors) == 1 and "fake:cmd" in errors[0]


def test_real_root_script_is_green(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm check:md` first.\n")
    assert _check(root) == []


def test_builtin_script_is_green(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm install`.\n")
    assert _check(root) == []


def test_dash_c_resolves_against_named_package(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm -C pkg build:release`.\n")
    assert _check(root) == []


def test_dash_c_fake_script_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm -C pkg nope:cmd`.\n")
    errors = _check(root)
    assert len(errors) == 1 and "nope:cmd" in errors[0]


def test_recursive_flag_accepts_any_package_script(tmp_path):
    # `pnpm -r build`: build exists only in the root here; a script present in
    # any workspace package must satisfy the recursive form.
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm -r build:release`.\n")
    assert _check(root) == []


def test_recursive_flag_fake_script_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm -r nope:cmd`.\n")
    errors = _check(root)
    assert len(errors) == 1 and "any workspace package" in errors[0]


def test_dash_c_missing_package_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm -C ghost build`.\n")
    errors = _check(root)
    assert len(errors) == 1 and "ghost" in errors[0]


def test_broken_package_json_is_unsafe_but_green(tmp_path):
    # An unparsable package.json yields no scripts; the citation then reads
    # as unknown — red, not a crash.
    root = _fixture_root(tmp_path)
    _write(root, "broken/package.json", "{not json")
    _write(root, "CONTRIBUTING.md", "Run `pnpm -C broken build`.\n")
    errors = _check(root)
    assert len(errors) == 1


def test_flag_only_invocation_is_skipped(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Check (`pnpm --version`) live.\n")
    assert _check(root) == []


def test_empty_builtins_fails_closed(tmp_path):
    # CLI unavailable: built-ins are not silently accepted — every citation
    # that is not a package script turns red so the outage is loud.
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm install`.\n")
    errors = _check(root, builtins=set())
    assert len(errors) == 1 and "install" in errors[0]


def test_agents_md_and_config_yaml_are_in_domain(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "AGENTS.md", "MUST run `pnpm fake:a`.\n")
    _write(root, "openspec/config.yaml", "        run `pnpm fake:b` now\n")
    errors = _check(root)
    assert len(errors) == 2


def test_code_comment_citation_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "tools/x.py", "# run `pnpm fake:c` before shipping\n")
    errors = _check(root)
    assert len(errors) == 1 and "fake:c" in errors[0]


# --- path tokens inside command spans ----------------------------------------------


def test_command_span_fake_py_path_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `python3 scripts/nope.py` now.\n")
    errors = _check(root)
    assert len(errors) == 1 and "scripts/nope.py" in errors[0]


def test_command_span_fake_sh_path_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `bash scripts/nope.sh` now.\n")
    errors = _check(root)
    assert len(errors) == 1 and "scripts/nope.sh" in errors[0]


def test_command_span_real_path_is_green(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `python3 scripts/real.py` now.\n")
    assert _check(root) == []


def test_uv_run_span_path_is_checked(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `uv run python scripts/nope.py`.\n")
    errors = _check(root)
    assert len(errors) == 1 and "scripts/nope.py" in errors[0]


def test_bare_path_span_left_to_dead_paths(tmp_path):
    # A span that is only a path (no command word) is dead_paths' territory;
    # the command gate must not double-report it.
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "See `scripts/nope.py` for details.\n")
    assert _check(root) == []


def test_variable_tokens_are_skipped(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm -C $PKG build` and `python3 x/${f}.py`.\n")
    assert _check(root) == []


# --- domain: planning dir, ledger, changes -------------------------------------------


def test_plan_may_cite_planned_scripts(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "Plan/todo.md", "Later run `pnpm publish:all`.\n")
    assert _check(root) == []


def test_plan_retired_path_in_command_span_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "Plan/todo.md", "Run `python3 scripts/gone.py`.\n")
    errors = _check(root, ever={"scripts/gone.py"})
    assert len(errors) == 1 and "retired" in errors[0]


def test_plan_future_path_in_command_span_is_green(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "Plan/todo.md", "Later run `python3 scripts/future.py`.\n")
    assert _check(root, ever={"scripts/gone.py"}) == []


def test_plan_skips_retired_criterion_without_git(tmp_path):
    # ever=None (git unavailable): the planning-dir retired-path criterion is
    # skipped rather than silently passing every citation.
    root = _fixture_root(tmp_path)
    _write(root, "Plan/todo.md", "Run `python3 scripts/gone.py`.\n")
    assert _check(root, ever=None) == []


def test_ledger_is_exempt(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "openspec/specs/lessons-learned/ci.md", "We ran `pnpm fake:d`.\n")
    assert _check(root) == []


def test_changes_dir_is_excluded(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "openspec/changes/x/proposal.md", "Run `pnpm fake:e`.\n")
    _write(root, "openspec/changes/archive/2026/x/proposal.md", "Ran `pnpm fake:f`.\n")
    assert _check(root) == []


def test_dangling_symlink_match_is_skipped(tmp_path):
    # rglob yields dangling symlinks (a package manager's symlink farm holds
    # them in CI); the is_file() guard must skip them before any read.
    root = _fixture_root(tmp_path)
    (root / "gone.py").symlink_to("missing.py")
    assert _check(root) == []


# --- pnpm built-ins parsing ----------------------------------------------------------


HELP_SAMPLE = """Package manager

Usage: pnpm [OPTIONS] <COMMAND>

Commands:
  add             Add a package
  recursive       Runs in all projects [aliases: multi, m]
  test            Runs the test script [alias: t]
  run             Runs a defined package script

Options:
  -r, --recursive
"""


def test_parse_help_names_and_aliases():
    names = g._parse_help(HELP_SAMPLE)
    assert {"add", "recursive", "multi", "m", "test", "t", "run"} <= names
    assert "--recursive" not in names and "Options:" not in names


def test_parse_help_garbage_is_empty():
    assert g._parse_help("no commands here") == set()


def test_builtins_from_real_cli():
    names = g.pnpm_builtins()
    assert "install" in names and "i" in names  # alias parsed too


def test_builtins_fail_closed_when_cli_missing(monkeypatch):
    def boom(*a, **k):
        raise OSError("no pnpm")

    monkeypatch.setattr(g.subprocess, "run", boom)
    assert g.pnpm_builtins() == set()


# --- real repo: day-one green and wiring ---------------------------------------------


def test_real_repo_is_green():
    assert g.check(g.ROOT) == []


def test_main_reports_and_exits(tmp_path, capsys):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "Run `pnpm fake:g`.\n")
    code = g.main(root=root, builtins=BUILTINS)
    assert code == 1
    assert "fake:g" in capsys.readouterr().out


def test_main_zero_on_clean(tmp_path):
    root = _fixture_root(tmp_path)
    assert g.main(root=root, builtins=BUILTINS) == 0


def test_exit_code_through_main():
    # The process exit code is what CI consumes; pin it through runpy so the
    # `sys.exit(main())` line is covered and a regression that drops the exit
    # code is caught.
    script = str(Path(g.__file__))
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as exit_code:
        assert exit_code.code == 0
    else:
        pytest.fail("check_commands.py did not sys.exit")
