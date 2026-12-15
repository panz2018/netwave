# workspace-layout Specification

## Purpose

定义 netwave monorepo 的目录结构、workspace 组织与发布名解耦契约，保证 core 与
三绑定同仓同步发版（ABI 严格同步）且各注册表命名稳定。

## Requirements

### Requirement: 平铺 monorepo 结构

仓库为平铺 monorepo：core 与三绑定（python/node/browser）同仓同步发版
（ABI 严格同步）；`typescript/` 是唯一的 npm 发布壳——不持 TS 源码、不编译
任何 glue，仅在构建期把 node 与 browser 的构建产物合并进自身 `dist/`，经
exports 条件分发单包发布。目录一律短名，发布名与目录名解耦、在各清单文件
独立声明；依赖方向单向指向 core，各端 MUST NOT 被 core 反向依赖。
`browser/` 与 `node/` 为自包含子项目：本端 Rust glue crate、TS 壳、本端测试
与本端测试/构建入口脚本全部住本端目录。`oracle/` 为数值真值参照与阅卷
子项目，不发布、不参与 Cargo/pnpm workspace。门禁与测试消费某端构建产物
MUST 从该端 `dist/` 读取，MUST NOT 依赖 typescript/dist 的发布副本。构建
不变式：两端 `dist` MUST 先于 typescript 合并步骤构建（合并读取两端已构建
产物，缺任一端即失败）。未来新增网页端插件的 npm 发布名 MUST 使用
`@netwave/<功能名>` 形式。workspace 成员、包名、private 标记与 exports
映射以各清单文件（`Cargo.toml`、`pnpm-workspace.yaml`、各
`package.json`）为唯一真相源，本 spec 不重述。

#### Scenario: 命名空间预留名不占用

- **WHEN** 未来新增网页端插件（如 Touchstone 格式转换器 / 显示器）
- **THEN** 其 npm 发布名 MUST 使用 `@netwave/<功能名>` 形式
  （预留：`@netwave/converter`、`@netwave/touchstone`），与已定名字不冲突

### Requirement: 主 CI 零 Python 依赖

各端主构建/测试路径（cargo test、pytest 读 oracle 样本、vitest、wasm 构建）
MUST NOT 依赖 Python 运行时生成数据；oracle 的生成/阅卷步骤不在此条款范围
（skrf 圈禁于 oracle 环境，见 governance 铁律四）。`oracle/` 承载容差
manifest 与 Touchstone 输入样本，其当前内容清单以 `oracle/` 目录本身为
唯一真相源，本 spec 不重述。

#### Scenario: 构建不触发 Python

- **WHEN** 在无 skrf 安装的环境执行 `cargo test --workspace` 与
  `pnpm -r build`
- **THEN** 全部命令成功退出（exit 0），无 skrf 导入错误

### Requirement: 根级 Python 工具环境

仓库根 MUST 存在 uv 工具工程（private，不发布）及其 lock 文件与
`.python-version`，作为全部仓库治理脚本（闸门与治理脚本单测）的统一
Python 环境：工具依赖 MUST 在该工程 dev 组声明并锁死，MUST NOT 依赖开发者
全局 Python 所装内容。根工程 MUST NOT 声明 uv workspace 成员；`python/`
维持独立 uv 工程（发布物依赖故事独立，uv 按就近目录解析互不干扰）。根
`.python-version` 与主工程 `python/.python-version` 同值，由规则驱动闸门
自动纳入覆盖，无需登记。治理脚本单测 MUST 置于 `scripts/tests/`，其运行
配置 MUST 落在根工程 `pyproject.toml`；单测 MUST NOT 联网，联网输出的一致性
验证由一次性临时基线承担，基线文件 MUST NOT 入库。工程文件名与依赖清单
以 `pyproject.toml`/`uv.lock` 为唯一真相源，本 spec 不重述。

#### Scenario: 门禁脚本经根环境运行

- **WHEN** 在仓库根运行 `uv run python scripts/versions/check_versions.py`
- **THEN** 命令经根 `uv.lock` 锁定的环境执行成功，不要求任何全局安装的
  第三方包

#### Scenario: 发布工程环境独立

- **WHEN** 在 `python/` 目录运行 `uv sync`
- **THEN** 解析到 `python/pyproject.toml` 自身工程（numpy/maturin/pytest
  等发布侧依赖），与根工具工程互不影响

#### Scenario: 根 Python 钉版由四律自动覆盖

- **WHEN** 规则驱动闸门扫描仓库 manifest
- **THEN** 根 `.python-version` 受矩阵覆盖律约束（值 MUST 出现在 CI python
  矩阵格中）、根 `pyproject.toml` 的 `[project]` 受 Python 工程律约束
  （`requires-python` + 同目录 `.python-version`），漏声明当场 FAIL——
  登记表退役后无任何登记环节

#### Scenario: 治理脚本单测离线可跑

- **WHEN** 在无网络环境执行 `uv run pytest scripts/tests`
- **THEN** 全部用例成功（纯逻辑夹具，无网络请求、无子进程依赖外部网络）

#### Scenario: 单测挂进 Python 闸门

- **WHEN** 运行 `pnpm check:py`
- **THEN** ruff lint/format 检查之后自动运行 `uv run pytest scripts/tests`，
  任一用例失败即该命令 FAIL

### Requirement: 治理脚本分层

`scripts/versions/` MUST 按三层组织：门面（`check_versions.py`、
`check_outdated.py`）、共享库（`lib/` 包）、单测（`scripts/tests/`）。
门面 MUST 只做输入组装、检查集选择与退出码汇总；跨门面共用的仓库扫描、
钉版提取与版本解析比较 MUST 收进 `lib/` 且全仓仅此一份；只被单个门面
使用的联网探测逻辑亦 MUST 进 `lib/`，不与门面并列平铺。共享库 MUST 以
`Path(__file__)` 定位仓库根，MUST NOT 依赖调用方 cwd。

#### Scenario: 跳过目录集合单一来源

- **WHEN** 任一门面或共享库扫描仓库文件
- **THEN** 其排除目录集合取自 `lib/` 的单一常量，仓库内不存在第二份
  跳过目录清单

#### Scenario: 版本比较语义唯一

- **WHEN** 任一工具需要比较两个版本号大小或判断精确钉版
- **THEN** 判定取自 `lib/` 的统一实现（缺失补丁位按 0 补齐后比较），
  仓库内不存在第二套版本解析/比较实现

#### Scenario: 门面保持薄聚合

- **WHEN** 新增一条版本规则或体检段
- **THEN** 判定逻辑进 `lib/`，门面只增加"选入检查集 + 汇总"的接线，
  不在门面内内联规则判定

### Requirement: core 零绑定依赖，三端各持全部绑定代码

core MUST 是纯数学库：源码与清单 MUST NOT 含任何绑定符号或绑定依赖/feature；
browser/python/node 的绑定代码 MUST 全住各自 crate。三端对 core 的依赖
MUST 零绑定 feature（功能 feature 如 HTTP 能力不在此禁），使 core 可作为
零绑定依赖库独立发布。core 源码与清单 MUST NOT 含平台 cfg（`target_arch`/
`target_os`）——平台选择归消费方，被依赖库不感知平台。绑定符号族与平台 cfg 的
禁止清单与检查实现以 `scripts/check_vocab.py` 为唯一真相源，本 spec 不重述。

#### Scenario: 绑定符号污染 core 即红

- **WHEN** 向 `core/` 任一源文件或清单注入绑定符号
- **THEN** `pnpm check`（经 `scripts/check_vocab.py`）当场红报文件行号，
  无需构建任何产物

#### Scenario: core 依赖树只剩数学库

- **WHEN** 在仓库根运行 `cargo tree -p netwave`（默认 feature）
- **THEN** 依赖树无任何绑定族（wasm/pyo3/napi）的 crate

#### Scenario: 平台 cfg 污染 core 即红

- **WHEN** 向 `core/` 任一源文件或清单注入 `target_arch`/`target_os` 平台 cfg
- **THEN** `pnpm check`（经 `scripts/check_vocab.py`）当场红报文件行号

#### Scenario: wasm 依赖树不含 HTTP 栈

- **WHEN** 在仓库根对 wasm32-unknown-unknown target 解析 netwave 默认 feature 依赖树
- **THEN** 依赖树无 reqwest（HTTP 后端仅由 native-http feature 开启，browser
  不开即不进 wasm 产物）
