"""Gate tests for check_ll_refs.py: every LL-NNN a domain file cites must have
an INDEX row; INDEX rows and ledger shard entries reconcile both ways; the
INDEX scope column must name the shard holding the entry; and a 「X」 that
verbatim equals another file's spec Requirement/Scenario title must be written
as an anchored link. Ledger and Plan/ are in the reference domain;
openspec/changes/** and scripts/tests/** are excluded."""

import runpy
from pathlib import Path

import check_ll_refs as g
import pytest

SPEC = """# Spec

## Requirements

### Requirement: 元规则 示例规则

正文。

#### Scenario: 例子场景

- **WHEN** x
- **THEN** y
"""


def _write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _fixture_root(tmp_path: Path) -> Path:
    _write(
        tmp_path,
        "openspec/specs/lessons-learned/INDEX.md",
        "# Lessons-learned index\n\n"
        "| LL     | scope | 规则 |\n"
        "| ------ | ----- | ---- |\n"
        "| LL-001 | ci    | 例子规则 |\n",
    )
    _write(
        tmp_path,
        "openspec/specs/lessons-learned/ci.md",
        "# ci ledger\n\n### LL-001 例子规则\n\n正文，同族 LL-001。\n",
    )
    _write(tmp_path, "openspec/specs/project-governance/spec.md", SPEC)
    _write(tmp_path, "AGENTS.md", "见 LL-001。\n")
    return tmp_path


# --- LL reconciliation edges ----------------------------------------------------------


def test_clean_fixture_is_green(tmp_path):
    assert g.check(_fixture_root(tmp_path)) == []


def test_index_fake_row_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    idx = root / "openspec/specs/lessons-learned/INDEX.md"
    idx.write_text(
        idx.read_text(encoding="utf-8") + "| LL-999 | ci    | 假行 |\n",
        encoding="utf-8",
    )
    errors = g.check(root)
    assert len(errors) == 1 and "LL-999" in errors[0]


def test_dangling_reference_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "See LL-123 for the rule.\n")
    errors = g.check(root)
    assert len(errors) == 1 and "LL-123" in errors[0]


def test_shard_entry_without_index_row_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    shard = root / "openspec/specs/lessons-learned/ci.md"
    shard.write_text(
        shard.read_text(encoding="utf-8") + "\n### LL-002 孤儿条目\n\n正文。\n",
        encoding="utf-8",
    )
    errors = g.check(root)
    assert len(errors) == 1 and "LL-002" in errors[0]


def test_index_scope_column_mismatch_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    idx = root / "openspec/specs/lessons-learned/INDEX.md"
    idx.write_text(
        idx.read_text(encoding="utf-8").replace("| LL-001 | ci ", "| LL-001 | docs "),
        encoding="utf-8",
    )
    errors = g.check(root)
    assert len(errors) == 1 and "scope" in errors[0]


def test_ledger_cross_reference_dangling_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    shard = root / "openspec/specs/lessons-learned/ci.md"
    shard.write_text(
        shard.read_text(encoding="utf-8").replace("同族 LL-001", "同族 LL-777"),
        encoding="utf-8",
    )
    errors = g.check(root)
    assert len(errors) == 1 and "LL-777" in errors[0]


def test_script_docstring_reference_is_checked(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "scripts/tool.py", '"""Rule per LL-555."""\n')
    errors = g.check(root)
    assert len(errors) == 1 and "LL-555" in errors[0]


def test_plan_is_in_domain(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "Plan/todo.md", "参考 LL-666。\n")
    errors = g.check(root)
    assert len(errors) == 1 and "LL-666" in errors[0]


def test_changes_dir_is_excluded(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "openspec/changes/x/proposal.md", "见 LL-888。\n")
    _write(root, "openspec/changes/archive/2026/x/proposal.md", "见了 LL-889。\n")
    assert g.check(root) == []


def test_scripts_tests_are_excluded(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "scripts/tests/test_fixture.py", "# decoy LL-444\n")
    assert g.check(root) == []


# --- quoted-name anchor rule -----------------------------------------------------------


def test_quoted_title_without_link_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "AGENTS.md", "governance spec「元规则 示例规则」规定。\n")
    errors = g.check(root)
    assert len(errors) == 1 and "元规则 示例规则" in errors[0]


def test_quoted_title_with_anchor_link_is_green(tmp_path):
    root = _fixture_root(tmp_path)
    _write(
        root,
        "AGENTS.md",
        "[governance spec「元规则 示例规则」]"
        "(openspec/specs/project-governance/spec.md#requirement-元规则-示例规则)。\n",
    )
    assert g.check(root) == []


def test_same_file_quote_is_exempt(tmp_path):
    root = _fixture_root(tmp_path)
    spec = root / "openspec/specs/project-governance/spec.md"
    spec.write_text(
        SPEC + "\n本文件「元规则 示例规则」自引合法。\n",
        encoding="utf-8",
    )
    assert g.check(root) == []


def test_prose_quote_not_a_title_is_green(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "AGENTS.md", "未实证标「未验证」。\n")
    assert g.check(root) == []


def test_scenario_title_quote_without_link_is_red(tmp_path):
    root = _fixture_root(tmp_path)
    _write(root, "AGENTS.md", "按「例子场景」执行。\n")
    errors = g.check(root)
    assert len(errors) == 1 and "例子场景" in errors[0]


# --- real repo --------------------------------------------------------------------------


def test_real_repo_is_green():
    assert g.check(g.ROOT) == []


def test_main_reports_and_exits(tmp_path, capsys):
    root = _fixture_root(tmp_path)
    _write(root, "CONTRIBUTING.md", "See LL-123.\n")
    assert g.main(root=root) == 1
    assert "LL-123" in capsys.readouterr().out


def test_main_zero_on_clean(tmp_path):
    assert g.main(root=_fixture_root(tmp_path)) == 0


def test_exit_code_through_main():
    # The process exit code is what CI consumes; pin it through runpy so the
    # `sys.exit(main())` line is covered and a regression that drops the exit
    # code is caught.
    try:
        runpy.run_path(g.__file__, run_name="__main__")
    except SystemExit as exit_code:
        assert exit_code.code == 0
    else:
        pytest.fail("check_ll_refs.py did not sys.exit")
