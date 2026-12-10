"""Gate tests for check_doc_budget.py: governance text only decreases.

The gate compares each managed target's working-tree line count against its
HEAD line count (git show / git ls-tree, never a history scan) and fails when
the working tree is larger. Managed: governance spec, the lessons-learned
ledger (sum of its shards), AGENTS.md, openspec/config.yaml, CONTRIBUTING.md.
Plan/ and capability specs are NOT managed. Tests build a real local git repo
in tmp_path so the git reads run offline."""

import runpy
import subprocess
from pathlib import Path

import check_doc_budget as g
import pytest


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
        cwd=root,
        check=True,
        capture_output=True,
    )


def _write(root: Path, rel: str, lines: int) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x\n" * lines, encoding="utf-8")


def _repo(tmp_path: Path) -> Path:
    """A committed repo holding every managed target plus unmanaged decoys."""
    _git(tmp_path, "init", "-q")
    for rel in g.MANAGED_FILES:
        _write(tmp_path, rel, 10)
    _write(tmp_path, "openspec/specs/lessons-learned/ci.md", 8)
    _write(tmp_path, "openspec/specs/lessons-learned/INDEX.md", 2)
    _write(tmp_path, "Plan/future.md", 3)
    _write(tmp_path, "openspec/specs/dependency-upgrade/spec.md", 3)
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "seed")
    return tmp_path


def test_unchanged_is_green(tmp_path: Path) -> None:
    assert g.check(_repo(tmp_path)) == []


def test_growing_managed_file_is_red(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "AGENTS.md", 11)
    errors = g.check(root)
    assert any("AGENTS.md" in e for e in errors)


def test_shrinking_is_green(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "CONTRIBUTING.md", 5)
    assert g.check(root) == []


def test_ledger_growth_is_red(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "openspec/specs/lessons-learned/ci.md", 12)
    errors = g.check(root)
    assert any(g.LEDGER_LABEL in e for e in errors)


def test_plan_and_capability_spec_not_managed(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _write(root, "Plan/future.md", 100)
    _write(root, "openspec/specs/dependency-upgrade/spec.md", 100)
    assert g.check(root) == []


def test_missing_worktree_managed_file_still_computes(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "openspec" / "config.yaml").unlink()
    assert g.check(root) == []


def test_empty_repo_is_red(tmp_path: Path) -> None:
    """No commit yet: every HEAD read fails (git show / ls-tree), so the head
    baseline is 0 and any managed content is red. Exercises both git excepts."""
    _git(tmp_path, "init", "-q")
    for rel in g.MANAGED_FILES:
        _write(tmp_path, rel, 4)
    _write(tmp_path, "openspec/specs/lessons-learned/ci.md", 4)
    assert g.check(tmp_path)


def test_main_prints_ok_on_green(tmp_path, capsys) -> None:
    assert g.main(_repo(tmp_path)) == 0
    assert "check_doc_budget: OK" in capsys.readouterr().out


def test_main_returns_one_on_red(tmp_path, capsys) -> None:
    root = _repo(tmp_path)
    _write(root, "AGENTS.md", 20)
    assert g.main(root) == 1
    assert "AGENTS.md" in capsys.readouterr().out


def test_exit_code_through_main() -> None:
    # The process exit code is what CI consumes; pin it through runpy so the
    # `sys.exit(main())` line is covered and a regression that drops the exit
    # code is caught. Runs against the real repo, which is green.
    try:
        runpy.run_path(g.__file__, run_name="__main__")
    except SystemExit as exit_code:
        assert exit_code.code == 0
    else:
        pytest.fail("check_doc_budget.py did not sys.exit")
