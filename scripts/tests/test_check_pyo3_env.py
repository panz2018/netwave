"""Gate tests for check_pyo3_env.py: the guard must speak before the workspace
build dies at `cannot find -lpythonX.Y`, and it must grade the interpreter pyo3
actually resolves (explicit setting first, PATH only as fallback)."""

import runpy
import subprocess
from types import SimpleNamespace

import check_pyo3_env as gate
import pytest


def _runner(answer, returncode=0):
    """A stand-in subprocess.run for one interpreter's sysconfig answer."""

    def run(cmd, **kwargs):
        return SimpleNamespace(returncode=returncode, stdout=answer)

    return run


def _raising(error):
    def run(cmd, **kwargs):
        raise error

    return run


def _touch(tmp_path, name="libpython3.15.so"):
    (tmp_path / name).write_text("", encoding="utf-8")
    return str(tmp_path)


def test_explicit_interpreter_precedence():
    assert gate.explicit_interpreter({"PYO3_PYTHON": "/uv/bin/python"}) == "/uv/bin/python"
    assert gate.explicit_interpreter({"VIRTUAL_ENV": "/venv"}) == "/venv/bin/python"
    assert gate.explicit_interpreter({"CONDA_PREFIX": "/conda"}) == "/conda/bin/python"
    assert gate.explicit_interpreter({}) is None


def test_probe_returns_the_three_sysconfig_fields():
    answer = "libpython3.15.so\nlibpython3.15.a\n/uv/lib\n"

    assert gate.probe("/uv/bin/python", _runner(answer)) == (
        "libpython3.15.so",
        "libpython3.15.a",
        "/uv/lib",
    )


def test_probe_rejects_a_failing_or_unusable_interpreter():
    assert gate.probe("python3", _runner("", returncode=1)) is None
    assert gate.probe("python3", _runner("Python 2.7\n")) is None
    assert gate.probe("gone", _raising(OSError("no such file"))) is None
    assert gate.probe("slow", _raising(subprocess.TimeoutExpired("python3", 30))) is None


def test_resolve_gives_an_explicit_interpreter_no_fallback():
    """A broken VIRTUAL_ENV stays red even though PATH would answer: pyo3 uses
    the explicit interpreter as given, so the guard must not paper over it."""

    def run(cmd, **kwargs):
        if cmd[0] == "/gone/bin/python":
            return SimpleNamespace(returncode=1, stdout="")
        return SimpleNamespace(returncode=0, stdout="libpython3.15.so\n\n/uv/lib\n")

    assert gate.resolve({"VIRTUAL_ENV": "/gone"}, run) == ("/gone/bin/python", None)


def test_resolve_falls_back_to_path_in_pyo3_order():
    def run(cmd, **kwargs):
        if cmd[0] == "python":
            return SimpleNamespace(returncode=1, stdout="")
        return SimpleNamespace(returncode=0, stdout="libpython3.13.so\n\n/usr/lib\n")

    assert gate.resolve({}, run) == ("python3", ("libpython3.13.so", "", "/usr/lib"))
    assert gate.resolve({}, _runner("", returncode=1)) == (None, None)


def test_link_target_accepts_shared_and_static(tmp_path):
    _touch(tmp_path)
    (tmp_path / "libpython3.15.a").write_text("", encoding="utf-8")

    assert (
        gate.link_target(("libpython3.15.so", "", str(tmp_path))) == tmp_path / "libpython3.15.so"
    )
    assert gate.link_target(("", "libpython3.15.a", str(tmp_path))) == tmp_path / "libpython3.15.a"


def test_link_target_rejects_a_missing_file(tmp_path):
    assert gate.link_target(("libpython3.13.so", "", str(tmp_path / "absent"))) is None
    assert gate.link_target(("", "", str(tmp_path))) is None


def test_main_green_names_the_resolved_target(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(gate.sys, "platform", "linux")
    env = {"PYO3_PYTHON": "/uv/bin/python"}

    code = gate.main(env, _runner(f"libpython3.15.so\n\n{_touch(tmp_path)}\n"))

    assert code == 0
    assert "pyo3 link check OK" in capsys.readouterr().out


def test_main_red_prints_the_copy_pasteable_exports(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(gate.sys, "platform", "linux")
    env = {"PYO3_PYTHON": "/usr/bin/python3"}

    code = gate.main(env, _runner("libpython3.13.so\n\n/usr/lib/aarch64-linux-gnu\n"))

    err = capsys.readouterr().out
    assert code == 1
    assert "::error::/usr/bin/python3 has no linkable libpython" in err
    assert 'export PYO3_PYTHON="$VIRTUAL_ENV/bin/python"' in err


def test_main_red_when_no_interpreter_answers(capsys, monkeypatch):
    monkeypatch.setattr(gate.sys, "platform", "linux")

    assert gate.main({}, _runner("", returncode=1)) == 1
    assert "no usable python interpreter" in capsys.readouterr().out


def test_main_skips_off_linux(capsys, monkeypatch):
    monkeypatch.setattr(gate.sys, "platform", "darwin")

    assert gate.main({"PYO3_PYTHON": "/usr/bin/python3"}, _runner("", returncode=1)) == 0
    assert "skipped on darwin" in capsys.readouterr().out


def test_main_reads_the_environment_when_none_is_passed(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(gate.sys, "platform", "linux")
    monkeypatch.setenv("PYO3_PYTHON", "/uv/bin/python")

    code = gate.main(None, _runner(f"libpython3.15.so\n\n{_touch(tmp_path)}\n"))

    assert code == 0
    assert "pyo3 link check OK" in capsys.readouterr().out


def test_script_entry_exits_with_the_gate_verdict(monkeypatch):
    """The `__main__` guard is what a test entry calls, so its exit code is the
    contract with the caller."""
    monkeypatch.setattr(gate.subprocess, "run", _runner("libpython3.15.so\n\n/definitely/absent\n"))
    monkeypatch.setenv("PYO3_PYTHON", "/uv/bin/python")

    with pytest.raises(SystemExit) as excinfo:
        runpy.run_path(gate.__file__, run_name="__main__")

    assert excinfo.value.code == 1
