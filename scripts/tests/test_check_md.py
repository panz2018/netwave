"""Gate tests for check_md.py: the README file-listing ban (a bullet line
outside code fences that enumerates repo files by path, or a `## Layout`-style
structure heading) is red in live docs; Plan/ and the archive are exempt;
command blocks and inline commands are exempt."""

import sys

import check_md as g


def _run(capsys, root):
    old = sys.argv
    sys.argv = ["check_md.py", str(root)]
    try:
        code = g.main()
    finally:
        sys.argv = old
    return code, capsys.readouterr().out


def _write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_bullet_file_path_red(tmp_path, capsys):
    _write(tmp_path, "README.md", "# x\n\n- `src/lib.rs` — the API\n")
    code, out = _run(capsys, tmp_path)
    assert code == 1
    assert "FILE LISTING" in out


def test_layout_heading_red(tmp_path, capsys):
    _write(tmp_path, "core/README.md", "# core\n\n## Layout\n\nstuff\n")
    code, out = _run(capsys, tmp_path)
    assert code == 1
    assert "FILE LISTING" in out


def test_command_block_exempt(tmp_path, capsys):
    _write(
        tmp_path,
        "README.md",
        "# x\n\n```bash\ncargo run -p netwave --example dump oracle/tmp\n```\n",
    )
    code, _ = _run(capsys, tmp_path)
    assert code == 0


def test_inline_command_exempt(tmp_path, capsys):
    _write(tmp_path, "README.md", "# x\n\nRun `cargo test` here.\n")
    code, _ = _run(capsys, tmp_path)
    assert code == 0


def test_plan_exempt(tmp_path, capsys):
    _write(tmp_path, "Plan/task.md", "# t\n\n- edit `scripts/check_md.py` now\n")
    code, _ = _run(capsys, tmp_path)
    assert code == 0


def test_archive_exempt(tmp_path, capsys):
    _write(
        tmp_path,
        "openspec/changes/archive/x/tasks.md",
        "# t\n\n- `scripts/foo.py` — done\n",
    )
    code, _ = _run(capsys, tmp_path)
    assert code == 0


def test_prose_path_not_in_list_exempt(tmp_path, capsys):
    # A path in running prose (not a list item) is not an enumeration.
    _write(tmp_path, "README.md", "# x\n\nSee `scripts/run/test_rs.sh` for the gate.\n")
    code, _ = _run(capsys, tmp_path)
    assert code == 0


def test_prose_bullet_mid_sentence_path_exempt(tmp_path, capsys):
    # A rule/ledger-style bullet that mentions a path mid-sentence is not a
    # file enumeration: only a bullet whose first item is a backticked path
    # counts.
    _write(
        tmp_path,
        "openspec/specs/foo/spec.md",
        "# f\n\n- recurrence check: `python3 scripts/check_py.py` must stay green\n",
    )
    code, _ = _run(capsys, tmp_path)
    assert code == 0


def test_archive_broken_link_exempt(tmp_path, capsys):
    # Archive is frozen history: links to live files deleted later must not
    # turn the gate red.
    _write(
        tmp_path,
        "openspec/changes/archive/x/proposal.md",
        "# p\n\nsee [old spec](../../../specs/gone/spec.md)\n",
    )
    code, _ = _run(capsys, tmp_path)
    assert code == 0


def test_config_yaml_bad_anchor_red(tmp_path, capsys):
    # The governance config file's link targets and heading anchors resolve
    # like a live document; a bad anchor there is red.
    _write(tmp_path, "openspec/specs/governance/spec.md", "# G\n\n## Requirement: 例子规则\n")
    _write(
        tmp_path,
        "openspec/config.yaml",
        "  see [spec](specs/governance/spec.md#requirement-不存在).\n",
    )
    code, out = _run(capsys, tmp_path)
    assert code == 1
    assert "BAD ANCHOR" in out


def test_config_yaml_good_anchor_green(tmp_path, capsys):
    _write(tmp_path, "openspec/specs/governance/spec.md", "# G\n\n## Requirement: 例子规则\n")
    _write(
        tmp_path,
        "openspec/config.yaml",
        "  see [spec](specs/governance/spec.md#requirement-例子规则).\n",
    )
    code, _ = _run(capsys, tmp_path)
    assert code == 0


def test_config_yaml_markdown_rules_not_applied(tmp_path, capsys):
    # A backtick-heavy YAML line must not trip the markdown-only OPEN CODE
    # SPAN / FILE LISTING rules.
    _write(tmp_path, "openspec/config.yaml", "  run `pnpm check:md` and `pnpm test`\n")
    code, _ = _run(capsys, tmp_path)
    assert code == 0
