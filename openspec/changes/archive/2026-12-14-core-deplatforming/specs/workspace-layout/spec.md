# Spec Delta

## MODIFIED Requirements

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
