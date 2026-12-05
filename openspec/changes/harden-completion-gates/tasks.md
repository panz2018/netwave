# Tasks

## 1. 判卷器加固（check_tasks.py）

- [ ] 1.1 `判卷器先行`：确认本节为全文件第一组任务，后续文档修复任务被新判卷闸门直接检验；本节未完前 MUST NOT 打勾任何后续节任务。验证: `pnpm check`
- [ ] 1.2 red：`scripts/tests/test_check_tasks.py` 加失败夹具——嵌套去重（`pnpm check` 与 `pnpm check:meta` 并存只跑前者）、`自身跳过`（验证命令为 `pnpm check:tasks` 时去重跳过不报错，夹具取自 task 6.8 真实递归场景）、`失败传播`（&& 链首段失败则被覆盖任务一并判红并报断点）、`禁验证none`（none 任务行即红、只查在途不回溯 archive）、`findings正文分级`（approved 零正文即红、体检类缺维度标题即红）。验证: `pnpm check:py`
- [ ] 1.3 green：`scripts/check_tasks.py` 实现 `极大命令集`——读根与子包 package.json 脚本图，展开嵌套 && 链（`pnpm <script>`/`pnpm run <script>`/`pnpm -C <dir>` 三形态归一化，`展开边界` 止于脚本图、不解析 shell 内部），被覆盖命令删除，极大命令各跑一遍；`自身跳过`——含 `check_tasks.py`/`check:tasks` 的命令从列表去重跳过、不报错不递归，任务仍查 findings；`失败传播`——聚合入口按 && 段逐段执行，首段非零即停并报断在哪一段。验证: `pnpm check`
- [ ] 1.4 green：`scripts/check_tasks.py` 实现 `findings正文分级`（普通任务 ≥1 行结论；体检类须全部维度标题行 + 逐维结论，维度常量由 `scripts/tests/` 单测对账 health-check spec「五维度清单」）与 `禁验证none`（拒绝 `验证: none` 任务行）。验证: `pnpm check`
- [ ] 1.5 `禁验证none` 规则落位：`openspec/config.yaml` tasks 规则删 none 豁免表述、补判定型任务改写模板（产物存在性 + `grep -c` 逐维计数）；`scripts/check_proposal.py` 同口径校验任务行必须带可复跑命令。验证: `pnpm check`

## 2. 归档闸门与反向校验

- [ ] 2.1 `归档体检钩子`：`.githooks/pre-commit` 增归档 commit 校验——检出向 `openspec/changes/archive/` 的目录移动时，校验该 change 磁盘 `.findings/` 最新轮 findings 含全部维度标题行，缺即拒绝 commit 并附精确补救命令（跑哪个体检、报告落哪）；受控夹具测试同步。验证: `pnpm check`
- [ ] 2.2 `rules.tasks删枚举`：`openspec/config.yaml` `rules.tasks` 收尾锚点任务行删锚点枚举、改指 `operations.apply.guidance` 锚点标记定义的全集；`scripts/check_proposal.py` 加反向校验（`rules.tasks` 段不得再出现反引号包裹的锚点名清单）——两项 MUST 同任务交付。验证: `pnpm check`

## 3. 体检裁决修复

- [ ] 3.1 `ci-matrix删枚举`：核对 specs delta 中覆盖率地板句已改"以 `pyproject.toml` `[tool.coverage]` source 列表为唯一真相源"且已删"暂不设地板"整句；`README口径`：`scripts/README.md` coverage_gate 行改"由各产出覆盖率报告的测试入口调用"，不列报告名。验证: `pnpm check:md`
- [ ] 3.2 `Plan表收窄`：`Plan/README.md`"当前文件"表限定待执行任务类文件，注明体检输出档与待拍板档不入表。验证: `pnpm check:md`
- [ ] 3.3 `typecheck接线`：`browser/scripts/test.sh` 在 build 之后加一行 `pnpm -C browser typecheck`（fail-fast），CI 经 `pnpm -C browser test` 传递跑到。验证: `pnpm test:browser`
- [ ] 3.4 `check_ci放宽`：`scripts/check_ci.py` 必接 CI 的键由 `test:*` 扩为 `test:*` + 精确名 `typecheck`（精确匹配，不采宽口径）；delta spec 措辞与 `scripts/tests/test_check_ci.py::test_non_test_scripts_ignored` 夹具同任务交付。验证: `pnpm check`

## 4. 账本

- [ ] 4.1 `LL-120闸门标注`：`openspec/specs/lessons-learned/workflow.md` LL-120 正文补"已落闸门：极大命令集去重（自身跳过）"一句，规则正文保留作解释；`LL-121`：新增"散文抄机器拥有的清单必漂移"落 `openspec/specs/lessons-learned/docs.md` 分片 + `INDEX.md` 登记，附「不可门禁化原因」段（同 LL-098 诚实标注先例）。验证: `pnpm check:md`

## 5. 收尾

- [ ] 5.1 `单change全装`对账：proposal「已定裁决」每个关键词的载体任务行全部打勾，由门禁判卷。验证: `pnpm check:meta`
- [ ] 5.2 `pnpm test` 全绿（全量含四端对拍，先于 review 排除实现断裂）。验证: `pnpm test`
- [ ] 5.3 `旧名清零`：跑门禁，退役清单由 `scripts/check_proposal.py` 从本 change 首提交父机器推导，活文件零残留。验证: `pnpm check`
- [ ] 5.4 `引用归位`：搬动文件清单全仓 grep 散文引用并更新到位，门禁 exit 0。验证: `pnpm check:meta`
- [ ] 5.5 `三轴` review：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，逐文件对上 tasks.md，硬伤清零。验证: `pnpm check`
- [ ] 5.6 `体检`：被触碰文件全文 apply 态只读体检，findings 逐维结论落档（本任务同时实战检验 `自身跳过`——验证命令即判卷器）。验证: `pnpm check:tasks`
- [ ] 5.7 `迟到追加`：复查 apply 中途拍板的决定已当场追加进 proposal「已定裁决」段且载体任务已打勾。验证: `pnpm check:meta`
- [ ] 5.8 `Plan/` 瘦身：`Plan档删除`——删 `Plan/根治虚假完成声明-2026-12-03.md`、`Plan/判卷器重入哨兵-2026-12-04.md`、`Plan/体检-2026-12-04.md`、`Plan/体检-2026-12-05.md` 四档（框架选型档保留）。验证: `pnpm check:md`
- [ ] 5.9 `三态时效`：扫 `openspec/specs/` 全目录，产出更新/新增/退役三态结论留痕本文件完成记录。验证: `pnpm check:md`
- [ ] 5.10 `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化所报 LAG，复跑至 SUMMARY 归零。验证: `pnpm check:outdated`
