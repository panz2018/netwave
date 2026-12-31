#!/usr/bin/env python3
"""Cross-end verb-set equality gate (spec: api-contract / memory-lifecycle
"unified drop verb", ironclad rule 12 — one name per concept, no alias).

The three generated type artifacts are the user-visible surface; a rename on
one end that fails to propagate shows up here as a drifted method set. This
gate extracts the method names of the `Frequency` and `Touchstone` classes
and the module-level free functions from each artifact, normalizes snake_case
to camelCase (the mechanical mapping, ironclad rule 9 exemption), and
asserts they match the single canonical verb set.

    python3 scripts/check_verbs.py

Rules:
  - Frequency verbs equal on all three ends: {fromF, npoints, drop}
  - Touchstone verbs equal on python and node; the browser equals that set plus
    the registered platform-capability list (factories + data surface + drop)
  - the two stateless free verbs {frequencyUnits, liveCount} are on all three
  - the worker wire: every glue dispatch arm sits in a verb list, every registered
    wire-only arm exists, and every `"verb"` literal the browser shell sends has
    an arm — a rename on one side alone is red (nothing generated connects them)
  - FORBIDDEN: `free`/`release` as a member/function name on any user-visible
    artifact is red (the retired verbs must never resurface)
  - ironclad rule 15 (construction entry): no `pub fn new` in core/src, no
    `#[new]`/`#[napi(constructor)]` in the native bindings, every
    `constructor(` in node/src must be `private` — public construction
    is `fromX` factories only

Run after all three glues are built (the node job's `test:cross` step).
Exit code 1 on any drift. Pure stdlib.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Independent canonical verb sets (a core rename SHOULD trip this gate —
# same tripwire idiom as check_vocab_types.py's CANONICAL vocabulary list).
FREQUENCY_VERBS = {
    "fromF",
    "fromWavelength",
    "f",
    "fScaled",
    "w",
    "unit",
    "wavelength",
    "copy",
    "npoints",
    "drop",
}
FREE_VERBS = {"frequencyUnits", "liveCount"}
# Touchstone instance/static verbs (excl. the constructor): the four
# factories, the pure-data constructor's data surface, the name pipeline, and
# the unified drop verb (memory-lifecycle spec — drop() on all three ends).
TOUCHSTONE_VERBS = {
    "fromData",
    "fromText",
    "fromBytes",
    "fromFile",
    "fromUrl",
    "s",
    "z",
    "y",
    "g",
    "h",
    "f",
    "z0",
    "setZ0",
    "setPortZ0",
    "nports",
    "npoints",
    "name",
    "comments",
    "version",
    "parameter",
    "data",
    "toText",
    "toBytes",
    "toFile",
    "filenameFromPath",
    "nameFromFilename",
    "nportsFromFilename",
    "drop",
}
# Platform-capability carve-out: a verb only one end's
# shell can honour is REGISTERED here, not faked with an empty shell on the
# ends lacking it. `toWritable` hand-writes a pump loop, which only the browser
# shell may do (node has a global WritableStream too; python has none). The
# browser's set MUST equal the canonical set plus this list; else it is drift.
BROWSER_ONLY_TOUCHSTONE_VERBS = {"toWritable"}
# Wire names the dispatch answers outside the per-namespace glue arms: `drop` is
# intercepted by the handle table before any arm runs.
DISPATCH_INTERCEPTED_VERBS = {"drop"}
# Glue arms that no user-visible verb names: `fromStream`/`toChunks`/`next`
# are hand-written on both sides of the browser shell, `parseFill`/`parseFinish`
# ride a planned parse's scatter list, `setUnit` answers the `unit` setter.
# Nothing generated connects a Rust arm to a JS literal, so the two sides are
# graded against each other: a rename on either one is red here.
WORKER_ONLY_ARMS = {
    "fromStream",
    "toChunks",
    "next",
    "parseFill",
    "parseFinish",
    "setUnit",
}
# Language-native protocol hooks: named per platform
# (py __str__/__repr__/__len__, JS toString), so they are exempt from the
# cross-end verb-set equality — the unified display string they produce is
# pinned by the per-end display-string tests instead.
PROTOCOL_HOOKS = {"toString", "str", "repr", "len"}
# Retired verbs: must never appear as a name on any user-visible surface.
FORBIDDEN = {"free", "release", "writeTouchstone"}
# Output verbs take the `to*` prefix (paired with the read side's `from*`);
# a `write*` verb on any user-visible surface is red. Graded on the extracted
# verb sets (instance + static).
FORBIDDEN_OUTPUT_PREFIX = "write"

PYI = ROOT / "python" / "netwave" / "_netwave.pyi"
NODE_DTS = ROOT / "node" / "dist" / "index.node.generated.d.mts"
BROWSER_DTS = ROOT / "browser" / "dist" / "index.browser.d.mts"
# The wasm glue is the raw wasm-bindgen output: the single generic `call` is
# the ONLY dispatch entry, plus the `register_resources` start hook (a
# registration entry, not a verb — wasm-bindgen exports the `start` fn by name
# regardless of Rust visibility), and the wasm-pack generated init/default. The
# `FrequencyUnit`/`WavelengthUnit` enums cross to the browser as build-time
# generated values (values.generated.mjs), never as wasm exports. Any per-verb
# `#[wasm_bindgen]` export reappearing here is the relapse this pin detects.
WASM_GLUE_DTS = ROOT / "browser" / "dist" / "wasm" / "netwave_browser.d.ts"
WASM_GLUE_EXPORTS = {"call", "register_resources"}
# The worker wire's two hand-written sides, graded against each other: the glue's
# dispatch arms and the browser shell's `call(handle, "verb", [args])` literals.
TOUCHSTONE_GLUE = ROOT / "browser" / "src" / "touchstone_glue.rs"
FREQUENCY_GLUE = ROOT / "browser" / "src" / "frequency_glue.rs"
BROWSER_SHELL = ROOT / "browser" / "src" / "index.browser.ts"
# The build-time generated values file: the shared constants plus the two
# vocabulary enums (member name -> declaration-order ordinal).
VALUES_GENERATED = ROOT / "browser" / "dist" / "values.generated.mjs"
VOCAB_ENUMS = {"FrequencyUnit", "WavelengthUnit"}

# Freshness of the graded surface: the verb sets come from build artifacts and
# `pnpm test:cross` only probes that they exist (it never rebuilds them), so a
# source edit that skips the rebuild makes this gate grade the previous
# surface -- a verb added in `browser/src/index.browser.ts` would pass unseen
# until some later build refreshed the declaration. Each artifact is therefore
# compared against the newest source that generates it; equal timestamps are
# fresh (a build may land in the same clock tick as the edit).
FRESHNESS = (
    (PYI, ("python/src",), {"rs"}, "bash python/scripts/build.sh"),
    (NODE_DTS, ("node/src",), {"rs"}, "pnpm test:node"),
    (BROWSER_DTS, ("browser/src",), {"ts", "rs"}, "pnpm -C browser build"),
)


def camel(name: str) -> str:
    """snake_case -> camelCase (the mechanical cross-end mapping)."""
    parts = name.split("_")
    return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])


def strip_comments(src: str) -> str:
    src = re.sub(r"/\*[\s\S]*?\*/", "", src)
    return re.sub(r"//.*$", "", src, flags=re.MULTILINE)


def class_block(code: str, name: str) -> str:
    """The body of `class Name { ... }` (brace-balanced) from TS d.ts."""
    match = re.search(r"class\s+" + re.escape(name) + r"\b", code)
    if not match:
        raise ValueError(f"class {name} not found")
    start = code.index("{", match.start())
    depth = 0
    for i in range(start, len(code)):
        if code[i] == "{":
            depth += 1
        elif code[i] == "}":
            depth -= 1
            if depth == 0:
                return code[start : i + 1]
    raise ValueError(f"unbalanced class {name}")


def ts_class_verbs(src: str, name: str) -> set:
    """Method names of a TS class: `name(`, `static name(`, and accessor
    `get/set name(` (normalized to the property name), minus the constructor
    and the language-native protocol hooks."""
    code = strip_comments(src)
    block = class_block(code, name)
    verbs = set(re.findall(r"\bstatic\s+([A-Za-z_]\w*)\s*\(", block))
    verbs |= set(re.findall(r"^\s+([A-Za-z_]\w*)\s*\(", block, flags=re.MULTILINE))
    # accessors: `get f(` / `set unit(` -> the property name (the plain
    # regex above does not match them: `get` is followed by the name).
    verbs |= set(re.findall(r"^\s+(?:get|set)\s+([A-Za-z_]\w*)\s*\(", block, flags=re.MULTILINE))
    return {camel(v) for v in verbs if v != "constructor" and camel(v) not in PROTOCOL_HOOKS}


def py_class_verbs(src: str, name: str) -> set:
    """Method names of a pyclass: `def name(` under `class Name`, minus
    `__new__` (the constructor). The block ends at the next dedented line."""
    lines = src.split("\n")
    cls = re.compile(r"^class\s+" + re.escape(name) + r"\b")
    start = next((i for i, line in enumerate(lines) if cls.match(line)), None)
    if start is None:
        raise ValueError(f"class {name} not found")
    verbs = set()
    for line in lines[start + 1 :]:
        member = re.match(r"^ {4}def\s+([A-Za-z_]\w*)\s*\(", line)
        # skip the constructor and the dunder protocol hooks (__str__/
        # __repr__/__len__: exempt from verb equality).
        if member and not member.group(1).startswith("__"):
            verbs.add(camel(member.group(1)))
        elif line.strip() == "" or line.startswith("    ") or line.startswith("@"):
            continue
        else:
            break
    return verbs


def ts_free_verbs(src: str) -> set:
    """Module-level exported function/const names (the free verbs)."""
    code = strip_comments(src)
    names = set(re.findall(r"^export declare function\s+([A-Za-z_]\w*)", code, flags=re.MULTILINE))
    names |= set(re.findall(r"^export declare const\s+([A-Za-z_]\w*)", code, flags=re.MULTILINE))
    return {camel(n) for n in names}


def wasm_glue_exports(src: str) -> set:
    """Top-level export names of the wasm-bindgen glue d.ts. wasm-bindgen
    emits plain `export function`/`export class` (no `declare`); the wasm-pack
    init (`export default` / `export function initSync`) is tool-generated and
    excluded; everything else MUST be the single `call` and the
    `register_resources` start hook."""
    code = strip_comments(src)
    names = set(re.findall(r"^export function\s+([A-Za-z_]\w*)", code, flags=re.MULTILINE))
    names |= set(re.findall(r"^export enum\s+([A-Za-z_]\w*)", code, flags=re.MULTILINE))
    names |= set(re.findall(r"^export class\s+([A-Za-z_]\w*)", code, flags=re.MULTILINE))
    names |= set(re.findall(r"^export const\s+([A-Za-z_]\w*)", code, flags=re.MULTILINE))
    return names - {"init", "initSync"}


def py_free_verbs(src: str) -> set:
    """Module-level `def name(` at column 0 (the free verbs)."""
    return {camel(m) for m in re.findall(r"^def\s+([A-Za-z_]\w*)\s*\(", src, flags=re.MULTILINE)}


def glue_arms(src: str) -> set:
    """Dispatch arm names of a browser glue module: its `"name" =>` match arms.
    Arms never reach the generated `.d.mts`, so this is the only way to grade
    them against the literals the shells send."""
    return {camel(m) for m in re.findall(r'"([a-z][A-Za-z0-9_]*)"\s*=>', strip_comments(src))}


def shell_call_verbs(src: str) -> set:
    """Method literals a TS shell sends: every `call(..., "verb", [args])`. The
    resident worker's template names no verb (fixed-template rule), so the shells
    hold every hand-written verb literal on the JS side."""
    return {camel(m) for m in re.findall(r'"([A-Za-z][A-Za-z0-9]*)"\s*,\s*\[', strip_comments(src))}


def read(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"generated artifact missing: {path} (rebuild it)")
    return path.read_text(encoding="utf-8")


def check_napi_int_types(root: Path) -> list[str]:
    """Return errors for napi signatures using `usize`/`isize`: napi maps them
    to JS `bigint` while wasm/Python expose `number`/`int`, breaking cross-end
    type parity. Cross-end integers are `u32`. Only the signature (params and
    return type) is graded — `as usize` casts inside bodies stay legal."""
    errors: list[str] = []
    node_src = root / "node" / "src"
    if not node_src.is_dir():
        return errors
    sig = re.compile(
        r"#\[napi[^\]]*\]\s*(?:#\[[^\]]*\]\s*)*pub fn\s+\w+\s*\(([^)]*)\)\s*"
        r"(?:->\s*([^{]*?))?\s*\{"
    )
    for path in sorted(node_src.rglob("*.rs")):
        code = strip_comments(path.read_text(encoding="utf-8"))
        for match in sig.finditer(code):
            signature = f"{match.group(1)} {match.group(2) or ''}"
            hit = re.search(r"\b(?:usize|isize)\b", signature)
            if hit:
                errors.append(
                    f"VERBS: napi signature in {path} uses {hit.group(0)} — "
                    "napi maps it to bigint, breaking cross-end parity; use u32"
                )
    return errors


def _newest_source(root: Path, dirs: tuple[str, ...], suffixes: set[str]) -> Path | None:
    newest: Path | None = None
    for name in dirs:
        for src in sorted((root / name).rglob("*")):
            if src.suffix.lstrip(".") not in suffixes or not src.is_file():
                continue
            if newest is None or src.stat().st_mtime > newest.stat().st_mtime:
                newest = src
    return newest


def check_artifact_freshness(root: Path) -> list[str]:
    """Errors when a graded artifact predates the source that generates it."""
    errors: list[str] = []
    for artifact, dirs, suffixes, rebuild in FRESHNESS:
        built = root / artifact.relative_to(ROOT)
        if not built.is_file():
            continue  # main() reports a missing artifact together with its builder
        newest = _newest_source(root, dirs, suffixes)
        if newest is None:
            continue  # nothing to compare against (a checkout without sources)
        if built.stat().st_mtime < newest.stat().st_mtime:
            rel = newest.relative_to(root)
            errors.append(
                f"STALE ARTIFACT: {artifact.relative_to(ROOT)} predates {rel} "
                f"-- rebuild it with: {rebuild}"
            )
    return errors


def expected_touchstone(end: str) -> set:
    """The Touchstone verb set one end MUST land: the canonical set, plus the
    REGISTERED platform-capability list on the browser alone. A verb only one
    platform honours is listed here, never faked as an empty shell elsewhere."""
    if end == "browser":
        return TOUCHSTONE_VERBS | BROWSER_ONLY_TOUCHSTONE_VERBS
    return set(TOUCHSTONE_VERBS)


def touchstone_drift(end: str, got: set) -> list[str]:
    """Errors when an end's Touchstone set is not `expected_touchstone(end)`: one
    verb more or one less than the registered list is drift in both directions."""
    want = expected_touchstone(end)
    if got == want:
        return []
    return [f"VERBS: {end}.Touchstone {sorted(got)} != {sorted(want)}"]


def check_worker_wiring(glue_sources: list[str], shell_sources: list[str]) -> list[str]:
    """Errors when the two hand-written sides of the worker wire disagree: a glue
    arm no list registers, a registered wire arm that disappeared, or a shell
    literal no arm answers (the silent rename on one side this pin exists for)."""
    arms = set().union(*(glue_arms(src) for src in glue_sources))
    registered = (
        FREQUENCY_VERBS
        | TOUCHSTONE_VERBS
        | FREE_VERBS
        | BROWSER_ONLY_TOUCHSTONE_VERBS
        | PROTOCOL_HOOKS
        | WORKER_ONLY_ARMS
    )
    errors: list[str] = []
    if arms - registered:
        errors.append(
            f"ARMS: glue arm(s) {sorted(arms - registered)} are in no verb list — register a "
            "wire-only arm in WORKER_ONLY_ARMS, a user-visible one in the canonical verb set"
        )
    if WORKER_ONLY_ARMS - arms:
        errors.append(
            f"ARMS: registered wire arm(s) {sorted(WORKER_ONLY_ARMS - arms)} have no glue arm "
            "— drop the entry or restore the arm"
        )
    called = set().union(*(shell_call_verbs(src) for src in shell_sources))
    if called - arms - DISPATCH_INTERCEPTED_VERBS:
        errors.append(
            f"ARMS: shells call {sorted(called - arms - DISPATCH_INTERCEPTED_VERBS)} that no "
            "glue arm answers"
        )
    return errors


def main() -> int:
    stale = check_artifact_freshness(ROOT)
    if stale:
        for err in stale:
            print(err, file=sys.stderr)
        return 1

    try:
        pyi = read(PYI)
        node = read(NODE_DTS)
        browser = read(BROWSER_DTS)
    except (FileNotFoundError, ValueError) as exc:
        print(f"VERBS: {exc}", file=sys.stderr)
        return 1

    ends = {
        "python": {
            "Frequency": py_class_verbs(pyi, "Frequency"),
            "Touchstone": py_class_verbs(pyi, "Touchstone"),
            "free": py_free_verbs(pyi),
        },
        "node": {
            "Frequency": ts_class_verbs(node, "Frequency"),
            "Touchstone": ts_class_verbs(node, "Touchstone"),
            "free": ts_free_verbs(node),
        },
        "browser": {
            "Frequency": ts_class_verbs(browser, "Frequency"),
            "Touchstone": ts_class_verbs(browser, "Touchstone"),
            "free": ts_free_verbs(browser),
        },
    }

    bad = 0

    # Frequency verbs equal on all three ends.
    for end, verbs in ends.items():
        if verbs["Frequency"] != FREQUENCY_VERBS:
            got = sorted(verbs["Frequency"])
            print(f"VERBS: {end}.Frequency {got} != {sorted(FREQUENCY_VERBS)}")
            bad += 1

    # Touchstone verbs: python and node equal the canonical set exactly; the
    # browser equals it plus the REGISTERED platform-capability list: a verb only
    # one platform honours is listed, never an empty shell on the ends without it.
    for end, verbs in ends.items():
        for error in touchstone_drift(end, verbs["Touchstone"]):
            print(error)
            bad += 1

    # Output-verb family: no `write*` verb on any user-visible surface.
    for end, groups in ends.items():
        for cls, verbs in groups.items():
            for verb in sorted(verbs):
                if verb.startswith(FORBIDDEN_OUTPUT_PREFIX):
                    print(f"VERBS: {end}.{cls} output verb {verb!r} uses the retired write* family")
                    bad += 1

    # The two stateless free verbs are on all three ends.
    for end, verbs in ends.items():
        if not FREE_VERBS <= verbs["free"]:
            print(f"VERBS: {end} free missing {sorted(FREE_VERBS - verbs['free'])}")
            bad += 1

    # FORBIDDEN retired verbs must never resurface as a name.
    for label, src in (("python .pyi", pyi), ("node .d.mts", node), ("browser .d.mts", browser)):
        code = strip_comments(src)
        for verb in FORBIDDEN:
            hit = re.search(r"\b(?:def|function|const|static)\s+" + re.escape(verb) + r"\b", code)
            if hit:
                print(f"VERBS: FORBIDDEN verb {verb!r} on {label}: {hit.group(0)}")
                bad += 1

    # The wasm glue export set is pinned: the single generic `call` plus the
    # start hook — no per-verb entry may reappear (relapse detector).
    try:
        glue = read(WASM_GLUE_DTS)
    except FileNotFoundError as exc:
        print(f"VERBS: {exc}", file=sys.stderr)
        return 1
    got = wasm_glue_exports(glue)
    if got != WASM_GLUE_EXPORTS:
        extra = sorted(got - WASM_GLUE_EXPORTS)
        missing = sorted(WASM_GLUE_EXPORTS - got)
        print(
            f"VERBS: wasm glue exports {sorted(got)} != {sorted(WASM_GLUE_EXPORTS)}"
            f" (extra={extra} missing={missing})"
        )
        bad += 1

    # The worker wire: the glue's dispatch arms and the shells' hand-written
    # literals must name the same verbs — no generated artifact connects them.
    arms_in = [TOUCHSTONE_GLUE, FREQUENCY_GLUE]
    shells_in = [BROWSER_SHELL]
    absent = [path for path in (*arms_in, *shells_in) if not path.is_file()]
    if absent:
        print(f"VERBS: worker wire source missing: {absent}", file=sys.stderr)
        return 1
    for error in check_worker_wiring(
        [path.read_text(encoding="utf-8") for path in arms_in],
        [path.read_text(encoding="utf-8") for path in shells_in],
    ):
        print(error)
        bad += 1

    # The two vocabulary enums live in the build-time generated values file
    # (their only browser home).
    try:
        values = read(VALUES_GENERATED)
    except FileNotFoundError as exc:
        print(f"VERBS: {exc}", file=sys.stderr)
        return 1
    for enum in sorted(VOCAB_ENUMS):
        if not re.search(r"^export const " + re.escape(enum) + r"\s*=\s*\{", values, re.MULTILINE):
            print(f"VERBS: {VALUES_GENERATED.name} missing enum {enum}")
            bad += 1

    # Construction entry: public construction is `fromX` factories only.
    # The gate scans the SOURCE (not the generated d.ts):
    # core has no `pub fn new`, the native bindings have no `#[new]` /
    # `#[napi(constructor)]`, and every `constructor(` in the TS shells is
    # `private` (the @internal handle-wrap is not a public entry).
    src_gates = [
        ("core/src", ROOT / "core" / "src", r"\bpub fn new\s*[<(]"),
        ("python/src", ROOT / "python" / "src", r"#\[new\]"),
        (
            "node/src",
            ROOT / "node" / "src",
            r"#\[napi\(constructor\)\]",
        ),
    ]
    for label, folder, pattern in src_gates:
        regex = re.compile(pattern)
        for path in sorted(folder.rglob("*.rs")):
            code = strip_comments(path.read_text(encoding="utf-8"))
            hit = regex.search(code)
            if hit:
                print(f"VERBS: construction — {label} has {hit.group(0)!r} ({path})")
                bad += 1
    for error in check_napi_int_types(ROOT):
        print(error)
        bad += 1
    for path in sorted((ROOT / "node" / "src").rglob("*.ts")):
        code = strip_comments(path.read_text(encoding="utf-8"))
        for match in re.finditer(r"^\s*(private\s+)?constructor\(", code, flags=re.MULTILINE):
            if not match.group(1):
                print(f"VERBS: construction — {path} has a non-private constructor")
                bad += 1

    if bad:
        print(f"VERBS: {bad} drift(s) across the three artifacts")
        return 1
    print(
        f"verbs OK: Frequency={sorted(FREQUENCY_VERBS)} "
        f"Touchstone={sorted(TOUCHSTONE_VERBS)} "
        f"free={sorted(FREE_VERBS)} construction=fromX-only, no free/release"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
