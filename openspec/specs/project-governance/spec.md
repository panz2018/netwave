# project-governance Specification

## Purpose

定义 netwave 全部不可协商硬约束（铁律 + 元规则）的唯一真相源 spec：
数据布局、TDD、容差分层、skrf 边界、z0 定位、性能底线、覆盖率与文档语言
约定，供四端实现、CI 门禁与 code-review 三轴共同引用。

## Requirements

### Requirement: 铁律一 数据布局是契约

核心数据 MUST 永远是 `(nfreq, nports, nports)` 交错复数扁平 f64
（complex128，`[re, im, re, im, ...]`），与 scikit-rf `Network.s` 的内存
布局逐字节相同；对 skrf/numpy 的零拷贝即同一块内存的 reinterpret，无需
转换、无 strided 拷贝。绑定层 MUST NOT 逐元素搬运复数对象。钉死此顺序的
理由与代价分析属实现决策，只存账本 `LL-072`，本 spec 不重述。

#### Scenario: 布局逐字节一致

- **WHEN** 任一绑定层取 core 缓冲视图
- **THEN** 视图内存与 skrf `Network.s` 同形状下逐字节相同（reinterpret，零转换）

#### Scenario: 布局变更四端同步

- **WHEN** 有人提议更改数据布局
- **THEN** 该变更等同修改本 spec（最高级变更），core/python/node/wasm 必须
  同一 PR 同步改、同步发版，否则 code-review Standards 轴拒绝

### Requirement: 铁律二 TDD——无失败测试不许写实现

任何产生/变换复数数值的函数（S↔Z/Y/T/ABCD、级联、mixed-mode、FFT 时域、
Touchstone 解析）MUST 先有一条会失败的测试（red），看到 red 后才写实现
（green）。期望值来源 MUST 是独立真值：skrf 预生成 golden、教科书闭式解、
物理不变量；MUST NOT 用被测代码自己算期望值（tautological test）。

#### Scenario: red 先于 green

- **WHEN** 提交包含新数值实现的 PR
- **THEN** 其提交历史中存在先于实现、且当时确实失败的测试提交

#### Scenario: 期望值独立

- **WHEN** code-review Standards 轴审查数值测试
- **THEN** 每条断言的期望值可追溯到 golden / 闭式解 / 物理不变量三者之一，
  无一条从被测函数输出反推

### Requirement: 铁律三 容差集中在 manifest，精度分层是契约

跨端阅卷的数值容差 MUST 只在 `oracle/manifest.json` 定义（`core_tol` 键），
阅卷源码 MUST NOT 出现字面量容差。core 内部 unit/property 测试容差为测试
自述常量（`const`），与 oracle 零依赖——容差集中治理的边界是跨端阅卷层，
不含 core 自校验层。放宽任何容差 MUST 在 manifest 注明原因。精度分层
（bit 级适用范围、跨平台相对容差、写出读回 bit 级）与默认量级属阅卷机制，
唯一正文见 `oracle-harness` spec「精度分层」，本 spec 不重述。

#### Scenario: 测试代码无字面量容差

- **WHEN** 检查 oracle 阅卷脚本
- **THEN** 数值比较的容差全部来自 manifest 读取，无硬编码 `1e-9` 类字面量

#### Scenario: core 自校验容差为自述常量

- **WHEN** 检查 core 的 unit/property 测试源码
- **THEN** 容差以测试内 `const` 常量声明并注明适用层；core 测试不读
  `oracle/manifest.json`，对 oracle 零依赖

#### Scenario: wasm 对拍走相对容差

- **WHEN** cross-binding 对拍比较 wasm 与原生结果
- **THEN** 使用 manifest `core_tol` 相对容差（非 bit 级、非绝对容差）；
  原生三端同机互比 MUST bit 级

### Requirement: 铁律四 skrf 是 oracle 但主 CI 零 Python

scikit-rf 是数值权威，MUST 只出现在 `oracle/` 子项目内，各端主测试路径
（cargo test / pytest / vitest）MUST 零 skrf 依赖。golden 生成机制（生成脚本、
oracle uv 环境、CI golden job）当前未落地，属独立里程碑另立 change；本铁律
约束其落地后的形态：golden 数据 MUST NOT 提交进 git——由 oracle 在 CI 现算，
只活在 gitignore 的 `oracle/tmp/golden/`（阅后即焚）。skrf 版本 MUST 由 oracle
的 uv lock 钉死（lock 文件路径以承载它的设计文档为唯一真相源，本 spec 不复制
路径），升级 = 显式改 lock 的 PR。常驻文档 MUST NOT 把未落地的机制写成已交付
事实。CI 侧 job 编排与落地时序属 CI 机制，唯一正文见 `ci-matrix` spec
「主 CI 零 Python 运行时依赖」与 `oracle-harness` spec，本 spec 不重述。

#### Scenario: 主 CI 无 skrf

- **WHEN** 检查 `.github/workflows/ci.yml` 的 cargo test / pytest / vitest
  步骤
- **THEN** 无任何安装或调用 scikit-rf 的步骤（skrf 亦只出现在 oracle 阅卷
  步骤，各端步骤保持零 skrf）

#### Scenario: golden 不入库

- **WHEN** `git ls-files` 检查受版本控制的文件
- **THEN** 无任何 golden 数值 `.bin` 被跟踪；golden 只存在于
  `oracle/tmp/golden/`（gitignore）

#### Scenario: 未落地机制禁写已交付

- **WHEN** 检查常驻文档（spec、`Plan/`）中关于 golden 机制的表述
- **THEN** `gen_golden.py`、oracle uv 环境、CI golden job 等未落地项 MUST
  标注为未实施并指向其设计文档，MUST NOT 出现在"已交付/全绿"口径下

### Requirement: 铁律五 域无关，z0 是端口属性

核心类型 MUST NOT 出现 `rf` 前缀，使用 `Port`/`Network`/`Circuit`/`Wave`
中性词。参考阻抗 `z0` MUST 是端口属性而非全局常量，且 MUST 支持复数
（对齐 skrf；Touchstone 选项行 `R` 原生支持标量/每端口列表/复数）。

#### Scenario: z0 不作全局常量

- **WHEN** code-review Standards 轴审查核心类型
- **THEN** 无硬编码 50Ω、无 RF 专属假设；z0 挂在 Port 上且类型为复数

### Requirement: 铁律六 大文件性能底线

原生端（Python/Node）解析 50MB s4p MUST < 100ms；浏览器 wasm 单线程回退
场景待 wasm 性能定标实测定标后回写本 spec。基准回归阈值与 CI job 编排属
CI 机制，唯一正文见 `ci-matrix` spec「criterion 基准进 CI」，本 spec 不重述。

#### Scenario: 基准回归即红

- **WHEN** criterion 结果相对基线劣化超过 `ci-matrix` 规定的阈值
- **THEN** bench job 失败（`scripts/bench_gate.py`）

### Requirement: 铁律七 覆盖率 100% 硬约束

四端（core/python/node/wasm）产码行覆盖率 MUST 100%，CI 低于 100% 即失败，
unit 层零豁免。唯一例外为结构性不可达代码，MUST 逐条显式标注豁免并写明理由，
MUST NOT 整文件/整目录批量豁免。100% 是下限不是目标：数值正确性由
golden/property/cross-binding 三层负责。覆盖率 MUST 按 crate/包归属各自度量，
MUST NOT 用 `llvm-cov report` 默认路径做 100% 闸门，也 MUST NOT 用
`--workspace` 把绑定 crate 的 core 副本并入 core 度量。结构性不可达代码的
类别、各语言豁免标记语法、闸门命令与工具合并语义属工具机制，唯一正文见
`ci-matrix` spec「覆盖率门槛生效」与账本 `LL-020`/`LL-057`，本 spec 不重述。

#### Scenario: 未测代码即红

- **WHEN** 新增一行未被任何测试执行的产码
- **THEN** 对应覆盖率 job 失败

#### Scenario: 豁免逐条标注

- **WHEN** 某段代码申请覆盖率豁免
- **THEN** 豁免标记紧邻该行且附理由，无批量/整文件豁免

#### Scenario: 跨 crate 重复计数即红

- **WHEN** core 覆盖率经 `--workspace` 合并统计（绑定二进制内的 core 副本
  被重复计入）
- **THEN** 该度量方式违规；改用 `-p netwave` 单 crate 度量

#### Scenario: 工具机制解释不入宪法

- **WHEN** 需要记录某覆盖率工具的行合并语义、计数口径或实测数字
- **THEN** 写入 lessons-learned 账本对应 scope 分片，本 spec 只留契约句与
  指向该 LL 的指针；同一事实不在两层同时出现正文

### Requirement: 铁律八 常驻 worker 数据权威与单点所有权

浏览器端 wasm 实例 MUST 只存在于一个常驻 worker 内：主线程 MUST NOT init wasm、
MUST NOT 持有任何数据副本。任一时刻每份数据 MUST 只有唯一所有者（单点所有权），
跨线程移动 MUST 经显式 transfer，MUST NOT 存在隐式复制路径。worker MUST 常驻
至页面关闭，不做按需起停，且为**模块级单例**：同一页面内无论 import 多少次
库入口、创建多少库实例（句柄）， MUST 共用同一 worker。数值容差不因本铁律
改变，仍引用 manifest `core_tol`（铁律三）。transfer 零拷贝机制、元数据搭
结果便车、输入不消耗等实现契约的唯一正文见 `zero-copy-roundtrip` spec
「异步与 Worker 边界契约」；跨 realm 内存生命周期（registry 驱动释放、
共享不误删、显式 `drop()` 逃生口、node napi finalizer）见 `memory-lifecycle`
spec。本 spec 不重述。

#### Scenario: 主线程无 wasm

- **WHEN** 真浏览器测试（vitest browser mode，Chromium）加载浏览器端入口并执行
  一次计算
- **THEN** 主线程 globalThis 上不存在已初始化的 wasm 实例/导出命名空间
- **AND** 计算在常驻 worker 内完成，结果经 transfer 回主线程

#### Scenario: 单点所有权与显式 transfer

- **WHEN** 主线程经 `fromData` 把 buffer 交给 worker（`data` 进 transfer list）
  后再读原 buffer
- **THEN** 原 buffer 已 detached（所有权已移动），不发生隐式复制
- **AND** 计算结果 buffer 为 worker 新分配并以 transfer 送回，主线程从返回值
  重建视图，数据与 worker 内计算结果一致（容差引用 manifest `core_tol`）

#### Scenario: 元数据搭结果便车

- **WHEN** 主线程 `await` 一次计算并读取结果的 shape/frequency
- **THEN** 元数据随该次计算结果同消息回传，无额外 worker 往返消息

#### Scenario: 多实例共用单一 worker

- **WHEN** 同一页面多次 import 库入口并创建多个句柄/实例后各执行一次计算
- **THEN** 页面内存活 worker 数仍为一（模块级单例），全部计算在同一 worker 内执行
- **AND** 各句柄在同一 worker 内独立寻址，互不串扰

### Requirement: 铁律九 跨端协议钩子

每个公开类 MUST 在全部存在该对象的端提供统一显示串，格式
`ClassName(摘要)`（如 `Frequency(1.0-5.0 GHz, 3 pts)`），各端 MUST 使用同一
字符串内容。入口按语言原生协议命名，MUST NOT 自造跨语言同名方法（Python 不
写 `toString()`，JS 不写 `__str__`）。跨端统一惯用法 `await x.toString()`
MUST 在 node 与浏览器同时成立。逐语言入口形态、长度协议与协议保留名清单属
API 面细节，唯一正文见 `api-contract` spec「跨端显示串与协议保留名」，
本 spec 不重述。

#### Scenario: print 自动触发

- **WHEN** 在 Rust/Python/Node 中 `println!("{f}")` / `print(f)` / `console.log(f)`
- **THEN** 输出统一显示串 `ClassName(摘要)`，无需显式调用转换方法

#### Scenario: 跨端 await toString 一致

- **WHEN** 同一段 `await x.toString()` 分别跑在 node 与浏览器
- **THEN** 两端返回同一显示串

### Requirement: 铁律十 scikit-rf API 兼容优先

公开 API 的命名、参数、返回值与语义 MUST 默认对齐 scikit-rf 同名概念（如
`from_f`、`f`/`f_scaled`/`unit`/`npoints`/`copy`）。偏离 MUST 在对应 change
的 design.md 写明更强收获（能力增量或契约强化），否则一律兼容。本条是
**机械映射豁免**的唯一定义处：TS camelCase（`fScaled` ↔ `f_scaled`）、
Rust/Python snake_case、语言原生协议钩子（`__str__`/`toString`/
`inspect.custom`）、worker 隔离导致的 async 化（铁律八所致）不算偏离；
其余铁律引用本条，不重述豁免清单。

#### Scenario: 偏离须有立案收获

- **WHEN** 新公开 API 与 skrf 同名概念命名或语义不同
- **THEN** design.md 含"更强收获"论证，code-review Standards 轴据此判定；
  无论证即打回

### Requirement: 铁律十一 绑定薄壳

绑定层（pyo3/napi/wasm-bindgen 壳与 TS/Python 再导出壳）MUST 是薄壳：只做
类型搬运与再导出，MUST NOT 含业务逻辑、数值计算、状态存储或适配转换代码。
新增能力 MUST 在 core 添加（含为某端类型便利添加的入参重载，如 enum|str
双收、数组|标量双收），绑定端 MUST NOT 为此改动壳代码。某端缺少所需能力时，
修复位置 MUST 是 core 本身（新增/扩展 core 函数），而非 JS/Python/绑定壳。协议钩子对契约成员的一行
委托（如 py `__len__` 调 `npoints`）属名字搬运，不算壳逻辑。

#### Scenario: 壳内逻辑即打回

- **WHEN** code-review Standards 轴在 `node/src/`、`browser/src/` 或
  `python/netwave/` 壳中发现数值换算、状态持有或词汇表
- **THEN** 打回，要求下沉 core；能力缺失改 core，壳保持零改动

### Requirement: 铁律十二 API 名字单源，禁别名壳

公开 API 的名称（方法/函数/属性）在 core/Python/node/浏览器 MUST 是同一个名字。
统一 MUST 靠**直接命名实现**达成：core 里该函数就叫这个名字，绑定宏原样搬运同名
方法——MUST NOT 在任何层添加转发到另一名字的别名函数/属性来"凑"统一。改名 MUST
连实现带名字一起改（重命名），MUST NOT 保留旧名作兼容别名（无 deprecated 转发、
无 `free() { this.drop() }` 式垫片）。机械映射豁免沿用铁律十定义，本条不重述。

工具链生成物名字不受本铁律管辖（如 wasm-bindgen 为导出类自动生成的 `free()`），
但生成物 MUST NOT 出现在用户可见面：用户可见面只允许那个唯一的名字。

本铁律是铁律十一（绑定薄壳）在名字维度的补集：铁律十一禁壳内有逻辑，本铁律禁
壳内有第二个名字。

#### Scenario: 别名壳即打回

- **WHEN** code-review Standards 轴在任一端发现转发定义：Rust `fn free` 体内
  调 `self.drop()`，或 TS `drop()` 体内 `return this.free()`
- **THEN** 打回：要求把实现直接命名为统一名并删除转发

#### Scenario: 改名不留旧别名

- **WHEN** 公开 API 改名（如 `release`→`drop`）
- **THEN** 同一 PR 内旧名在全部端、测试、文档与生成物（`.pyi`/`.d.mts`）中
  消失，无兼容别名残留

#### Scenario: 三端动词集合相等即绿

- **WHEN** CI 运行 `scripts/check_verbs.py` 提取三端公开动词集合
- **THEN** 三端集合逐名相等（机械 camelCase 映射后比较），任一名字漂移即失败

#### Scenario: 生成物不上浮公开面

- **WHEN** 检查浏览器/node 用户可见导出面
- **THEN** 不含 wasm-bindgen 生成物名（`free`）；该名字仅存在于 worker 内部
  对生成物的调用点

#### Scenario: 统一形态为实例方法

- **WHEN** 检查三端手动释放的调用形态
- **THEN** 公开形态统一为实例方法 `obj.drop()`（浏览器主线程持 `Touchstone`/
  `Frequency` 壳实例，壳内是数字 handle）；`drop(handle)` 仅作为 worker 内部
  `postMessage` 命令形态存在，MUST NOT 上浮为公开 API

### Requirement: 铁律十三 else 只做错误兜底

`else` / 通配分支 MUST NOT 承载正确行为：正确路径 MUST 写在显式条件/显式
match 臂里，`else` / `_` MUST 只用于错误兜底或防御性报错（直接返回错误、
panic 或抛异常），MUST NOT 静默放行。枚举 `match` MUST 穷尽列举且
MUST NOT 加通配臂——新增变体时编译报错即强制处理，运行期过滤器做不到这点。
防御性错误臂 MUST 有直接测试钉住其报错语义。

#### Scenario: 通配臂吞掉新变体

- **WHEN** 枚举新增变体而 `match` 带 `_ =>` 通配臂
- **THEN** review 打回：通配臂静默放行新变体属违规，改穷尽 match

#### Scenario: else 静默通过即红

- **WHEN** `else` 分支在输入异常时仍正常返回
- **THEN** review 打回：else MUST 报错而非兜底成功

### Requirement: 铁律十四 覆盖率不得牺牲性能

MUST NOT 为提升覆盖率指标而在热路径增加计算、拷贝、重排或额外分支（如为
触达某分支给快路径加判断、为覆盖造冗余调用）。覆盖率缺口 MUST 用正确途径
解决：直接测私有函数、按 crate 归属度量、结构性不可达代码逐条豁免。性能
不变式（如 S 域数据从存储零拷贝直通、不为覆盖率改写数据流）优先级高于
覆盖率数字。

#### Scenario: 为覆盖加运算即红

- **WHEN** diff 显示为触达未覆盖分支而在产码热路径新增计算/拷贝
- **THEN** review 打回：改用直接测试或逐条豁免

#### Scenario: 零拷贝直通优先

- **WHEN** 覆盖率方案与零拷贝直通路径冲突
- **THEN** 保直通，覆盖率缺口走豁免通道并注明理由

### Requirement: 铁律十五 构造入口用 fromX 工厂，公开面禁裸构造器

四端用户面全部类的构造入口 MUST 是 `fromX` 静态工厂（名单见下方指针），
且在 core/Python/node/浏览器四端 MUST 公开可达且同名（机械映射豁免沿用
铁律十）。裸 `new`/构造器 MUST NOT 出现在任何端公开面：Rust core MUST NOT
有 `pub fn new`，Python MUST NOT 有 `#[new]`，node MUST NOT 有
`#[napi(constructor)]`，浏览器壳 MUST NOT 有公开 `constructor`。
浏览器壳内部 `private constructor(handle)` 是壳持 handle 的传输细节、非构造入口，
不受本铁律管辖。管辖范围 = 四端用户面全部类（机制规则不点名），内部 Rust
结构（`Registry` 等资源表）不受管辖。工厂名单属 API 面细节，唯一正文见
`api-contract` spec「fromX 构造入口名单」，本 spec 不重述。

#### Scenario: 裸构造器即打回

- **WHEN** code-review Standards 轴在任一端公开面发现 `pub fn new`/`#[new]`/
  `#[napi(constructor)]`/公开 `constructor`
- **THEN** 打回：要求改名为 `fromX` 静态工厂并四端同步

#### Scenario: 构造入口四端同名

- **WHEN** `check_verbs.py` 提取四端某类的构造入口名
- **THEN** 四端集合逐名相等（机械 camelCase/snake_case 映射后比较），且无裸
  构造器名（`new`/`constructor`）出现在公开面

#### Scenario: 壳内私有 handle 构造器豁免

- **WHEN** 检查浏览器壳 `constructor`
- **THEN** 仅存在 `private constructor(handle)`（内部传输细节），无公开构造器；
  用户构造一律经 `fromX` 工厂

### Requirement: 铁律编号是名字，编号退役不复用

铁律编号是规则的**名字**而非目录位置：新增铁律取当前最大号 +1，铁律退役
或迁出后其编号 MUST NOT 复用、MUST NOT 重排其余编号，使任意历史引用
（账本、归档 change、review 记录）中的编号永久指向同一规则。文档
MUST NOT 以编号范围（"铁律一~N"）描述铁律集合——范围随增删失效，
用"全部铁律"或点名具体规则。

#### Scenario: 退役编号不复用

- **WHEN** 某条铁律被废除或整条迁出本 spec
- **THEN** 其编号留空，后续新增铁律不占用该号，其余铁律编号不变

#### Scenario: 文档禁写编号范围

- **WHEN** 常驻文档需要指代全部铁律
- **THEN** 写"全部铁律"或点名规则，不写随增删失效的编号区间

### Requirement: 元规则 优先级与单一真相源

本 spec 优先级高于一切临时决定；spec/plan/tasks 与本 spec 冲突时改
spec/plan/tasks，不改铁律（修铁律走独立最高级变更并评估三端影响）。铁律
正文 MUST 只存于本 spec：`AGENTS.md` 只放通用行为准则与指针，不得重述铁律
正文；`openspec/config.yaml` context 只放指针与工件专属规则。语言约定：代码
注释与代码内文档（rustdoc/docstring/JSDoc）一律英文；OpenSpec 工件与规划
文档中文，结构标题与 SHALL/MUST 保持英文。

#### Scenario: 铁律正文唯一存放

- **WHEN** 检查 AGENTS.md 与 openspec/config.yaml
- **THEN** 二者对铁律只有链接/指针与工件规则，无铁律正文重述

### Requirement: 文档语言约定唯一正文在本 spec

文档语言约定的契约级正文 MUST 只存于本 spec 元规则「优先级与单一真相源」
末段；`AGENTS.md` 等 agent 行为准则文档对此只放指针，MUST NOT 重述约定正文。

#### Scenario: 行为准则不重述语言约定

- **WHEN** 检查 `AGENTS.md` 语言相关条目
- **THEN** 该条只含对话行为准则（镜像用户语言、先大白话）与指向本 spec 的
  指针，无文档语言规则正文重述

### Requirement: 元规则 冻结非不可变——有问题必修正

已归档 change、已冻结测试、已定案 spec MUST NOT 成为"不可修改"的理由。发现设计
缺陷、重复实现或错误时 MUST 当轮修正：改实现 + 出对应 spec delta + 同步更新冻结
测试中受影响的断言（断言**意图**不变，实现随契约更新）。"测试已冻结""功能已完成"
"已归档" MUST NOT 用作拒绝修正的论据。冻结的含义是"锁定意图防无意漂移"，不是
"禁止有意修正"；有意修正走正常 spec delta + review 三轴，靠 git log 追溯。

#### Scenario: 以冻结为由拒绝修正即打回

- **WHEN** 实现或 code-review 中以"该测试已冻结 / 该 change 已归档 / 该功能已
  完成"为由拒绝修正已知缺陷
- **THEN** 打回：缺陷 MUST 修正，冻结测试的受影响断言随契约同步更新（意图不变）

#### Scenario: 修正走正常变更通道

- **WHEN** 修正一个已冻结契约的实现（如把两张资源表合并为一张）
- **THEN** 走 spec delta + 更新冻结测试协议断言 + review 三轴，不静默改

### Requirement: 元规则 教学式文档与类型标注

每个公开函数/结构体/类 MUST 有 docs（rustdoc/docstring/JSDoc），跨模块逻辑
与非直观实现 MUST 有行内注释，目标：不懂 RF 的读者仅凭代码内文档即可看懂
程序为何如此编写。术语定义与公式 MUST 直接写进 docs（自包含）——编写以
权威术语源为准，但 MUST NOT 以"见某书某章"代替内容。算法处 MUST 写明公式
来源、近似/适用条件、容差依据（引用 manifest key）。全部公开 API MUST 有
完整静态类型标注（Python 全量 type hints 过 mypy/pyright；TS 禁无差别
`any`）。

代码内文档引用权威书目 MUST 用「书名 + 可访问链接」，引用格式唯一真相源为
根 README 的 References 节；MUST NOT 在代码内文档写本地绝对路径（外部读者
不可访问）。权威术语源的机器限定查阅入口（本机镜像绝对路径 + 许可红线）
唯一落根 CONTRIBUTING.md「Local reference mirrors (this machine only)」表，
换机以路径存在性 `ls` 自检；本 spec 只留指针不留路径。

#### Scenario: 缺 docs 即不完成

- **WHEN** code-review Standards 轴发现公开 API 缺 docs 或类型标注
- **THEN** 该 PR 判不完成

#### Scenario: 代码内文档禁本地路径

- **WHEN** rustdoc/docstring/JSDoc 出现本机绝对路径引用
- **THEN** code-review Standards 轴打回，改用 README References 的书名+链接
  格式

### Requirement: 元规则 代码只写使用信息

代码与配置面向最终用户。`.rs`/`.py`/`.ts` 的注释与 rustdoc/docstring/JSDoc，
以及 `.yml`/`.yaml`/`.toml` 配置的注释，MUST 只描述当前契约（做什么、为什么、
触发条件），MUST NOT 含任何开发过程信息。`scripts/*_allowlist.txt` 兜底白名单
每行均为给人读的说明文本，MUST 同样纳入扫描。本规则分两层，分工明确：

- **固定形态层（门禁强制）**：`scripts/check_comments.py`（命令 `pnpm check:meta`）
  扫描上述六类后缀的注释与 `scripts/*_allowlist.txt`，命中下列**封闭的固定形态
  标记集**即红——这些标记机械可判、零语义歧义：
  1. `LL-` 编号；
  2. CI run 号（`CI run` 后接六位以上数字）；
  3. 动词+日期归因（`Re-enabled` 后接日期、`重新启用` 后接日期、`已标定`）；
  4. 改动名（`openspec/changes/` 含 archive 下现存目录名，动态生成）；
  5. 指向开发文档的指针（`spec: <capability>`、铁律编号——含中文 `铁律N` 与英文
     `ironclad rule N` / `rule N` 写法、`openspec/`、`Plan/`）；
  6. 讨论代号（`design decision` 后接数字、`design D` 后接数字）；
  7. 既有考古叙述短语（`replaces X`、`no longer`、`deviation filed`，
     大小写不敏感）——沿用现行模式，扩面不削既有执法。
     路线图数字代号（中文「阶段」后接数字、英文 `stage`/`phase` 后接数字、
     表示"未成形的临时骨架"或"某功能稍后到来"的英文词）沿用既有模式，一并命中即红。
     标准契约用语 `Deprecated: use X instead` 中的 `deprecated` 不属被禁标记。
- **语义层（AI 审查承担）**：历史归因、口径变更叙述等需理解上下文才能判定的
  考古文字（如中文"某口径已废止""原方案被推翻"式叙述、契约声明与历史归因的
  区分）**不进任何门禁词表**，改由两个 AI 审查环节承担：diff 行内的语义考古
  归「元规则 review 三轴」Standards 轴，被触碰文件的全文归 health-check spec
  的 apply 态体检。门禁只守固定形态，语义判断不交给词表硬匹配。

注释判定口径：`.py` 与 `scripts/*_allowlist.txt` 中，行内 `#` 之后的内容即视为
注释（不限于以 `#` 开头的整行）；当某 `#` 之前未转义的单引号或双引号任一为奇数个
时，该 `#` 判定落在字符串字面量内，整行跳过不扫。其余后缀沿用"以注释前缀开头的行
才算注释"的现行判定。

**文件级豁免**（白名单，白名单之外零豁免）：`pnpm-lock.yaml`（生成物）、
`openspec/changes/archive/` 下的 `.openspec.yaml`（冻结历史）、既有构建目录
（`target`/`target-wasm`/`node_modules`/`.venv`/`dist`/`coverage`/`tmp` 等）、
`openspec/config.yaml`（其路径引用是流程指令的功能语义，非开发过程泄漏）。
历史靠 git log 追溯，不靠注释或配置注释。

#### Scenario: 代码注释写开发文档指针即红

- **WHEN** `.rs`/`.py`/`.ts`/`.yml`/`.yaml`/`.toml` 注释或 rustdoc/docstring/
  JSDoc 出现 `spec: <capability>`、`LL-` 编号、铁律编号、`openspec/` 或
  `Plan/` 指针
- **THEN** `pnpm check:meta` 失败（`scripts/check_comments.py` 命中报告）

#### Scenario: 注释写英文铁律编号即红

- **WHEN** 被扫描文件的注释出现 `ironclad rule` 后接数字，或独立单词 `rule`
  后接数字（如 `rule 2`、`rule-15`）
- **THEN** `pnpm check:meta` 失败（`scripts/check_comments.py` 命中报告）

#### Scenario: allowlist 说明文本写铁律编号即红

- **WHEN** `scripts/*_allowlist.txt` 某行 `#` 之后的说明文本出现铁律编号
- **THEN** `pnpm check:meta` 失败（`scripts/check_comments.py` 命中报告）

#### Scenario: Python 行内注释写被禁标记即红

- **WHEN** `.py` 某行代码后的行内 `#` 注释出现被禁固定形态标记
- **THEN** `pnpm check:meta` 失败（`scripts/check_comments.py` 命中报告）

#### Scenario: 字符串字面量内的井号不误报

- **WHEN** `.py` 某行的 `#` 之前未转义单引号或双引号任一为奇数个（即 `#` 落在
  字符串字面量内）
- **THEN** 该行跳过不扫，`pnpm check:meta` 不因该 `#` 之后内容报错

#### Scenario: 代码注释写改动名或阶段代号即红

- **WHEN** 上述六类文件注释出现 `openspec/changes/` 下任一目录名、
  中文「阶段」后接数字、或英文 `stage`/`phase` 后接数字
- **THEN** `pnpm check:meta` 失败（`scripts/check_comments.py` 命中报告）

#### Scenario: 配置注释写固定形态标记即红

- **WHEN** `.yml`/`.yaml`/`.toml` 注释出现 `LL-` 编号、`CI run` 后接数字、
  `Re-enabled`/`重新启用` 后接日期、`已标定`、`design decision` 后接数字、
  `spec: <capability>`、铁律编号、`openspec/` 或 `Plan/` 指针
- **THEN** `pnpm check:meta` 失败（`scripts/check_comments.py` 命中报告）

#### Scenario: 配置文件豁免白名单不误报

- **WHEN** `pnpm-lock.yaml`、`openspec/config.yaml`、archive 下 `.openspec.yaml`
  或构建目录（含 `tmp`）内的配置文件含上述固定形态标记
- **THEN** `pnpm check:meta` 通过——这些文件在文件级豁免白名单内

#### Scenario: 裸日期不误伤夹具

- **WHEN** 注释或测试夹具出现无动词前缀的裸日期（如版本串含
  `2026-10-13`）
- **THEN** `pnpm check:meta` 通过——日期归因只在动词（`Re-enabled`/`重新启用`）
  后接日期时命中，裸日期不触发

#### Scenario: 语义考古交 AI 审查不进门禁

- **WHEN** 常驻文档或配置注释含需理解语义才能判定的历史归因（如中文"某口径
  已废止"式叙述）
- **THEN** `pnpm check:meta` 与 `pnpm check:md` 均不因该语义内容报错——
  此类考古由 code-review 的 AI 审查承担，门禁词表不覆盖

### Requirement: 元规则 开发者文档引用自解释

开发者文档（`openspec/specs/`、`AGENTS.md`、`CONTRIBUTING.md`、`Plan/`）中的
引用 MUST 一眼可懂、不依赖读者再去定位可能已归档或终将删除的文档：跨文档引用
MUST 用标题跳转链接（`[标题](文件.md#锚点)`）而非章节序号或代号；指向归档的
引用 MUST 是完整路径且该目录 MUST 现存（改名时全仓同步更新）；MUST NOT 以
「见某规划文档第 N 节」「跟踪于某待决清单」等需二次定位的表述替代可直接读出
的结论。路线图数字代号（中文「阶段」后接数字、英文 `stage`/`phase` 后接数字）
MUST NOT 出现在任何 Markdown。本规则 MUST 门禁化：`scripts/check_md.py`
（命令 `pnpm check:md`）扫描全仓 Markdown，扫描范围与命令唯一定义处见
CONTRIBUTING.md；治理 spec 本文、lessons-learned 账本与 archive 均不豁免——
治理 spec 正文描述被禁词时 MUST 用描述性表达（不含字面触发词），使门禁可
零豁免扫描全仓。

#### Scenario: 文档面阶段代号命中即红

- **WHEN** 任一 Markdown（含 `openspec/specs/`、`Plan/`、
  `openspec/changes/archive/`）出现「阶段」后接数字或英文 `stage`/`phase`
  后接数字
- **THEN** `pnpm check:md` 失败（`scripts/check_md.py` 命中报告）

#### Scenario: 归档指针指向不存在目录即红

- **WHEN** Markdown 出现行内代码形态的 `openspec/changes/archive/<name>/`
  完整路径而该目录不存在
- **THEN** `pnpm check:md` 失败（改名后残留旧路径被捕获）

#### Scenario: 治理 spec 反例不触发自身门禁

- **WHEN** 治理 spec 正文描述被禁止的考古词
- **THEN** 以描述性语言表达（如"英文阶段词后接数字"），不含字面触发词，
  `pnpm check:md` 通过

#### Scenario: 引用需二次定位即打回

- **WHEN** code-review Standards 轴发现开发者文档用章节序号、讨论代号或
  "见某规划文档"式表述指代结论，而结论未就地写出
- **THEN** 判不完成，要求改写为自包含表述或标题跳转链接

### Requirement: 元规则 文档受众分层

全部规矩文档的受众 MUST 是 AI：`AGENTS.md`（行为准则 + 指针）、
`openspec/specs/README.md`（spec 路由单入口，见「元规则 spec 路由单入口」）
构成 **AI 必读区**；其余 spec（本 spec、lessons-learned 账本、各能力 spec）、
`openspec/config.yaml`（工件规则与流程钩子）与各子项目 README（本目录命令）
MUST 经 README 路由按需读取。人只看区只有两项——根 README（项目是什么）
与 AI 呈上的决策表/全景表。人 MUST NOT 被要求阅读细节或撰写账本；
人的职责 = 决策方向与点名执行。

内容按变更级别归层，每条事实 MUST 只存一份正文：① 契约级决定（改动波及
已发布代码/跨端契约）MUST 入本 spec，走最高级变更；② agent 行为准则
（约束执行动作而非系统状态）MUST 入 `AGENTS.md`，保持精简（准则 + 指针，
MUST NOT 重述 spec 正文与内容清单细节）；③ 事件级事实（踩坑、实现决策、
人工纠正）MUST 只入 lessons-learned 账本。同一事实 MUST NOT 跨层重复。

Plan/ 生命周期（只放未执行任务、结论吸收后删除、终态整目录清空）的
**唯一正文 MUST 是 `openspec/config.yaml`** 的 `operations` 段——规则正文
随执行钩子存放，注入链最短；`AGENTS.md` 与 `CONTRIBUTING.md` 对此 MUST
只留指针，MUST NOT 重述正文。

各文档的内容分配清单属第②层执行细节，只列于 `openspec/specs/README.md`
（按两区组织），清单增删不触发本 spec 变更。

#### Scenario: 新事实正确归层

- **WHEN** 产生一条新信息（坑/决定/准则/契约）
- **THEN** 按判据归入唯一层，其余层不出现其正文

#### Scenario: 坑只进账本

- **WHEN** 新增环境坑或实现决策记录
- **THEN** 仅出现在 lessons-learned 账本，README/CONTRIBUTING 无新增坑节

#### Scenario: 清单调整不动宪法

- **WHEN** 内容分配清单需要调整（新增目录/章节改归属）
- **THEN** 只改 `openspec/specs/README.md`，本 spec 与 `AGENTS.md` 不动

#### Scenario: 规矩文档不要求人读细节

- **WHEN** 某文档条目把人类设为读者或执行者（要求人扫清单、写记录、
  逐条核对）
- **THEN** 判违规：改写为 AI 的执行动作，人侧只保留决策与点名

#### Scenario: Plan 生命周期正文唯一

- **WHEN** 检查 `AGENTS.md`、`CONTRIBUTING.md`、`openspec/config.yaml`
  三处关于 Plan/ 生命周期的表述
- **THEN** 仅 `config.yaml` 有正文，另两处为指针，无第二份正文

#### Scenario: 必读区收敛为两文件

- **WHEN** 检查 `AGENTS.md` 文档阅读入口与 `openspec/specs/README.md`
- **THEN** 必读区只有 AGENTS.md 与 specs/README.md 两项，其余 spec 的
  阅读时机只出现在 README 路由行，不散现于 AGENTS.md

### Requirement: 元规则 知识产权合规

本项目算法与 API 借鉴第三方公开作品，知识产权合规是发布前置硬约束：
① 借鉴 MUST clean-room——只取算法思想、数学方法、接口语义与规范格式，
实现 MUST 用目标语言习惯独立重写；MUST NOT 逐行翻译或结构性照搬第三方
源码（变量命名、函数切分、注释文字、组织顺序）。② GPL 源 MUST NOT 有
任何代码或逐行翻译件进入本仓，仅 MAY 参考其输入输出定义与算法思想；
GPL 源名单属事件级事实，唯一正文见账本许可表 `LL-029`。③ 借鉴第三方算法的函数
MUST 在 rustdoc/docstring 标注算法出处（书目 DOI、规范节名或上游项目
URL）——出处标注是独立实现的证据链。④ 第三方代码或派生数据进入分发物
时其声明 MUST 随分发（见 license-compliance spec）。⑤ 受版权保护的书籍
MUST NOT 复制原文/图表进本仓文档，仅 MAY 引用思想与书目信息。⑥ 商标
（Touchstone®）MUST 尊重，用法见 license-compliance spec。

#### Scenario: GPL 代码混入即事故

- **WHEN** review 发现任何源自 GPL 许可上游项目的代码或逐行翻译件
- **THEN** 立即移除并打回；该 LL 计入复发记录

#### Scenario: 借鉴实现标注出处

- **WHEN** 新算法函数借鉴自第三方（书/开源项目/规范）
- **THEN** 函数级 rustdoc/docstring 含出处标注，review Standards 轴
  逐条核对

#### Scenario: 参考前先查许可

- **WHEN** agent 或人准备参考某第三方项目/书籍
- **THEN** 先在账本许可表核对其 license；GPL 源只读思想不开代码

### Requirement: 元规则 提案工件必带三节

在途 change 的 `proposal.md` MUST 含 `## Non-goals`、`## Prior art`、
`## 专家增补` 三节。前两节 MUST 有实质内容：Non-goals 至少一条非空条目；
Prior art 至少一条非空条目且含 URL、仓库内文件路径或「无现成方案」声明
之一（纯套话不算出处）。`## 专家增补` 存在性硬、内容可空：节缺失即红，
节为空或仅写「无」合法（诚实无增补是合法出口）；非空时每条增补 MUST 含
具体指涉——反引号标识符、仓库内文件路径或 URL 之一，泛谈无具体指涉视为
注水即红。无在途 change 时视为通过。已归档 change
（`openspec/changes/archive/`）不回溯校验——历史不改写。本规则 MUST 门禁化：
`scripts/check_proposal.py`（命令 `pnpm check:meta`）扫描在途 proposal，
缺节即红，零豁免；`openspec/config.yaml` 的 `rules.proposal` 与本脚本判定
字面严格一致，软提示与硬闸门不脱节。增补的语义质量（是否真是专家级发现）
归 review，不属门禁。

#### Scenario: 缺节即红

- **WHEN** 在途 `openspec/changes/<name>/proposal.md` 缺 `## Non-goals`、
  `## Prior art` 或 `## 专家增补` 任一节，或前两节下无实质内容
- **THEN** `pnpm check:meta` 失败（`scripts/check_proposal.py` 命中报告，
  `::error::` 指明文件与缺失节名）

#### Scenario: 无先例走合法出口

- **WHEN** Prior art 节写明「无现成方案」及理由，不含 URL 或文件路径
- **THEN** `pnpm check:meta` 通过——零豁免针对的是缺节与空节，不针对
  诚实声明无先例

#### Scenario: 专家增补空节合法

- **WHEN** `## 专家增补` 节为空或仅写「无」
- **THEN** `pnpm check:meta` 通过——闸门查存在性，不强制有内容

#### Scenario: 专家增补注水即红

- **WHEN** `## 专家增补` 节非空，且某条增补不含反引号标识符、仓库内
  文件路径或 URL（泛谈无具体指涉）
- **THEN** `pnpm check:meta` 失败——每条增补须指到本任务的具体文件 /
  接口 / 测试名

#### Scenario: 归档不回溯

- **WHEN** change 归档进 `openspec/changes/archive/`
- **THEN** 该 proposal 退出扫描范围，闸门不因旧文件缺新节而红

### Requirement: 元规则 apply guidance 收尾覆盖门禁

`openspec/config.yaml` 的 `operations.apply.guidance` 每条 MUST 携带一个
锚点词（该条的机器可查标识）。在途 change（`openspec/changes/<name>/`，
不含 `archive/`）的 `tasks.md` MUST 逐条覆盖全部 guidance 锚点：每条锚点
至少出现在一个打勾任务行（`- [ ]` 或 `- [x]`）中。判定只查存在性、不数
次数——锚点在正文其他位置重复出现不影响判定；散文行（非打勾任务行）含
锚点不算覆盖。人工裁决跳过某条 guidance 时，MUST 写成打勾任务行并含该
锚点、"跳过"字样与 ISO 日期（`YYYY-MM-DD`），此为合法出口——闸门只拦
静默漏抄，不推翻人工裁决。本规则 MUST 门禁化：`scripts/check_proposal.py`
（命令 `pnpm check:meta`）执行上述校验，缺哪条锚点即红并指名该条；
已归档 change 不回溯校验——历史不改写。无在途 change 时视为通过。

#### Scenario: 静默漏抄即红

- **WHEN** 在途 change 的 `tasks.md` 没有任何打勾任务行含某条 guidance
  的锚点词
- **THEN** `pnpm check:meta` 失败（`scripts/check_proposal.py` 命中报告，
  `::error::` 指明 change 名与缺失的锚点词）

#### Scenario: 明示跳过合法

- **WHEN** `tasks.md` 某打勾任务行同时含某锚点、"跳过"字样与 ISO 日期
  （如 `- [ ] 7.3 apply 态体检：经人工裁决跳过（2026-11-16）`）
- **THEN** `pnpm check:meta` 通过——该条视为已覆盖，裁决留痕在任务行内

#### Scenario: 散文提及不算覆盖

- **WHEN** 某锚点词只出现在 `tasks.md` 的非打勾行（标题、说明散文、
  Workflow follow-up 圆点）
- **THEN** `pnpm check:meta` 失败——覆盖判定只认打勾任务行

#### Scenario: 多次提及不加分也不报错

- **WHEN** 同一锚点在打勾任务行出现多次（一条 guidance 拆成多条任务，
  或锚点词在别处被顺带提及）
- **THEN** `pnpm check:meta` 通过——判定为存在性，非计数相等

#### Scenario: 归档不回溯锚点校验

- **WHEN** change 归档进 `openspec/changes/archive/`
- **THEN** 其 `tasks.md` 退出扫描范围，闸门不因旧文件缺锚点任务而红

### Requirement: 元规则 决定捕获进 change

讨论中拍板的每个决定 MUST 当场写入在途 change（`openspec/changes/<name>/`，
不含 `archive/`）的 `proposal.md` 之 `## 已定裁决` 段，逐条以反引号包裹的
关键词标识；该段 MUST 存在且非空。每个关键词 MUST 在 `tasks.md` 至少有一个
含同关键词的任务行，使决定具备 apply 执行载体。本规则 MUST 门禁化于
`scripts/check_proposal.py`（命令 `pnpm check:meta`），缺则红并指名缺的关键词；
已归档 change 不回溯校验。本规则取代旧裁决"琐碎文档修复直接改、不新开 change"。

#### Scenario: 决定无任务载体即红

- **WHEN** 在途 change 的 `proposal.md` 某关键词在 `tasks.md` 没有任何含
  同关键词的任务行
- **THEN** `pnpm check:meta` 失败（`scripts/check_proposal.py` 命中报告，
  `::error::` 指明 change 名与缺载体的关键词）

#### Scenario: 已定裁决段缺失或空即红

- **WHEN** 在途 change 的 `proposal.md` 没有 `## 已定裁决` 段，或该段无任何
  反引号关键词条目
- **THEN** `pnpm check:meta` 失败——该段必须存在且非空，不设"写无"出口

#### Scenario: 扩容或新开合法

- **WHEN** 决定与当前在途 change 不同主题域，或当前无在途 change
- **THEN** 先尝试扩容当前 change；不强塞，塞不下则新开 change 承载——两种落笔
  方式均合法，闸门只要求最终每个关键词在其所属 change 内有任务载体

#### Scenario: apply 中途追加决定

- **WHEN** apply 进行中拍板了新决定
- **THEN** 当场追加进 `## 已定裁决` 段并补对应任务行；收尾复查每个关键词任务
  已打勾，未打勾即红——防迟到决定蒸发

#### Scenario: 归档不回溯决定捕获

- **WHEN** change 归档进 `openspec/changes/archive/`
- **THEN** 其 `proposal.md`/`tasks.md` 退出扫描范围，闸门不因旧文件缺已定裁决
  段而红——历史不改写

### Requirement: 元规则 最小规则原则

规矩文档（`AGENTS.md`、本 spec、`openspec/config.yaml`、lessons-learned 账本）
MUST 以"能完整表达预期行为的**最小信息集**"为编写目标，而非穷举规则清单；
约束形态上**动作边界**（拦住不可逆后果的硬闸，如未点名禁止执行、不主动
commit）优于**过程管束**（规定如何思考与问答的软约束），前者少而硬地保留，
后者默认不写入常驻文档。细则见下方三个 Scenario；`AGENTS.md` 只留对应
准则句与指向本 Requirement 的指针。本条外部依据的出处链接只存立案
change 的 Prior art，不入宪法正文。

#### Scenario: 已有门禁不再重述

- **WHEN** 某规则已被 `scripts/` 闸门或 CI 步骤强制，而常驻文档写出其
  全部判据与格式细节
- **THEN** review Standards 轴判冗余，要求压成"必跑命令"一句 + 指针

#### Scenario: 新增规则先查重

- **WHEN** 准备向 `AGENTS.md` 或本 spec 新增一条规则
- **THEN** 先确认既有门禁/规则未覆盖；已覆盖则只改指针，不新增正文

#### Scenario: 仪式不入常驻

- **WHEN** 提议向常驻准则添加固定问答格式、档位表或打勾自检清单
- **THEN** 默认拒绝；确有必要时须先门禁化（可机检），否则只允许进
  `Plan/` 临时文档

### Requirement: 元规则 文档引用有效性机器闸门

文档与代码注释里的路径/命令引用 MUST 由机器判定有效性，MUST NOT 采信 agent 的
"已 grep 确认"散文。闸门分两层，均接进 `pnpm check:meta`（命令唯一定义处为根
`package.json`）：

- **常驻层** `scripts/check_dead_paths.py`：与任何 change 无关，每次 `pnpm check`
  必跑。扫描域为现行态文档（`openspec/specs/`、各 README、`CONTRIBUTING.md`）与
  代码注释中的路径 token。被检 token MUST 以真实文件扩展名结尾（`.rs`/`.py`/`.ts`/
  `.mjs`/`.json`/`.md`/`.toml`/`.yaml` 等）——裸目录泛指（`dist/`、`src/`、`tests/`
  这类只表"某类目录"概念、不指向具体文件者）MUST NOT 被检，否则误红。判据按文档性质二分：
  - **现行态文档与代码注释**：路径不存在即红——这些文本陈述当前现实。
  - **`Plan/`**：路径不存在且 git 历史（`git log --diff-filter=A`）里出现过即红
    （过时残留）；从未出现过则放行（未来计划文件）。
  - **lessons-learned 账本**（`openspec/specs/lessons-learned/`）MUST NOT 被检——
    账本按设计引用违规旧路径作反面证据，扫描等于销毁证据（与 `check_md.py` DECISION TAG
    的账本豁免、review 三轴的账本考古豁免同口径）。
  - 例外只收三类：外部仓库路径、构建生成物、spec 有意描述的未来文件（`planned`）。
    MUST 登记在 `scripts/dead_paths_allowlist.txt`，一行一条附理由；缺理由即红。
  - 相对路径判存在时 MUST 依次尝试仓库根、文件所在目录、最近的含 `package.json` 或
    `Cargo.toml` 的祖先目录——包内/crate 内相对路径（如 `browser/dist/values.generated.mjs`、
    `core/scripts/dump.rs`）真实存在，不解析即误红。
- **apply 层** `scripts/check_proposal.py`：`旧名清零` 锚点的退役清单（改名/移动/删除的
  文件路径、这些路径的 basename（仅当该 basename 在全仓历史中唯一对应被改名者）、
  `package.json` script 键差集、`Cargo.toml` features/members 键差集）与 `引用归位`
  锚点的搬动文件清单（改名/移动/删除的文件路径）MUST 由脚本从本次 diff 推导。
  MUST NOT 由 agent 手写清单。打勾项由脚本自己全仓 grep
  判卷（扫描域含 `Plan/` 与代码注释，排除 `openspec/changes/archive/`、
  `target*`、`dist`、`node_modules`、`.venv`、`coverage`），命中即红并报文件+行号。

  该 diff 的基线 MUST 是「本 change 首次提交的前一个 commit」，MUST NOT 是 `HEAD`——
  基线取 `HEAD` 时改动一旦 commit，工作区变干净、diff 报空，已提交的改名/删除全部漏检
  （门禁"看不见却显示通过"）。基线由脚本机器推导：取本 change 目录
  （`openspec/changes/<name>/*`）首次提交的前一个 commit；改名识别 MUST 显式开启
  （`-M`），不依赖各人 git 配置。change 目录尚无任何提交（纯起草期）或基线推导失败
  （如 CI 浅克隆取不到历史、目录已归档移入 `archive/`）时 MUST 回退 `HEAD`，且回退
  MUST 向 stderr 出声说明「已提交改动不在核对范围内」，MUST NOT 静默。

  清单 MUST 先由脚本算出再判卷：清单非空时，收尾任务申报「不适用」MUST 即红——
  MUST NOT 存在"写一句不适用就让门禁闭嘴"的自报出口；清单为空时该任务无需申报即放行。

容差：存在性与退出码闸门，无数值阈值；扫描域排除表与 `scripts/check_md.py` 的
跳过目录口径一致，不另立一套。

#### Scenario: 已提交的改名删除仍被核对

- **WHEN** 某 change 在 apply 期已 commit 了文件改名/删除，工作区干净，收尾跑
  `scripts/check_proposal.py`
- **THEN** 闸门仍以「本 change 首提交父」为基线推导出该改名/删除路径并核对清单——
  改动 commit 后门禁不失效

#### Scenario: 清单非空却申报不适用即红

- **WHEN** 机器清单非空（本 change 确有改名/移动/删除的文件），而收尾任务行申报「不适用」
- **THEN** `pnpm check:meta` 非零退出——不存在"写不适用即放行"的自报出口

#### Scenario: 基线推不出时回退并出声

- **WHEN** 脚本无法定位本 change 首提交（纯起草期无提交、CI 浅克隆取不到历史、或目录
  已归档）
- **THEN** 回退以 `HEAD` 为基线，且向 stderr 打印一行说明已提交改动不在核对范围内——
  回退不静默，避免把失明重新放回而无人知

#### Scenario: 现行态文档死路径即红

- **WHEN** `openspec/specs/` 或某 README 的正文出现一个以真实扩展名结尾、当前不存在
  且从未在 git 历史出现过的路径 token
- **THEN** `pnpm check:meta` 非零退出并报该文件与行号——写错的路径不因"从未存在"而放行

#### Scenario: Plan 里的未来路径放行

- **WHEN** `Plan/` 某文档提到一个当前不存在、git 历史里也从未出现过的路径
- **THEN** `pnpm check:meta` 通过——计划中待创建的文件不是死引用

#### Scenario: Plan 里的过时路径即红

- **WHEN** `Plan/` 某文档把一个 git 历史里存在过、现已消失的路径当现行事实提及
- **THEN** `pnpm check:meta` 非零退出并报该文件与行号——计划文档不豁免过时残留

#### Scenario: 账本证据引用豁免

- **WHEN** `openspec/specs/lessons-learned/` 某账本条目引用一个已退役的旧路径作反面证据
- **THEN** `pnpm check:meta` 不报错——账本扫描域整体豁免，改了等于销毁违规证据

#### Scenario: 裸目录泛指不检

- **WHEN** 现行态文档出现 `dist/`、`src/`、`tests/` 这类只表目录类别概念、不以真实
  文件扩展名结尾的裸目录 token
- **THEN** `pnpm check:meta` 不因此报错——被检 token MUST 以文件扩展名结尾，
  目录泛指无具体指向不作判定

#### Scenario: 同名活文件不误红

- **WHEN** 某退役路径的 basename 在仓库里仍有同名活文件（如 `publish_shell.mjs`
  住在 `browser/scripts/`）
- **THEN** 闸门不因该同名活文件报错——只有全路径或唯一 basename 才是有效信号

#### Scenario: 非唯一 basename 不查短名

- **WHEN** 某被改名文件的旧 basename 是通用名（`spec.md`、`test.sh` 这类在历史上
  对应过多个不同文件者）
- **THEN** apply 层不查该短名——避免同名活文件造成假红

#### Scenario: 消失的 script 键被机器列出

- **WHEN** 本次 diff 从某 `package.json` 删除了一个 script 键，而某活文件仍提及该键名
- **THEN** `pnpm check:meta` 非零退出并报该文件行号——裸符号退役不依赖 agent 申报

#### Scenario: 漏报不再可能

- **WHEN** agent 在 tasks.md 的 `旧名清零` 项里少写或漏写退役路径，随后打勾
- **THEN** `pnpm check:meta` 仍非零退出——退役清单由脚本从 diff 推导，与 agent 写了
  什么无关

#### Scenario: allowlist 缺理由即红

- **WHEN** `scripts/dead_paths_allowlist.txt` 某行没有理由说明，或所登记项不属于
  外部仓库路径/构建生成物/spec 有意描述的未来文件三类
- **THEN** `pnpm check:meta` 非零退出——例外清单不是"暂时不想修"的收纳处

#### Scenario: crate 内相对路径不误红

- **WHEN** 某 rust 代码注释引用一个 crate 内相对路径（如 `core/scripts/dump.rs` 的
  注释以 crate 内相对形式 scripts/dump.rs 引用），该文件相对其 `Cargo.toml` 祖先真实存在
- **THEN** `pnpm check:meta` 不报错——相对路径按最近的 `package.json`/`Cargo.toml` 祖先解析

#### Scenario: spec 描述的未来文件经 allowlist 放行

- **WHEN** live spec 引用一个尚未立项或尚未生成、但已在 allowlist 登记为 `planned`/
  `generated` 并附理由的路径（如 `oracle/gen_golden.py`）
- **THEN** `pnpm check:meta` 不报错——有意描述的未来态不是过时残留

#### Scenario: 归档历史不追溯

- **WHEN** `openspec/changes/archive/` 内的文档含已退役路径
- **THEN** 两层闸门均不报错——冻结历史是既成证据，扫描域排除该目录

### Requirement: 元规则 治理脚本覆盖率确定性

治理脚本（`scripts/` 下被 `pnpm check:meta` 调用的闸门）的 100% 测试覆盖率 MUST
由 `tmp_path` fixture 确定性达成——每一行可执行代码的存在性测试 MUST 在 `tmp_path`
里自建所需输入（文件、目录、git 状态），MUST NOT 依赖仓库工作树里 gitignored 的
构建产物或测试输出残留（如 `coverage/`、各包 `dist/`、`typescript/.vitest/`）来
触发某行。本地绿而干净检出红即违规：覆盖率是 `pytest` 全量跑出来的，单脚本本地跑
绿不能证明干净检出也绿。

- 容差：纯语义约束，由 review Standards 轴人工核查（见「元规则 review 三轴」），
  无机器阈值——"覆盖率是否依赖工作树残留"无法用固定词表判定，唯一可靠的机器检测
  是干净克隆跑 `pnpm check`，本仓库以 CI（`actions/checkout` 全新检出）承担该检测。
- 反例锚点：`scripts/check_dead_paths.py` 的 `if not path.is_file()` 兜底行若仅被
  gitignored 的 vitest 残留目录（`typescript/.vitest/attachments/failure-screenshots/`
  下名为 `*.test.ts` 的目录）触发，干净检出无此残留即致覆盖率掉到 99%——此类行
  MUST 由 `tmp_path` fixture 触发。

#### Scenario: 兜底行由 fixture 覆盖不靠残留

- **WHEN** 治理脚本有一行只在"扫到名字像代码实为目录"等边缘输入下才执行
- **THEN** 该行 MUST 由 `tmp_path` 里自建的目录/文件触发，MUST NOT 依赖工作树里
  gitignored 残留——干净检出跑 `pnpm check` 覆盖率仍为 100%

#### Scenario: 本地绿不等于干净检出绿

- **WHEN** 某治理脚本改动后本地 `pnpm check` 全绿
- **AND** 其覆盖率依赖了仅本地存在的 gitignored 产物
- **THEN** 该改动视为未完成——CI 全新检出会因覆盖率不足 `fail_under` 而红，
  Standards 轴 MUST 打回并要求把触发条件移入 `tmp_path` fixture

### Requirement: 元规则 review 三轴

合并前 review MUST 三轴并行，逐轴给出结论：

- **Standards**：对照本 spec 全部铁律与元规则 + 代码坏味道；其中
  「元规则 代码只写使用信息」的**语义层考古**（历史归因、口径变更叙述、
  契约声明与历史归因的区分）由本轴 AI 审查承担——门禁只拦固定形态标记，
  需理解上下文才能判定的考古文字在本轴逐行核查本次 diff；`openspec/`
  下的 archive、lessons-learned 账本与 `Plan/` 不在本轴考古审查范围
  （冻结历史与临时笔记）。diff 之外的全文考古由「diff 审后专职全文考古
  步骤」收口（见下方 Scenario 与 health-check spec）。
- **Spec**：对照本 change 的 `specs/` delta 逐条核实现是否落地；
- **Lessons**：对照 lessons-learned 账本 INDEX 逐条核对，命中即打回，
  并按该条目的复发检测方法复验。

任一轴命中违规即打回，不得以"其余轴通过"抵销。跨绑定改动另跑
`pnpm test:cross`；CI 全绿是合并前置条件。三轴的执行者是 agent，
人只看结论表。

**结论须附证据**：任一轴给出"通过"结论时 MUST 附该结论所依据的**实际执行记录**
——跑过的命令原文与其原始输出（含退出码）、或核对过的文件+行号清单。无执行记录的
"已审/已核对/确认无误"视为该轴未执行，等同打回。本条把"agent 自报完成"与
"机器/命令可复核的完成"分开：机械判定 MUST 由闸门脚本承担，语义判断 MAY 由 agent
承担但 MUST 留可复跑的证据。

#### Scenario: 命中账本即打回

- **WHEN** Lessons 轴发现改动命中 INDEX 某条目的情形
- **THEN** 打回该改动，按该条目登记的检测方法复验后重新 review

#### Scenario: 轴间不可抵销

- **WHEN** 某轴判违规而其余轴通过
- **THEN** 仍打回——三轴是并列闸门，不是加权评分

#### Scenario: spec 与实现脱节即打回

- **WHEN** Spec 轴发现 delta 中某 Requirement 在代码无对应落地
- **THEN** 判不完成，要求补实现或撤该 Requirement

#### Scenario: 语义考古由 Standards 轴打回

- **WHEN** Standards 轴发现本次 diff 改动的行内含门禁词表未覆盖的语义考古
  （历史归因、口径变更叙述）
- **THEN** 该轴判违规打回，要求改写为只陈述当前契约——不因"门禁未报"而放行

#### Scenario: diff 审后专职全文考古步骤

- **WHEN** 三轴 review（审 diff）完成
- **THEN** MUST 另有一道专职步骤对 diff 触碰文件的**全文**做语义考古审查
  （机制与只读纪律见 health-check spec 的 apply 态体检）——三轴审 diff
  确认本次变更准确有效，专职步骤收口"被触碰但不在 diff 内"的旧考古，
  两步分工不可互相替代

#### Scenario: 冻结历史与临时笔记不入考古审查

- **WHEN** Standards 轴审查范围涉及 `openspec/changes/archive/`、
  lessons-learned 账本或 `Plan/`
- **THEN** 不对这些位置做语义考古打回——冻结历史证据与在途临时笔记豁免

#### Scenario: 无执行记录的通过结论视为未审

- **WHEN** 某轴给出"通过"但未附实际执行记录（命令原文 + 原始输出/退出码，
  或核对过的文件+行号清单）
- **THEN** 该轴判未执行并打回——散文式"已核对确认"不构成审查证据

### Requirement: 元规则 任务完成须独立核验

每个 OpenSpec 任务的"打勾"（`tasks.md` 里 `- [x]`）MUST 由独立于执行者的核验
承担，使"声称完成"与"实际完成"分离。核验链 MUST 终止于确定性命令的退出码，
MUST NOT 终止于任何 LLM 的自报；闸门边界只到"抓漏做/空勾"，不以"防 reviewer
自身伪造退出码"为目标（无法自证）。apply 期每个产生改动的任务 MUST 由 worker
子代理执行、reviewer 子代理独立核验，主代理 MUST NOT 既当执行者又当裁判；
worker/reviewer 定义文件 MUST 入库于 `.github/agents/`。本规则 MUST 门禁化于
`scripts/check_tasks.py`（在 pre-commit 与 apply 末尾跑，MUST NOT 进 CI），
缺证据即红。`tasks.md` 每个任务行 MUST 带 `验证:` 字段且值为可复跑命令——
`验证: none` 不被接受（判定型任务的验证写成产物存在性与逐维标题计数等可复跑
形式；留 `none` 豁免即给任何任务留自称判定型的后门），门禁化于
`scripts/check_proposal.py` 与 `scripts/check_tasks.py`，两者均只查在途 change、
MUST NOT 回溯 `archive/`。

判卷器复跑验证命令 MUST 按**极大命令集**执行，使一条命令一次运行内只真跑一遍：
先收集全部已勾任务的 `验证:` 命令，再按根与子包 `package.json` 的脚本图展开
嵌套（`pnpm check` 自动含其 && 链内的 `check:md`/`check:meta` 等，`pnpm -C <dir>`
跟进该子包 `package.json`），凡被另一条待跑命令覆盖者从列表删除，剩下的极大
命令各跑一遍。展开边界止于 `package.json` 脚本图，MUST NOT 解析 shell 脚本内部
调用链。验证命令指向判卷器自身（`check_tasks.py` 或 `pnpm check:tasks`）时
MUST 从列表去重跳过——不报错、不递归（"给判卷器加闸门"这类任务的验证命令本就
应是它，报错等于把合法任务判死）。极大命令失败时，被它覆盖的任务 MUST 全部
判未完成，报错 MUST 写明该 && 链断在哪一段。

`verdict: approved` 的 findings 文件 MUST 含实质正文，MUST NOT 只有机器头
（verdict/command/exit_code/severity）——正文按任务类型分级：普通任务 ≥1 行
非空结论；体检类任务 MUST 含维度全名标题行（如"维度①文档断言"）与逐维结论行
（"已查，无"是合法结论），维度集合按体检态取——findings 头部 `state: apply`
（缺省即 apply）查①②③④四维，`state: archive` 查①-⑤全五维（health-check
spec 规定维度⑤与符号级子项仅 archive 态适用）。容差：存在性、逐维标题计数与
退出码闸门，无数值阈值。

修复循环 MUST NOT 超过 5 轮（第 1-3 轮复用原 worker，第 4-5 轮换 fresh 上下文
并升级更强模型，第 5 轮仍红升级主代理裁决）；reviewer 发现分 Critical/Important
（阻塞打回）与 Minor（不阻塞）三级，Out-of-Scope 观察 MUST NOT 延长循环或阻塞任务。

#### Scenario: reviewer 复跑命令并写 findings

- **WHEN** reviewer 核验某任务
- **THEN** MUST 复跑该任务的 `验证:` 命令取真实退出码、读 `git diff HEAD` 工作区
  改动，把结论写入 `.findings/task-<任务号>-r<轮次>.md`（含 verdict/command/
  exit_code/severity 字段与逐维或逐条结论正文；`.findings/` 不入 git，随 change
  归档进 archive）；MUST NOT 采信 worker 自报（本仓 worker 不写任何报告文件）

#### Scenario: 打勾无 findings 即红

- **WHEN** `tasks.md` 某任务为 `- [x]` 但 change 的 `.findings/` 下无对应
  `task-<任务号>-r*.md`
- **THEN** `scripts/check_tasks.py` 失败并指明缺 findings 的任务号

#### Scenario: 复跑退出码非零即红

- **WHEN** `check_tasks.py` 复跑某 `- [x]` 任务的极大验证命令，退出码非零
- **THEN** 该闸门失败——打勾不成立，任务须回退为 `- [ ]` 并修复

#### Scenario: findings 未通过即红

- **WHEN** 某 `- [x]` 对应 findings 的 verdict 非 approved（含未闭合 Critical/Important）
- **THEN** `check_tasks.py` 失败——reviewer 未放行，任务不得算完成

#### Scenario: findings 零正文即红

- **WHEN** 某 `- [x]` 的 findings 文件写 `verdict: approved` 但机器头之外无正文，
  或体检类任务缺任一维度标题行
- **THEN** `check_tasks.py` 失败并指明任务号——零正文盖章是橡皮章，不构成核验

#### Scenario: 验证命令为 none 即红

- **WHEN** 在途 change 的 `tasks.md` 某任务行写 `验证: none`
- **THEN** `check_tasks.py` 与 `check_proposal.py` 失败并指明任务行——判定型
  任务须改写为可复跑的产物存在性/逐维计数命令

#### Scenario: 判定类任务无 findings 即红

- **WHEN** 某 `- [x]` 任务无任何可复跑 `验证:` 命令（旧口径 `验证: none`）且无
  对应 findings 文件
- **THEN** `check_tasks.py` 失败——判定类任务既缺可复跑命令又缺 findings，
  双重不成立（旧口径的"none 豁免复跑"已随禁 `验证: none` 废止）

#### Scenario: 任务行缺验证字段即红

- **WHEN** 在途 change 的 `tasks.md` 某任务行无 `验证: \`<命令>\`` 字段
- **THEN** `scripts/check_proposal.py` 失败并指明缺字段的任务行

#### Scenario: 嵌套命令只跑一遍

- **WHEN** 同一 change 的 tasks.md 同时有验证 `pnpm check` 与验证 `pnpm check:meta`
  的已勾任务
- **THEN** `check_tasks.py` 只跑 `pnpm check` 一遍（`check:meta` 被其覆盖而删除），
  MUST NOT 先跑 `check:meta` 再在 `check` 内重复跑它

#### Scenario: 验证命令指向判卷器自身时跳过不递归

- **WHEN** 某已勾任务的 `验证:` 命令是 `pnpm check:tasks` 或
  `python3 scripts/check_tasks.py`
- **THEN** `check_tasks.py` 从待跑列表中去重跳过该命令，不报错、不复跑自己，
  该任务仍照常校验 findings——判卷器自身的闸门由外层那次运行承担

#### Scenario: 极大命令失败时覆盖任务一并判红

- **WHEN** 极大命令 `pnpm check` 在其 && 链前段（如 `check:md`）失败，
  另有任务的验证命令是被它覆盖的 `pnpm check:meta`
- **THEN** 两个任务都判未完成，报错写明链断于 `check:md`、`check:meta` 未跑到——
  无证据不判绿

#### Scenario: reviewer 越界写文件即红

- **WHEN** reviewer 在 change 顶层散落 `task-*.md`，或在 `.findings/` 内新增/修改
  `task-*.md` 以外的文件
- **THEN** `check_tasks.py` 失败——reviewer 只许在 `.findings/` 写报告，越界写动作即红

#### Scenario: 修复循环超上限升级裁决

- **WHEN** 某任务 reviewer 连续打回达 5 轮仍未通过
- **THEN** 停止自动循环，升级主代理裁决——MUST NOT 进入第 6 轮无限重试

#### Scenario: Minor 与越界观察不阻塞

- **WHEN** reviewer 某发现分级为 Minor，或属 Out-of-Scope 观察
- **THEN** 该发现不触发打回、不延长修复循环——只有 Critical/Important 阻塞

#### Scenario: superpowers 未安装时优雅跳过

- **WHEN** `check_tasks.py` 运行时 `~/.claude/superpowers` 不存在
- **THEN** 跳过 skill 相关校验、仍执行 findings 与退出码校验，闸门不因缺 superpowers 报错

#### Scenario: 不回溯已归档 change

- **WHEN** `check_tasks.py` 扫描 change 目录
- **THEN** 只判 `openspec/changes/` 下在途 change，`archive/` 内历史任务的
  `验证: none` 与旧口径 findings MUST NOT 使闸门变红

### Requirement: 元规则 规则生命周期

每条规则从诞生到退出 MUST 走归层路由与退役判据，防止规则堆只增不减：

- **归层路由**（新增规则先定落点，单一正文）：跨端产品契约→本 spec 铁律段；
  文档/流程/法务元约束→本 spec 元规则段；能力专属契约→对应能力 spec；
  环境坑、实现决策、人工纠正→lessons-learned 账本；agent 行为准则→
  `AGENTS.md`（只放准则句与指针）。写规则前先查既有覆盖，禁就近塞入。
- **退役判据**（满足任一即可退出，退出时正文内容不得蒸发）：① 被更高层
  规则完整覆盖（核对覆盖度，缺的细节先并入该高层规则 rationale）；② 被
  门禁/编译器/固化脚本承载（先证明违规样例变红）；③ 契约废止或一次性事实
  失效。退役动作与去向 MUST 留痕于当次 change 工件。
- **编号纪律**：铁律与 LL 编号是名字，退役后不复用、不重排（沿用
  「铁律编号是名字，编号退役不复用」，账本侧见 lessons-learned spec
  「账本条目退役」）。
- **分片阈值**：任一常驻规则文件超过 1000 行或超过 40 条 Requirement 时，
  MUST 触发拆分评审（评而不必拆，结论留痕）。本 spec 维持单文件双段
  （铁律段/元规则段），拆分与否只由本条阈值触发评审决定。

本条为治理机制约束，无数值容差；可测性由 review Standards 轴与
`scripts/check_md.py`（路由一致性）承担。

#### Scenario: 新增规则先归层

- **WHEN** 准备新增一条规则（铁律/元规则/能力契约/账本条目/行为准则）
- **THEN** 先按路由表确定唯一落点并核对既有覆盖；已覆盖只改指针，
  未覆盖才新增正文；落点与规则性质不符即 review 打回

#### Scenario: 退役附证据与去向

- **WHEN** 某条规则申请退役
- **THEN** 附三类判据之一的证据（覆盖对照 / 违规样例红 / 废止声明），
  且正文去向写明（并入 rationale / 迁出 / 删除靠 git log），编号不复用；
  无证据即打回

#### Scenario: 超阈值触发拆分评审

- **WHEN** 某常驻规则文件行数超 1000 或 Requirement 数超 40
- **THEN** 下一次触碰该文件的 change MUST 含拆分评审结论（拆或维持，
  留痕 design.md），不得无视

### Requirement: 元规则 spec 路由单入口

`openspec/specs/README.md` MUST 是全部 spec 的唯一路由入口：宪法按任务
路由（改代码/API/CI 读铁律段、改文档/流程/法务读元规则段）、账本先扫
INDEX、每个能力 spec 一行"何时读"条件。`AGENTS.md` 对此 MUST 只留一句
硬护栏指针（"动手前先读 `openspec/specs/README.md`"），MUST NOT 重述
路由清单；`openspec/specs/` 下新增或删除能力目录 MUST 同一 change 内
同步更新 README。本条为治理机制约束，无数值容差；一致性由
`scripts/check_md.py` SPECS ROUTER 规则门禁强制。

#### Scenario: 路由与目录双向一致

- **WHEN** `openspec/specs/` 存在某能力目录而 README 无对应行，
  或 README 某行指向不存在的目录
- **THEN** `pnpm check:md` 失败（SPECS ROUTER 命中报告）

#### Scenario: 行为准则不重述路由清单

- **WHEN** 检查 `AGENTS.md` 的文档阅读入口相关内容
- **THEN** 只含指向 specs/README.md 的指针句，无逐 spec 路由清单正文

### Requirement: 元规则 语言分区机器闸门

文档语言约定（代码/配置/CI 步骤体属英文区，中文只进 `openspec/` 与 `Plan/`）
MUST 由 `scripts/check_comments.py`（命令 `pnpm check:meta`）机器强制：对扫描
面内六类后缀（`.rs`/`.py`/`.ts`/`.yml`/`.yaml`/`.toml`）文件的**全部行**（不
限注释行）检测 CJK 统一表意文字（`\u4e00-\u9fff`），命中即红。全角标点不属
被禁字符。仅两条豁免路径——有效 spec 标题引用形状、门禁自身与自测白名单——
判据见场景；`openspec/` 与 `Plan/` 属中文区，沿用既有豁免目录机制不扫。

#### Scenario: 英文区文件出现中文即红

- **WHEN** 扫描面内某六类后缀文件的任一行（含 `ci.yml` 的 `run:` 步骤体等非
  注释行）出现 CJK 统一表意文字，且该行无有效豁免
- **THEN** `pnpm check:meta` 失败，报告指明文件、行号与命中的具体字符

#### Scenario: 有效 spec 标题引用放行

- **WHEN** 某行含 `「过期体检命令」(specs/dependency-upgrade/spec.md)` 且该
  spec 文件存在、`过期体检命令` 确为该文件中的标题
- **THEN** `pnpm check:meta` 对该行放行，不因中文报错

#### Scenario: 无效 spec 引用不放行

- **WHEN** 某行含 `「不存在标题」(specs/dependency-upgrade/spec.md)`（标题在
  该文件不存在）或路径指向不存在的 spec 文件
- **THEN** `pnpm check:meta` 失败并报"豁免引用无效"

#### Scenario: 半截豁免形状不放行

- **WHEN** 某行只含 `「某标题」`（缺路径）或只含 `(specs/.../spec.md)`（缺
  中文标题），形状不完整
- **THEN** `pnpm check:meta` 对该行照常检测中文，半截形状不产生豁免

#### Scenario: 门禁自身与自测文件不误报

- **WHEN** `scripts/check_md.py` 的 `STAGE_WORDS` 含中文匹配模式，或
  `scripts/tests/` 下自测夹具含中文诱饵
- **THEN** `pnpm check:meta` 通过——这些文件在门禁白名单内整文件豁免

#### Scenario: 中文区目录不扫

- **WHEN** `openspec/` 或 `Plan/` 下的 `.md`/`.yaml` 等文件含中文
- **THEN** `pnpm check:meta` 不报错——中文区沿用既有豁免目录机制
