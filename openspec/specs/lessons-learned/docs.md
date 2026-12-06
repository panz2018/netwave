# LL ledger — scope: docs

## Entries

### LL-005 命令先验证存在

- 犯过：建议不存在的 `openspec validate` 子命令（session 两次追问）；
  复发（2026-11-13）：`unify-coverage-gates` 工件写 `cargo llvm-cov exec`
  包住外部驱动——该子命令不存在（`cargo llvm-cov --help` 仅
  `test|run|report|show-env|clean|nextest`），apply 首步即报
  `unrecognized subcommand`。未遵守原因：写工件时凭印象拼命令，未跑
  `--help`，且 review 抽查未覆盖到该字面
- 规则：让用户/文档引用的命令先自己跑或引 `--help`
- 复发检测：review 抽查文档命令可执行；可门禁化去向——第二次复发即建
  `scripts/check_artifact_commands.py`（扫工件命令字面比对 `--help`/
  `cargo --list`）接入 `check:meta`（人工裁决 2026-11-13：本轮先记账不上闸）

### LL-006 输出写绝对路径

- 犯过：dump 脚本只 print "dumped bin" 无位置（`5645e11` 修）
- 规则：写文件的脚本输出含完整文件路径
- 复发检测：可门禁化——脚本输出断言测试

### LL-010 读非 ASCII 文件显式 utf-8

- 犯过：Windows cp1252 读含中文 manifest 抛 `UnicodeDecodeError`（`89e28f2`）
- 规则：所有 `read_text()`/`open()` 显式 `encoding="utf-8"`
- 复发检测：已落闸门 `scripts/check_py.py`（AST 查 `read_text()` 与文本模式
  `open()` 缺 `encoding=`，二进制豁免）；`write_text()` 不在本条口径内

### LL-028 sync 后 archive 会重复追加 delta

- 犯过：手动 sync 后再跑 `openspec archive`，CLI 二次应用 delta，
  governance spec 出现重复需求块（MD024 红）
- 规则：sync 与 archive 只选其一应用 delta；archive 自带 sync，手动
  sync 过则归档后必须 diff 主 spec 去重
- 复发检测：可门禁化——`pnpm check:md` MD024 重复标题即红（已生效）

### LL-029 第三方许可表与 GPL 红线

- 犯过：无（预防性登记，license-compliance）
- 规则：参考第三方前先查本表——scikit-rf BSD-3-Clause
  (<https://github.com/scikit-rf/scikit-rf>) 可抄代码但声明随分发；
  SignalIntegrity GPL-3.0-or-later
  (<https://github.com/Nubis-Communications/SignalIntegrity>) **禁抄代码/
  禁逐行翻译，只读思想**；Touchstone spec v2.1 IBIS 条款
  (<https://ibis.org/touchstone_ver2.1/touchstone_ver2_1.pdf>) 实现自由、
  全文勿入仓；《S-Parameters for Signal Integrity》CUP 全版权
  (<https://doi.org/10.1017/9781108784863>) 禁复制原文/图表。借鉴实现
  MUST 在 rustdoc 标注出处
- 复发检测：元数据一致性已门禁化 `pnpm check:meta`；GPL 混入检测待立项；
  review Lessons 轴对照本表

### LL-032 持久文档禁写临时名称

- 犯过：spec/账本/Plan 写入"方案一"等讨论代号与路线图数字代号，代号随时改名导致
  引用漂移（人工纠正）
- 规则：持久文档用内容命名（如"worker 常驻架构"），需时点附定案日期；引用结论
  用标题跳转链接不用代号
- 复发检测：路线图数字代号已门禁化——`check_md.py` STAGE WORD 规则 grep
  `阶段N`/`stage N`/`phase-N`/`phase N` 于全仓 Markdown（零豁免）即红；"方案[一二三]"
  式讨论代号与无意义日期戳未门禁化，靠 review Standards 轴对照

### LL-106 英文区文件禁写中文（含报错文案与 CI 步骤体）

- 犯过：change `drain-stray-profraw-in-tests` 把 profraw 清扫的报错文案写成
  中文，落进 `scripts/tests/conftest.py`、`python/conftest.py`、
  `typescript/test/global-drain-profraw.ts` 与 `ci.yml` 六处步骤体共 18 行
  （人工纠正"为什么在英文中混着中文"）；写代码时只想着"报错要看得懂"，
  没有回看语言约定
- 规则：语言约定正文见 governance spec「元规则 优先级与单一真相源」末段——
  代码、代码内文档（rustdoc/docstring/JSDoc）、配置文件与 CI 步骤体属英文区，
  **报错文案与 stderr 输出同样算代码**，不因"给人读"而豁免；中文只出现在
  `openspec/` 工件与 `Plan/` 规划文档。写含用户可见字符串的代码前先判该文件
  属哪个区
- 复发检测：已落闸门 `scripts/check_comments.py`（CJK 正则逐行扫全仓源码与
  `ci.yml`，英文区文件出现 CJK 即红；豁免闸门自身源码 `scripts/check_*.py`
  与自测 `scripts/tests/` 里作为被禁词模式的中文字面量，以及中文区
  `openspec/`、`Plan/`），已接入 `pnpm check:meta`

### LL-121 散文抄机器拥有的清单必漂移，只留指针不抄枚举

- 犯过：散文复述机器工件拥有的清单，机器清单一变散文即烂——本会话现场抓到
  两处以上：`openspec/config.yaml` 里手抄的 apply-guidance 锚点枚举与真实
  guidance 标记脱节（LL-104 的锚点段烂约 20 天）；ci-matrix 描述里的覆盖率
  范围句与 `pyproject.toml` 的 source 列表脱节（烂 20 天）；`scripts/README`
  的报告清单与实际调用方（4 处）不符。与 LL-076「同一知识两份清单必漂移」
  同族，本条专指散文抄配置/代码的场景
- 规则：机器工件（config.yaml、pyproject.toml、调用方集合）拥有清单时，散文
  MUST 只写指向该真相源的指针（文件名/键名），MUST NOT 复述枚举内容；
  需要说明范围时写"以 X 文件为准"
- 复发检测：机器清单变更时，grep 全仓散文是否含该清单的抄本（拿清单元素当
  关键词搜），命中即本条复发；review Standards 轴核对新增散文是否复述了
  机器清单
- 不可门禁化原因：判定散文中哪些字符构成"对某机器清单的枚举复述"是模糊
  语义判断，部分抄写/改写/近似表述无法用模式匹配穷举，硬落闸门只会造出
  常绿或常红的假闸门（诚实标注同 LL-098 先例）；兜底为上述 grep 习惯 +
  review 比对
