# Proposal

## Why

`scripts/check_comments.py` 的 docstring 声称拦"铁律编号（iron-rule numbers）"，
但 `DEV_DOC_POINTERS` 正则只匹配中文 `铁律[一二三四五六七八九十]+`，英文写法
`ironclad rule 15` / `rule 2` 全漏，导致四端源码、测试与闸门自身共十余处开发文档
指针注释带病上线。同时该文件只扫六类源码/配置后缀、且只把"以 `#`/`//` 等前缀
开头的行"当注释，使 `scripts/*_allowlist.txt` 整类文件与 `.py` 行内注释里的指针
完全不在扫描面内。

## What Changes

- 扩 `DEV_DOC_POINTERS` 正则：除既有中文 `铁律N` 外，新增英文 `ironclad rule \d+`
  与 `\brule[- ]?\d+\b` 两种写法（Q5）。
- 扫描面扩到 `scripts/*_allowlist.txt`（glob，两个 allowlist 一起纳入，Q4/Q10）。
- `.py`/`.txt` 的注释判定从"仅 `#` 开头行"改为"行内 `#` 之后即注释"（Q11）；
  并加单行引号配对检测——`#` 之前未转义 `'`/`"` 任一为奇数即判该 `#` 落在字符串
  字面量内、跳过该行（Q15/Q16）。
- `EXEMPT_DIRS` 加 `tmp`，豁免 `oracle/tmp/` 构建产物（Q14）。
- 清理全部现存英文铁律编号注释/输出串（四端源码、测试、`check_verbs.py` 自身
  注释与 `rule15=` 输出串改 `construction=`，Q9/Q13）。
- `scripts/dead_symbols_allowlist.txt` 的 `liveCount` 行保留 `rule15` 作新闸门
  有效性探针：扩正则后该行先红、清理阶段最后删 `rule15` 转绿，实证闸门生效（Q1/Q6）。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `project-governance`: 「元规则 代码只写使用信息」固定形态标记集第 5 项
  "铁律编号"扩含英文 `ironclad rule N` / `rule N` 写法；扫描文件面与注释判定
  口径同步更新（`.txt` allowlist 纳入、`.py`/`.txt` 行内 `#` 判定 + 引号配对检测）。

## Impact

- 闸门：`scripts/check_comments.py`（正则、扫描面、注释判定、EXEMPT_DIRS）、
  `scripts/tests/test_check_comments.py`（新增探针测试）。
- 被清理文件：`scripts/check_verbs.py`、`browser/src/index.browser.ts`、
  `core/src/touchstone.rs`、`node/src/index.node.ts`、`node/src/lib.rs`、
  `python/src/lib.rs`、`node/test/native.roundtrip.test.ts`、
  `python/tests/test_roundtrip.py`、`python/tests/test_touchstone_class.py`、
  `scripts/dead_symbols_allowlist.txt`（探针行）。
- spec：`openspec/specs/project-governance/spec.md` 元规则段（delta）。
- 引用铁律：铁律十五（构造入口 fromX 工厂）——本 change 只清其"编号指针"注释，
  不改其约束本身。

## Non-goals

- 不做三引号多行字符串的跨行状态检测——单行配对检测已覆盖实际风险，逐行扫描器
  不维护跨行状态（Q16）。
- 不改铁律十五的约束内容，只清代码/配置里指向它的编号指针。
- 不给 `dead_paths_allowlist.txt` 现有内容加任何豁免——实测其除探针外全部干净。

## Prior art

- `scripts/check_comments.py`——现行注释闸门，本 change 在其 `DEV_DOC_POINTERS`
  与扫描逻辑上扩展，非另起炉灶。
- `openspec/specs/project-governance/spec.md`「元规则 代码只写使用信息」——
  固定形态标记集第 5 项即被扩对象。
- `scripts/dead_paths_allowlist.txt`——allowlist 行格式（`<glob> # <reason>`）
  的既有先例，纳入扫描面时沿用其格式契约。

## 专家增补

- 顶尖专家会在扩扫描面前实测"新规则会不会误伤现有内容"：本 change 已实测
  `dead_paths_allowlist.txt` 全部行（含 `(touchstone-core spec)` 但不含
  `spec:`/`rule N`/铁律编号）与 `oracle/tmp/**/version.txt`（纯版本号），
  确认除探针外零误报，故 allowlist 无需额外豁免。
- 顶尖专家会把"行内 `#` 即注释"的字符串误伤风险量化：实测全仓 `.py` 当前无
  "字符串字面量含 `#` 且其后命中被禁标记"的行，故引号配对检测属预防性加固。

## 已定裁决

- `探针保留`：`scripts/dead_symbols_allowlist.txt` 的 `liveCount` 行暂留 `rule15`
  作新闸门有效性探针，清理阶段最后删（Q1/Q6）。
- `立change承载`：本改进新开 change 承载全部拍板，不并入他处（Q2/Q3）。
- `扫描面扩allowlist`：扫描面扩到 `scripts/*_allowlist.txt`，两个 allowlist 一起纳入（Q4/Q10）。
- `英文正则`：拦 `ironclad rule \d+` 与 `\brule[- ]?\d+\b` 两种写法（Q5）。
- `清理顺序`：先扩正则补测试→报出全部含探针→逐处清注释→删 `liveCount` 的 `rule15`（Q6）。
- `spec正文补英文`：governance spec 元规则第 5 项补"含英文 `rule N`/`ironclad rule N`"（Q8）。
- `输出串改名`：`check_verbs.py` 输出串 `rule15=` 改 `construction=`（Q9）。
- `行内注释判定`：`.py`/`.txt` 改为行内 `#` 之后即注释，非仅 `#` 开头行（Q11）。
- `allowlist整行扫`：allowlist 文件按行内 `#` 判定，无需额外豁免（Q12）。
- `python测试注释并入`：`test_roundtrip.py`/`test_touchstone_class.py` 行内
  `(rule N)`/`(ironclad rule N)` 并入清理清单（Q13）。
- `tmp豁免`：`EXEMPT_DIRS` 加 `tmp`，豁免 `oracle/tmp/`（Q14）。
- `引号配对检测`：`.py` 单行统计 `#` 前未转义 `'`/`"` 个数，任一奇数即判在字符串内跳过（Q15/Q16）。
