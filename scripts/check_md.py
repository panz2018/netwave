#!/usr/bin/env python3
"""Validate markdown: links, anchors, and inline-code spans.

Anchor slugs follow GitHub's rule: lowercase, spaces -> '-', punctuation
dropped, CJK kept. Run from repo root after editing any Markdown:

    python3 scripts/check_md.py

Exit code 1 on any violation. Skips code blocks (links there do not
render) and http(s) URLs.

Checks:
- BROKEN FILE / BAD ANCHOR: link targets and heading anchors.
- OPEN CODE SPAN: a line with an odd number of backticks opens a code
  span that is never closed on the same line. Cross-line spans make
  Prettier drop the continuation line's indentation (it must not add
  spaces inside code content) and render badly on GitHub; close the
  span on one line instead.
- LEDGER SECTION: child READMEs (core/python/typescript/oracle) must
  not carry "Implementation notes" / "Gotchas" headings — those live in
  the lessons-learned ledger (openspec/specs/lessons-learned/). LL gate.
- ARCHIVE LINK: no document may link into openspec/changes/archive/ —
  archived proposals are historical; link the live spec instead. LL gate.
- DECISION TAG: ephemeral decision numbers ("design D1", "（D2）") must
  not leak into live documents or TS sources — reference decisions by
  their heading text instead. LL-033 gate. Archive is frozen history and
  is exempt.
- STAGE WORD: roadmap stage numbers (Chinese stage word + digit, English
  `stage N` / `phase-N` / `phase N`) must not appear in any Markdown —
  live specs, Plan/, archive, and READMEs alike; name content by what it
  is, not by a roadmap position. Zero exemptions (governance meta-rule).
- VERSION TAG: bare roadmap version codenames (`v1`, `v2`, ...) must not
  enter live documents — name scope by content ("public API surface",
  "deferred"), not by a version slot that will be renamed. Dotted
  external-standard versions (`v1.0`, `v1.1`, `v2.x`) and `v8` (the V8
  coverage provider) are legitimate and whitelisted. Archive and the
  lessons-learned ledger are frozen evidence and exempt.
- ARCHIVE PATH: an inline-code path of the form
  `openspec/changes/archive/<name>/` must point at an existing directory
  (renamed archives leave no stale pointers behind).
- SPECS ROUTER: openspec/specs/README.md is the single routing entry for
  every capability spec — each capability directory (one holding a
  spec.md) must be linked there, and every spec link there must resolve
  to an existing capability. Adding or removing a spec without updating
  the router is red.
"""

import os
import re
import sys
import unicodedata
from glob import glob

LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
HEADING = re.compile(r"#{1,6} (.*)")
STAGE_WORDS = re.compile(r"阶段\s*[0-9]|stage [0-9]|phase[- ][0-9]")
ARCHIVE_PATH = re.compile(r"openspec/changes/archive/([A-Za-z0-9._-]+)/?`")
# Bare roadmap codenames ("v1"): banned in live docs. Whitelist: dotted
# external-standard versions (v1.0/v1.1/v2.x — a dot follows) and v8 (V8).
VERSION_TAG = re.compile(r"\bv(?!8\b)\d+\b(?!\.)")


def slug(title: str) -> str:
    out = []
    for ch in title.strip().lower():
        if ch in (" ", "-"):
            out.append("-")
        elif unicodedata.category(ch)[0] in ("L", "N", "M"):
            out.append(ch)
    return "".join(out)


def headings(path: str) -> set[str]:
    hs, in_code = set(), False
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.lstrip().startswith("```"):
                in_code = not in_code
                continue
            if in_code:
                continue
            m = HEADING.match(line)
            if m:
                hs.add("#" + slug(m.group(1)))
    return hs


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    files = sorted(glob(os.path.join(root, "*.md"))) + sorted(
        glob(os.path.join(root, "**", "*.md"), recursive=True)
    )
    cache: dict[str, set[str]] = {}
    bad = 0
    child_readmes = {
        os.path.normpath(p)
        for p in (
            "core/README.md",
            "python/README.md",
            "typescript/README.md",
            "oracle/README.md",
        )
    }
    ledger_heading = re.compile(r"^#{1,6} .*(Implementation notes|Gotchas)")
    # Decision-number tags (D1/D2/...) are ephemeral — they only make
    # sense inside the single document that defines them, and never inside
    # code comments. Reference decisions by heading text.
    decision_tag = re.compile(r"design D\d|[（(]D\d[）)、，,]|按 D\d|见 D\d")
    # TS sources: decision-tag scan only (markdown link/backtick rules
    # do not apply to code; template literals would false-positive).
    # The lessons-learned ledger is exempt: it quotes the violation as
    # evidence (same rationale as the archive exemption).
    ledger = "openspec/specs/lessons-learned/"
    for f in sorted(glob(os.path.join(root, "**", "*.ts"), recursive=True)):
        if "node_modules" in f or ledger in f.replace("\\", "/"):
            continue
        with open(f, encoding="utf-8") as fh:
            for i, line in enumerate(fh, 1):
                if decision_tag.search(line):
                    print(f"DECISION TAG   {f}:{i} {line.rstrip()[:70]}")
                    bad += 1
    for f in files:
        if "/.git/" in f or "node_modules" in f:
            continue
        norm = os.path.normpath(f)
        in_archive = "openspec/changes/archive/" in norm.replace("\\", "/")
        is_child_readme = norm in child_readmes
        in_code = False
        with open(f, encoding="utf-8") as fh:
            for i, line in enumerate(fh, 1):
                if line.lstrip().startswith("```"):
                    in_code = not in_code
                    continue
                if in_code:
                    continue
                # no ephemeral decision-number tags
                # (ledger exempt: it quotes the violation as evidence)
                if (
                    not in_archive
                    and ledger not in norm.replace("\\", "/")
                    and decision_tag.search(line)
                ):
                    print(f"DECISION TAG   {f}:{i} {line.rstrip()[:70]}")
                    bad += 1
                # governance meta-rule: roadmap stage numbers are banned in
                # every Markdown, zero exemptions (archive included)
                if STAGE_WORDS.search(line):
                    print(f"STAGE WORD     {f}:{i} {line.rstrip()[:70]}")
                    bad += 1
                # bare roadmap version codenames (v1/v2/...) are banned in
                # live docs; archive + ledger quote frozen evidence, exempt
                if (
                    not in_archive
                    and ledger not in norm.replace("\\", "/")
                    and VERSION_TAG.search(line)
                ):
                    print(f"VERSION TAG    {f}:{i} {line.rstrip()[:70]}")
                    bad += 1
                # archive pointers in inline code must resolve to a live dir
                for m in ARCHIVE_PATH.finditer(line + "`"):
                    tgt = os.path.normpath(
                        os.path.join(root, "openspec/changes/archive", m.group(1))
                    )
                    if not os.path.isdir(tgt):
                        print(f"ARCHIVE PATH   {f}:{i} {m.group(1)} (no such directory)")
                        bad += 1
                # LL gate: child READMEs must not carry notes/gotchas
                if is_child_readme and ledger_heading.match(line):
                    print(f"LEDGER SECTION {f}:{i} {line.rstrip()[:70]}")
                    bad += 1
                # unclosed inline-code span: odd backtick count outside
                # fences (see module docstring for why this matters)
                if line.count("`") % 2 == 1:
                    print(f"OPEN CODE SPAN {f}:{i} {line.rstrip()[:70]}")
                    bad += 1
                # strip inline-code spans: links there are format templates,
                # not real links (AGENTS.md documents the link syntax inside
                # backticks, so those must not be resolved)
                line = re.sub(r"`+[^`]*`+", "", line)
                for text, target in LINK.findall(line):
                    if target.startswith("http"):
                        continue
                    path, _, anchor = target.partition("#")
                    if path.startswith("~"):
                        path = os.path.expanduser(path)
                    tgt = os.path.normpath(os.path.join(os.path.dirname(f), path)) if path else f
                    if not os.path.exists(tgt):
                        print(f"BROKEN FILE  {f}:{i} [{text}]({target})")
                        bad += 1
                        continue
                    # LL gate: never link into archived change proposals
                    # (documents inside the archive may cross-link freely —
                    # archived history is frozen and self-contained)
                    if "openspec/changes/archive/" in tgt.replace("\\", "/") and not in_archive:
                        print(f"ARCHIVE LINK {f}:{i} [{text}]({target})")
                        bad += 1
                        continue
                    if anchor:
                        if tgt not in cache:
                            cache[tgt] = headings(tgt)
                        if "#" + anchor not in cache[tgt]:
                            print(f"BAD ANCHOR   {f}:{i} [{text}]({target})")
                            bad += 1
    # SPECS ROUTER: the specs router README must route to every capability spec
    # and nothing else (single routing entry; governance meta-rule "spec 路由单入口").
    specs_dir = os.path.join(root, "openspec", "specs")
    router = os.path.join(specs_dir, "README.md")
    caps = sorted(
        os.path.basename(d)
        for d in glob(os.path.join(specs_dir, "*"))
        if os.path.isfile(os.path.join(d, "spec.md"))
    )
    if os.path.isfile(router):
        with open(router, encoding="utf-8") as fh:
            router_text = fh.read()
        for cap in caps:
            if f"]({cap}/spec.md)" not in router_text:
                print(f"SPECS ROUTER {cap}: not routed in openspec/specs/README.md")
                bad += 1
        for m in re.finditer(r"\]\(([^)]*?/spec\.md)\)", router_text):
            tgt = m.group(1)
            if tgt.startswith("http"):
                continue
            cap = tgt.split("/")[-2]
            if cap not in caps:
                print(f"SPECS ROUTER README links missing capability: {tgt}")
                bad += 1
    elif caps:
        print("SPECS ROUTER openspec/specs/README.md missing")
        bad += 1
    print(f"checked {len(files)} files;", "OK" if bad == 0 else f"{bad} broken")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
