# netwave python binding

PyO3 binding over the Rust core (`../core`): a thin transport that hands numpy a
**borrowed view** of core-allocated memory. The binding never recomputes values
(governance spec rule: bindings only move memory; see
[`openspec/specs/project-governance/spec.md`](../openspec/specs/project-governance/spec.md)).
The public API and encoding contracts live in the code itself.

## Commands

Run from this directory. Any shell that builds the Rust workspace needs pyo3
pointed at this project's uv interpreter: with nothing exported, pyo3 resolves a
distro `python3` instead, and the link step of a Rust test binary dies with
`cannot find -lpythonX.Y` because that interpreter ships no linkable libpython.
`pnpm check:env` grades the same condition — first in `pnpm check`, and ahead of
`pnpm test:rs`, the entry whose chain builds every crate's targets — and prints
these exports when the shell is missing them.

```bash
uv sync                           # create/refresh .venv from uv.lock
export VIRTUAL_ENV="$PWD/.venv"
export PYO3_PYTHON="$VIRTUAL_ENV/bin/python"
export LD_LIBRARY_PATH="$("$PYO3_PYTHON" -c "import sysconfig as s;print(s.get_config_var('LIBDIR'))")${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

uv run maturin develop            # build the extension into .venv
cargo fmt --check                 # format check of this crate's Rust (what CI runs)
cargo fmt                         # auto-fix formatting
cargo clippy -- -D warnings       # lint the Rust binding, warnings are errors
cargo clippy --fix --allow-dirty  # auto-fix lint (review the diff!)
uv run ruff check .               # lint the Python side (tests, config)
uv run ruff format --check .      # format check only (what CI runs)
uv run ruff check --fix .         # auto-fix lint (review the diff!)
uv run ruff format .              # auto-format the Python side
uv run pytest                     # run tests with coverage (scope and 100% floor
                                  # come from [tool.coverage] in pyproject.toml)
```

Coverage scope and the floor are declared once in `pyproject.toml`
(`[tool.coverage.run].source = ["netwave"]`, `[tool.coverage.report].fail_under`);
CI runs the same bare `uv run pytest`, so local and CI grade the same set. The
`[tool.pytest.ini_options]` table is what keeps pytest from inheriting the repo
root's config — without it the root's bare `--cov` would widen this project's
floor to the whole repo.

Ruff config is the repo-root `ruff.toml` (single source of truth covering
`python/` AND `scripts/`; ruff walks up from each file to find it). For the
whole-repo Python gate run root `pnpm check:py` / `pnpm fix:py`.

Cross-binding dump (python side of the four-way comparison; run from the repo
root):

```bash
uv run --project python python python/scripts/dump.py oracle/tmp
```

## Test and build entry scripts

The aggregate entries live in this directory and are called from the repo root
(local `pnpm test:py` and the CI python job both run them, so parameters cannot
drift apart). They probe for `cargo-llvm-cov`/`uv` and print the install command
and fail when one is missing — they never auto-install.

| Script                    | What it does                                                                                                                              |
| ------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `python/scripts/test.sh`  | python test entry: rust-glue coverage chain (`show-env` + `clean --workspace` + maturin develop + pytest + floor) + profraw drain         |
| `python/scripts/build.sh` | python glue build entry: uv sync + maturin develop + stub_gen (with the uv libpython `LD_LIBRARY_PATH` export); called by `test_cross.sh` |
