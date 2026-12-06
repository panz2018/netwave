"""Gate tests for check_tasks.py: every checked task in an in-flight change must
carry fresh, machine-reproducible completion evidence — its `验证:` command re-run
to a zero exit code and an approved findings file — so a task cannot be checked off
without actually being done (the empty-checkbox / 空勾 problem).

Fixtures build a minimal change directory under tmp_path and inject a fake command
runner, so the gate is graded on real exit codes without touching the network or
the repo tree."""

import json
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
        f"verdict: {verdict}\ncommand: true\nexit_code: 0\nseverity: none\n\n结论：通过\n",
        encoding="utf-8",
    )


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


def test_parse_findings_unreadable_is_none(tmp_path: Path) -> None:
    d = tmp_path / "findings-1.1-r1.md"  # a directory where a file is expected
    d.mkdir()
    assert check_tasks.parse_findings(d) == (None, "apply", [])


def test_latest_findings_ignores_non_numeric_round(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    findings = change / ".findings"
    findings.mkdir()
    (findings / "task-1.1-rX.md").write_text("verdict: approved\n", encoding="utf-8")
    assert check_tasks.latest_findings(change, "1.1") is None  # glob matches, regex does not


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


def test_latest_findings_none_when_no_findings(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    assert check_tasks.latest_findings(change, "1.1") is None


def test_latest_findings_picks_highest_round(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    _findings(change, "1.1", 2, "rejected")
    _findings(change, "1.1", 10, "approved")  # numeric sort: r10 > r2
    path = check_tasks.latest_findings(change, "1.1")
    assert check_tasks.parse_findings(path)[0] == "approved"


def test_parse_findings_missing_field_is_none(tmp_path: Path) -> None:
    f = tmp_path / "findings-1.1-r1.md"
    f.write_text("command: true\n", encoding="utf-8")
    assert check_tasks.parse_findings(f)[0] is None


# The shape .github/agents/reviewer.agent.md prescribes (and real reports use):
# a markdown heading, then the machine fields inside a ```yaml fenced block.
_FENCED_FINDINGS = """# Task 1.2 review — round 2

```yaml
verdict: approved
command: pnpm check
exit_code: 0
severity: minor
```

## Verdict

通过。
"""


def test_parse_findings_reads_fenced_yaml_header(tmp_path: Path) -> None:
    # Fields inside the fenced block are the machine header; the heading and
    # fence lines are not body; prose after the closing fence is.
    f = tmp_path / "findings-1.2-r2.md"
    f.write_text(_FENCED_FINDINGS, encoding="utf-8")
    verdict, state, body = check_tasks.parse_findings(f)
    assert verdict == "approved"
    assert state == "apply"  # fenced header without `state:` still defaults to apply
    assert any("## Verdict" in line for line in body)
    assert not any("```" in line or line.startswith("# Task") for line in body)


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


def test_verify_none_checked_is_banned(tmp_path: Path) -> None:
    # A checked task with `验证: none` is banned even with approved findings:
    # a judgement task must rewrite its verification as a reproducible command.
    calls: list[str] = []
    change = _change(tmp_path, "- [x] 1.1 x 验证: none\n")
    _findings(change, "1.1", 1, "approved")
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert calls == []  # none has no command to run
    assert any("1.1" in e and "验证: none is banned" in e for e in errs)


def test_missing_verify_field_checked_is_banned(tmp_path: Path) -> None:
    # A missing `验证:` field is the same ban as `验证: none` once checked.
    change = _change(tmp_path, "- [x] 1.1 no verify field\n")
    _findings(change, "1.1", 1, "approved")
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
    _findings(change, "1.1", 1, "approved")
    _findings(change, "1.2", 1, "approved")
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert errs == []
    assert calls == ["same"]  # identical command runs once across both checks


def test_unchecked_task_not_graded(tmp_path: Path) -> None:
    change = _change(tmp_path, "- [ ] 1.1 x 验证: `false`\n")
    assert check_tasks.check_change(change, run=lambda _c: 9) == []


# --- findings body grading ------------------------------------------------------


def _raw_findings(change: Path, number: str, text: str) -> None:
    """Write a findings file with exact content, bypassing the body-bearing fixture."""
    findings = change / ".findings"
    findings.mkdir(exist_ok=True)
    (findings / f"task-{number}-r1.md").write_text(text, encoding="utf-8")


def test_approved_findings_without_body_is_red(tmp_path: Path) -> None:
    # Header-only approved findings is a rubber stamp, not verification.
    change = _change(tmp_path, "- [x] 1.1 x 验证: `true`\n")
    _raw_findings(change, "1.1", "verdict: approved\ncommand: true\nexit_code: 0\nseverity: none\n")
    errs = check_tasks.check_change(change, run=lambda _c: 0)
    assert any("1.1" in e and "no body" in e for e in errs)


def test_fenced_prescribed_findings_grades_clean(tmp_path: Path) -> None:
    # End-to-end: a checked task whose findings use the reviewer-prescribed
    # fenced shape must grade as done, not "no findings file".
    change = _change(tmp_path, "- [x] 1.2 x 验证: `true`\n")
    _raw_findings(change, "1.2", _FENCED_FINDINGS)
    assert check_tasks.check_change(change, run=lambda _c: 0) == []


def test_exam_task_apply_state_needs_four_dimensions(tmp_path: Path) -> None:
    # A 体检 task (default state: apply) must carry heading+conclusion lines for
    # dimensions ①-④; the fifth dimension is archive-only.
    change = _change(tmp_path, "- [x] 1.1 apply 收尾`体检` 验证: `true`\n")
    header = "verdict: approved\ncommand: true\nexit_code: 0\nseverity: none\n"
    dims = "\n".join(f"## {d}：已查，无" for d in check_tasks.DIMENSIONS[:3])
    _raw_findings(change, "1.1", f"{header}\n{dims}\n")
    errs = check_tasks.check_change(change, run=lambda _c: 0)
    assert any("1.1" in e and check_tasks.DIMENSIONS[3] in e for e in errs)
    assert not any(check_tasks.DIMENSIONS[4] in e for e in errs)  # ⑤ not required
    four = "\n".join(f"## {d}：已查，无" for d in check_tasks.DIMENSIONS[:4])
    _raw_findings(change, "1.1", f"{header}\n{four}\n")
    assert check_tasks.check_change(change, run=lambda _c: 0) == []


def test_exam_task_archive_state_needs_five_dimensions(tmp_path: Path) -> None:
    # `state: archive` in the findings header extends the required set to ①-⑤.
    change = _change(tmp_path, "- [x] 1.1 归档`体检` 验证: `true`\n")
    header = "verdict: approved\nstate: archive\ncommand: true\nexit_code: 0\nseverity: none\n"
    four = "\n".join(f"## {d}：已查，无" for d in check_tasks.DIMENSIONS[:4])
    _raw_findings(change, "1.1", f"{header}\n{four}\n")
    errs = check_tasks.check_change(change, run=lambda _c: 0)
    assert any("1.1" in e and check_tasks.DIMENSIONS[4] in e for e in errs)
    five = "\n".join(f"## {d}：已查，无" for d in check_tasks.DIMENSIONS)
    _raw_findings(change, "1.1", f"{header}\n{five}\n")
    assert check_tasks.check_change(change, run=lambda _c: 0) == []


def test_exam_dimension_heading_without_conclusion_is_red(tmp_path: Path) -> None:
    # A bare dimension heading with no conclusion on the line does not count.
    change = _change(tmp_path, "- [x] 1.1 `体检` 验证: `true`\n")
    header = "verdict: approved\ncommand: true\nexit_code: 0\nseverity: none\n"
    lines = [f"## {d}：已查，无" for d in check_tasks.DIMENSIONS[:4]]
    lines[0] = f"## {check_tasks.DIMENSIONS[0]}"  # heading only, no conclusion
    _raw_findings(change, "1.1", f"{header}\n" + "\n".join(lines) + "\n")
    errs = check_tasks.check_change(change, run=lambda _c: 0)
    assert any(check_tasks.DIMENSIONS[0] in e for e in errs)


def test_non_exam_task_needs_no_dimensions(tmp_path: Path) -> None:
    # A normal task passes with any single non-empty body line.
    change = _change(tmp_path, "- [x] 1.1 普通任务 验证: `true`\n")
    _raw_findings(
        change,
        "1.1",
        "verdict: approved\ncommand: true\nexit_code: 0\nseverity: none\n\n已核对 diff。\n",
    )
    assert check_tasks.check_change(change, run=lambda _c: 0) == []


def test_task_mentioning_exam_word_without_anchor_is_normal(tmp_path: Path) -> None:
    # A task whose description merely contains the word (rule names, deleted
    # filenames) without the exact `体检` anchor is graded as a normal task.
    change = _change(
        tmp_path,
        "- [x] 1.1 「…体检类缺维度标题即红」与 `归档体检钩子` 验证: `true`\n",
    )
    _raw_findings(
        change,
        "1.1",
        "verdict: approved\ncommand: true\nexit_code: 0\nseverity: none\n\nsubstantive report\n",
    )
    assert check_tasks.check_change(change, run=lambda _c: 0) == []


def test_dimension_constants_match_health_check_spec() -> None:
    # The dimension constants must track the health-check spec's five-dimension
    # checklist: same count, same circled numbers in the same order.
    spec = Path(check_tasks.__file__).resolve().parent.parent / (
        "openspec/specs/health-check/spec.md"
    )
    text = spec.read_text(encoding="utf-8")
    scenario = text.split("#### Scenario: 五维度清单", 1)[1].split("#### Scenario:", 1)[0]
    assert len(check_tasks.DIMENSIONS) == 5
    for mark, dim in zip("①②③④⑤", check_tasks.DIMENSIONS, strict=True):
        assert mark in scenario  # the spec still enumerates this dimension
        assert dim.startswith(f"维度{mark}")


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
    _findings(change, "1.1", 1, "approved")
    _findings(change, "1.2", 1, "approved")
    calls: list[str] = []
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert errs == []
    assert calls == ["pnpm check:md", "pnpm check:meta"]  # each segment exactly once


def test_nested_command_runs_once_reverse_order(tmp_path: Path, monkeypatch) -> None:
    # Coverage pruning is order-independent: listing the covered command
    # (`pnpm check:meta`) BEFORE its coverer (`pnpm check`) must still prune it,
    # so it runs zero times standalone — only check's chain segments run.
    _fake_root(tmp_path, monkeypatch, _CHECK_GRAPH)
    change = _change(
        tmp_path,
        "- [x] 1.1 a 验证: `pnpm check:meta`\n- [x] 1.2 b 验证: `pnpm check`\n",
    )
    _findings(change, "1.1", 1, "approved")
    _findings(change, "1.2", 1, "approved")
    calls: list[str] = []
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert errs == []
    # Only check's segments, each once: no standalone check:meta run on top of
    # the chain segment (which would make it appear twice).
    assert calls == ["pnpm check:md", "pnpm check:meta"]


def test_self_check_command_skipped_without_error(tmp_path: Path) -> None:
    # A verify command pointing back at this gate must not run (no recursion)
    # and must not error; the task is still graded for findings.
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
    assert any("1.1" in e and "findings" in e for e in errs)
    assert any("1.2" in e and "findings" in e for e in errs)
    _findings(change, "1.1", 1, "approved")
    _findings(change, "1.2", 1, "approved")
    assert check_tasks.check_change(change, run=run) == []


def test_failed_chain_marks_covered_tasks_red_with_broken_segment(
    tmp_path: Path, monkeypatch
) -> None:
    _fake_root(tmp_path, monkeypatch, _CHECK_GRAPH)
    change = _change(
        tmp_path,
        "- [x] 1.1 a 验证: `pnpm check`\n- [x] 1.2 b 验证: `pnpm check:meta`\n",
    )
    _findings(change, "1.1", 1, "approved")
    _findings(change, "1.2", 1, "approved")

    def run(cmd: str) -> int:
        return 5 if cmd == "pnpm check:md" else 0

    errs = check_tasks.check_change(change, run=run)
    assert len(errs) == 2  # both covered tasks red, no findings errors mixed in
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
    _findings(change, "1.1", 1, "approved")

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
    for n in ("1.1", "1.2", "1.3"):
        _findings(change, n, 1, "approved")
    calls: list[str] = []
    errs = check_tasks.check_change(change, run=lambda c: calls.append(c) or 0)
    assert errs == []
    assert calls == ["pnpm -C browser test", "pnpm nope", "pnpm check:md"]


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
