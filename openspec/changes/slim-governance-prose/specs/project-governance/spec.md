# Spec Delta

## MODIFIED Requirements

### Requirement: 元规则 规则生命周期

每条规则从诞生到退出 MUST 走归层路由、净增预算与退役判据，防止规则堆只增不减：

- **归层路由**（新增规则先定落点，单一正文）：跨端产品契约→本 spec 铁律段；
  文档/流程/法务元约束→本 spec 元规则段；能力专属契约→对应能力 spec；
  环境坑、实现决策、人工纠正→lessons-learned 账本；agent 行为准则→
  `AGENTS.md`（只放准则句与指针）。写规则前先查既有覆盖，禁就近塞入。
- **净增预算**：向本 spec 或 lessons-learned 账本新增一条 Requirement/条目时，
  MUST 在同一 change 内同时申报收缩或退役一条既有条目，或在 proposal.md 写明
  为何净增（无可合并对象的具体理由）。能力 spec（dependency-upgrade 等）随功能
  净增不受本条约束。此预算由 review Standards 轴核查，不建脚本——数条数会诱导
  为凑数乱改条目。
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

本条为治理机制约束，无数值容差；可测性由 review Standards 轴承担。

#### Scenario: 新增规则先归层

- **WHEN** 准备新增一条规则（铁律/元规则/能力契约/账本条目/行为准则）
- **THEN** 先按路由表确定唯一落点并核对既有覆盖；已覆盖只改指针，
  未覆盖才新增正文；落点与规则性质不符即 review 打回

#### Scenario: 净增须附预算

- **WHEN** 某 change 向本 spec 或账本新增一条 Requirement/条目
- **THEN** 同一 change 内 MUST 有对应的收缩或退役动作，或 proposal.md 写明
  无可合并对象的净增理由；两者皆无即 Standards 轴打回

#### Scenario: 退役附证据与去向

- **WHEN** 某条规则申请退役
- **THEN** 附三类判据之一的证据（覆盖对照 / 违规样例红 / 废止声明），
  且正文去向写明（并入 rationale / 迁出 / 删除靠 git log），编号不复用；
  无证据即打回

#### Scenario: 超阈值触发拆分评审

- **WHEN** 某常驻规则文件行数超 1000 或 Requirement 数超 40
- **THEN** 下一次触碰该文件的 change MUST 含拆分评审结论（拆或维持，
  留痕 design.md），不得无视
