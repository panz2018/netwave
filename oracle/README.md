# oracle

Numeric reference and grading for netwave cross-validation. All cross-end
comparison happens here; each binding (core/python/node/browser) only dumps its
own computed results into `tmp/` (gitignored). The tolerance contract, sample
provenance and grader behavior live in the files themselves.

## Run

From the repo root:

```sh
pnpm test:cross
```

Or grade an existing dump directory directly (dumps must already exist):

```sh
python3 oracle/compare_cross.py oracle/tmp
```

All dumps print the resolved absolute path of every file they write, so a
wrong cwd surfaces immediately (`tmp/` must be shared by all four ends).

Comparison tiers and tolerance layering are defined in the governance spec
([project-governance spec](../openspec/specs/project-governance/spec.md)) —
this README only points there, never restates.
