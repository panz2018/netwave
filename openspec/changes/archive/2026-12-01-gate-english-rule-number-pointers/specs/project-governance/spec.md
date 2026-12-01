# Spec Delta: project-governance

## MODIFIED Requirements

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
- **THEN** `pnpm check:meta` 不报错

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
