# Delta: project-governance

## MODIFIED Requirements

### Requirement: 铁律八 常驻 worker 数据权威与单点所有权

浏览器端 wasm 实例 MUST 只存在于 worker 内：主线程 MUST NOT init wasm、
MUST NOT 持有任何数据副本。常驻**主 worker** 至页面关闭，不做按需起停，且为
**模块级单例**：同一页面内无论 import 多少次库入口、创建多少库实例（句柄），
MUST 共用同一主 worker。解析并行允许主 worker 派生**临时解析 worker**
（数量由 `navigator.hardwareConcurrency` 派生），任务完成即终止；解析 worker
各自持有独立 wasm 实例，仅处理被 transfer 给它的字节区间与其产出的数值段。
任一时刻每份数据 MUST 只有唯一所有者（单点所有权），跨线程移动 MUST 经显式
transfer，MUST NOT 存在隐式复制路径（SharedArrayBuffer 属隐式共享，MUST
NOT 采用——部署绑死 COOP/COEP）。数值容差不因本铁律改变，仍引用 manifest
`core_tol`（铁律三）。transfer 零拷贝机制与跨 realm 内存生命周期的实现契约
以代码与测试为唯一真相源，本 spec 不重述。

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
- **THEN** 页面内存活常驻 worker 数仍为一（模块级单例；解析期临时 worker
  任务毕即终止，不计入常驻数），全部计算在同一主 worker 内执行
- **AND** 各句柄在同一 worker 内独立寻址，互不串扰

### Requirement: 铁律十二 API 名字单源，禁别名壳

公开 API 的名称（方法/函数/属性）在 core/Python/node/浏览器 MUST 是同一个名字。
统一 MUST 靠**直接命名实现**达成：core 里该函数就叫这个名字，绑定宏原样搬运同名
方法——MUST NOT 在任何层添加转发到另一名字的别名函数/属性来"凑"统一。改名 MUST
连实现带名字一起改（重命名），MUST NOT 保留旧名作兼容别名（无 deprecated 转发、
无 `free() { this.drop() }` 式垫片）。

**平台能力独有成员豁免**：仅某端平台能力成立的动词（如浏览器 `toWritable`
——node/python 无 WritableStream 目的地语义）MUST NOT 为凑三端相等而在其他端
添加空壳实现；该成员 MUST 在闸门脚本的浏览器独有清单内显式登记，未登记的
跨端缺失仍红。

工具链生成物名字不受本铁律管辖（如 wasm-bindgen 为导出类自动生成的 `free()`），
但生成物 MUST NOT 出现在用户可见面。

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
- **THEN** core/Python/node 三端集合逐名相等（机械 camelCase 映射后比较），
  任一名字漂移即失败；浏览器集合 MUST 等于三端集合加上闸门脚本显式登记的
  浏览器独有清单（清单外缺失或多余即失败）

#### Scenario: 生成物不上浮公开面

- **WHEN** 检查浏览器/node 用户可见导出面
- **THEN** 不含 wasm-bindgen 生成物名（`free`）；该名字仅存在于 worker 内部
  对生成物的调用点

#### Scenario: 统一形态为实例方法

- **WHEN** 检查三端手动释放的调用形态
- **THEN** 公开形态统一为实例方法 `obj.drop()`（浏览器主线程持 `Touchstone`/
  `Frequency` 壳实例，壳内是数字 handle）；`drop(handle)` 仅作为 worker 内部
  `postMessage` 命令形态存在，MUST NOT 上浮为公开 API

#### Scenario: 输出动词家族 to_* 机器强制

- **WHEN** CI 运行 `scripts/check_verbs.py`，用户面出现任何 `write*` 前缀的输出
  动词
- **THEN** 闸门红：输出动词 MUST 取 `to_*` 前缀，`write*` 家族名禁止上浮用户面；判据唯一承载在闸门脚本
