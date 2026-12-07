# Tasks

## 1. 前提实测与承载确认

- [ ] 1.1 收缩前跑常驻死引用闸门，确认现行态文档基线为绿（收缩不得制造新死引用） 验证: `python3 scripts/check_dead_paths.py`
- [ ] 1.2 `单change承载`：确认本 change 四件套齐备且为唯一承载治理瘦身的在途 change 验证: `test -f openspec/changes/slim-governance-prose/tasks.md`
- [ ] 1.3 `proposal税不动`：确认本 change 不放宽 proposal 四节必填与任务行 `验证:` 要求（闸门脚本零改动） 验证: `git diff --quiet scripts/check_proposal.py`

## 2. config.yaml 去复述

- [ ] 2.1 `config删判定复述`：删除 rules/guidance 中对脚本判定逻辑的散文复述，每条留一句意图加"判定以 `scripts/check_proposal.py` 为准" 验证: `pnpm check:meta`
- [ ] 2.2 `Plan只删已完成`：给 config.yaml Plan/ 瘦身条款加逐条核对限定，未完成任务行保留或迁"待办"段（锚点 `Plan/`） 验证: `grep -q '逐条核对' openspec/config.yaml`

## 3. governance spec 收缩与净增预算

- [ ] 3.1 `一进一出预算`：向「元规则 规则生命周期」并入净增预算子项（MODIFIED delta，保留全部既有 Scenario 加新增一条），范围限 governance spec 与账本新增 验证: `grep -q '净增预算' openspec/changes/slim-governance-prose/specs/project-governance/spec.md`
- [ ] 3.2 `闸门元规则收缩一行`：sync 期直改主 spec（不进 delta，复用改名先例），把「apply guidance 收尾覆盖门禁」「决定捕获进 change」「文档引用有效性机器闸门」「打勾须机器证据」「语言分区机器闸门」收缩为一行加存在理由，删复述脚本行为的正文与 Scenario；改前 grep 全仓活文档确认被删 Scenario 锚点零入链 验证: `pnpm check:md`

## 4. lessons-learned spec 退役契约更新

- [ ] 4.1 `退役agent操刀`：sync 期直改主 spec（不进 delta，删旧 Scenario「未经确认不得退役」），「账本条目退役」执行主体改为 agent 按三判据自主执行加 design.md 留痕，删"人逐条确认""批量标签不构成确认"口径；改前 grep 确认该 Scenario 锚点零入链 验证: `grep -q '自主执行' openspec/specs/lessons-learned/spec.md`
- [ ] 4.2 `单测即退役证据`：sync 期直改主 spec，判据 2 的证据接受覆盖该规则的既有闸门单测用例名 验证: `grep -q '单测用例名' openspec/specs/lessons-learned/spec.md`
- [x] 4.3 `delta形态入账本`：把 openspec delta 的 Scenario 限制（MODIFIED 禁丢既有场景标题、同名 REMOVED+ADDED 被拒）与"sync/归档期直改主 spec 不进 delta"处理法（先例 `2026-11-29` §2）登记为 lessons-learned workflow 分片新条目并同步 INDEX.md 一行 验证: `grep -q 'LL-122' openspec/specs/lessons-learned/INDEX.md`

## 5. 账本退役执行

- [ ] 5.1 `账本按判据退役`：逐条核对三判据，删除满足判据的条目正文与 `INDEX.md` 对应行（不留墓碑），孤儿索引行一并清 验证: `pnpm check:md`
- [ ] 5.2 在 design.md 填 `LL→去向` 映射表，每条附判据与证据（判据 2 附单测用例名） 验证: `grep -c '^| LL-' openspec/changes/slim-governance-prose/design.md`

## 6. AGENTS.md 豁免条款

- [ ] 6.1 `判据驱动豁免`：「不确定必须问」加判据驱动豁免句，无判据覆盖的语义决策仍问人 验证: `grep -q '判据' AGENTS.md`

## 7. apply 收尾闸门

- [ ] 7.1 全量测试先于 review 全绿 验证: `pnpm test`
- [ ] 7.2 `旧名清零`：跑全量闸门清退役旧名残留（本 change 无改名/删除文件时清单为空即放行） 验证: `pnpm check`
- [ ] 7.3 `引用归位`：核对搬动文件清单的散文引用已随改动更新（清单为空即放行） 验证: `pnpm check:meta`
- [ ] 7.4 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，结论附执行记录 验证: `grep -c '^| LL-' openspec/changes/slim-governance-prose/design.md`
- [ ] 7.5 `迟到追加`：复查 `## 已定裁决` 每个关键词的载体任务已打勾 验证: `python3 scripts/check_proposal.py`
- [ ] 7.6 `check:outdated`：跑体检并消化所报 LAG 至 SUMMARY 归零 验证: `uv run python scripts/versions/check_outdated.py`
