# Spec Delta: ci-matrix

## MODIFIED Requirements

### Requirement: CI 接线闸门根级口径

`scripts/check_ci.py` MUST 以全部 package.json（根与 browser、node、typescript）
为真相源：每条 `test:*` 脚本（含 `test:rs:cov` 这类多段名）与精确名为 `typecheck`
的脚本 MUST 接进 CI——其调用命令逐字出现在 `ci.yml`，或被某个已接进 CI 的命令调用，
缺失即非零退出并指名缺失项。纳管键 MUST 按精确名匹配，MUST NOT 用"名字含
check/type/lint 即管"的宽口径——宽口径会把 `fix:*`、`build:release` 这类人工工具
键拖成假红。该闸门的回归 MUST 由
`scripts/tests/` 下的治理单测兜底，经 `pnpm check:meta` 在 lint job 执行。

容差：存在性与退出码闸门，无数值阈值。

#### Scenario: 删一条调用即红

- **WHEN** 从 `ci.yml` 删除某条 `scripts/run/test_*.sh` 调用后运行
  `pnpm check:meta`
- **THEN** `check_ci.py` 以非零码退出并指名该 `test:*` 未被 CI 调用——
  CI 不跑的测试不算闸门（LL-037）

#### Scenario: 子包 test 脚本脱离 CI 即红

- **WHEN** 某子包 package.json 的 `test:*` 既不在 ci.yml 出现、也不被任何已接进
  CI 的命令调用
- **THEN** `check_ci.py` 以非零退出并点名该脚本

#### Scenario: typecheck 脱离调用链即红

- **WHEN** 某子包 package.json 的 `typecheck` 既不在 ci.yml 出现、也不被该包或根的
  任何已接进 CI 的命令调用
- **THEN** `check_ci.py` 以非零退出并点名该 `typecheck`——文档宣称的类型闸门
  必须真接线，否则是假门禁

#### Scenario: 人工工具键不误纳管

- **WHEN** 某子包 package.json 有 `fix:ts`、`build:release` 这类名字含
  check/type/lint 语义但未接 CI 的脚本
- **THEN** `check_ci.py` 通过——纳管键只含 `test:*` 与精确名 `typecheck`

#### Scenario: typescript 发布壳质检经包内 test 受守卫

- **WHEN** typescript/package.json 的 `test`（build+test:unit+typecheck）被 ci.yml 调用
- **THEN** check_ci.py 通过；发布壳质检的守卫面来自该包 package.json 自身的 `test` 脚本

#### Scenario: CI 接线判据只看调用链可达

- **WHEN** `check_ci.py` 判定某条受管脚本是否已接进 CI
- **THEN** 判据是该脚本能否从 ci.yml 的调用链到达（逐字出现或被已接进 CI 的命令调用），
  与 ci.yml 里是否残留任何历史命令字面无关

### Requirement: 治理脚本单测进 CI

CI MUST 运行治理脚本单测（`scripts/tests/`，命令细节唯一定义在根
`package.json` 的 `check:py`），使 `scripts/` 闸门的回归由 CI 兜底；
lint job MUST 经 `pnpm check` 覆盖该单测，MUST NOT 在 `pnpm check` 之外
重复跑单测命令（命令唯一真相源），MUST NOT 新增独立 job 或重复环境
准备，MUST NOT 引入联网测试（联网一致性验证为本地一次性基线，见
workspace-layout「根级 Python 工具环境」）。

覆盖率的范围与阈值 MUST 定义在根 `pyproject.toml` 的 `[tool.coverage]`
与 `[tool.pytest.ini_options]`（单一真相源），`check:py` 命令行 MUST NOT
再携带 `--cov=` 范围或 `--cov-fail-under=` 阈值——范围列于命令行属易漏
清单，改测试域时须同步改命令与 CI，漂移即失效。行覆盖率地板的**范围与阈值
均以 `pyproject.toml` 为唯一定义处**（散文不复制数字、不复制 source 枚举——
本 spec 曾抄一份范围清单并因此与实际 source 漂移）。

#### Scenario: 闸门回归 CI 兜底

- **WHEN** 任一 PR 改动 `scripts/` 且使治理脚本单测失败
- **THEN** lint job FAIL 并指向失败用例——闸门脚本的回归不能只靠本地

#### Scenario: 不重复命令真相源

- **WHEN** 查看 lint job 步骤序列
- **THEN** 单测仅经 `pnpm check`（内含 `check:py`）运行一次，
  ci.yml 不出现第二处单测命令

#### Scenario: 覆盖率地板范围以 pyproject 为准

- **WHEN** 需要确认某治理脚本是否受行覆盖率地板约束
- **THEN** 查 `pyproject.toml` `[tool.coverage]` 的 source 列表——该列表是唯一
  真相源；常驻 spec/README MUST NOT 另抄一份 source 枚举

#### Scenario: versions 域覆盖率地板生效

- **WHEN** `scripts/versions` 域行覆盖率低于 `pyproject.toml` 所钉
  `fail_under` 阈值（含新增未测行、也含删除既有覆盖用例）
- **THEN** `pnpm check:py` 退出码非 0，lint job FAIL——覆盖率不得
  无声下滑；结构性不可达行如需豁免，按铁律七逐条标注并附理由

#### Scenario: 阅卷人与门禁脚本覆盖率地板生效

- **WHEN** `pyproject.toml` source 列表内的治理脚本（如阅卷人
  `scripts/coverage_gate.py`）出现未测行（新增分支、或删除既有覆盖用例）
- **THEN** `pnpm check:py` 退出码非 0，lint job FAIL——阅卷人回归 =
  全部覆盖率地板失效，门禁脚本回归 = 该门禁静默失效，两者必须有测试兜底

#### Scenario: 覆盖率配置单一真相源

- **WHEN** 查看根 `package.json` 的 `check:py` 命令
- **THEN** 其中不含 `--cov=` 或 `--cov-fail-under=`——范围与阈值只在
  `pyproject.toml` 声明一处；命令行与配置文件两处并存即 review 打回
  （两份清单必漂移）
