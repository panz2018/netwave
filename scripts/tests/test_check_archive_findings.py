"""Gate tests for check_archive_findings.py: a commit that moves a change directory
into openspec/changes/archive/ must carry that change's on-disk archive-state
体检 findings — latest round approved, one heading-and-conclusion line per health-check
dimension (①-⑤) — or the commit is rejected with the exact remedy.

Fixtures build an archived change directory under tmp_path and swap out the
staged-diff reader, so the gate is graded without touching git or the repo tree."""

from pathlib import Path

import check_archive_findings
import check_tasks
import pytest

# One staged rename line: a change directory moved into archive/ (tab-separated
# `R<score>\t<source>\t<dest>` as produced by `git diff --cached --name-status -M`).
_MOVE = "R100\topenspec/changes/old-change/tasks.md\topenspec/changes/archive/old-change/tasks.md"


def _archived_change(tmp_path: Path, name: str = "old-change", tasks: str | None = None) -> Path:
    change = tmp_path / name
    change.mkdir()
    text = "- [x] 3.1 归档体检 验证: `true`\n" if tasks is None else tasks
    (change / "tasks.md").write_text(text, encoding="utf-8")
    return change


def _findings(
    change: Path,
    number: str,
    *,
    verdict: str = "approved",
    dims: int = 5,
    round_no: int = 1,
) -> None:
    """A findings file with `dims` dimension heading-and-conclusion lines."""
    findings = change / ".findings"
    findings.mkdir(exist_ok=True)
    header = f"verdict: {verdict}\nstate: archive\ncommand: true\nexit_code: 0\nseverity: none\n"
    body = "\n".join(f"## {d}：已查，无" for d in check_tasks.DIMENSIONS[:dims])
    (findings / f"task-{number}-r{round_no}.md").write_text(f"{header}\n{body}\n", encoding="utf-8")


def _wire(tmp_path: Path, monkeypatch, diff_lines: list[str]) -> None:
    """Point the gate at a tmp archive dir and a fixed staged diff."""
    monkeypatch.setattr(check_archive_findings, "ARCHIVE_DIR", tmp_path)
    monkeypatch.setattr(check_archive_findings, "staged_archive_moves", lambda: diff_lines)


# --- main: the three commit shapes ----------------------------------------------


def test_no_archive_moves_passes_through(tmp_path: Path, monkeypatch, capsys) -> None:
    # Ordinary commit: no staged move into archive/ -> zero extra work, exit 0.
    _wire(tmp_path, monkeypatch, [])
    assert check_archive_findings.main() == 0
    assert "no staged archive moves" in capsys.readouterr().out


def test_archive_move_without_findings_is_rejected(tmp_path: Path, monkeypatch, capsys) -> None:
    _archived_change(tmp_path)
    _wire(tmp_path, monkeypatch, [_MOVE])
    assert check_archive_findings.main() == 1
    err = capsys.readouterr().err
    assert "::error::" in err
    assert "old-change" in err and "3.1" in err  # names the change and the task
    # Remedy: which health check to run and where the report lands.
    assert "archive-state health check" in err
    assert ".findings" in err and "task-3.1-r<N>.md" in err


def test_archive_state_findings_pass(tmp_path: Path, monkeypatch, capsys) -> None:
    # Five dimension headings, verdict approved -> the archive commit goes through.
    change = _archived_change(tmp_path)
    _findings(change, "3.1")
    _wire(tmp_path, monkeypatch, [_MOVE])
    assert check_archive_findings.main() == 0
    assert "check_archive_findings OK" in capsys.readouterr().out


# --- findings grading -------------------------------------------------------------


def test_apply_state_findings_do_not_satisfy_archive(tmp_path: Path, monkeypatch, capsys) -> None:
    # Apply-state findings (①-④ only) must NOT satisfy an archive commit: the
    # fifth dimension needs the whole-repo view taken at archive time.
    change = _archived_change(tmp_path)
    _findings(change, "3.1", dims=4)
    _wire(tmp_path, monkeypatch, [_MOVE])
    assert check_archive_findings.main() == 1
    assert check_tasks.DIMENSIONS[4] in capsys.readouterr().err


def test_latest_round_not_approved_is_rejected(tmp_path: Path, monkeypatch, capsys) -> None:
    # Only the latest round counts: a rejected r2 overrides an approved r1.
    change = _archived_change(tmp_path)
    _findings(change, "3.1", round_no=1)
    _findings(change, "3.1", verdict="rejected", round_no=2)
    _wire(tmp_path, monkeypatch, [_MOVE])
    assert check_archive_findings.main() == 1
    assert "rejected" in capsys.readouterr().err


def test_change_without_exam_task_is_rejected(tmp_path: Path, monkeypatch, capsys) -> None:
    # An archived change whose tasks.md carries no 体检 task skipped the
    # archive-state health check outright — same rejection, same remedy.
    _archived_change(tmp_path, tasks="- [x] 3.1 普通任务 验证: `true`\n")
    _wire(tmp_path, monkeypatch, [_MOVE])
    assert check_archive_findings.main() == 1
    assert "体检" in capsys.readouterr().err


def test_change_without_tasks_md_is_rejected(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "bare-change").mkdir()
    # A move split across commits shows up as an add under archive/ — graded too.
    _wire(tmp_path, monkeypatch, ["A\topenspec/changes/archive/bare-change/proposal.md"])
    assert check_archive_findings.main() == 1


# --- staged-diff detection ----------------------------------------------------------


def test_archived_changes_collects_moves_into_archive() -> None:
    lines = [
        _MOVE,  # rename into archive/ -> old-change
        "A\topenspec/changes/archive/split/add.md",  # split move -> split
        "M\topenspec/changes/live/tasks.md",  # modification, not a move
        "R100\ta/b.md\tc/d.md",  # rename outside archive/
        "R100\tx/y.md\topenspec/changes/archive/",  # no change name after prefix
        "D\topenspec/changes/gone/tasks.md",  # deletion, not a move in
    ]
    assert check_archive_findings.archived_changes(lines) == ["old-change", "split"]


class _Completed:
    def __init__(self, stdout: str) -> None:
        self.stdout = stdout


def test_staged_archive_moves_reads_git(monkeypatch) -> None:
    monkeypatch.setattr(
        check_archive_findings.subprocess, "run", lambda *_a, **_k: _Completed(_MOVE + "\n")
    )
    assert check_archive_findings.staged_archive_moves() == [_MOVE]


def test_staged_archive_moves_git_failure_is_empty(monkeypatch) -> None:
    def _fail(*_a, **_k):
        raise OSError("no git")

    monkeypatch.setattr(check_archive_findings.subprocess, "run", _fail)
    assert check_archive_findings.staged_archive_moves() == []


def test_dimension_headings_reuse_check_tasks() -> None:
    # Single source of truth: the archive gate grades with the very same tuple
    # check_tasks holds, so the two gates can never drift apart.
    assert check_archive_findings.DIMENSIONS is check_tasks.DIMENSIONS


# --- module guard ---------------------------------------------------------------------


def test_main_guard_exits(tmp_path: Path, monkeypatch) -> None:
    import runpy

    # runpy re-imports the module fresh, so monkeypatching module constants does
    # not apply; patch subprocess.run (shared via sys.modules) so main() sees an
    # empty staged diff and exits without touching the real repo.
    monkeypatch.setattr(check_archive_findings.subprocess, "run", lambda *_a, **_k: _Completed(""))
    with pytest.raises(SystemExit):
        runpy.run_path(check_archive_findings.__file__, run_name="__main__")
