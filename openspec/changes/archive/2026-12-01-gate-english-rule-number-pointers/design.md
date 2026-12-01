# Design

## 决策一：英文铁律编号正则的边界

`DEV_DOC_POINTERS` 现值只含中文 `铁律[一二三四五六七八九十]+`。新增两支：

- `ironclad rule \d+`——精确匹配现存全部写法（四端源码 + 测试）。
- `\brule[- ]?\d+\b`——覆盖 `rule 2`/`rule-15`/`rule15`，防将来漏 `ironclad` 前缀。

误报评估：本仓 `.py`/`.rs`/`.ts` 注释里带数字的 `rule` 仅指铁律编号；版本规则脚本
（`scripts/versions/lib/rules.py`）的 "rule" 是普通词但不带数字后缀，`\brule[- ]?\d+\b`
要求紧跟数字，不命中。合并为一支正则：
`铁律[一二三四五六七八九十]+|ironclad rule \d+|\brule[- ]?\d+\b`。

## 决策二：扫描面扩到 allowlist

`SCAN_SUFFIXES` 加 `txt` 会误纳 `oracle/tmp/**/version.txt` 等，故不用全局加后缀，
改为在 `iter_scanned_files` 内单独放行 `scripts/` 下 basename 匹配 `*_allowlist.txt`
的文件；同时 `EXEMPT_DIRS` 加 `tmp` 兜底排除 `oracle/tmp/`。allowlist 文件不走
`is_comment` 的"前缀开头"判定，整行按行内 `#` 规则处理。

## 决策三：注释判定与引号配对检测

新增 `comment_slice(line, is_hash_lang)`：

- `is_hash_lang`（`.py`/`.txt`）为真时，找行内第一个不在字符串内的 `#`，返回其后内容；
- 字符串内判定：扫描 `#` 之前的字符，统计未转义 `'` 与 `"` 出现次数（跳过 `\`
  转义），任一为奇数即该 `#` 在字符串内，继续找下一个 `#`；无可用 `#` 则整行非注释。
- 其余后缀沿用现行 `is_comment`（前缀开头）。

单行配对不处理三引号多行串（Non-goal）：逐行扫描器无跨行状态，且三引号串体内
恰藏 `rule N`/`LL-` 的概率极低。

## 决策四：探针先红后绿验证顺序

1. 改 `check_comments.py`（正则 + 扫描面 + 注释判定 + EXEMPT_DIRS）+ 补
   `test_check_comments.py` 探针测试（英文 rule、行内 #、引号跳过、allowlist 命中）。
2. 跑 `python3 scripts/check_comments.py`——应报出全部现存英文铁律编号处，
   含 `dead_symbols_allowlist.txt` 的 `liveCount # rule15` 探针行（红=闸门生效实证）。
3. 逐处清理源码/测试/`check_verbs.py`（含输出串 `rule15=`→`construction=`）。
4. 最后删 `liveCount` 行的 `rule15`，闸门转绿。

## 决策五：清理改写口径

被清注释一律改成直述当前契约、不留编号。例：
`# ironclad rule 15 — construction only through fromX` →
`# construction only through fromX factories`；
`# Tolerance manifest (rule 3): ...` → `# Tolerance manifest: ...`。
