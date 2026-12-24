"""Gate tests for check_proposal.py's apply-guidance coverage rule: an in-flight
change's tasks.md must map every `operations.apply.guidance` anchor into a checked
task line, so a closing step cannot be silently dropped (LL-104).

Fixtures use real closing lines from this repo's own tasks.md (the
gate-apply-guidance-coverage change and the archived drain-stray-profraw change),
not invented text, so the gate is graded against what tasks.md actually looks like
(LL-108)."""

from pathlib import Path

import check_proposal
import pytest

# Closing task lines covering each apply-step anchor, in guidance order.
ALL = [
    "- [ ] 4.5 Plan/ 瘦身：本 change 结论若涉及 `Plan/` 对应章节则当场删除。 验证: `pnpm check:md`",
    "- [ ] 4.9 旧名清零：全仓 grep 本次改名/删除的旧标识符，活文件零残留。 验证: `pnpm check`",
    "- [ ] 4.9b 引用归位：逐个改名/移动文件核对散文。 验证: `pnpm check:meta`",
    "- [ ] 4.2 三轴 review：按 governance「元规则 review 三轴」审实现 diff。 验证: `pnpm check`",
    "- [ ] 4.7 apply 中途迟到追加的决定已当场写回已定裁决段并补任务。 验证: `pnpm check:meta`",
    "- [ ] 4.6 跑 `pnpm check:outdated` 并消化所报 LAG。 验证: `pnpm check:outdated`",
]

# An anchor removed from the fixture to exercise the missing-anchor path.
PROBE_ANCHOR = "三轴"


def _write(tmp_path: Path, lines: list[str]) -> Path:
    change = tmp_path / "some-change"
    change.mkdir()
    (change / "tasks.md").write_text("# Tasks\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    return change


def test_all_anchors_covered(tmp_path: Path) -> None:
    change = _write(tmp_path, ALL)
    assert check_proposal.check_guidance_coverage(change) == []


def test_missing_one_anchor_is_error(tmp_path: Path) -> None:
    change = _write(tmp_path, [ln for ln in ALL if PROBE_ANCHOR not in ln])
    errs = check_proposal.check_guidance_coverage(change)
    assert errs == [PROBE_ANCHOR]


def test_anchor_only_in_prose_is_not_covered(tmp_path: Path) -> None:
    # The anchor mentioned only in a non-checkbox prose line -> not covered.
    lines = [ln for ln in ALL if PROBE_ANCHOR not in ln]
    lines.append(f"本 change 的{PROBE_ANCHOR}步骤见上文说明。")
    change = _write(tmp_path, lines)
    assert check_proposal.check_guidance_coverage(change) == [PROBE_ANCHOR]


def test_explicit_skip_line_counts_as_covered(tmp_path: Path) -> None:
    lines = [ln for ln in ALL if PROBE_ANCHOR not in ln]
    lines.append(f"- [ ] 4.2 {PROBE_ANCHOR}：经人工裁决跳过（2026-11-16）。")
    change = _write(tmp_path, lines)
    assert check_proposal.check_guidance_coverage(change) == []


def test_repeated_anchor_still_covered(tmp_path: Path) -> None:
    lines = ALL + ["- [ ] 9.9 再跑一次 check:outdated 复核归零。"]
    change = _write(tmp_path, lines)
    assert check_proposal.check_guidance_coverage(change) == []


def test_anchors_mirrored_in_config_yaml() -> None:
    # The gate reads anchors from config.yaml at runtime; assert it finds the
    # expected ones in guidance order (no second hardcoded list to drift).
    assert check_proposal.guidance_anchors() == [
        "Plan/",
        "旧名清零",
        "引用归位",
        "三轴",
        "迟到追加",
        "check:outdated",
    ]


VALID_PROPOSAL = """# Proposal

## Why
motivation

## Non-goals
- not this

## Prior art
- `scripts/check_proposal.py`

## 专家增补
- tighten `check_proposal.py`
"""


def _valid_tasks() -> str:
    return "# Tasks\n\n" + "\n".join(ALL) + "\n- [ ] 9.0 落地 `裁决段` 机制。 验证: `pnpm check`\n"


def _make_change(tmp_path: Path, name: str, proposal: str, tasks: str | None) -> Path:
    change = tmp_path / "changes" / name
    change.mkdir(parents=True)
    (change / "proposal.md").write_text(proposal, encoding="utf-8")
    if tasks is not None:
        (change / "tasks.md").write_text(tasks, encoding="utf-8")
    return change


def test_section_body_present_and_absent() -> None:
    lines = ["## Foo", "body", "## Bar", "other"]
    assert check_proposal.section_body(lines, "Foo") == ["body"]
    assert check_proposal.section_body(lines, "Missing") is None


def test_blindspot_missing_section_is_error() -> None:
    errs = check_proposal.check_blindspot(["## Non-goals", "- x"], "p.md")
    assert errs == ["p.md: missing required section '## 专家增补'"]


def test_blindspot_empty_is_legal() -> None:
    assert check_proposal.check_blindspot(["## 专家增补", "", "## Next"], "p.md") == []


def test_blindspot_lone_none_is_legal() -> None:
    assert check_proposal.check_blindspot(["## 专家增补", "- 无"], "p.md") == []


def test_blindspot_padding_without_reference_is_error() -> None:
    errs = check_proposal.check_blindspot(["## 专家增补", "- just a vague idea"], "p.md")
    assert len(errs) == 1
    assert "lacks a concrete reference" in errs[0]


def test_check_file_valid_proposal_passes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    proposal = tmp_path / "p.md"
    proposal.write_text(VALID_PROPOSAL, encoding="utf-8")

    assert check_proposal.check_file(proposal) == []


def test_check_file_missing_section_is_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    proposal = tmp_path / "p.md"
    proposal.write_text(
        "# Proposal\n\n## Prior art\n- `x.py`\n\n## 专家增补\n- 无\n",
        encoding="utf-8",
    )

    errs = check_proposal.check_file(proposal)
    assert any("Non-goals" in e for e in errs)


def test_check_file_empty_section_is_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    proposal = tmp_path / "p.md"
    proposal.write_text(
        "# Proposal\n\n## Non-goals\n\n## Prior art\n- `x.py`\n\n## 专家增补\n- 无\n",
        encoding="utf-8",
    )

    errs = check_proposal.check_file(proposal)
    assert any("has no content" in e for e in errs)


def test_check_file_prior_art_without_citation_is_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    proposal = tmp_path / "p.md"
    proposal.write_text(
        "# Proposal\n\n## Non-goals\n- x\n\n## Prior art\n- vague prose\n\n## 专家增补\n- 无\n",
        encoding="utf-8",
    )

    errs = check_proposal.check_file(proposal)
    assert any("no citation" in e for e in errs)


def test_main_no_changes_dir_is_ok(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "CHANGES_DIR", tmp_path / "absent")
    assert check_proposal.main() == 0


def test_main_valid_change_passes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    monkeypatch.setattr(check_proposal, "CHANGES_DIR", tmp_path / "changes")
    monkeypatch.setattr(check_proposal, "ARCHIVE_DIR", tmp_path / "changes" / "archive")
    _make_change(tmp_path, "good", _decision_proposal(["裁决段"]), _valid_tasks())

    assert check_proposal.main() == 0


def test_main_missing_anchor_is_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    monkeypatch.setattr(check_proposal, "CHANGES_DIR", tmp_path / "changes")
    monkeypatch.setattr(check_proposal, "ARCHIVE_DIR", tmp_path / "changes" / "archive")
    tasks = "\n".join(ln for ln in _valid_tasks().splitlines() if "体检" not in ln)
    _make_change(tmp_path, "bad", VALID_PROPOSAL, tasks + "\n")

    assert check_proposal.main() == 1


def test_main_skips_archive_dir(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "CHANGES_DIR", tmp_path / "changes")
    monkeypatch.setattr(check_proposal, "ARCHIVE_DIR", tmp_path / "changes" / "archive")
    archived = tmp_path / "changes" / "archive" / "old"
    archived.mkdir(parents=True)
    (archived / "proposal.md").write_text("# Proposal\n", encoding="utf-8")

    assert check_proposal.main() == 0


def test_blindspot_multi_bullet_with_continuation(tmp_path: Path) -> None:
    lines = ["## 专家增补", "- ref `a.py`", "  continuation text", "- ref `b.py`"]
    assert check_proposal.check_blindspot(lines, "p.md") == []


def test_guidance_coverage_missing_tasks_returns_all(tmp_path: Path) -> None:
    change = tmp_path / "no-tasks"
    change.mkdir()
    assert check_proposal.check_guidance_coverage(change) == list(check_proposal.guidance_anchors())


def test_main_guard_exits_with_code(tmp_path: Path, monkeypatch) -> None:
    import runpy

    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    monkeypatch.setattr(check_proposal, "CHANGES_DIR", tmp_path / "changes")
    monkeypatch.setattr(check_proposal, "ARCHIVE_DIR", tmp_path / "changes" / "archive")
    _make_change(tmp_path, "good", _decision_proposal(["裁决段"]), _valid_tasks())

    with pytest.raises(SystemExit) as excinfo:
        runpy.run_path(check_proposal.__file__, run_name="__main__")
    assert excinfo.value.code == 0


# --- 已定裁决 capture rule -------------------------------------------------


def _decision_proposal(keywords: list[str]) -> str:
    body = "\n".join(f"- `{k}`：决定。" for k in keywords)
    return VALID_PROPOSAL + "\n## 已定裁决\n" + body + "\n"


def test_decision_section_missing_is_error(tmp_path: Path) -> None:
    change = tmp_path / "c"
    change.mkdir()
    (change / "proposal.md").write_text(VALID_PROPOSAL, encoding="utf-8")
    (change / "tasks.md").write_text(_valid_tasks(), encoding="utf-8")
    errs = check_proposal.check_decision_capture(change)
    assert any("已定裁决" in e for e in errs)


def test_decision_section_empty_is_error(tmp_path: Path) -> None:
    change = tmp_path / "c"
    change.mkdir()
    (change / "proposal.md").write_text(VALID_PROPOSAL + "\n## 已定裁决\n\n", encoding="utf-8")
    (change / "tasks.md").write_text(_valid_tasks(), encoding="utf-8")
    errs = check_proposal.check_decision_capture(change)
    assert any("no decision" in e or "no content" in e for e in errs)


def test_decision_keyword_without_task_is_error(tmp_path: Path) -> None:
    change = tmp_path / "c"
    change.mkdir()
    (change / "proposal.md").write_text(_decision_proposal(["裁决段", "孤儿"]), encoding="utf-8")
    (change / "tasks.md").write_text(_valid_tasks(), encoding="utf-8")
    errs = check_proposal.check_decision_capture(change)
    assert any("孤儿" in e for e in errs)


def test_decision_keyword_with_task_passes(tmp_path: Path) -> None:
    change = tmp_path / "c"
    change.mkdir()
    (change / "proposal.md").write_text(_decision_proposal(["裁决段", "双层"]), encoding="utf-8")
    tasks = _valid_tasks() + "- [ ] 9.1 实现 `双层` 保障。\n"
    (change / "tasks.md").write_text(tasks, encoding="utf-8")
    assert check_proposal.check_decision_capture(change) == []


def test_decision_all_checked_requires_tick(tmp_path: Path) -> None:
    change = tmp_path / "c"
    change.mkdir()
    (change / "proposal.md").write_text(_decision_proposal(["裁决段", "双层"]), encoding="utf-8")
    # every task checked, but the 双层 carrier stays unchecked -> red.
    tasks = (
        "\n".join(ln.replace("[ ]", "[x]") for ln in _valid_tasks().splitlines())
        + "\n- [ ] 9.1 实现 `双层` 保障。\n"
    )
    (change / "tasks.md").write_text(tasks, encoding="utf-8")
    errs = check_proposal.check_decision_capture(change)
    assert any("双层" in e for e in errs)


def test_decision_carrier_checked_when_all_done(tmp_path: Path) -> None:
    change = tmp_path / "c"
    change.mkdir()
    (change / "proposal.md").write_text(_decision_proposal(["裁决段", "双层"]), encoding="utf-8")
    tasks = _valid_tasks() + "- [x] 9.1 实现 `双层` 保障。\n"
    tasks = "\n".join(ln.replace("[ ]", "[x]") for ln in tasks.splitlines()) + "\n"
    (change / "tasks.md").write_text(tasks, encoding="utf-8")
    assert check_proposal.check_decision_capture(change) == []


def test_decision_keyword_on_continuation_line_is_carrier(tmp_path: Path) -> None:
    # A long task wraps onto a continuation line; the keyword sits only on the
    # continuation, not on the checkbox line. The carrier is the whole item, so
    # the keyword is matched and, once every task is checked, the item closes.
    change = tmp_path / "c"
    change.mkdir()
    (change / "proposal.md").write_text(_decision_proposal(["裁决段", "双层"]), encoding="utf-8")
    tasks = _valid_tasks() + "- [ ] 9.1 落实跨边界单位约定，\n  由 `双层` 保障其一致性。\n"
    tasks = "\n".join(ln.replace("[ ]", "[x]") for ln in tasks.splitlines()) + "\n"
    (change / "tasks.md").write_text(tasks, encoding="utf-8")
    assert check_proposal.check_decision_capture(change) == []


def test_main_decision_missing_is_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    monkeypatch.setattr(check_proposal, "CHANGES_DIR", tmp_path / "changes")
    monkeypatch.setattr(check_proposal, "ARCHIVE_DIR", tmp_path / "changes" / "archive")
    # proposal without 已定裁决 section
    _make_change(tmp_path, "bad", VALID_PROPOSAL, _valid_tasks())
    assert check_proposal.main() == 1


# --- 引用归位 reference-relocation rule ------------------------------------


def _relocate_change(tmp_path: Path, relocate_line: str) -> Path:
    change = tmp_path / "c"
    change.mkdir()
    (change / "tasks.md").write_text("# Tasks\n\n" + relocate_line + "\n", encoding="utf-8")
    return change


def test_relocate_lists_all_rd_files_passes(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        check_proposal, "renamed_or_deleted_files", lambda name: {"a/old.py", "a/new.py"}
    )
    change = _relocate_change(
        tmp_path,
        "- [x] 9.0 引用归位：`a/old.py` → `a/new.py` 散文已核。",
    )
    assert check_proposal.check_reference_relocation(change) == []


def test_relocate_rd_path_on_continuation_line_is_carrier(tmp_path: Path, monkeypatch) -> None:
    # The 引用归位 item wraps across lines (the renamed/moved/deleted path sits on an
    # indented continuation) and a later task line follows. Exercises
    # _checked_item_texts's continuation-append branch (cur += ...) and its
    # flush-on-next-task branch (items.append when a new task line arrives while cur is set).
    monkeypatch.setattr(check_proposal, "renamed_or_deleted_files", lambda name: {"a/old.py"})
    change = _relocate_change(
        tmp_path,
        "- [x] 9.0 引用归位：清单见下行\n      `a/old.py` 散文已核。\n- [ ] 9.1 其他任务。",
    )
    assert check_proposal.check_reference_relocation(change) == []


def test_relocate_missing_rd_file_is_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        check_proposal, "renamed_or_deleted_files", lambda name: {"a/old.py", "a/new.py"}
    )
    change = _relocate_change(tmp_path, "- [x] 9.0 引用归位：只提 `a/new.py`。")
    errs = check_proposal.check_reference_relocation(change)
    assert any("a/old.py" in e for e in errs)


def test_relocate_not_applicable_with_list_is_error(tmp_path: Path, monkeypatch) -> None:
    # The 不适用 self-report exit is gone: a non-empty list declared 不适用 is red.
    monkeypatch.setattr(check_proposal, "renamed_or_deleted_files", lambda name: {"a/old.py"})
    change = _relocate_change(tmp_path, "- [x] 9.0 引用归位：不适用。")
    errs = check_proposal.check_reference_relocation(change)
    assert any("不适用" in e and "a/old.py" in e for e in errs)


def test_relocate_quoted_not_applicable_mention_is_not_waiver(tmp_path: Path, monkeypatch) -> None:
    # A task that merely *discusses* the 不适用 exit (inside 「」 quotes) is not a
    # waiver declaration: with the list listed, it passes.
    monkeypatch.setattr(check_proposal, "renamed_or_deleted_files", lambda name: {"a/old.py"})
    change = _relocate_change(
        tmp_path,
        "- [x] 9.0 引用归位：删除「记不适用」措辞；`a/old.py` 散文已核。",
    )
    assert check_proposal.check_reference_relocation(change) == []


def test_relocate_no_checked_line_defers_to_coverage(tmp_path: Path, monkeypatch) -> None:
    # No checked 引用归位 task -> existence is graded elsewhere; no relocation error.
    monkeypatch.setattr(check_proposal, "renamed_or_deleted_files", lambda name: {"a/old.py"})
    change = _relocate_change(tmp_path, "- [ ] 9.0 引用归位：待办。")
    assert check_proposal.check_reference_relocation(change) == []


def test_relocate_no_rd_files_passes(tmp_path: Path, monkeypatch) -> None:
    # Nothing renamed/moved/deleted against the baseline: a checked 引用归位 line is fine.
    monkeypatch.setattr(check_proposal, "renamed_or_deleted_files", lambda name: set())
    change = _relocate_change(tmp_path, "- [x] 9.0 引用归位：无改名移动删除。")
    assert check_proposal.check_reference_relocation(change) == []


def test_relocate_no_tasks_file_returns_empty(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "renamed_or_deleted_files", lambda name: {"a.py"})
    change = tmp_path / "c"
    change.mkdir()  # no tasks.md
    assert check_proposal.check_reference_relocation(change) == []


def test_relocate_inactive_when_anchor_absent(tmp_path: Path, monkeypatch) -> None:
    # config.yaml does not declare 引用归位 -> the rule is dormant.
    monkeypatch.setattr(check_proposal, "guidance_anchors", lambda: ["旧名清零"])
    monkeypatch.setattr(check_proposal, "renamed_or_deleted_files", lambda name: {"a.py"})
    change = _relocate_change(tmp_path, "- [x] 9.0 引用归位：未列 a.py。")
    assert check_proposal.check_reference_relocation(change) == []


def test_renamed_or_deleted_files_parses_r_and_d(monkeypatch) -> None:
    monkeypatch.setattr(
        check_proposal.subprocess,
        "run",
        _Run(
            {
                "log --format=%H --reverse": "deadbeef\n",
                "diff -M --name-status": "R100\tsrc/old.py\tsrc/new.py\nD\tgone.py\nM\tmod.py\n",
            }
        ),
    )
    assert check_proposal.renamed_or_deleted_files("some-change") == {
        "src/old.py",
        "src/new.py",
        "gone.py",
    }


def test_renamed_or_deleted_files_swallows_git_error(monkeypatch) -> None:
    import subprocess

    def _boom(*a, **k):
        raise subprocess.CalledProcessError(128, ["git"])

    monkeypatch.setattr(check_proposal.subprocess, "run", _boom)
    assert check_proposal.renamed_or_deleted_files("some-change") == set()


# --- baseline derivation (_change_baseline) ---------------------------------


def test_change_baseline_uses_first_commit_parent(monkeypatch) -> None:
    monkeypatch.setattr(
        check_proposal.subprocess, "run", _Run({"log --format=%H --reverse": "abc123\n"})
    )
    assert check_proposal._change_baseline("some-change") == "abc123^"


def test_change_baseline_no_commits_falls_back_head(monkeypatch) -> None:
    monkeypatch.setattr(check_proposal.subprocess, "run", _Run({"log --format=%H --reverse": "\n"}))
    assert check_proposal._change_baseline("some-change") == "HEAD"


def test_change_baseline_git_error_falls_back_head(monkeypatch) -> None:
    import subprocess

    def _boom(*a, **k):
        raise subprocess.CalledProcessError(128, ["git"])

    monkeypatch.setattr(check_proposal.subprocess, "run", _boom)
    assert check_proposal._change_baseline("some-change") == "HEAD"


def test_change_baseline_fallback_prints_stderr(monkeypatch, capsys) -> None:
    monkeypatch.setattr(check_proposal.subprocess, "run", _Run({"log --format=%H --reverse": ""}))
    assert check_proposal._change_baseline("some-change") == "HEAD"
    assert "HEAD" in capsys.readouterr().err


def test_change_baseline_uses_explicit_M(monkeypatch) -> None:
    seen = []

    def _run(cmd, *a, **k):
        joined = " ".join(cmd)
        seen.append(joined)
        if "log --format=%H" in joined:
            return type("R", (), {"stdout": "abc123\n"})()
        return type("R", (), {"stdout": ""})()

    monkeypatch.setattr(check_proposal.subprocess, "run", _run)
    check_proposal.renamed_or_deleted_files("some-change")
    assert any("diff -M --name-status abc123^" in c for c in seen)


# --- machine-derived retired list (旧名清零 grading) --------------------------------


class _Run:
    """Fake subprocess.run returning canned stdout per command substring."""

    def __init__(self, mapping):
        self.mapping = mapping

    def __call__(self, cmd, *a, **k):
        joined = " ".join(cmd)
        for key, val in self.mapping.items():
            if key in joined:
                return type("R", (), {"stdout": val})()
        raise AssertionError(f"unexpected git cmd: {joined}")


def test_diff_name_status_parses_and_swallows(monkeypatch):
    monkeypatch.setattr(
        check_proposal.subprocess, "run", _Run({"diff -M --name-status": "D\ta.py\nM\tb.py\n"})
    )
    assert check_proposal._diff_name_status("HEAD") == ["D\ta.py", "M\tb.py"]

    def _boom(*a, **k):
        import subprocess as sp

        raise sp.CalledProcessError(128, ["git"])

    monkeypatch.setattr(check_proposal.subprocess, "run", _boom)
    assert check_proposal._diff_name_status("HEAD") == []


def test_git_show_returns_and_swallows(monkeypatch):
    monkeypatch.setattr(check_proposal.subprocess, "run", _Run({"show": "hello\n"}))
    assert check_proposal._git_show("HEAD", "a.py") == "hello\n"

    def _boom(*a, **k):
        import subprocess as sp

        raise sp.CalledProcessError(128, ["git"])

    monkeypatch.setattr(check_proposal.subprocess, "run", _boom)
    assert check_proposal._git_show("HEAD", "a.py") is None


def test_pkg_script_keys_valid_and_bad():
    assert check_proposal._pkg_script_keys('{"scripts": {"build": "x", "test": "y"}}') == {
        "build",
        "test",
    }
    assert check_proposal._pkg_script_keys("not json") == set()  # ValueError
    assert check_proposal._pkg_script_keys('{"scripts": null}') == set()  # TypeError


def test_cargo_member_feature_keys_valid_and_bad():
    text = '[workspace]\nmembers = ["core", "node"]\n[features]\ndefault = []\nnapi = []\n'
    assert check_proposal._cargo_member_feature_keys(text) == {"core", "node", "default", "napi"}
    assert check_proposal._cargo_member_feature_keys("= bad toml =") == set()


def test_manifest_key_removals_pkg_and_cargo(tmp_path, monkeypatch):
    (tmp_path / "p").mkdir()
    (tmp_path / "p" / "package.json").write_text('{"scripts": {"test": "x"}}', encoding="utf-8")
    (tmp_path / "c").mkdir()
    (tmp_path / "c" / "Cargo.toml").write_text("[features]\nold = []\n", encoding="utf-8")
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    monkeypatch.setattr(
        check_proposal,
        "_diff_name_status",
        lambda baseline: [
            "M\tp/package.json",
            "M\tc/Cargo.toml",
            "A\tnew/package.json",  # added -> skipped
            "M\treadme.md",  # not a manifest -> skipped
        ],
    )
    monkeypatch.setattr(
        check_proposal,
        "_git_show",
        lambda baseline, p: (
            '{"scripts": {"test": "x", "build:native": "y"}}'
            if p.endswith("package.json")
            else "[features]\nold = []\ngone = []\n"
        ),
    )
    assert check_proposal._manifest_key_removals("HEAD") == {"build:native", "gone"}


def test_tracked_basenames_counts_and_swallows(monkeypatch):
    monkeypatch.setattr(
        check_proposal.subprocess, "run", _Run({"ls-files": "a/spec.md\nb/spec.md\nc/only.rs\n"})
    )
    counts = check_proposal._tracked_basenames()
    assert counts == {"spec.md": 2, "only.rs": 1}

    def _boom(*a, **k):
        import subprocess as sp

        raise sp.CalledProcessError(128, ["git"])

    monkeypatch.setattr(check_proposal.subprocess, "run", _boom)
    assert check_proposal._tracked_basenames() == {}


def test_retired_paths_r_and_d(monkeypatch):
    monkeypatch.setattr(
        check_proposal,
        "_diff_name_status",
        lambda baseline: ["R100\told.py\tnew.py", "D\tgone.py", "M\tmod.py"],
    )
    assert check_proposal._retired_paths("HEAD") == {"old.py", "gone.py"}


def test_retired_names_unique_basename_only(monkeypatch):
    monkeypatch.setattr(check_proposal, "_change_baseline", lambda name: "HEAD")
    monkeypatch.setattr(check_proposal, "_retired_paths", lambda b: {"a/unique.rs", "b/spec.md"})
    monkeypatch.setattr(check_proposal, "_manifest_key_removals", lambda b: set())
    monkeypatch.setattr(
        check_proposal, "_tracked_basenames", lambda: {"unique.rs": 1, "spec.md": 3}
    )
    names = check_proposal.retired_names("some-change")
    assert "a/unique.rs" in names and "unique.rs" in names  # unique -> short name kept
    assert "spec.md" not in names  # non-unique basename -> short name dropped


def test_retired_names_same_name_live_file_not_short(monkeypatch):
    # A retired path whose basename still lives elsewhere (publish_shell.mjs moved
    # from typescript/scripts to browser/scripts) -> the short name is NOT retired,
    # so a live reference to the surviving file is not flagged.
    monkeypatch.setattr(check_proposal, "_change_baseline", lambda name: "HEAD")
    monkeypatch.setattr(
        check_proposal, "_retired_paths", lambda b: {"typescript/scripts/publish_shell.mjs"}
    )
    monkeypatch.setattr(check_proposal, "_manifest_key_removals", lambda b: set())
    monkeypatch.setattr(check_proposal, "_tracked_basenames", lambda: {"publish_shell.mjs": 2})
    names = check_proposal.retired_names("some-change")
    assert "typescript/scripts/publish_shell.mjs" in names  # full path still retired
    assert "publish_shell.mjs" not in names  # but the shared short name is not


def test_grep_roots_excludes_dirs_and_fixtures(tmp_path, monkeypatch):
    for rel in [
        "keep.md",
        "node_modules/x/dep.md",
        "openspec/changes/live/spec.md",
        "scripts/tests/test_x.py",
        "target/debug/gen.rs",
        "binary.bin",
    ]:
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x", encoding="utf-8")
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    rels = {p.relative_to(tmp_path).as_posix() for p in check_proposal._grep_roots()}
    assert rels == {"keep.md"}


def _old_names_change(tmp_path, line):
    change = tmp_path / "c"
    change.mkdir()
    (change / "tasks.md").write_text("# Tasks\n\n" + line + "\n", encoding="utf-8")
    return change


def test_old_names_anchor_absent_dormant(tmp_path, monkeypatch):
    monkeypatch.setattr(check_proposal, "guidance_anchors", lambda: ["引用归位"])
    change = _old_names_change(tmp_path, "- [x] 9.0 旧名清零：done。")
    assert check_proposal.check_old_names_cleared(change) == []


def test_old_names_no_tasks_file(tmp_path, monkeypatch):
    monkeypatch.setattr(check_proposal, "guidance_anchors", lambda: ["旧名清零"])
    change = tmp_path / "c"
    change.mkdir()
    assert check_proposal.check_old_names_cleared(change) == []


def test_old_names_no_checked_item_defers(tmp_path, monkeypatch):
    monkeypatch.setattr(check_proposal, "guidance_anchors", lambda: ["旧名清零"])
    change = _old_names_change(tmp_path, "- [ ] 9.0 旧名清零：待办。")
    assert check_proposal.check_old_names_cleared(change) == []


def test_old_names_not_applicable_with_list_is_error(tmp_path, monkeypatch):
    # 不适用 is not a self-report exit: a non-empty retired list declared
    # 不适用 is red.
    monkeypatch.setattr(check_proposal, "guidance_anchors", lambda: ["旧名清零"])
    monkeypatch.setattr(check_proposal, "retired_names", lambda name: {"a/old.py"})
    change = _old_names_change(tmp_path, "- [x] 9.0 旧名清零：不适用。")
    errs = check_proposal.check_old_names_cleared(change)
    assert any("不适用" in e and "a/old.py" in e for e in errs)


def test_old_names_no_retired_passes(tmp_path, monkeypatch):
    monkeypatch.setattr(check_proposal, "guidance_anchors", lambda: ["旧名清零"])
    monkeypatch.setattr(check_proposal, "retired_names", lambda name: set())
    change = _old_names_change(tmp_path, "- [x] 9.0 旧名清零：纯新增。")
    assert check_proposal.check_old_names_cleared(change) == []


def test_old_names_surviving_reference_is_red(tmp_path, monkeypatch):
    monkeypatch.setattr(check_proposal, "guidance_anchors", lambda: ["旧名清零"])
    monkeypatch.setattr(check_proposal, "retired_names", lambda name: {"a/old.py"})
    hit = tmp_path / "doc.md"
    hit.write_text("intro\nsee a/old.py here\n", encoding="utf-8")
    monkeypatch.setattr(check_proposal, "_grep_roots", lambda: [hit])
    change = _old_names_change(tmp_path, "- [x] 9.0 旧名清零：已核。")
    errs = check_proposal.check_old_names_cleared(change)
    assert len(errs) == 1 and "doc.md:2" in errs[0] and "a/old.py" in errs[0]


def test_old_names_unreadable_file_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(check_proposal, "guidance_anchors", lambda: ["旧名清零"])
    monkeypatch.setattr(check_proposal, "retired_names", lambda name: {"a/old.py"})
    bad = tmp_path / "bin.md"
    bad.write_bytes(b"\xff\xfe not utf8 a/old.py")  # UnicodeDecodeError on read
    monkeypatch.setattr(check_proposal, "_grep_roots", lambda: [bad])
    change = _old_names_change(tmp_path, "- [x] 9.0 旧名清零：已核。")
    assert check_proposal.check_old_names_cleared(change) == []


def test_real_repo_old_names_clean():
    # The committed tree has no checked 旧名清零 task carrying surviving names.
    change = check_proposal.CHANGES_DIR / "gate-dead-path-references"
    assert check_proposal.check_old_names_cleared(change) == []


# --- 验证字段 verify-field rule -------------------------------------------------


def _verify_change(tmp_path: Path, tasks_text: str) -> Path:
    change = tmp_path / "c"
    change.mkdir()
    (change / "tasks.md").write_text(tasks_text, encoding="utf-8")
    return change


def test_missing_verify_field(tmp_path: Path) -> None:
    # A task line without any `验证:` field is red, with its line number.
    change = _verify_change(tmp_path, "# Tasks\n\n- [ ] 1.1 do it\n")
    errs = check_proposal.check_verify_field(change)
    assert len(errs) == 1 and ":3:" in errs[0]


def test_verify_none_is_error(tmp_path: Path) -> None:
    # `验证: none` is banned (same criterion as check_tasks.py, which bans it for
    # checked tasks; this gate checks every task line, unchecked included,
    # because drafting must not introduce none). A judgement task rewrites
    # its verification as a reproducible product-existence command.
    change = _verify_change(tmp_path, "# Tasks\n\n- [ ] 1.1 judge 验证: none\n")
    errs = check_proposal.check_verify_field(change)
    assert len(errs) == 1 and ":3:" in errs[0] and "none" in errs[0]


def test_verify_field_without_command_is_error(tmp_path: Path) -> None:
    # A `验证:` field whose value is not a backticked command (anything but
    # `none`, e.g. bare prose) carries nothing reproducible to rerun -> red.
    change = _verify_change(tmp_path, "# Tasks\n\n- [x] 1.1 done 验证: 人工确认\n")
    errs = check_proposal.check_verify_field(change)
    assert len(errs) == 1 and ":3:" in errs[0]


def test_verify_backticked_command_ok(tmp_path: Path) -> None:
    change = _verify_change(tmp_path, "# Tasks\n\n- [x] 1.1 run 验证: `true`\n")
    assert check_proposal.check_verify_field(change) == []


def test_verify_field_on_continuation_line_ok(tmp_path: Path) -> None:
    # A long task wraps; the 验证 field sits on the indented continuation line,
    # so the whole item carries it and is not reported.
    change = _verify_change(
        tmp_path, "# Tasks\n\n- [ ] 1.1 a long task that wraps,\n  验证: `true`\n"
    )
    assert check_proposal.check_verify_field(change) == []


def test_verify_field_no_tasks_file(tmp_path: Path) -> None:
    change = tmp_path / "c"
    change.mkdir()  # no tasks.md
    assert check_proposal.check_verify_field(change) == []


def test_main_missing_verify_field_is_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    monkeypatch.setattr(check_proposal, "CHANGES_DIR", tmp_path / "changes")
    monkeypatch.setattr(check_proposal, "ARCHIVE_DIR", tmp_path / "changes" / "archive")
    _make_change(tmp_path, "bad", _decision_proposal(["裁决段"]), "# Tasks\n\n- [ ] 1.1 no field\n")
    assert check_proposal.main() == 1


# --- rules.tasks anchor-enumeration reverse check --------------------------
# operations.apply.guidance defines each closing-step anchor with an
# end-of-line 「锚点 `X`」 marker; rules.tasks must point at that machine-defined
# set, never copy the enumeration — two copies of the same list drift apart.
# Threshold: >= 2 distinct backticked
# guidance-anchor names inside rules.tasks = enumeration.

_ANCHOR_CONFIG_TMPL = """rules:
  tasks:
{tasks_lines}
operations:
  apply:
    guidance:
      - Plan 瘦身（锚点 `Plan/`）
      - 三态时效检查（锚点 `三态时效`）
      - 三轴 review（锚点 `三轴`）
  archive:
    guidance:
      - 归档瘦身
"""


def _anchor_config(tasks_rule: str) -> str:
    tasks_lines = "\n".join(f"    - {ln}" for ln in tasks_rule.splitlines())
    return _ANCHOR_CONFIG_TMPL.format(tasks_lines=tasks_lines)


def test_rules_tasks_enumeration_is_error(tmp_path: Path, monkeypatch) -> None:
    # rules.tasks copying the anchor list (here 3 of the fixture's anchors) is red.
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        _anchor_config(
            "收尾打勾任务 MUST 逐条覆盖八条锚点（`Plan/`、`三态时效`、`三轴`），"
            "每条锚点至少出现在一个任务行。"
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(check_proposal, "CONFIG_YAML", cfg)
    errs = check_proposal.check_config_rules_no_anchor_enumeration()
    assert len(errs) == 1
    assert "rules.tasks" in errs[0]
    assert "Plan/" in errs[0]


def test_rules_tasks_pointer_only_is_ok(tmp_path: Path, monkeypatch) -> None:
    # The pointer wording (`operations.apply.guidance` is not an anchor name)
    # and non-anchor backticked text (`- [ ]`) stay green.
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        _anchor_config(
            "写 tasks.md 时收尾打勾任务 MUST 逐条覆盖 `operations.apply.guidance` "
            "锚点标记定义的全集；每条锚点至少出现在一个 `- [ ]`/`- [x]` 行。"
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(check_proposal, "CONFIG_YAML", cfg)
    assert check_proposal.check_config_rules_no_anchor_enumeration() == []


def test_rules_tasks_single_anchor_mention_is_ok(tmp_path: Path, monkeypatch) -> None:
    # One legitimate backticked anchor reference is not an enumeration: the
    # threshold is >= 2 distinct guidance anchors.
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        _anchor_config("tasks.md 在收尾前 MUST 有一条按 `三轴` 的 review 任务。"),
        encoding="utf-8",
    )
    monkeypatch.setattr(check_proposal, "CONFIG_YAML", cfg)
    assert check_proposal.check_config_rules_no_anchor_enumeration() == []


def test_rules_tasks_section_absent_is_ok(tmp_path: Path, monkeypatch) -> None:
    cfg = tmp_path / "config.yaml"
    cfg.write_text("rules:\n  proposal:\n    - x\n", encoding="utf-8")
    monkeypatch.setattr(check_proposal, "CONFIG_YAML", cfg)
    assert check_proposal.check_config_rules_no_anchor_enumeration() == []


def test_real_repo_rules_tasks_is_pointer_only() -> None:
    # The live config.yaml points at the anchor set and never copies it.
    assert check_proposal.check_config_rules_no_anchor_enumeration() == []


def test_main_rules_tasks_enumeration_is_error(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    monkeypatch.setattr(check_proposal, "CHANGES_DIR", tmp_path / "changes")
    monkeypatch.setattr(check_proposal, "ARCHIVE_DIR", tmp_path / "changes" / "archive")
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        _anchor_config("收尾打勾任务 MUST 覆盖（`Plan/`、`三态时效`、`三轴`）。"),
        encoding="utf-8",
    )
    monkeypatch.setattr(check_proposal, "CONFIG_YAML", cfg)
    _make_change(tmp_path, "good", _decision_proposal(["裁决段"]), _valid_tasks())
    assert check_proposal.main() == 1


# --- 机器化判定 section rule -------------------------------------------------


def _mj_change(tmp_path: Path, proposal_extra: str, added: list[str]) -> Path:
    """Change dir with delta specs carrying `added` ADDED requirements and a
    proposal whose tail is `proposal_extra`."""
    change = tmp_path / "changes" / "mj"
    (change / "specs" / "cap").mkdir(parents=True)
    delta = "## ADDED Requirements\n" + "".join(
        f"\n### Requirement: {r}\n\n- text\n" for r in added
    )
    (change / "specs" / "cap" / "spec.md").write_text(delta, encoding="utf-8")
    (change / "proposal.md").write_text(VALID_PROPOSAL + proposal_extra, encoding="utf-8")
    (change / "tasks.md").write_text(_valid_tasks(), encoding="utf-8")
    return change


def _mj_env(tmp_path: Path, monkeypatch, ledger_added: list[str]) -> None:
    (tmp_path / "package.json").write_text('{"scripts": {"check:md": "x"}}', encoding="utf-8")
    scripts_dir = tmp_path / "scripts"
    scripts_dir.mkdir()
    (scripts_dir / "check_gate.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    monkeypatch.setattr(check_proposal, "_ledger_added_entries", lambda: set(ledger_added))


def test_ledger_added_entries_git_failure_returns_empty(tmp_path, monkeypatch) -> None:
    """A failing `git diff` degrades to no additions, never raises. ROOT points
    at a non-git directory so the real `git diff` exits non-zero."""
    monkeypatch.setattr(check_proposal, "ROOT", tmp_path)
    assert check_proposal._ledger_added_entries() == set()


def test_ledger_added_entries_parses_added_ll_numbers(monkeypatch) -> None:
    """The success path collects `### LL-` numbers from the working diff."""
    import subprocess as sp

    class FakeResult:
        stdout = "+### LL-201 new\n context line\n+### LL-202 another\n"

    class FakeSubprocess:
        CalledProcessError = sp.CalledProcessError

        @staticmethod
        def run(*args, **kwargs):
            return FakeResult()

    monkeypatch.setattr(check_proposal, "subprocess", FakeSubprocess)
    assert check_proposal._ledger_added_entries() == {"LL-201", "LL-202"}


def test_machine_judgment_missing_section_when_additions(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(tmp_path, "", ["新规矩"])
    errs = check_proposal.check_machine_judgment(change)
    assert any("机器化判定" in e for e in errs)


def test_machine_judgment_added_requirement_unlisted_is_error(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(tmp_path, "\n## 机器化判定\n- 无\n", ["新规矩"])
    errs = check_proposal.check_machine_judgment(change)
    assert any("新规矩" in e for e in errs)


def test_machine_judgment_line_citing_missing_command_is_error(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(tmp_path, "\n## 机器化判定\n- 新规矩：`pnpm does:not:exist`\n", ["新规矩"])
    errs = check_proposal.check_machine_judgment(change)
    assert any("新规矩" in e for e in errs)


def test_machine_judgment_existing_script_passes(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(tmp_path, "\n## 机器化判定\n- 新规矩：`pnpm check:md`\n", ["新规矩"])
    assert check_proposal.check_machine_judgment(change) == []


def test_machine_judgment_committed_entry_lines_survive(tmp_path, monkeypatch) -> None:
    """After the ledger entry is committed it leaves the working diff, so
    additions is empty; the entry line graded in that earlier run must stay
    and must not be forced back to 无."""
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(tmp_path, "\n## 机器化判定\n- LL-123：`pnpm check:md`\n", [])
    assert check_proposal.check_machine_judgment(change) == []


def test_machine_judgment_empty_section_without_additions_still_needs_wu(
    tmp_path, monkeypatch
) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(tmp_path, "\n## 机器化判定\n\n", [])
    errs = check_proposal.check_machine_judgment(change)
    assert any("无" in e for e in errs)


def test_machine_judgment_scripts_py_passes(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(
        tmp_path, "\n## 机器化判定\n- 新规矩：`scripts/check_gate.py`\n", ["新规矩"]
    )
    assert check_proposal.check_machine_judgment(change) == []


def test_machine_judgment_not_machineable_exit_passes(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(
        tmp_path, "\n## 机器化判定\n- 新规矩：不可机器化：语义判断归 review\n", ["新规矩"]
    )
    assert check_proposal.check_machine_judgment(change) == []


def test_machine_judgment_vague_not_exit_is_error(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(tmp_path, "\n## 机器化判定\n- 新规矩：暂不可机器化\n", ["新规矩"])
    errs = check_proposal.check_machine_judgment(change)
    assert any("新规矩" in e for e in errs)


def test_machine_judgment_empty_reason_is_error(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(tmp_path, "\n## 机器化判定\n- 新规矩：不可机器化：\n", ["新规矩"])
    errs = check_proposal.check_machine_judgment(change)
    assert any("新规矩" in e for e in errs)


def test_machine_judgment_no_additions_writes_none(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(tmp_path, "\n## 机器化判定\n- 无\n", [])
    assert check_proposal.check_machine_judgment(change) == []


def test_machine_judgment_no_additions_missing_none_is_error(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = _mj_change(tmp_path, "\n## 机器化判定\n- 随便一句话\n", [])
    errs = check_proposal.check_machine_judgment(change)
    assert any("机器化判定" in e for e in errs)


def test_machine_judgment_ledger_entry_unlisted_is_error(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, ["LL-999"])
    change = _mj_change(tmp_path, "\n## 机器化判定\n- 无\n", [])
    errs = check_proposal.check_machine_judgment(change)
    assert any("LL-999" in e for e in errs)


def test_machine_judgment_ledger_entry_listed_passes(tmp_path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, ["LL-999"])
    change = _mj_change(tmp_path, "\n## 机器化判定\n- LL-999：不可机器化：环境事实\n", [])
    assert check_proposal.check_machine_judgment(change) == []


def test_machine_judgment_modified_delta_does_not_count(tmp_path: Path, monkeypatch) -> None:
    _mj_env(tmp_path, monkeypatch, [])
    change = tmp_path / "changes" / "mj"
    (change / "specs" / "cap").mkdir(parents=True)
    (change / "specs" / "cap" / "spec.md").write_text(
        "## MODIFIED Requirements\n\n### Requirement: 改过的规矩\n\n- text\n", encoding="utf-8"
    )
    (change / "proposal.md").write_text(
        VALID_PROPOSAL + "\n## 机器化判定\n- 无\n", encoding="utf-8"
    )
    (change / "tasks.md").write_text(_valid_tasks(), encoding="utf-8")
    assert check_proposal.check_machine_judgment(change) == []


def test_machine_judgment_real_repo_change_passes() -> None:
    change = check_proposal.CHANGES_DIR / "machine-rules-over-prose"
    if not (change / "proposal.md").is_file():
        pytest.skip("change archived")
    assert check_proposal.check_machine_judgment(change) == []
