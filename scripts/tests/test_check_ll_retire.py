"""Gate tests for check_ll_retire.py: a ledger entry whose rule a gate already
enforces must be retired, or carry a keep-judgment line.

Each entry's 复发检测 field is scanned for backtick tokens that cite an
existing enforcer — a `pnpm <script>` present in package.json, a `scripts/*.py`
on disk, or a test file path on disk. When an entry cites one and has no
`保留判定：<non-empty reason>` line, the gate is red for that entry. Tests use
tmp_path fixtures (pure file parsing, no git)."""

import json
from pathlib import Path

import check_ll_retire as g
import pytest

LEDGER = "openspec/specs/lessons-learned"


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _fixture(root: Path, shard_body: str) -> Path:
    _write(root, "package.json", json.dumps({"scripts": {"check:md": "x", "test": "y"}}))
    _write(root, "scripts/check_py.py", "")
    _write(root, "scripts/tests/test_offline_guard.py", "")
    _write(root, f"{LEDGER}/ci.md", "# LL ledger — scope: ci\n\n## Entries\n\n" + shard_body)
    return root


def test_cites_existing_script_without_keep_is_red(tmp_path: Path) -> None:
    root = _fixture(
        tmp_path,
        "### LL-001 标题\n\n- 复发检测：`pnpm check:md` 即红\n",
    )
    errors = g.check(root)
    assert any("LL-001" in e for e in errors)


def test_cites_existing_with_keep_judgment_is_green(tmp_path: Path) -> None:
    root = _fixture(
        tmp_path,
        "### LL-001 标题\n\n- 复发检测：`pnpm check:md` 即红\n- 保留判定：闸门只拦一半，规则更宽\n",
    )
    assert g.check(root) == []


def test_cites_missing_script_is_green(tmp_path: Path) -> None:
    root = _fixture(
        tmp_path,
        "### LL-001 标题\n\n- 复发检测：`pnpm does:not:exist` 即红\n",
    )
    assert g.check(root) == []


def test_cites_test_path_on_disk_is_red(tmp_path: Path) -> None:
    root = _fixture(
        tmp_path,
        "### LL-002 标题\n\n- 复发检测：`scripts/tests/test_offline_guard.py` 钉死\n",
    )
    assert any("LL-002" in e for e in g.check(root))


def test_cites_scripts_py_on_disk_is_red(tmp_path: Path) -> None:
    root = _fixture(
        tmp_path,
        "### LL-003 标题\n\n- 复发检测：`scripts/check_py.py` 拦\n",
    )
    assert any("LL-003" in e for e in g.check(root))


def test_empty_keep_judgment_is_red(tmp_path: Path) -> None:
    root = _fixture(
        tmp_path,
        "### LL-004 标题\n\n- 复发检测：`pnpm test` 即红\n- 保留判定：\n",
    )
    assert any("LL-004" in e for e in g.check(root))


def test_no_recurrence_field_is_green(tmp_path: Path) -> None:
    root = _fixture(
        tmp_path,
        "### LL-005 标题\n\n- 规则：`pnpm test` 相关但没有复发检测字段\n",
    )
    assert g.check(root) == []


def test_recurrence_citing_plain_prose_is_green(tmp_path: Path) -> None:
    root = _fixture(
        tmp_path,
        "### LL-006 标题\n\n- 复发检测：review Standards 轴核对 `if:` 跳过即打回\n",
    )
    assert g.check(root) == []


def test_missing_package_json_is_green(tmp_path: Path) -> None:
    root = tmp_path
    _write(root, f"{LEDGER}/ci.md", "### LL-001 标题\n\n- 复发检测：`pnpm check:md` 即红\n")
    assert g.check(root) == []


def test_main_ok_on_green(tmp_path: Path, capsys) -> None:
    root = _fixture(
        tmp_path,
        "### LL-001 标题\n\n- 复发检测：`pnpm does:not:exist` 即红\n",
    )
    assert g.main(root) == 0
    assert "check_ll_retire: OK" in capsys.readouterr().out


def test_main_one_on_red(tmp_path: Path, capsys) -> None:
    root = _fixture(
        tmp_path,
        "### LL-001 标题\n\n- 复发检测：`pnpm check:md` 即红\n",
    )
    assert g.main(root) == 1
    assert "LL-001" in capsys.readouterr().out


def test_exit_code_through_main() -> None:
    # The process exit code is what CI consumes; pin it through runpy so the
    # `sys.exit(main())` line is covered. Runs against the real repo, green.
    import runpy

    try:
        runpy.run_path(g.__file__, run_name="__main__")
    except SystemExit as exit_code:
        assert exit_code.code == 0
    else:
        pytest.fail("check_ll_retire.py did not sys.exit")
