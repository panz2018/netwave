# scripts/versions — version consistency gate & freshness check

Version pins live in the files that carry them (`rust-toolchain.toml`,
`.python-version`, `pyproject.toml`, `package.json`,
`.github/workflows/ci.yml`, lockfiles) — those files are the single source
of truth; prose docs point at paths instead of copying numbers. This domain
holds the two tools that police those pins: an offline rule gate and a
networked freshness report. Spec:
[dependency-upgrade](../../openspec/specs/dependency-upgrade/spec.md).

Facades only assemble inputs, select checks, and aggregate the exit code;
judgement lives in `lib/` — read the modules for their current roles. Unit
tests: `scripts/tests/versions/` (offline
fixtures plus swapped-out network/subprocess helpers — tests never reach the
network; an autouse guard in `scripts/tests/conftest.py` enforces this;
wired into `pnpm check:py`, which CI runs via `pnpm check`; discovery is
`testpaths` in root `pyproject.toml`). This domain's line coverage is held
at a 100% floor by `[tool.coverage]` in root `pyproject.toml` (scope and
threshold defined only there; `check:py` carries no `--cov` flags).

## Exit codes

`check_versions.py`: 0 = all laws hold, 1 = violations (each printed as
`::error::` on stderr). `check_outdated.py` is itself a gate: it exits
non-zero while any LAG remains, SKIP (unreachable source) never counts, and
FAILED is reserved for real errors — the full contract is the
[dependency-upgrade spec requirement「过期体检命令」](../../openspec/specs/dependency-upgrade/spec.md#requirement-过期体检命令)
and the script itself.

## Usage (from repo root)

```bash
uv run python scripts/versions/check_versions.py   # offline gate (also: pnpm check:meta)
uv run python scripts/versions/check_outdated.py   # networked freshness (also: pnpm check:outdated)
```

Both run in the root uv tooling project (`pyproject.toml` / `uv.lock` at the
repo root); no global Python packages required.

`check:outdated` runs automatically as the last task of every OpenSpec
apply (wired in `openspec/config.yaml`); the LAGs it reports are
pre-authorized upgrades per the dependency-upgrade spec. A tool the repo
pins through a mechanism that applies automatically (pnpm `packageManager`
via corepack, rustc `rust-toolchain.toml` via rustup) is upgraded by
editing that pin file — the pin, not the machine, is its source of truth.
A tool with no auto-applied repo pin (node, npm, openspec, uv, wasm-pack…)
is upgraded on the host: `npm install -g` / `cargo install` / re-downloaded
tarball, and for node `nvm install <latest> --reinstall-packages-from=<old>`
followed by `nvm alias default <latest>` so a freshly opened terminal uses
the new version with its global packages migrated (`.nvmrc` alone does not
auto-apply — nvm does not read it unless a cd hook is installed). Repo
pins first, then global CLIs, each gated. After digesting, re-run
`pnpm check:outdated` until it exits 0 (SUMMARY back to zero) — that zero is
what marks the digest step done; leftover LAGs make the command exit non-zero.
It can also be run by hand any time.

## Registering a version restriction

`restrictions.json` (this directory) is the single carrier of bad-version
facts: which exact versions are unusable, and why. It is consumed by
`check_outdated.py` only — never by a CI gate; correctness stays with the
builds and tests that catch an unregistered bad version.

Register only what you have actually run and seen fail. An untested version
or combination MUST NOT be recorded (a record is a measurement, not a guess),
and records are append-only — never delete one, even after the upstream fix.

1. Reproduce the failure and keep the command + exit code, e.g.
   `pnpm -C typescript build` → rc 1 with `typescript@X` and
   `tsdown@Y` installed.
2. Append a record to `scripts/versions/restrictions.json`:

   ```json
   {
     "restrictions": [
       {
         "reason": "one sentence: what breaks and where",
         "combos": [{ "npm:typescript": "7.0.2", "npm:tsdown": "0.23.0" }]
       }
     ]
   }
   ```

   - `reason` — one sentence, shared by every combo listed under it.
   - `combos` — every combination you actually tested and saw fail under that
     reason. One package per combo is fine (a package's own bug); N packages
     is the same shape (a pairing bug). Combos within a record are OR'd; the
     packages inside one combo are AND'd, so untested cross products stay
     allowed.
   - Package names carry an ecosystem prefix — `npm:` / `cargo:` / `pypi:` —
     because names collide across ecosystems (`numpy` is both a PyPI package
     and a Rust crate).
   - Runtime/tool pins join combos under prefixed names too
     (`pypi:python`, `cargo:rustc`), at the pin's own granularity (CPython
     minor): write every party of a measured runtime×library incompatibility
     into one combo, e.g.
     `{ "pypi:python": "3.16", "pypi:numpy": "2.3.0" }`.
   - Versions are the exact ones you tested. Ranges (`^`, `>=`, `*`) are
     rejected by the loader.
   - A bad version of a machine-wide CLI or tarball tool (node, openspec,
     wasm-pack — not tracked by this repo's lockfiles/pins) goes in the
     lessons-learned ledger, **not** here: `restrictions.json` only carries
     combos this repo's peers can form, and a name the freshness probe
     never matches would sit dead.

3. Tighten the pin in the manifest that carries it, same round: raise the
   lower bound of the existing range and keep its style (`^0.23.0` →
   `^0.23.2`). Never switch to `>=` and never add an upper bound the range
   did not have — that would widen the untested surface.
4. Verify: `pnpm check:outdated` prints a `SKIP <reason>` line for the
   package and advertises a target below the recorded version; the failing
   combination is gone from `pnpm install` output.
