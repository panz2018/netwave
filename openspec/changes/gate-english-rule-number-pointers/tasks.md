# Tasks

- [x] 0.1 本 change 以 `gate-english-rule-number-pointers` 独立目录承载全部拍板，不并入他处（`立change承载`）

## 1. 闸门逻辑（red 先于 green）

- [x] 1.1 在 `scripts/tests/test_check_comments.py` 加失败测试：英文 `ironclad rule 15`、`rule 2`、`rule-15` 命中即红（`英文正则` 载体）
- [x] 1.2 加失败测试：`.py` 行内 `# rule 2`（非 `#` 开头整行）命中即红（`行内注释判定` 载体）
- [x] 1.3 加失败测试：`.py` 行 `x = "# openspec/x"`（`#` 前单/双引号奇数）整行跳过不报（`引号配对检测` 载体）
- [x] 1.4 加失败测试：`scripts/dead_symbols_allowlist.txt` 某行 `# rule15` 命中即红（`扫描面扩allowlist` 载体）
- [x] 1.5 加失败测试：`oracle/tmp/` 下含标记的文件被豁免不报（`tmp豁免` 载体）

## 2. 闸门实现（让 1.x 转绿）

- [x] 2.1 `check_comments.py` 的 `DEV_DOC_POINTERS` 扩 `ironclad rule \d+|\brule[- ]?\d+\b`（`英文正则`）
- [x] 2.2 `iter_scanned_files` 放行 `scripts/*_allowlist.txt`，`EXEMPT_DIRS` 加 `tmp`（`扫描面扩allowlist`、`tmp豁免`）
- [x] 2.3 新增 `comment_slice`：`.py`/`.txt` 行内 `#` 之后即注释，配单行引号配对检测跳过字符串内 `#`（`行内注释判定`、`引号配对检测`、`allowlist整行扫`）
- [x] 2.4 跑 `python3 scripts/check_comments.py`——应报出全部现存英文铁律编号处含 `liveCount # rule15` 探针行，实证闸门生效（实测 100 处含探针行，红=闸门生效）（`清理顺序`、`探针保留`）

## 3. 清理现存指针

- [x] 3.1 清 `check_verbs.py` 注释里的 `ironclad rule 15`，输出串 `rule15=` 改 `construction=`（`输出串改名`）
- [x] 3.2 清全部四端源码与测试注释里的英文铁律编号（实测约 100 处、跨约 40 文件：`core/src/*`、`core/tests/*`、`node/src/*`、`node/test/*`、`python/src/*`、`python/tests/*`、`browser/src/*`、`browser/test/*`、`browser/vitest.e2e.config.ts`、`scripts/check_*.py`、`scripts/coverage_gate.py`、`scripts/find_dead_symbols.py`），逐处删编号留当前契约（`python测试注释并入`）
- [x] 3.3 清 `scripts/dead_paths_allowlist.txt:19-20` 引用 spec 的中文短语改英文（allowlist 纳入扫描后触发 CJK 门）
- [x] 3.4 最后删 `scripts/dead_symbols_allowlist.txt` 的 `liveCount` 行 `rule15`，闸门转绿（`探针保留`、`清理顺序`）

## 4. spec 同步

- [x] 4.1 governance spec「元规则 代码只写使用信息」第 5 项补英文 `rule N`/`ironclad rule N`，扫描面与注释判定口径同步（delta 已写，archive sync 入主 spec）（`spec正文补英文`）

## 5. 收尾闸门与对账

- [x] 5.1 跑 `pnpm check` 全绿（含 `check:meta`、旧名清零——本 change 无改名/移动/删除，退役清单为空即放行）（`旧名清零`）
- [x] 5.2 核对搬动文件清单——本 change 唯一删除文件 `Plan/体检-2026-12-01-archive.md`（吸收上一 change 体检记录），全仓无指向它的散文引用需改；其余纯内容修改无搬动（`引用归位`）
- [x] 5.3 跑 `pnpm test` 全绿（含四端对拍）
- [x] 5.4 按 governance spec「元规则 review 三轴」审实现 diff，逐文件对上 tasks.md（diff 45 文件全落在闸门实现/清理/spec delta，无越权）（`三轴`）
- [x] 5.5 对被触碰文件执行 health-check spec apply 态只读体检（已查，无适用发现：转换仅删指针留当前契约，未引入历史归因）（`体检`）
- [x] 5.6 复查 `## 已定裁决` 每关键词载体任务已打勾，未打勾即红（check_proposal 绿）（`迟到追加`）
- [x] 5.7 扫 `openspec/specs/` 全目录出三态时效：更新=project-governance（delta 已写待 sync）；新增=无；退役=无（`三态时效`）
- [x] 5.8 本 change 在 Plan/ 无自建章节（Plan/体检-2026-12-01-archive.md 属上一 change 的 archive 态体检记录，非本 change 章节）跳过 2026-12-01（`Plan/`）
- [x] 5.9 跑 `pnpm check:outdated` 消化 3 LAG（cargo http 1.5→1.6、uv CLI 0.13.10→0.13.12、setup-uv action v10.4.0→v10.4.1），全闸门+四端对拍复跑绿，复跑至 SUMMARY 0（`check:outdated`）
