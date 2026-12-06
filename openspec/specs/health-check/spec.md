# health-check Specification

## Purpose

定义两态只读体检（apply 态被触碰文件全文 / archive 态全项目存量）的
触发时机、维度清单、扫描只读边界与当场实证、三级去重与归属一处、
输出格式与上限、硬伤醒目标注与执行机制，使闸门抓不到的问题——diff
缝隙里的旧行与存量问题（死条款、孤儿文件、规则冲突、LL 未落闸门、
Plan/ 过期）——在每次 apply 与归档后被自动发现并落成可圈定的清单。

## Requirements

### Requirement: 两态只读体检（apply 被触碰文件 / archive 全项目存量）

体检是同一套只读机制的两种触发，覆盖三个互不重叠的范围——diff 行归
review 三轴，被触碰文件的全文归 apply 态体检，改动面之外的存量归
archive 态体检：

- **archive 态**：每次 OpenSpec change 归档完成（sync 核对与目录移动完成）
  后，MUST 执行一次全项目只读体检，扫描范围 = 本 change 改动面之外的
  全部存量。
- **apply 态**：每次 apply 的三轴 review 之后、`pnpm check:outdated` 之前，
  MUST 执行一次只读体检，扫描范围 = 本次 diff 触碰过的文件全文（含不在
  diff 内的旧行）。每次 apply MUST 执行本步；若被触碰文件全部落在豁免
  范围（`Plan/`、`openspec/changes/archive/`、本 change 工件自身），
  MUST 记一行"已查，无适用文件"留痕，MUST NOT 以"本次不算"跳过。

两态体检 MUST 覆盖固定维度清单（见「五维度清单」与「语义考古维」两个
scenario），每维度 MUST 给出结论（无发现写"已查，无"），维度查完即终止，
MUST NOT 追加范围外扫描。体检扫描阶段 MUST NOT 修改任何被检文件；发现由
主代理汇总后写入 Plan/（Plan/ 是体检的输出载体，不受扫描只读约束）；
修复动作一律等人工点名后走正常授权流程。体检 MUST NOT 进 CI 或
`pnpm check`。

#### Scenario: 归档完成后触发体检

- **WHEN** 任一 change 归档完成（sync 核对与目录移动完成）
- **THEN** 随即执行 archive 态只读体检，每维度有明确结论，维度结论齐全
  才算体检完成；体检是归档的收尾附加，其发现不追溯影响归档结果

#### Scenario: apply 态触发被触碰文件体检

- **WHEN** 任一 change 的 apply 完成三轴 review，进入收尾序列
- **THEN** 随即对 diff 触碰过的每个文件的全文执行只读体检（豁免目录除外），
  位置在三轴 review 之后、`pnpm check:outdated` 之前；被触碰文件全部豁免时
  记"已查，无适用文件"，本步仍留执行痕迹

#### Scenario: 五维度清单

- **WHEN** 执行体检确定扫描范围
- **THEN** 逐维覆盖且仅覆盖：①文档断言 vs 环境实测——常驻文档
  （`AGENTS.md`、各 spec、各 README、`openspec/config.yaml`）中的事实性
  断言逐条以只读命令核实；②死代码/孤儿文件——无引用的模块、脚本、
  配置项、Plan/ 条目，以及符号级死代码（建了却从不被引用的公开函数/
  属性，判据见「符号级死代码检测」Requirement）；③规则重复/冲突——
  `AGENTS.md`、governance spec、`openspec/config.yaml` 之间同一规则多处
  正文或互相矛盾；④可门禁化 LL 未落闸门——lessons-learned 账本中登记了
  检测方法却未进 `pnpm check:meta` 的条目（判据同 governance spec
  「元规则 review 三轴」的可门禁化落闸条款，本 spec 不重述）；⑤Plan/
  过期——已完成未删、与主 spec 冲突的 Plan/ 条目。其中维度⑤与维度②的
  符号级子项仅 archive 态适用（`Plan/` 是目录级对象、符号级死代码需全仓
  视野，apply 态的单文件范围均不含/判不准）

#### Scenario: 语义考古维（两态通用）

- **WHEN** 执行任一态体检
- **THEN** 除五维度外 MUST 另查语义考古维——被检文件全文中需理解上下文
  才能判定的历史归因与口径变更叙述（门禁词表不覆盖的语义层考古，判据见
  governance spec「元规则 代码只写使用信息」语义层），命中即列为发现并
  附文件+行号+证据；`openspec/changes/archive/`、lessons-learned 账本
  与 `Plan/` 不入本维

#### Scenario: 只读边界

- **WHEN** 体检过程中发现可修复的问题
- **THEN** 不修改该文件，写入体检输出（或按去重规则并入对应 Plan/
  条目），标注建议处置；仅人工点名后才执行修复

#### Scenario: 当场实证

- **WHEN** 某发现可用只读命令当场验证（如 `command -v`、grep 引用计数、
  `node -v`）
- **THEN** 体检时 MUST 当场执行该命令并在条目中记录"已实证"及命令输出
  摘要；无法只读验证的标"待人工确认"

#### Scenario: 本次改动违规走三轴不进体检

- **WHEN** 某违规位于本次 diff 改动的行内
- **THEN** 该违规不进体检输出，按 review 三轴"命中即打回"处理（补实现
  或撤 Requirement）；被触碰文件中不在 diff 内的旧行违规归 apply 态体检

### Requirement: 三级去重与归属一处

体检的每条新发现 MUST 依次过三级去重，命中即按对应规则处置：

1. 命中 lessons-learned INDEX 既有条目 → 不报；
2. 命中 `Plan/` 现有文件中的条目 → 不写入新文档；
3. 对 `Plan/` 现有条目构成补充 → 由主代理直接写入该旧 Plan/ 文件
   （归属一处，届时与该条目一起处理），不另立新条目。

子代理只返回发现、不写任何文件；三级去重与写入均在主代理汇总层执行。

仅三级均未命中的全新发现写入 `Plan/体检-<日期>.md`。若全部发现均命中
第二/三级，本次体检 MUST NOT 产生新文件。若本次体检**零发现**（各维度
均"已查，无"）或全部被检文件落在豁免范围（记"已查，无适用文件"），
MUST NOT 产生 `Plan/体检-<日期>.md`——零发现只在 apply/archive 汇报里
以一行结论呈现，不留空壳文件。

#### Scenario: 命中账本不报

- **WHEN** 新发现与 lessons-learned INDEX 某条目情形相同
- **THEN** 该发现不出现在任何输出中

#### Scenario: 补充并入旧 Plan 文件

- **WHEN** 新发现与 `Plan/` 某现有条目同主题且构成补充
- **THEN** 内容追加进该旧 Plan/ 文件对应节，`Plan/体检-<日期>.md`
  不出现该条

#### Scenario: 全新发现落新文件

- **WHEN** 发现未命中账本与任何 Plan/ 条目
- **THEN** 写入 `Plan/体检-<日期>.md`（当日文件已存在则追加），条目
  附文件+行号+证据

#### Scenario: 零发现不落空壳文件

- **WHEN** 一次体检各维度均无发现，或全部被检文件落在豁免范围
- **THEN** MUST NOT 创建 `Plan/体检-<日期>.md`；结论仅在汇报里以一行
  "已查，无发现"/"已查，无适用文件"呈现——杜绝零内容空壳文档

### Requirement: 体检输出格式与上限

体检输出（`Plan/体检-<日期>.md`）MUST 满足：每条发现附仓库内文件路径+
行号+证据，无证据不写；每条分级为"硬"（违反现行 spec/铁律/闸门口径
矛盾）或"待拍板"（低效、疑似不再需要等判断类）；按维度分组呈现，
MUST NOT 做跨维度重排序；上限只设每维度 ≤2 条——上限由各维度独立执行，
无需知道其他维度的发现数，超出本维只报计数（如"另有 N 条低优先级，
可加扫"）；不设全文上限（跨维度截断须跨维度比较，与禁止跨维度重排序
矛盾）。单维度报告 MUST 控制在一页内（约 400 词以内）。

#### Scenario: 无证据不写

- **WHEN** 某疑似问题给不出文件+行号+证据
- **THEN** 该条不写入体检输出

#### Scenario: 上限截断报计数

- **WHEN** 某维度发现超过 2 条
- **THEN** 只写本维度内按严重度排序的前 2 条，其余以计数一行呈现；
  其他维度不受影响，各自独立执行本维上限

### Requirement: 硬伤醒目标注

体检 MUST NOT 阻塞归档——归档本职（sync 核对与目录移动）先完成，体检为
收尾附加。发现分两级："硬"级发现（违反现行 spec/铁律或闸门口径矛盾）
MUST 在体检汇报置顶并在写入 Plan/ 时标注"硬"，供后续人工点名优先
处置；"待拍板"级正常列出。修复动作一律等人工点名，体检本身不修。

#### Scenario: 硬伤置顶

- **WHEN** 体检报出至少一条"硬"级发现
- **THEN** 该发现置顶体检汇报并在写入 Plan/ 时标注"硬"，归档结果
  不受影响

#### Scenario: 体检不阻塞归档

- **WHEN** 体检报出任意级别发现
- **THEN** 归档已完成不追溯暂停；发现项留在 Plan/ 等人工点名处置

### Requirement: 体检执行机制

体检 MUST 按维度派发 fresh-context 子代理并行执行（每子代理只携带本
维度清单与证据标准，轴间上下文互不污染）；执行环境无子代理能力时
MUST 降级为逐维度顺序执行，每维度扫完先固化结论再扫下一维度。体检
开始前 MUST 完成前置校验（`openspec/specs/`、
`openspec/specs/lessons-learned/INDEX.md`、`Plan/` 存在且可读），校验
失败即停并报错，MUST NOT 带病开扫。闸门（`pnpm check` 系列）已机械
强制的违规 MUST NOT 重复报出。

#### Scenario: 无子代理降级顺序

- **WHEN** 执行环境不提供 fresh-context 子代理
- **THEN** 按五维度顺序执行，结论逐维固化，体检照常完成，不报错终止

#### Scenario: 前置校验失败即停

- **WHEN** 前置校验发现必需路径缺失或不可读
- **THEN** 体检终止并报告缺失项，不派发任何维度扫描

#### Scenario: 闸门已覆盖不报

- **WHEN** 某违规已被 `pnpm check` 系列门禁机械强制
- **THEN** 体检不重复报该类问题

#### Scenario: 符号级子项由主代理执行

- **WHEN** archive 态体检执行维度②的符号级死代码子项
- **THEN** 本子项 MUST 由主代理执行（候选初筛 + LSP 引用查询确认均需
  主代理能力，fresh-context 子代理无引用查询工具），是「按维度派发
  子代理并行」的例外；其余维度仍按本 Requirement 派子代理

### Requirement: 符号级死代码检测

archive 态体检的维度② MUST 含符号级死代码子项：发现「建了却从不被引用」
的公开函数/属性。检测 MUST 分两段——先由只读初筛脚本批量产出「疑似零引用
候选」清单，再由主代理对每个候选跑引用查询确认后才写入体检输出；初筛脚本
MUST NOT 下死代码定论，MUST NOT 进 `pnpm check`/CI。候选只取公开符号
（Rust `pub`、TS `export`、Python 非下划线顶层名与 `__all__` 成员）。

#### Scenario: 两段式确认

- **WHEN** archive 态体检执行符号级子项
- **THEN** 先运行初筛脚本得候选清单（符号名+文件+行号），再对每个候选由
  主代理跑引用查询确认；仅引用查询确认为零引用的符号才列为发现，初筛
  候选本身不作为发现写入

#### Scenario: FFI 与入口符号自动豁免

- **WHEN** 候选符号带跨语言导出属性（`#[pyfunction]`/`#[napi]`/
  `#[wasm_bindgen]`）、或是 `__all__`/`__init__.py` 重导出名、`conftest.py`
  /`__main__`/测试入口
- **THEN** 该符号 MUST 自动豁免、不进候选（其真实消费者在引用查询不可见的
  边界外）；其余误判由 `scripts/dead_symbols_allowlist.txt` 一行一符号+理由
  兜底，白名单内符号不报

#### Scenario: test-only 分档

- **WHEN** 某公开符号仅被测试文件引用、生产代码无引用且非 FFI 导出
- **THEN** 该符号 MUST 列为低一档「疑似死(test-only)」而非直接判死，仍交
  主代理引用查询确认后写入体检输出

#### Scenario: 仅 archive 态适用

- **WHEN** 执行 apply 态体检
- **THEN** MUST NOT 执行符号级子项（死代码判定需全仓视野，apply 态仅扫被
  触碰文件、调用方常在未扫文件中，会大量误判）；符号级子项只在 archive 态跑

### Requirement: 归档 commit 前置校验体检 findings

含 `openspec/changes/archive/` 目录移动的 commit，提交前钩子 MUST 校验该归档
change 的 `.findings/` 目录含体检任务的 findings 文件，且其正文含 archive 态
全部维度（①-⑤）的全名标题行与逐维结论行（"已查，无"是合法结论；维度集合与
标题口径唯一正文见 governance spec「元规则 任务完成须独立核验」的 `维度按态`
条款，本条不复述）——缺失即拒绝 commit，报错 MUST 附精确补救命令（跑哪个体检、
报告落哪），防智能体绕闸而非补做。本校验只查产物存在性与逐维标题计数（确定性
判据），MUST NOT 判定发现内容对错。「零发现不落 `Plan/体检-<日期>.md`」的既有
规则不受影响——零发现时 findings 正文逐维写"已查，无"，文件照样存在。

容差：存在性与标题计数闸门，无数值阈值；只作用于含归档移动的 commit，
普通 commit 零开销。

#### Scenario: 归档 commit 缺体检 findings 即拒

- **WHEN** 一个 commit 把 change 目录移入 `openspec/changes/archive/`，
  而该目录 `.findings/` 下无含全部维度标题行的 findings 文件
- **THEN** 提交前钩子拒绝该 commit，报错指明缺哪个 change 的体检报告并附
  补救命令——archive 态体检发生在所有在途闸门视野之外，本钩子是其唯一机械闸

#### Scenario: 零发现归档照常放行

- **WHEN** archive 态体检零发现，findings 正文逐维写"已查，无"且
  `verdict: approved`，`Plan/` 下无新体检文件
- **THEN** 钩子放行——零发现不落 Plan/ 文件的既有规则不因本校验改变

#### Scenario: 普通 commit 不触发本校验

- **WHEN** commit 的改动不含 `openspec/changes/archive/` 下的目录移动
- **THEN** 本校验直接通过，不产生额外检查开销
