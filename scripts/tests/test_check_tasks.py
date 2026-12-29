"""Gate tests for check_tasks.py: every checked task in an in-flight change must
carry fresh, machine-reproducible completion evidence — its `验证:` command re-run
to a zero exit code — so a task cannot be checked off without actually being done
(the empty-checkbox / 空勾 problem). The judge is a deterministic command's exit
code, not a sub-agent report.

Fixtures build a minimal change directory under tmp_path and inject a fake command
runner, so the gate is graded on real exit codes without touching the network or
the repo tree."""

import json
import sys
from pathlib import Path

import check_tasks
import pytest


def _change(tmp_path: Path, tasks_text: str) -> Path:
    change = tmp_path / "some-change"
    change.mkdir()
    (change / "tasks.md").write_text(tasks_text, encoding="utf-8")
    return change


# --- parse_tasks ---------------------------------------------------------------


def test_parse_tasks_reads_number_checked_and_command() -> None:
    text = "# Tasks\n\n- [x] 1.1 do it 验证: `true`\n- [ ] 1.2 later 验证: `false`\n"
    tasks = check_tasks.parse_tasks(text)
    assert tasks == [
        {"number": "1.1", "checked": True, "verify": "true", "desc": "do it"},
        {"number": "1.2", "checked": False, "verify": "false", "desc": "later"},
    ]


def test_parse_tasks_verify_none_is_no_command() -> None:
    tasks = check_tasks.parse_tasks("- [x] 2.1 judge 验证: none\n")
    assert tasks == [{"number": "2.1", "checked": True, "verify": None, "desc": "judge"}]


def test_parse_tasks_reads_command_not_description_mention() -> None:
    # A task whose description mentions `验证:` literally must still yield the
    # real command at end-of-line, not the description's backticked mention.
    line = "- [x] 1.2 加测试：`验证:` 命令非零即红 验证: `pytest -k x`\n"
    assert check_tasks.parse_tasks(line)[0]["verify"] == "pytest -k x"


def test_parse_tasks_skips_non_task_lines() -> None:
    assert check_tasks.parse_tasks("# Tasks\n\nprose line\n") == []


def test_parse_tasks_no_verify_field_is_none() -> None:
    assert check_tasks.parse_tasks("- [x] 1.1 no field here\n") == [
        {"number": "1.1", "checked": True, "verify": None, "desc": "no field here"}
    ]


def test_run_command_oserror_is_127(monkeypatch) -> None:
    def _boom(*_a, **_k):
        raise OSError("no shell")

    monkeypatch.setattr(check_tasks.subprocess, "run", _boom)
    assert check_tasks.run_command("true") == 127


def _py(code: str) -> str:
    """This interpreter running `code`, in the shell-quoted form run_command takes."""
    return f'"{sys.executable}" -c "{code}"'


def _echoed_body(err: str) -> list[str]:
    """Only the echoed command-output lines (the header line repeats the command,
    so assertions on output must not read it)."""
    return [ln for ln in err.splitlines() if ln.startswith("  | ")]


def test_run_command_failure_names_command_and_exit(capsys) -> None:
    code = check_tasks.run_command(_py("raise SystemExit(3)"))
    err = capsys.readouterr().err
    assert code == 3
    assert "exit 3" in err
    assert sys.executable in err


def test_run_command_failure_echoes_stdout_and_stderr(capsys) -> None:
    cmd = _py(
        "import sys; print('to-stdout'); print('to-stderr', file=sys.stderr); raise SystemExit(4)"
    )
    assert check_tasks.run_command(cmd) == 4
    body = _echoed_body(capsys.readouterr().err)
    assert any("to-stdout" in ln for ln in body)
    assert any("to-stderr" in ln for ln in body)


def test_run_command_failure_echoes_tail_not_head(capsys) -> None:
    cmd = _py(
        "print('HEADLINE'); [print(i) for i in range(400)]; print('TAILLINE'); raise SystemExit(7)"
    )
    assert check_tasks.run_command(cmd) == 7
    body = _echoed_body(capsys.readouterr().err)
    assert any("TAILLINE" in ln for ln in body)
    assert not any(ln.endswith("HEADLINE") for ln in body)


def test_run_command_success_is_silent(capsys) -> None:
    assert check_tasks.run_command(_py("print('quiet')")) == 0
    assert capsys.readouterr().err == ""


def test_check_change_no_tasks_file_is_empty(tmp_path: Path) -> None:
    change = tmp_path / "empty-change"
    change.mkdir()
    assert check_tasks.check_change(change, run=lambda _c: 0) == []


# --- check_change: exit code ---------------------------------------------------


def test_nonzero_exit(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `false`\n")
    errs = check_tasks.check_change(change, run=lambda _cmd: 3)
    assert any("1.1" in e and "exit 3" in e for e in errs)


def test_clean_exit_is_done(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    assert check_tasks.check_change(change, run=lambda _cmd: 0) == []


def test_verify_none_checked_is_banned(tmp_path: Path) -> None:
    # A checked task with `验证: none` is banned: a judgement task must rewrite
    # its verification as a reproducible command.
    calls: list[str] = []
    change = _change(tmp_path, "- [x] 1.1 x 验证: none\n")
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert calls == []  # none has no command to run
    assert any("1.1" in e and "验证: none is banned" in e for e in errs)


def test_missing_verify_field_checked_is_banned(tmp_path: Path) -> None:
    # A missing `验证:` field is the same ban as `验证: none` once checked.
    change = _change(tmp_path, "- [x] 1.1 no verify field\n")
    errs = check_tasks.check_change(change, run=lambda _c: 0)
    assert any("1.1" in e and "验证: none is banned" in e for e in errs)


def test_unchecked_none_is_drafting_state(tmp_path: Path) -> None:
    # Drafting state: an unchecked task may still carry `验证: none`.
    change = _change(tmp_path, "- [ ] 1.1 x 验证: none\n")
    assert check_tasks.check_change(change, run=lambda _c: 0) == []


def test_dedup(tmp_path: Path) -> None:
    calls = []
    change = _change(
        tmp_path,
        "- [x] 1.1 a 验证: `same`\n- [x] 1.2 b 验证: `same`\n",
    )
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert errs == []
    assert calls == ["same"]  # identical command runs once across both checks


def test_unchecked_task_not_graded(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [ ] 1.1 x 验证: `false`\n")
    assert check_tasks.check_change(change, run=lambda _c: 9) == []


# --- maximal command set (package.json script-graph expansion) ------------------

_CHECK_GRAPH = {
    "check": "pnpm check:md && pnpm check:meta",
    "check:md": "python3 scripts/check_md.py",
    "check:meta": "python3 scripts/check_meta.py",
}


def _fake_root(tmp_path: Path, monkeypatch, scripts: dict, subdirs: dict | None = None) -> Path:
    """A tmp ROOT whose package.json files define a synthetic script graph, so
    tests exercise expansion without invoking real pnpm."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "package.json").write_text(json.dumps({"scripts": scripts}), encoding="utf-8")
    for name, sub in (subdirs or {}).items():
        d = root / name
        d.mkdir()
        (d / "package.json").write_text(json.dumps({"scripts": sub}), encoding="utf-8")
    monkeypatch.setattr(check_tasks, "ROOT", root)
    return root


def test_pnpm_parts_recognizes_supported_forms() -> None:
    assert check_tasks._pnpm_parts("pnpm check") == ("", "check")
    assert check_tasks._pnpm_parts("pnpm run check") == ("", "check")
    assert check_tasks._pnpm_parts("pnpm -C browser test") == ("browser", "test")
    assert check_tasks._pnpm_parts("pnpm --filter browser test") == ("browser", "test")
    assert check_tasks._pnpm_parts("bash scripts/run.sh") is None
    assert check_tasks._pnpm_parts("pnpm -C browser") is None
    assert check_tasks._pnpm_parts("pnpm build && echo done") is None


def test_load_scripts_missing_or_broken_is_empty(tmp_path: Path) -> None:
    assert check_tasks._load_scripts(tmp_path / "absent.json") == {}
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert check_tasks._load_scripts(broken) == {}


def test_leaf_commands_expands_graph_and_stops_at_leaves(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "package.json").write_text(json.dumps({"scripts": _CHECK_GRAPH}), encoding="utf-8")
    assert check_tasks._leaf_commands("pnpm check", root) == {
        "python3 scripts/check_md.py",
        "python3 scripts/check_meta.py",
    }
    # Expansion boundary: shell internals are never parsed, unknown scripts
    # degrade to the command itself as a single leaf.
    assert check_tasks._leaf_commands("bash foo.sh", root) == {"bash foo.sh"}
    assert check_tasks._leaf_commands("pnpm nope", root) == {"pnpm nope"}


def test_leaf_commands_cycle_terminates(tmp_path: Path) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    (root / "package.json").write_text(
        json.dumps({"scripts": {"a": "pnpm b", "b": "pnpm a"}}), encoding="utf-8"
    )
    assert check_tasks._leaf_commands("pnpm a", root) == {"pnpm a"}


def test_maximal_commands_drops_covered_and_keeps_first_of_equal() -> None:
    leaves = {
        "pnpm check": frozenset({"a", "b"}),
        "pnpm run check": frozenset({"a", "b"}),  # equal set: first occurrence wins
        "pnpm check:meta": frozenset({"b"}),  # covered by pnpm check
        "bash extra.sh": frozenset({"x"}),  # unrelated: survives
    }
    assert check_tasks._maximal_commands(leaves) == ["pnpm check", "bash extra.sh"]


def test_nested_command_runs_once(tmp_path: Path, monkeypatch) -> None:
    # `pnpm check:meta` is covered by `pnpm check`, so only the maximal command
    # runs; its chain segments execute once, never a separate check:meta run.
    _fake_root(tmp_path, monkeypatch, _CHECK_GRAPH)
    change = _change(
        tmp_path,
        "- [x] 1.1 a 验证: `pnpm check`\n- [x] 1.2 b 验证: `pnpm check:meta`\n",
    )
    calls: list[str] = []
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert errs == []
    assert calls == ["pnpm check:md", "pnpm check:meta"]  # each segment exactly once


def test_nested_command_runs_once_reverse_order(tmp_path: Path, monkeypatch) -> None:
    # Coverage pruning is order-independent: listing the covered command
    # (`pnpm check:meta`) BEFORE its coverer (`pnpm check`) must still prune it.
    _fake_root(tmp_path, monkeypatch, _CHECK_GRAPH)
    change = _change(
        tmp_path,
        "- [x] 1.1 a 验证: `pnpm check:meta`\n- [x] 1.2 b 验证: `pnpm check`\n",
    )
    calls: list[str] = []
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert errs == []
    assert calls == ["pnpm check:md", "pnpm check:meta"]


def test_self_check_command_skipped_without_error(tmp_path: Path) -> None:
    # A verify command pointing back at this gate must not run (no recursion)
    # and must not error.
    change = _change(
        tmp_path,
        "- [x] 1.1 a 验证: `pnpm check:tasks`\n"
        "- [x] 1.2 b 验证: `python3 scripts/check_tasks.py`\n",
    )
    calls: list[str] = []

    def run(cmd: str) -> int:
        calls.append(cmd)
        return 0

    errs = check_tasks.check_change(change, run=run)
    assert calls == []  # neither self-referential command runs
    assert errs == []


def test_failed_chain_marks_covered_tasks_red_with_broken_segment(
    tmp_path: Path, monkeypatch
) -> None:
    _fake_root(tmp_path, monkeypatch, _CHECK_GRAPH)
    change = _change(
        tmp_path,
        "- [x] 1.1 a 验证: `pnpm check`\n- [x] 1.2 b 验证: `pnpm check:meta`\n",
    )

    def run(cmd: str) -> int:
        return 5 if cmd == "pnpm check:md" else 0

    errs = check_tasks.check_change(change, run=run)
    assert len(errs) == 2  # both covered tasks red
    for number in ("1.1", "1.2"):
        assert any(
            number in e
            and "exit 5" in e
            and "chain broke at pnpm check:md" in e
            and "pnpm check:meta not reached" in e
            for e in errs
        )


def test_chain_failure_on_last_segment_omits_not_reached(tmp_path: Path, monkeypatch) -> None:
    _fake_root(tmp_path, monkeypatch, _CHECK_GRAPH)
    change = _change(tmp_path, "- [x] 1.1 a 验证: `pnpm check`\n")

    def run(cmd: str) -> int:
        return 4 if cmd == "pnpm check:meta" else 0

    (errs,) = check_tasks.check_change(change, run=run)
    assert "exit 4" in errs and "chain broke at pnpm check:meta" in errs
    assert "not reached" not in errs  # nothing after the last segment


def test_non_aggregate_commands_run_whole(tmp_path: Path, monkeypatch) -> None:
    # `-C` commands (cwd matters), unknown scripts and single-segment scripts
    # all run as one command instead of being split into chain segments.
    _fake_root(
        tmp_path,
        monkeypatch,
        {"check:md": "python3 scripts/check_md.py"},
        subdirs={"browser": {"test": "bash scripts/test.sh && pnpm typecheck"}},
    )
    change = _change(
        tmp_path,
        "- [x] 1.1 a 验证: `pnpm -C browser test`\n"
        "- [x] 1.2 b 验证: `pnpm nope`\n"
        "- [x] 1.3 c 验证: `pnpm check:md`\n",
    )
    calls: list[str] = []
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert errs == []
    assert calls == ["pnpm -C browser test", "pnpm nope", "pnpm check:md"]


# --- orphan files --------------------------------------------------------------


def test_orphan_file_at_top_level(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    (change / "notes.md").write_text("stray", encoding="utf-8")
    errs = check_tasks.check_change(change, run=lambda _c: 0)
    assert any("notes.md" in e and "orphan" in e for e in errs)


def test_known_artifacts_allowed(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    (change / "proposal.md").write_text("p", encoding="utf-8")
    (change / ".openspec.yaml").write_text("y", encoding="utf-8")
    (change / "specs").mkdir()  # subdir is not a stray top-level file
    assert check_tasks.check_change(change, run=lambda _c: 0) == []


# --- main ----------------------------------------------------------------------


def _wire_main(tmp_path: Path, monkeypatch) -> Path:
    changes = tmp_path / "changes"
    monkeypatch.setattr(check_tasks, "ROOT", tmp_path)
    monkeypatch.setattr(check_tasks, "CHANGES_DIR", changes)
    monkeypatch.setattr(check_tasks, "ARCHIVE_DIR", changes / "archive")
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
    monkeypatch.setattr(check_tasks, "run_command", lambda _c: 0)
    assert check_tasks.main() == 0
    assert "check_tasks OK" in capsys.readouterr().out


def test_main_reports_error(tmp_path: Path, monkeypatch, capsys) -> None:
    changes = _wire_main(tmp_path, monkeypatch)
    change = changes / "c1"
    change.mkdir(parents=True)
    (change / "tasks.md").write_text("- [x] 1.1 x 验证: `false`\n", encoding="utf-8")
    monkeypatch.setattr(check_tasks, "run_command", lambda _c: 1)
    assert check_tasks.main() == 1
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
