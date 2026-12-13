# Spec Delta

## MODIFIED Requirements

### Requirement: 元规则 最小规则原则

规矩文档（`AGENTS.md`、本 spec、`openspec/config.yaml`、lessons-learned 账本）
MUST 以"能完整表达预期行为的**最小信息集**"为编写目标，而非穷举规则清单；
约束形态上**动作边界**（拦住不可逆后果的硬闸，如未点名禁止执行、不主动
commit）优于**过程管束**（规定如何思考与问答的软约束），前者少而硬地保留，
后者默认不写入常驻文档。凡能被脚本、闸门、CI 步骤或工具参数强制的行为，
MUST NOT 写成常驻文字；新增 Requirement 或账本条目 MUST 在 proposal.md 的
`## 机器化判定` 段逐条给出载体命令，或写明 `不可机器化：<理由>`。治理文字
只降不增：受管文件的行数与全仓注释比例超过其在 git 历史中的最小值即红，
由 `scripts/check_doc_budget.py`（命令 `pnpm check:meta`）强制。细则见下方
Scenario；`AGENTS.md` 只留对应准则句与指向本 Requirement 的指针。本条外部
依据的出处链接只存立案 change 的 Prior art，不入宪法正文。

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

#### Scenario: 能机器拦的禁写成文字

- **WHEN** 在途 change 新增 Requirement 或账本条目，而 proposal.md 的
  `## 机器化判定` 段缺对应条目行，或该行既无现存载体命令也无
  `不可机器化：<非空理由>`
- **THEN** `pnpm check:meta` 失败（`scripts/check_proposal.py`）——能门禁化的
  行为以代码承载，不写散文

#### Scenario: 治理文字只降不增

- **WHEN** 受管治理文件的行数或全仓注释比例高于其在 git 历史中的最小值
- **THEN** `pnpm check:meta` 失败（`scripts/check_doc_budget.py`）——治理文字
  单调收缩，方向为归零

### Requirement: 元规则 教学式文档与类型标注

每个公开函数/结构体/类 MUST 有 docs（rustdoc/docstring/JSDoc），跨模块逻辑
与非直观实现 MUST 有行内注释，目标：不懂 RF 的读者仅凭代码内文档即可看懂
程序为何如此编写。重述签名或名字的文字不构成 docs——docs 的最低标准是含
代码本身读不出的信息（公式来源、适用条件、容差依据、为何不用现成机制）。
术语定义与公式 MUST 直接写进 docs（自包含）——编写以权威术语源为准，但
MUST NOT 以"见某书某章"代替内容。算法处 MUST 写明公式来源、近似/适用条件、
容差依据（引用 manifest key）。全部公开 API MUST 有完整静态类型标注（TS 禁
无差别 `any`；类型标注的机器校验以现有类型闸门为唯一真相源，本 spec 不重述）。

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

#### Scenario: 重述签名不构成 docs

- **WHEN** code-review Standards 轴发现某 docs 的内容可由函数签名与名字直接
  得出（遮住注释只看签名能得到同一句话）
- **THEN** 该 docs 判不满足本条，要求删除或改写为含代码读不出的信息
