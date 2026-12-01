# Tasks

- [ ] 0.1 本 change 以 `gate-english-rule-number-pointers` 独立目录承载全部拍板，不并入他处（`立change承载`）

## 1. 闸门逻辑（red 先于 green）

- [ ] 1.1 在 `scripts/tests/test_check_comments.py` 加失败测试：英文 `ironclad rule 15`、`rule 2`、`rule-15` 命中即红（`英文正则` 载体）
- [ ] 1.2 加失败测试：`.py` 行内 `# rule 2`（非 `#` 开头整行）命中即红（`行内注释判定` 载体）
- [ ] 1.3 加失败测试：`.py` 行 `x = "# openspec/x"`（`#` 前单/双引号奇数）整行跳过不报（`引号配对检测` 载体）
- [ ] 1.4 加失败测试：`scripts/dead_symbols_allowlist.txt` 某行 `# rule15` 命中即红（`扫描面扩allowlist` 载体）
- [ ] 1.5 加失败测试：`oracle/tmp/` 下含标记的文件被豁免不报（`tmp豁免` 载体）

## 2. 闸门实现（让 1.x 转绿）

- [ ] 2.1 `check_comments.py` 的 `DEV_DOC_POINTERS` 扩 `ironclad rule \d+|\brule[- ]?\d+\b`（`英文正则`）
- [ ] 2.2 `iter_scanned_files` 放行 `scripts/*_allowlist.txt`，`EXEMPT_DIRS` 加 `tmp`（`扫描面扩allowlist`、`tmp豁免`）
- [ ] 2.3 新增 `comment_slice`：`.py`/`.txt` 行内 `#` 之后即注释，配单行引号配对检测跳过字符串内 `#`（`行内注释判定`、`引号配对检测`、`allowlist整行扫`）
- [ ] 2.4 跑 `python3 scripts/check_comments.py`——应报出全部现存英文铁律编号处含 `liveCount # rule15` 探针行，实证闸门生效（`清理顺序`、`探针保留`）

## 3. 清理现存指针

- [ ] 3.1 清 `check_verbs.py` 注释里的 `ironclad rule 15`，输出串 `rule15=` 改 `construction=`（`输出串改名`）
- [ ] 3.2 清四端源码注释：`browser/src/index.browser.ts`、`core/src/touchstone.rs`、`node/src/index.node.ts`、`node/src/lib.rs`、`python/src/lib.rs`
- [ ] 3.3 清测试注释：`node/test/native.roundtrip.test.ts`、`python/tests/test_roundtrip.py`、`python/tests/test_touchstone_class.py` 行内 `(rule N)`/`(ironclad rule N)`（`python测试注释并入`）
- [ ] 3.4 最后删 `scripts/dead_symbols_allowlist.txt` 的 `liveCount` 行 `rule15`，闸门转绿（`探针保留`、`清理顺序`）

## 4. spec 同步

- [ ] 4.1 governance spec「元规则 代码只写使用信息」第 5 项补英文 `rule N`/`ironclad rule N`，扫描面与注释判定口径同步（`spec正文补英文`）

## 5. 收尾闸门与对账

- [ ] 5.1 跑 `pnpm check` 全绿（含 `check:meta`、旧名清零——本 change 无改名/移动/删除，退役清单为空即放行）（`旧名清零`）
- [ ] 5.2 核对搬动文件清单——本 change 纯内容修改无文件搬动，引用归位闸门即放行（`引用归位`）
- [ ] 5.3 跑 `pnpm test` 全绿（含四端对拍）
- [ ] 5.4 按 governance spec「元规则 review 三轴」审实现 diff，逐文件对上 tasks.md（`三轴`）
- [ ] 5.5 对被触碰文件执行 health-check spec apply 态只读体检，发现落 Plan/ 等点名（`体检`）
- [ ] 5.6 复查 `## 已定裁决` 每关键词载体任务已打勾，未打勾即红（`迟到追加`）
- [ ] 5.7 扫 `openspec/specs/` 全目录出"更新/新增/退役"三态时效结论留痕（`三态时效`）
- [ ] 5.8 删本 change 在 `Plan/` 中对应章节（如有），删后跑 `pnpm check:md`（`Plan/`）
- [ ] 5.9 跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化 LAG，复跑至退出码 0（`check:outdated`）
