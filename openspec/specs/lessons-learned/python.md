# LL ledger — scope: python

## Entries

### LL-014 全仓构建按发布形状建绑定（pyo3 extension-module）

- 犯过：裸 shell 全仓构建时 pyo3 自选解释器没有可链接的 libpython，死在 cannot find -lpythonX.Y
- 规则：全仓构建按发布形状建绑定——maturin 的 .so 本就不链 libpython，只有 pyo3 auto 形状才链，故看门狗带 `--features pyo3/extension-module`；真需要 libpython 的 stub_gen 由 `python/scripts/build.sh` 现算 LIBDIR；macOS 上 extension-module 的 cdylib 由 `python/build.rs` 调 `pyo3_build_config::add_extension_module_link_args()` 补 `-undefined dynamic_lookup`（Linux/Windows no-op，实测）
- 复发（2026-12-31，CI run 52899487559）：extension-module 在 macOS 让 cdylib 不链 libpython，
  裸 `cargo build` 当场 Undefined symbols（rust darwin 格红）——maturin 自己传该链接参数
  （其二进制含 `link-arg=-undefined`/`dynamic_lookup`），cargo 不补。未遵守原因：只在
  Linux 验过"发布形状"就认定四端一致（LL-004 单 OS 模拟复现不了）
- 复发检测：暂不可门禁化（形状固定在 `core/scripts/test.sh` 的构建参数里，删了 CI 仍绿——runner 镜像自带 dev 包，只有缺它的机器会红），review 核对

### LL-016 零拷贝 base-object 绑定与打包

- 犯过：rust-numpy 0.25 无 `from_borrowed_data`；pyo3↔numpy 混版触发
  `links=python` 冲突；maturin 默认不打包 `.pyi`
- 规则：`#[pyclass(frozen)]` Owner 持 `Array3` +
  `PyArray3::borrow_from_array(&owner.get().data, owner.clone().into_any())`，base object
  保生命周期；pyo3 与 numpy 同 major 配对；maturin `include` 显式打包 `netwave.pyi`；
  `[lib] name` 须与 maturin `module-name` 末段一致；`crate-type = ["cdylib"]` 避 E0464 同名冲突
- 复发检测：`test_from_data_s_view_is_zero_copy` 断言 `owndata is False`；`pnpm test:cross`
- 保留判定：零拷贝测试只断言 borrow，maturin 打包 `.pyi` 与 pyo3↔numpy 同 major 配对仍靠 review

### LL-023 改 core 后先 maturin develop

- 犯过：直接 pytest 测到陈旧 .so；uv cache + target/release 双缓存致 .so
  md5 新旧横跳；`uv run maturin develop` 装对新产物后，`uv run pytest` 的隐式 sync
  又用缓存旧 wheel 覆盖回旧的（症状：maturin 报 Installed、.so 恒为旧大小与旧符号数）
- 规则：改 core 后先 `uv run --no-sync maturin develop`，再 `uv run --no-sync pytest`；`--no-sync` 阻断隐式 sync 回退
- 缓存异常时全清重建：`rm -rf python/target`、`cargo clean -p netwave -p netwave-python`、`uv cache clean`；md5/大小对比 venv/.so vs target/debug vs target/release 定位陈旧产物（maturin wheel 走 release profile，debug 对不代表 release 对）
- 复发检测：可门禁化——对拍前强制重建步骤；诊断口诀 `grep -ac <新符号> .so`

### LL-069 uv 删依赖后旧 .venv 残留旧二进制

- 犯过：`python/pyproject.toml` 删 ruff 并 `uv lock` 后，
  `uv run --project python ruff` 仍报可用——lock 已无 ruff，旧 `.venv/bin/ruff`
  还在（uv 默认不清理既有 venv 的多余包）
- 规则：判断依赖是否移除以 `uv.lock` 为准，不信旧 venv；本地要清干净用
  `uv sync --exact`，CI 新建 venv 天然干净
- 附带：根目录 `uv run` 时若 shell 激活了 `python/.venv`，uv 警告 `VIRTUAL_ENV ... ignored` 属正常（就近工程解析），不是错误

### LL-077 同秒等长还原源文件后 pytest 跑陈旧字节码

- 犯过：反向验证脚本改坏 `scripts/versions/` 源码跑红后同秒写回原文
  （字节数相同），随后 pytest 报 8 例失败——`__pycache__` 按
  mtime+size 判缓存有效，源码实际已换但缓存未失效，跑的是改坏时的旧字节码
- 规则：任何脚本化“改源码→跑测试→还原”流程，还原后必须清
  `__pycache__`（或给 pytest 加 `PYTHONDONTWRITEBYTECODE=1`）再复跑；
  症状口诀：git diff 干净但测试红 = 先想陈旧字节码
- 复发检测：反向验证类脚本内置 `find … -name __pycache__ -exec rm -rf`；
  暂不可 CI 门禁化（仅影响本地验证流程）

### LL-079 runpy 重执行门面时桩须打在 lib 源头模块

- 实证：受控实验确认——以 `runpy.run_path(facade, run_name="__main__")`
  覆盖门面的 `sys.exit(main())` 守卫行时，若沿用既有门面测试的写法把桩
  打在门面模块（`check_versions.all_laws`），runpy 重新执行门面文件，其
  `from lib.rules import ...` 在 exec 时按 `sys.modules` 重新绑定，取到
  lib 模块的原始函数，门面模块上的 monkeypatch 随重执行被冲掉——实测
  桩注入的违规未生效、真实四律对真仓库跑通、`SystemExit.code` 变 0
- 规则：runpy 类"重执行源文件"的测试，桩打在**源头模块属性**
  （`lib.rules.all_laws`、`lib.latest.run_cmd`）；直调 `main()` 的测试
  桩打在门面模块仍有效——两种缝各自成立，不可混用
- 复发检测：`scripts/tests/versions/test_check_*.py::TestMainGuard` 断言
  守卫退出码，桩绑错模块时 violations 例的 `SystemExit.code` 变 0 即红

### LL-094 改 pytest 全局配置须当轮全量跑并贴语义范围证据

- 犯过：`unify-coverage-gates` 给根 `pyproject.toml` 的 `pythonpath` 补
  `scripts`，当轮只跑 `-k coverage_gate` 过滤用例，未跑全量 pytest，
  也未在改动时刻贴"覆盖率范围未变"的证据；人工质疑"是否把整个 scripts
  纳入覆盖率"时只能事后补跑取证
- 规则：`pythonpath` 只注入 `sys.path`（pytest 源码
  `_pytest/config/__init__.py` "Add paths to sys.path"），覆盖率范围由
  `check:py` 的 `--cov=scripts/versions` 决定，两者不是一回事；改
  `pythonpath`/`testpaths` 等全局测试配置 MUST 当轮跑全量 pytest，
  并贴被统计的文件清单（`--cov-report=term` 输出）证明语义范围如所述
- 两问分开取证："改动没破坏"（全量绿）与"改动语义范围如我所说"
  （文件清单证据），后者不可用前者代替
- 复发检测：暂不可 CI 门禁化（属验证时序纪律）；review Standards 轴
  核对"改全局测试配置的 commit 是否附全量 pytest 文件清单证据"
