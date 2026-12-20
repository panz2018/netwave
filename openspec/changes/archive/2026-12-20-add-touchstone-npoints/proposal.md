# Proposal

## Why

`Touchstone` 没有用户可直接、高效读取频点数的接口；绑定层通过复制整条频率轴取得长度。本 change 补齐四端公开读取入口，并消除该隐藏拷贝。

## What Changes

- 新增 `Touchstone` 只读频点数接口：Rust 方法、Python/Node 属性、browser 异步属性。
- core 直接读取内部频率轴长度，不复制、不缓存第二份计数。
- 替换 Python、Node、browser 中通过频率轴复制取得长度的调用。
- Python `Touchstone` 增加长度协议，返回频点数。
- Node 和 Python 的整数边界统一 checked `u32`，超限报错；同步修复现有 `Frequency.npoints` 的静默截断。
- 四端 dump/compare 增加精确整数频点数字段，并加入负向验证。
- 新增测试-only 分配计数器，证明频点数读取零分配。

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

（无——本 change 设 `skip_specs: true`：公开接口由代码、生成类型、闸门和测试承载，不新增 spec delta。）

## Impact

- core、Python、Node、browser 的公开接口与内部调用。
- 四端测试、类型声明、动词闸门和 cross-binding dump/compare。
- 不新增运行时依赖。

## Non-goals

- 不迁移现有 `Frequency.npoints()` 或 `Touchstone.nports()` 的调用形态。
- 不统一全部 getter/方法。
- 不处理 `from_data` 对已释放输入轴的 panic；该问题单独 change。
- 不新增 spec delta、`AGENTS.md` 或 lessons-learned 文字。
- 不接入大轴 criterion CI 基线。

## Prior art

- scikit-rf 的频率轴接口见 `/config/GitHub/knowledge/RF/scikit-rf/Repo/scikit-rf/skrf/frequency.py`。
- 本仓 `core/src/frequency.rs` 已直接读取轴长度，可复用同一核心语义。

## 专家增补

- `core/tests/touchstone_data.rs` 中的分配计数测试必须隔离测试运行时自身分配，否则会产生假阳性。
- `live_count()` 不能证明频率轴没有复制，不能替代分配计数测试。
- 超 `u32` 的真实轴无法在测试中分配，必须通过私有转换 helper 和合成值测试。

## 已定裁决

- `npoints`：`Touchstone` 新增只读频点数接口，Rust 方法、Python/Node 属性、browser 异步属性。
- `core`：直接读取内部频率轴长度，不复制、不新增缓存字段；`Frequency` 和 `Touchstone` 的 `npoints` 都返回 `Result<u32>`。
- `scope`：只新增 `Touchstone.npoints` 并替换隐藏拷贝，不迁移其他接口形态。
- `drop`：`Touchstone` 释放后访问报错；空轴返回 `0`。
- `overflow`：core 统一频点数溢出错误，与 `Dropped` 分开；`Frequency` 和 `Touchstone` 都返回 `Result<u32>`，超限报错。
- `len`：Python `Touchstone` 增加 `len(ts)`，返回频点数。
- `cross-binding`：四端 dump/compare 增加 `npoints.txt`，精确比较并参加负向验证。
- `performance`：测试-only 分配计数器证明零分配；大轴基准仅本地补充。
- `split`：`from_data` 的 dropped 输入 panic 单独 change。
- `docs`：不新增 spec delta、`AGENTS.md` 或 lessons-learned 文字；删除 Plan 中已推翻的内部桥表述。
- `gates`：保留现有名称闸门，另加四端调用形态测试，不扩展闸门解析器。

## 机器化判定

无
