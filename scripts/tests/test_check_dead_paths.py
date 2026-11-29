"""Gate tests for check_dead_paths.py: every path a live doc or code comment
points at must exist, Plan/ uses git history to tell retired from future, and
the lessons-learned ledger is exempt."""

import runpy
import sys
from pathlib import Path

import check_dead_paths as g
import pytest


def _write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# --- _candidate: token recognition -------------------------------------------------


def test_candidate_md_backtick_path():
    assert list(g._candidate("see `core/src/lib.rs` here", True)) == ["core/src/lib.rs"]


def test_candidate_code_split_path():
    assert list(g._candidate("// see foo/bar.rs", False)) == ["foo/bar.rs"]


def test_candidate_skips_scheme_and_glob():
    assert list(g._candidate("`http://x/y.rs` `a/*/b.rs`", True)) == []


def test_candidate_skips_dot_and_placeholder():
    assert list(g._candidate("`.py` and `specs/.../x.rs`", True)) == []


def test_candidate_requires_slash_and_extension():
    # `lib` has no slash, `notes.txt.md` has no slash, `a/b.mdx` ends in an
    # unknown extension — none qualify.
    assert list(g._candidate("`lib` `notes.md` `a/b.mdx`", True)) == []


# --- _exists: resolution against root / dir / package / crate ----------------------


def test_exists_root(tmp_path):
    _write(tmp_path, "a/b.rs", "")
    assert g._exists("a/b.rs", tmp_path, tmp_path)


def test_exists_file_dir(tmp_path):
    d = _write(tmp_path, "x/y.rs", "").parent
    assert g._exists("y.rs", d, tmp_path)


def test_exists_package_ancestor(tmp_path):
    _write(tmp_path, "pkg/package.json", "{}")
    _write(tmp_path, "pkg/dist/gen.mjs", "")
    assert g._exists("dist/gen.mjs", tmp_path / "pkg" / "src", tmp_path)


def test_exists_cargo_ancestor(tmp_path):
    _write(tmp_path, "crate/Cargo.toml", "")
    _write(tmp_path, "crate/scripts/dump.rs", "")
    assert g._exists("scripts/dump.rs", tmp_path / "crate" / "src", tmp_path)


def test_exists_missing(tmp_path):
    assert not g._exists("no/such.rs", tmp_path, tmp_path)


# --- ever_seen_paths: git history --------------------------------------------------


def test_ever_seen_real_repo():
    ever = g.ever_seen_paths(g.ROOT)
    assert ever is not None and "Cargo.toml" in ever


def test_ever_seen_none_when_no_git(tmp_path):
    assert g.ever_seen_paths(tmp_path) is None


# --- load_allowlist ----------------------------------------------------------------


def test_allowlist_missing_file(tmp_path):
    assert g.load_allowlist(tmp_path) == ([], [])


def test_allowlist_valid_and_comments(tmp_path):
    _write(
        tmp_path,
        "scripts/dead_paths_allowlist.txt",
        "# comment\n\nskrf/**.py # external: third-party lib\n",
    )
    patterns, errors = g.load_allowlist(tmp_path)
    assert patterns == ["skrf/**.py"] and errors == []


def test_allowlist_missing_reason_is_error(tmp_path):
    _write(tmp_path, "scripts/dead_paths_allowlist.txt", "a/b.rs # generated\n")
    _, errors = g.load_allowlist(tmp_path)
    assert len(errors) == 1


def test_allowlist_unknown_category_is_error(tmp_path):
    _write(tmp_path, "scripts/dead_paths_allowlist.txt", "a/b.rs # maybe: because\n")
    _, errors = g.load_allowlist(tmp_path)
    assert len(errors) == 1 and "maybe" in errors[0]


# --- check: end-to-end verdicts ----------------------------------------------------


def test_check_live_dead_path_red(tmp_path):
    _write(tmp_path, "openspec/specs/x.md", "see `foo/bar/missing.rs`\n")
    errs = g.check(tmp_path, ever=set())
    assert len(errs) == 1 and "foo/bar/missing.rs" in errs[0]


def test_check_plan_future_passes(tmp_path):
    _write(tmp_path, "Plan/p.md", "will add `some/future/file.rs`\n")
    assert g.check(tmp_path, ever=set()) == []


def test_check_plan_retired_red(tmp_path):
    _write(tmp_path, "Plan/p.md", "moved `old/gone.rs` out\n")
    errs = g.check(tmp_path, ever={"old/gone.rs"})
    assert len(errs) == 1 and "retired" in errs[0]


def test_check_plan_git_unavailable_skips(tmp_path):
    # tmp_path is not a git repo, so ever_seen_paths returns None and the
    # plan-criterion is skipped rather than silently passing as green.
    _write(tmp_path, "Plan/p.md", "moved `old/gone.rs` out\n")
    assert g.check(tmp_path) == []


def test_check_ledger_exempt(tmp_path):
    _write(tmp_path, "openspec/specs/lessons-learned/x.md", "`dead/path.rs`\n")
    assert g.check(tmp_path, ever=set()) == []


def test_check_code_comment_scanned(tmp_path):
    _write(tmp_path, "src/a.rs", "// see foo/missing.rs\n")
    errs = g.check(tmp_path, ever=set())
    assert len(errs) == 1 and "foo/missing.rs" in errs[0]


def test_check_code_non_comment_line_skipped(tmp_path):
    _write(tmp_path, "src/a.rs", "let x = foo/missing.rs;\n")
    assert g.check(tmp_path, ever=set()) == []


def test_check_md_fenced_block_skipped(tmp_path):
    _write(tmp_path, "openspec/specs/x.md", "```\n`foo/bar.rs`\n```\n")
    assert g.check(tmp_path, ever=set()) == []


def test_check_allowlist_suppresses(tmp_path):
    _write(tmp_path, "scripts/dead_paths_allowlist.txt", "skrf/network.py # external: lib\n")
    _write(tmp_path, "openspec/specs/x.md", "`skrf/network.py`\n")
    assert g.check(tmp_path, ever=set()) == []


def test_check_archive_excluded(tmp_path):
    _write(tmp_path, "openspec/changes/archive/x/spec.md", "`dead/path.rs`\n")
    assert g.check(tmp_path, ever=set()) == []


def test_check_skip_dirs_excluded(tmp_path):
    _write(tmp_path, "node_modules/pkg/README.md", "`dead/path.rs`\n")
    assert g.check(tmp_path, ever=set()) == []


def test_iter_files_skips_md_named_directory(tmp_path):
    (tmp_path / "weird.md").mkdir(parents=True)
    assert list(g._iter_files(tmp_path)) == []


def test_iter_files_skips_code_named_directory(tmp_path):
    # A directory whose name ends in a code suffix (e.g. vitest's
    # failure-screenshots/<name>.test.ts) must not be yielded as a code file.
    (tmp_path / "weird.ts").mkdir(parents=True)
    assert list(g._iter_files(tmp_path)) == []


# --- main guard --------------------------------------------------------------------


def test_main_guard_exit_code_zero_on_real_repo(monkeypatch):
    script = str(Path(g.__file__).resolve())
    monkeypatch.setattr(sys, "argv", [script])
    with pytest.raises(SystemExit) as excinfo:
        runpy.run_path(script, run_name="__main__")
    assert excinfo.value.code == 0


def test_main_guard_exit_code_one_on_dead_path(tmp_path, monkeypatch):
    _write(tmp_path, "openspec/specs/x.md", "`foo/bar/missing.rs`\n")
    script = str(Path(g.__file__).resolve())
    monkeypatch.setattr(sys, "argv", [script, str(tmp_path)])
    with pytest.raises(SystemExit) as excinfo:
        runpy.run_path(script, run_name="__main__")
    assert excinfo.value.code == 1


def test_main_git_unavailable_prints_note(tmp_path, monkeypatch, capsys):
    # tmp_path is not a git repo: main() prints a note instead of silently
    # treating the plan-criterion as green.
    script = str(Path(g.__file__).resolve())
    monkeypatch.setattr(sys, "argv", [script, str(tmp_path)])
    with pytest.raises(SystemExit) as excinfo:
        runpy.run_path(script, run_name="__main__")
    assert excinfo.value.code == 0
    assert "git unavailable" in capsys.readouterr().out


def test_real_repo_passes():
    assert g.check(g.ROOT) == []
