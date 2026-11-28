"""Coverage-sink gate: each package's test scripts must carry `--coverage`
themselves, so any caller (local bare run, tasks.md, CI, the root aggregator)
gets coverage by default and a bare run cannot hide a branch gap (the #182
drift: tasks.md hand-copied a bare test command while CI ran it with --coverage).
The node end lives in the netwave-node package (test:unit); the browser end lives
in the netwave-browser package (test:unit/test:e2e). The typescript publish shell
is exempt: its test:unit asserts the built package structure (package.json + dist
artifacts), not source, so v8 coverage does not apply. The threshold values stay
in vitest.*.config.ts; this gate only asserts the collection flag is baked into the
package scripts."""

import json

from lib.repository import ROOT

NODE_PKG = ROOT / "node" / "package.json"
BROWSER_PKG = ROOT / "browser" / "package.json"


def test_node_test_scripts_carry_coverage() -> None:
    scripts = json.loads(NODE_PKG.read_text(encoding="utf-8"))["scripts"]
    for name in ("test:unit",):
        assert "--coverage" in scripts[name], f"{name} must bake in --coverage"


def test_browser_test_scripts_carry_coverage() -> None:
    scripts = json.loads(BROWSER_PKG.read_text(encoding="utf-8"))["scripts"]
    for name in ("test:unit", "test:e2e"):
        assert "--coverage" in scripts[name], f"{name} must bake in --coverage"
