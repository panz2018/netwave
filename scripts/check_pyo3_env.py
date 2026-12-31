#!/usr/bin/env python3
"""Gate: the interpreter pyo3 resolves has a linkable libpython.

Owned by no package: node builds only its napi crate and browser only the wasm32
target, so neither links libpython, and the python package's own entries run
under `uv run`, which exports its venv. The requirement belongs to any
whole-workspace cargo build — `cargo build --workspace --all-targets` links the
python crate's test binaries against libpython, and pyo3 resolves that
interpreter itself: `PYO3_PYTHON`, else `VIRTUAL_ENV`/`CONDA_PREFIX`, else
`python`/`python3` on PATH. A shell exporting none of them silently picks a
distro interpreter whose package split ships no linkable libpython, and the
build dies at the link step with `cannot find -lpythonX.Y` — minutes after the
cause, naming a linker rather than the missing variable. So this gate is graded
first in `pnpm check` and ahead of the rust test entry, before anything compiles.

The criterion is the linker's own: `-lpythonX.Y` resolves to `LDLIBRARY` or
`LIBRARY` inside `LIBDIR`, which is the directory pyo3 passes as `-L`. A
runtime-only `libpythonX.Y.so.1.0` satisfies the loader but not `-l`, so it does
not count; that is why a distro interpreter without its dev package is red here.

Graded on linux only: macOS links through a framework and Windows through
python.lib, so `LIBDIR` names no linkable file there and this check would be a
false red. The printed fix derives every path from `sysconfig` instead of
quoting a machine-specific one, so it stays correct across hosts and versions.

Usage: pnpm check:env (or python3 scripts/check_pyo3_env.py)
Exit code 1 when pyo3's interpreter has no linkable libpython, 0 otherwise.
"""

import os
import subprocess
import sys
from pathlib import Path

# One probe answers both questions: is this interpreter usable, and where does
# its libpython live. Exactly three lines is the answer contract; anything else
# (a deleted venv path, a python2, a non-executable name) means "no answer".
PROBE = """import sysconfig as s
for key in ("LDLIBRARY", "LIBRARY", "LIBDIR"):
    print(s.get_config_var(key) or "")
"""

# Copy-pasteable fix, the same three exports the python build entry derives:
# pyo3 takes the first two, the third puts that interpreter's lib dir on the
# loader path for running a binary that links libpython. Every path comes from
# sysconfig, so the lines stay correct across hosts and interpreter versions.
_LIBDIR_PROBE = "import sysconfig as s;print(s.get_config_var('LIBDIR'))"
FIX_LINES = (
    'export VIRTUAL_ENV="$PWD/.venv"',
    'export PYO3_PYTHON="$VIRTUAL_ENV/bin/python"',
    'export LD_LIBRARY_PATH="$("$PYO3_PYTHON" -c "' + _LIBDIR_PROBE + '")'
    '${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"',
)


def explicit_interpreter(env):
    """The interpreter pyo3 takes without falling back to PATH, or None."""
    if env.get("PYO3_PYTHON"):
        return env["PYO3_PYTHON"]
    for var in ("VIRTUAL_ENV", "CONDA_PREFIX"):
        if env.get(var):
            return str(Path(env[var]) / "bin" / "python")
    return None


def probe(exe, run):
    """(ldlibrary, library, libdir) for an interpreter that answers, else None."""
    try:
        done = run([exe, "-c", PROBE], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    fields = done.stdout.splitlines() if done.returncode == 0 else []
    if len(fields) != 3:
        return None
    return fields[0], fields[1], fields[2]


def resolve(env, run):
    """(interpreter, answer) the way pyo3 resolves one.

    An explicit interpreter gets no fallback: pyo3 uses it as given and fails
    when it is unusable, so a broken `VIRTUAL_ENV` must be red here too.
    """
    explicit = explicit_interpreter(env)
    if explicit:
        return explicit, probe(explicit, run)
    for exe in ("python", "python3"):
        answer = probe(exe, run)
        if answer is not None:
            return exe, answer
    return None, None


def link_target(answer):
    """The file `-lpythonX.Y` resolves to, or None when neither name exists."""
    ldlibrary, library, libdir = answer
    for name in (ldlibrary, library):
        if name and (Path(libdir) / name).exists():
            return Path(libdir) / name
    return None


def main(env=None, run=subprocess.run):
    if sys.platform != "linux":
        print(f"pyo3 link check skipped on {sys.platform} (linux-only criterion)")
        return 0
    name, answer = resolve(dict(os.environ) if env is None else env, run)
    if answer is None:
        print(f"::error::no usable python interpreter ({name or 'python, python3'})")
        return 1
    target = link_target(answer)
    if target is not None:
        print(f"pyo3 link check OK: {name} -> {target}")
        return 0
    print(f"::error::{name} has no linkable libpython in {answer[2]}")
    print(
        "  the workspace build links it with -lpythonX.Y; point pyo3 at this"
        " repo's uv interpreter, then re-run the build:"
    )
    print("\n".join(FIX_LINES))
    return 1


if __name__ == "__main__":
    sys.exit(main())
