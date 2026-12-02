"""Gate tests for check_tasks.py: every checked task in an in-flight change must
carry fresh, machine-reproducible completion evidence — its `验证:` command re-run
to a zero exit code and an approved findings file — so a task cannot be checked off
without actually being done (the empty-checkbox / 空勾 problem).

Fixtures build a minimal change directory under tmp_path and inject a fake command
runner, so the gate is graded on real exit codes without touching the network or
the repo tree."""

from pathlib import Path

import check_tasks
import pytest


def _change(tmp_path: Path, tasks_text: str) -> Path:
    change = tmp_path / "some-change"
    change.mkdir()
    (change / "tasks.md").write_text(tasks_text, encoding="utf-8")
    return change


def _findings(change: Path, number: str, round_no: int, verdict: str) -> None:
    findings = change / ".findings"
    findings.mkdir(exist_ok=True)
    (findings / f"task-{number}-r{round_no}.md").write_text(
        f"verdict: {verdict}\ncommand: true\nexit_code: 0\nseverity: none\n", encoding="utf-8"
    )


# --- parse_tasks ---------------------------------------------------------------


def test_parse_tasks_reads_number_checked_and_command() -> None:
    text = "# Tasks\n\n- [x] 1.1 do it 验证: `true`\n- [ ] 1.2 later 验证: `false`\n"
    tasks = check_tasks.parse_tasks(text)
    assert tasks == [
        {"number": "1.1", "checked": True, "verify": "true"},
        {"number": "1.2", "checked": False, "verify": "false"},
    ]


def test_parse_tasks_verify_none_is_no_command() -> None:
    tasks = check_tasks.parse_tasks("- [x] 2.1 judge 验证: none\n")
    assert tasks == [{"number": "2.1", "checked": True, "verify": None}]


def test_parse_tasks_reads_command_not_description_mention() -> None:
    # A task whose description mentions `验证:` literally must still yield the
    # real command at end-of-line, not the description's backticked mention.
    line = "- [x] 1.2 加测试：`验证:` 命令非零即红 验证: `pytest -k x`\n"
    assert check_tasks.parse_tasks(line)[0]["verify"] == "pytest -k x"


def test_parse_tasks_skips_non_task_lines() -> None:
    assert check_tasks.parse_tasks("# Tasks\n\nprose line\n") == []


def test_parse_tasks_no_verify_field_is_none() -> None:
    assert check_tasks.parse_tasks("- [x] 1.1 no field here\n") == [
        {"number": "1.1", "checked": True, "verify": None}
    ]


def test_parse_verdict_unreadable_is_none(tmp_path: Path) -> None:
    d = tmp_path / "findings-1.1-r1.md"  # a directory where a file is expected
    d.mkdir()
    assert check_tasks.parse_verdict(d) is None


def test_latest_verdict_ignores_non_numeric_round(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    findings = change / ".findings"
    findings.mkdir()
    (findings / "task-1.1-rX.md").write_text("verdict: approved\n", encoding="utf-8")
    assert check_tasks.latest_verdict(change, "1.1") is None  # glob matches, regex does not


def test_run_command_oserror_is_127(monkeypatch) -> None:
    def _boom(*_a, **_k):
        raise OSError("no shell")

    monkeypatch.setattr(check_tasks.subprocess, "run", _boom)
    assert check_tasks.run_command("true") == 127


def test_check_change_no_tasks_file_is_empty(tmp_path: Path) -> None:
    change = tmp_path / "empty-change"
    change.mkdir()
    assert check_tasks.check_change(change, run=lambda _c: 0) == []


# --- findings ------------------------------------------------------------------


def test_latest_verdict_none_when_no_findings(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    assert check_tasks.latest_verdict(change, "1.1") is None


def test_latest_verdict_picks_highest_round(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    _findings(change, "1.1", 2, "rejected")
    _findings(change, "1.1", 10, "approved")  # numeric sort: r10 > r2
    assert check_tasks.latest_verdict(change, "1.1") == "approved"


def test_parse_verdict_missing_field_is_none(tmp_path: Path) -> None:
    f = tmp_path / "findings-1.1-r1.md"
    f.write_text("command: true\n", encoding="utf-8")
    assert check_tasks.parse_verdict(f) is None


# --- check_change: findings / exit code ----------------------------------------


def test_missing_findings(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    errs = check_tasks.check_change(change, run=lambda _cmd: 0)
    assert any("1.1" in e and "findings" in e for e in errs)


def test_nonzero_exit(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `false`\n")
    _findings(change, "1.1", 1, "approved")
    errs = check_tasks.check_change(change, run=lambda _cmd: 3)
    assert any("1.1" in e and "exit 3" in e for e in errs)


def test_verdict_rejected(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    _findings(change, "1.1", 1, "rejected")
    errs = check_tasks.check_change(change, run=lambda _cmd: 0)
    assert any("1.1" in e and "rejected" in e for e in errs)


def test_verify_none(tmp_path: Path) -> None:
    # `验证: none` skips the command rerun but still requires findings.
    calls = []
    change = _change(tmp_path, "- [x] 1.1 x 验证: none\n")
    errs_missing = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert calls == []  # no command run for none
    assert any("findings" in e for e in errs_missing)
    _findings(change, "1.1", 1, "approved")
    assert check_tasks.check_change(change, run=lambda c: calls.append(c) or 0) == []


def test_dedup(tmp_path: Path) -> None:
    calls = []
    change = _change(
        tmp_path,
        "- [x] 1.1 a 验证: `same`\n- [x] 1.2 b 验证: `same`\n",
    )
    _findings(change, "1.1", 1, "approved")
    _findings(change, "1.2", 1, "approved")
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert errs == []
    assert calls == ["same"]  # identical command runs once across both checks


def test_unchecked_task_not_graded(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [ ] 1.1 x 验证: `false`\n")
    assert check_tasks.check_change(change, run=lambda _c: 9) == []


# --- reviewer overwrite --------------------------------------------------------


def test_reviewer_overwrite(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    _findings(change, "1.1", 1, "approved")
    (change / "notes.md").write_text("stray", encoding="utf-8")  # not a findings file
    errs = check_tasks.check_change(change, run=lambda _c: 0)
    assert any("notes.md" in e for e in errs)


def test_known_artifacts_and_findings_allowed(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    _findings(change, "1.1", 1, "approved")
    (change / "proposal.md").write_text("p", encoding="utf-8")
    (change / ".openspec.yaml").write_text("y", encoding="utf-8")
    (change / "specs").mkdir()  # subdir is not a stray top-level file
    assert check_tasks.check_change(change, run=lambda _c: 0) == []


def test_misplaced_findings_at_top_level_is_stray(tmp_path: Path) -> None:
    # A task-*.md report left at the change root (not under .findings/) is stray.
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    _findings(change, "1.1", 1, "approved")
    (change / "task-1.1-r1.md").write_text("verdict: approved\n", encoding="utf-8")
    errs = check_tasks.check_change(change, run=lambda _c: 0)
    assert any("task-1.1-r1.md" in e for e in errs)


def test_non_report_file_in_findings_dir_is_stray(tmp_path: Path) -> None:
    # A non-task-*.md file inside .findings/ is a reviewer writing outside reports.
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    _findings(change, "1.1", 1, "approved")
    (change / ".findings" / "notes.md").write_text("x", encoding="utf-8")
    errs = check_tasks.check_change(change, run=lambda _c: 0)
    assert any(".findings/notes.md" in e for e in errs)


# --- superpowers skill skip ----------------------------------------------------


def test_skip_when_absent(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_tasks, "SUPERPOWERS", tmp_path / "absent")
    assert check_tasks.check_skills() == []  # absent -> skip, no error


def test_skills_present_missing_skill(tmp_path: Path, monkeypatch) -> None:
    sp = tmp_path / "superpowers"
    (sp / "skills" / "verification-before-completion").mkdir(parents=True)
    monkeypatch.setattr(check_tasks, "SUPERPOWERS", sp)
    errs = check_tasks.check_skills()
    assert any("subagent-driven-development" in e for e in errs)


def test_skills_present_all_ok(tmp_path: Path, monkeypatch) -> None:
    sp = tmp_path / "superpowers"
    for s in check_tasks.SKILLS:
        (sp / "skills" / s).mkdir(parents=True)
    monkeypatch.setattr(check_tasks, "SUPERPOWERS", sp)
    assert check_tasks.check_skills() == []


# --- main ----------------------------------------------------------------------


def _wire_main(tmp_path: Path, monkeypatch) -> Path:
    changes = tmp_path / "changes"
    monkeypatch.setattr(check_tasks, "ROOT", tmp_path)
    monkeypatch.setattr(check_tasks, "CHANGES_DIR", changes)
    monkeypatch.setattr(check_tasks, "ARCHIVE_DIR", changes / "archive")
    monkeypatch.setattr(check_tasks, "SUPERPOWERS", tmp_path / "absent")
    return changes


def test_main_no_changes_dir_is_ok(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(check_tasks, "CHANGES_DIR", tmp_path / "absent")
    assert check_tasks.main() == 0
    assert "no changes directory" in capsys.readouterr().out


def test_main_all_evidence_ok(tmp_path: Path, monkeypatch, capsys) -> None:
    changes = _wire_main(tmp_path, monkeypatch)
    change = changes / "c1"
    change.mkdir(parents=True)
    (change / "tasks.md").write_text("- [x] 1.1 x 验证: `true`\n", encoding="utf-8")
    _findings(change, "1.1", 1, "approved")
    monkeypatch.setattr(check_tasks, "run_command", lambda _c: 0)
    assert check_tasks.main() == 0
    assert "check_tasks OK" in capsys.readouterr().out


def test_main_reports_error(tmp_path: Path, monkeypatch, capsys) -> None:
    changes = _wire_main(tmp_path, monkeypatch)
    change = changes / "c1"
    change.mkdir(parents=True)
    (change / "tasks.md").write_text("- [x] 1.1 x 验证: `true`\n", encoding="utf-8")
    monkeypatch.setattr(check_tasks, "run_command", lambda _c: 0)
    assert check_tasks.main() == 1  # missing findings
    assert "::error::" in capsys.readouterr().err


def test_main_skips_archive(tmp_path: Path, monkeypatch) -> None:
    changes = _wire_main(tmp_path, monkeypatch)
    archived = changes / "archive" / "old"
    archived.mkdir(parents=True)
    (archived / "tasks.md").write_text("- [x] 1.1 x 验证: `false`\n", encoding="utf-8")
    monkeypatch.setattr(check_tasks, "run_command", lambda _c: 1)
    assert check_tasks.main() == 0  # archive excluded


def test_main_guard_exits(tmp_path: Path, monkeypatch) -> None:
    import runpy

    # runpy re-imports the module fresh, so monkeypatching module constants does
    # not apply; patch subprocess.run (shared via sys.modules) so main() never
    # executes a real task command — one of which would recursively launch pytest.
    monkeypatch.setattr(check_tasks.subprocess, "run", lambda *_a, **_k: _Completed(0))
    with pytest.raises(SystemExit):
        runpy.run_path(check_tasks.__file__, run_name="__main__")


class _Completed:
    def __init__(self, returncode: int) -> None:
        self.returncode = returncode
