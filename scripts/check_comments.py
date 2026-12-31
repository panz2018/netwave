#!/usr/bin/env python3
"""Gate: code comments must state current usage facts only.

Code is user-facing documentation. Its comments (line comments plus
rustdoc/docstring/JSDoc) MUST describe the current contract -- what it does,
why, and under what conditions -- and MUST NOT carry development-process
information:

- change names (directory names under openspec/changes/ and its archive/,
  with the YYYY-MM-DD- prefix stripped);
- roadmap stage words (a Chinese stage word followed by a digit, English
  `stage N` / `phase-N` / `phase N`, plus words meaning "an unfinished
  temporary shell" or "arrives later");
- discussion codenames and archaeology narration ("replaces X", "no longer",
  "deviation filed", Chinese 曾经/曾名/已删除/旧名, a backtick kebab token);
- pointers to development documents (`spec: <capability>`, `LL-NNN`,
  iron-rule numbers, `openspec/`, `Plan/`): a reader of code never needs to
  open a planning document in order to use the API.

History is traced through git log, not through comments.

The change-name pattern list is generated dynamically from the filesystem so
a new change is covered without editing this script. Names that are also live
spec capability names (e.g. `frequency-unit`) are ordinary vocabulary in code,
not archaeology; a backtick kebab token earns that exclusion plus every real
identifier and file name found outside comments (scripts/tests/ bait excluded).

A second, independent check enforces the language-zone rule: every line (not
only comments) of the scanned files MUST be free of CJK ideographs, since code,
config, and CI step bodies are English-zone. The only exemptions are the gate's
own source (scripts/check_*.py) and self-test (scripts/tests/), whose Chinese is
functional (banned-word patterns, error strings, probe fixtures), and files in a
Chinese-zone directory (openspec/, Plan/). There is no spec-title exemption: a
code comment never earns Chinese by citing a spec. Fullwidth punctuation is out
of scope.

Scanned: comments in .rs/.py/.ts sources and .yml/.yaml/.toml configs.
Markdown is covered by scripts/check_md.py, the developer-documentation gate.
File-level exemptions (whitelist, nothing else is exempt): pnpm-lock.yaml
(generated), .openspec.yaml under openspec/changes/archive/ (frozen history),
openspec/config.yaml (its path references are the functional meaning of
workflow instructions, not development leakage), and build directories.

Run from repo root:

    python3 scripts/check_comments.py

Exit code 1 on any violation.
"""

import os
import re
import sys
from glob import glob

STAGE_WORDS = re.compile(r"阶段\s*[0-9]|stage [0-9]|phase[- ][0-9]|\bskeleton\b|arrives with")

# Pointers into development documents: reading the code must never require
# opening a spec, ledger, or planning document.
DEV_DOC_POINTERS = re.compile(
    r"spec: |LL-[0-9]+|铁律[一二三四五六七八九十]+"
    r"|ironclad rule \d+|\brule[- ]?\d+\b|openspec/|Plan/"
)

# Archaeology narration: describes a transition from a previous state instead
# of the current contract. Chinese forms carry the same leakage; the fixed term
# 旧名清零 names a grading criterion, so only that term keeps its retired-name word.
ARCHAEOLOGY = re.compile(r"replaces X|no longer|deviation filed", re.IGNORECASE)
CJK_ARCHAEOLOGY = re.compile(r"曾经|曾名|曾用|原本|已改名|已删除|历史上|旧名(?!清零)")

# Run identifiers: a CI run number is only ever a development-process pointer.
CI_RUN = re.compile(r"CI run [0-9]{6,}")

# Date attribution: a re-enable/calibration date explains why a value is what
# it is today. A bare date (a version string, a data value) is not attribution,
# so the verb prefix is required.
DATE_ATTRIBUTION = re.compile(
    r"Re-enabled [0-9]{4}-[0-9]{2}-[0-9]{2}|重新启用 [0-9]{4}-[0-9]{2}-[0-9]{2}|已标定"
)

# Discussion codenames: decision numbers only make sense inside the document
# that defines them, and so does a backtick-wrapped kebab token quoting a
# proposal keyword. Real identifiers and file names pass (see non_comment_text).
DECISION_CODENAME = re.compile(r"design decision [0-9]+|design D[0-9]+", re.IGNORECASE)
HYPHEN_CODENAME = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`")

COMMENT_PREFIXES = ("//", "///", "//!", "#", "/*", "*/", "* ", "--")

# CJK gate: every line (not only comments) of the scanned suffixes, exempting
# only the gate's own sources/self-tests and Chinese-zone directories.
CJK = re.compile(r"[\u4e00-\u9fff]")

EXEMPT_DIRS = (
    "node_modules",
    "target",
    "target-wasm",
    "target-wasm-cov",
    "dist",
    ".venv",
    ".git",
    ".claude",
    ".pytest_cache",
    "coverage",
    "tmp",
)

# Files skipped entirely: generated artifacts, frozen history, and the workflow
# config whose path references are instruction semantics rather than leakage.
EXEMPT_FILES = (
    "pnpm-lock.yaml",
    "openspec/config.yaml",
)

ARCHIVE_DIR = "openspec/changes/archive/"

SCAN_SUFFIXES = ("rs", "py", "ts", "yml", "yaml", "toml")


def is_exempt(rel: str) -> bool:
    """Match exempt directories by path component, not substring: a substring
    test would exempt `.github/` because it contains `.git`."""
    parts = rel.split("/")
    if any(part in EXEMPT_DIRS for part in parts):
        return True
    if rel in EXEMPT_FILES:
        return True
    if ARCHIVE_DIR in rel and rel.endswith(".openspec.yaml"):
        return True
    return False


def live_spec_names(root: str) -> set[str]:
    """Capability names of live specs: ordinary vocabulary in code, never
    archaeology, so they are excluded from the codename families."""
    return {
        os.path.basename(os.path.dirname(p))
        for p in glob(os.path.join(root, "openspec", "specs", "*", "spec.md"))
    }


def change_names(root: str) -> list[str]:
    """Change directory names, date prefix stripped, minus live spec names."""
    live = live_spec_names(root)
    names = set()
    for base in (
        os.path.join(root, "openspec", "changes"),
        os.path.join(root, "openspec", "changes", "archive"),
    ):
        for entry in os.listdir(base) if os.path.isdir(base) else []:
            if entry in (".gitkeep", "archive") or entry.startswith("."):
                continue
            name = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", entry)
            if name not in live:
                names.add(name)
    return sorted(names)


def is_comment(line: str) -> bool:
    s = line.lstrip()
    return s.startswith(COMMENT_PREFIXES)


def is_hash_lang(rel: str) -> bool:
    """Python and allowlist text treat an inline hash as a comment start,
    unlike the other suffixes which only scan whole comment-prefixed lines."""
    return rel.endswith(".py") or rel.endswith("_allowlist.txt")


def comment_slice(line: str, hash_lang: bool) -> str:
    """Return the comment text to scan, or '' when the line has no comment.

    For hash languages (Python, allowlist text) the comment begins at the
    first hash that is not inside a string literal: a hash whose preceding
    text carries an odd count of unescaped single or double quotes sits inside
    a string and is skipped. Other suffixes keep the whole-line rule."""
    if not hash_lang:
        return line if is_comment(line) else ""
    i = 0
    while True:
        h = line.find("#", i)
        if h == -1:
            return ""
        head = line[:h]
        single = _count_unescaped(head, "'")
        double = _count_unescaped(head, '"')
        if single % 2 == 0 and double % 2 == 0:
            return line[h:]
        i = h + 1


def _count_unescaped(text: str, quote: str) -> int:
    """Count occurrences of `quote` not preceded by a backslash escape."""
    count = 0
    pos = text.find(quote)
    while pos != -1:
        backslashes = 0
        j = pos - 1
        while j >= 0 and text[j] == "\\":
            backslashes += 1
            j -= 1
        if backslashes % 2 == 0:
            count += 1
        pos = text.find(quote, pos + 1)
    return count


def iter_scanned_files(root: str):
    """Yield (path, relpath) for every scannable source/config file.

    os.walk is used instead of glob because glob skips dot-prefixed paths, and
    the scan surface includes .github/workflows/ci.yml and .openspec.yaml.
    scripts/*_allowlist.txt is scanned too: each line is human-readable prose
    that must not carry development-document pointers."""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXEMPT_DIRS)
        for name in sorted(filenames):
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root).replace("\\", "/")
            is_allowlist = rel.startswith("scripts/") and name.endswith("_allowlist.txt")
            if not is_allowlist and not name.endswith(tuple("." + s for s in SCAN_SUFFIXES)):
                continue
            if is_exempt(rel):
                continue
            if "/dist/" in rel or rel.startswith("dist/") or "/generated" in rel:
                continue
            yield path, rel


def is_cjk_whitelist(rel: str) -> bool:
    """The gate's own sources (scripts/check_*.py at the top level) and its
    self-tests (scripts/tests/) carry functional Chinese -- banned-word
    patterns, error strings, and probe fixtures -- so the CJK gate skips them
    entirely. Every other English-zone file is scanned with no exemptions."""
    parts = rel.split("/")
    if rel.startswith("scripts/tests/"):
        return True
    return len(parts) == 2 and parts[0] == "scripts" and parts[1].startswith("check_")


def is_chinese_zone(rel: str) -> bool:
    """openspec/ and Plan/ are Chinese-zone directories: prose there is the
    contract language, so the CJK gate does not scan them."""
    return rel.startswith("openspec/") or rel.startswith("Plan/")


def non_comment_text(root: str) -> str:
    """Every scanned line with its comment removed, plus each scanned path:
    the text where real identifiers and file names live. scripts/tests/ is
    left out because its fixtures quote the markers this gate hunts on purpose,
    so a test fixture can never legalize the codename it is testing."""
    parts = []
    for path, rel in iter_scanned_files(root):
        if rel.startswith("scripts/tests/"):
            continue
        hash_lang = is_hash_lang(rel)
        parts.append(rel)
        with open(path, encoding="utf-8") as f:
            for line in f:
                comment = comment_slice(line, hash_lang)
                parts.append(line[: len(line) - len(comment)] if comment else line)
    return "\n".join(parts)


def main() -> int:
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    names = change_names(root)
    patterns = [re.compile(re.escape(n)) for n in names]
    patterns += [
        STAGE_WORDS,
        DEV_DOC_POINTERS,
        ARCHAEOLOGY,
        CJK_ARCHAEOLOGY,
        CI_RUN,
        DATE_ATTRIBUTION,
        DECISION_CODENAME,
    ]
    live = live_spec_names(root)
    real_names = non_comment_text(root)

    bad = 0
    for path, rel in iter_scanned_files(root):
        hash_lang = is_hash_lang(rel)
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                comment = comment_slice(line, hash_lang)
                if not comment:
                    continue
                for pat in patterns:
                    if pat.search(comment):
                        print(f"STALE REF      {path}:{i} {line.strip()[:70]}")
                        bad += 1
                        break
                else:
                    for token in HYPHEN_CODENAME.findall(comment):
                        if token not in live and token not in real_names:
                            print(f"STALE REF      {path}:{i} {line.strip()[:70]}")
                            bad += 1
                            break

    cjk_bad = 0
    for path, rel in iter_scanned_files(root):
        if is_cjk_whitelist(rel) or is_chinese_zone(rel):
            continue
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                m = CJK.search(line)
                if not m:
                    continue
                print(f"CJK            {m.group(0)} {path}:{i}")
                cjk_bad += 1

    if bad or cjk_bad:
        if bad:
            print(f"check_comments: {bad} stale reference(s) found")
        if cjk_bad:
            print(f"check_comments: {cjk_bad} CJK character(s) in English-zone file(s)")
        return 1
    print("check_comments: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
