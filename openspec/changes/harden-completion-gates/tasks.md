# Tasks

## 1. 判卷器加固（check_tasks.py）

- [x] 1.1 `判卷器先行`：确认本节为全文件第一组任务，后续文档修复任务被新判卷闸门直接检验；本节未完前 MUST NOT 打勾任何后续节任务。验证: `pnpm check`
- [x] 1.2 `red并入green`：`scripts/tests/test_check_tasks.py` 先加失败夹具（看到 red）——嵌套去重（`pnpm check` 与 `pnpm check:meta` 并存只跑前者）、`自身跳过`（验证命令为 `pnpm check:tasks` 时去重跳过不报错，夹具取自 task 6.8 真实递归场景）、`失败传播`（&& 链首段失败则被覆盖任务一并判红并报断点）；再在 `scripts/check_tasks.py` 实现 green——`极大命令集`（读根与子包 package.json 脚本图，展开嵌套 && 链，`pnpm <script>`/`pnpm run <script>`/`pnpm -C <dir>` 三形态归一化，`展开边界` 止于脚本图、不解析 shell 内部；被覆盖命令删除，极大命令各跑一遍）、`自身跳过`（含 `check_tasks.py`/`check:tasks` 的命令从列表去重跳过、不报错不递归，任务仍查 findings）、`失败传播`（聚合入口按 && 段逐段执行，首段非零即停并报断在哪一段）。red 过程写进 findings。验证: `pnpm check`
- [x] 1.3 red+green：`scripts/tests/test_check_tasks.py` 先加失败夹具（看到 red）——`禁验证none`（none 任务行即红、只查在途不回溯 archive）、`findings正文分级`（approved 零正文即红、体检类缺维度标题即红）；再在 `scripts/check_tasks.py` 实现 green——`禁验证none`（拒绝 `验证: none` 任务行）、`findings正文分级`（普通任务 ≥1 行结论；体检类须维度标题行 + 逐维结论）、`维度按态`（findings 头部 `state: apply|archive`，apply 查①②③④、archive 查①-⑤，缺字段按 apply 处理）、`维度全名标题`（findings 用"维度①文档断言"式全名标题行，脚本内置全名常量，单测 grep health-check spec「五维度清单」对账圈号计数防漂移）；并落 `findings免检`——`.findings/` 加进 `.prettierignore` 与 markdownlint 配置忽略。red 过程写进 findings。验证: `pnpm check`
- [x] 1.4 `禁验证none` 规则落位：`openspec/config.yaml` tasks 规则删 none 豁免表述、补判定型任务改写模板（产物存在性 + `grep -c` 逐维计数）；`scripts/check_proposal.py` 同口径校验任务行必须带可复跑命令。验证: `pnpm check`

## 2. 归档闸门与反向校验

- [x] 2.1 `归档体检钩子`：`.githooks/pre-commit` 增归档 commit 校验——检出向 `openspec/changes/archive/` 的目录移动时，校验该 change 磁盘 `.findings/` 最新轮 findings 含全部维度标题行，缺即拒绝 commit 并附精确补救命令（跑哪个体检、报告落哪）；受控夹具测试同步。验证: `pnpm check`
- [x] 2.2 `rules.tasks删枚举`：`openspec/config.yaml` `rules.tasks` 收尾锚点任务行删锚点枚举、改指 `operations.apply.guidance` 锚点标记定义的全集；`scripts/check_proposal.py` 加反向校验（`rules.tasks` 段不得再出现反引号包裹的锚点名清单）——两项 MUST 同任务交付。验证: `pnpm check`

## 3. 体检裁决修复

- [x] 3.1 `ci-matrix删枚举`：核对 specs delta 中覆盖率地板句已改"以 `pyproject.toml` `[tool.coverage]` source 列表为唯一真相源"且已删"暂不设地板"整句；`README口径`：`scripts/README.md` coverage_gate 行改"由各产出覆盖率报告的测试入口调用"，不列报告名。验证: `pnpm check:md`
- [x] 3.2 `Plan表收窄`：`Plan/README.md`"当前文件"表限定待执行任务类文件，注明体检输出档与待拍板档不入表。验证: `pnpm check:md`
- [x] 3.3 `typecheck接线`：`browser/scripts/test.sh` 在 build 之后加一行 `pnpm -C browser typecheck`（fail-fast），CI 经 `pnpm -C browser test` 传递跑到。验证: `pnpm test:browser`
- [x] 3.4 `check_ci放宽`：`scripts/check_ci.py` 必接 CI 的键由 `test:*` 扩为 `test:*` + 精确名 `typecheck`（精确匹配，不采宽口径）；delta spec 措辞与 `scripts/tests/test_check_ci.py::test_non_test_scripts_ignored` 夹具同任务交付。验证: `pnpm check`

## 4. 账本

- [x] 4.1 `LL-120闸门标注`：`openspec/specs/lessons-learned/workflow.md` LL-120 正文补"已落闸门：极大命令集去重（自身跳过）"一句，规则正文保留作解释；`LL-121`：新增"散文抄机器拥有的清单必漂移"落 `openspec/specs/lessons-learned/docs.md` 分片 + `INDEX.md` 登记，附「不可门禁化原因」段（同 LL-098 诚实标注先例）。验证: `pnpm check:md`

## 5. 收尾

- [x] 5.1 `单change全装`对账：proposal「已定裁决」每个关键词的载体任务行全部打勾，由门禁判卷。验证: `pnpm check:meta`
  - 完成记录：载体门禁在其余任务全勾后实跑，仅报本关键词（载体即本任务，门禁报文即"the decision task must close too"），其余 19 关键词载体全部已勾；本任务打勾后复跑门禁 exit 0。
- [x] 5.2 `pnpm test` 全绿（全量含四端对拍，先于 review 排除实现断裂）。验证: `pnpm test`
- [x] 5.3 `旧名清零`：跑门禁，退役清单由 `scripts/check_proposal.py` 从本 change 首提交父机器推导，活文件零残留。验证: `pnpm check`
- [x] 5.4 `引用归位`：搬动文件清单（本 change 基线 diff 的删除项：`Plan/根治虚假完成声明-2026-12-03.md`、`Plan/判卷器重入哨兵-2026-12-04.md`、`Plan/体检-2026-12-04.md`、`Plan/体检-2026-12-05.md`）全仓 grep 散文引用并更新到位（框架选型档对已删调研档的引用改指常驻 spec），门禁 exit 0。验证: `pnpm check:meta`
- [x] 5.5 `三轴` review：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，逐文件对上 tasks.md，硬伤清零。验证: `pnpm check`
- [x] 5.6 `体检`：被触碰文件全文 apply 态只读体检，findings 逐维结论落档（本任务同时实战检验 `自身跳过`——验证命令即判卷器）。验证: `pnpm check:tasks`
- [x] 5.7 `迟到追加`：复查 apply 中途拍板的决定已当场追加进 proposal「已定裁决」段且载体任务已打勾。验证: `pnpm check:meta`
- [x] 5.8 `Plan/` 瘦身：`Plan档删除`——删 `Plan/根治虚假完成声明-2026-12-03.md`、`Plan/判卷器重入哨兵-2026-12-04.md`、`Plan/体检-2026-12-04.md`、`Plan/体检-2026-12-05.md` 四档（框架选型档保留）。验证: `pnpm check:md`
- [x] 5.9 `三态时效`：扫 `openspec/specs/` 全目录，产出更新/新增/退役三态结论留痕本文件完成记录。验证: `pnpm check:md`
  - 完成记录（三态结论）：**更新**——常驻 `ci-matrix`「治理脚本单测进 CI」的覆盖率范围枚举句与已假的"暂不设地板"句（L563-566）、`project-governance`「元规则 任务完成须独立核验」的 `验证: none` 豁免场景（L1106-1111），均由本 change 三个 delta 的 MODIFIED/ADDED Requirement 整段替换，archive sync 时落入常驻 spec；**新增**——`health-check`「归档 commit 前置校验体检 findings」（delta ADDED，archive sync 时新建）；**退役**——全目录 grep 无其他指向已删 Plan 四档或本 change 旧口径的残留（`根治虚假完成声明|判卷器重入哨兵|体检-2026-12` 零命中），无整条 Requirement 需退役。
- [x] 5.10 `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化所报 LAG，复跑至 SUMMARY 归零。验证: `pnpm check:outdated`
  - 完成记录：所报 LAG（cargo `sync_wrapper 1.0.2 → 1.0.3`、`memchr 2.8.3 → 2.8.4`，均传递依赖 patch 位）已 `cargo update -p` 逐一消化，`cargo check --workspace --all-targets` exit 0 验证无回归，复跑 SUMMARY: 0 LAG。

## 6. 补修（grilling 2026-12-05，`补修并入本change` / `补修新节`）

- [ ] 6.1 `考古维不占圈号`：`scripts/check_tasks.py` 维度常量拆为「圈号五维」与「语义考古维（两态通用）」两组，体检类 findings 判卷两态均要求语义考古维标题行（apply=①-④+考古维，archive=①-⑤+考古维）；防漂移单测改 grep health-check spec「语义考古维」scenario；`scripts/check_archive_findings.py` 的维度文案与单测随常量同步。验证: `pnpm check`
- [ ] 6.2 `reviewer模板补全`：`.github/agents/reviewer.agent.md` 的 findings 格式补 `state: apply|archive` 字段说明、体检类任务逐维标题行指引、报告写 change 目录绝对路径一句。验证: `grep -c "state:" .github/agents/reviewer.agent.md`
- [ ] 6.3 `打勾时序LL` + `只读边界LL`：`openspec/specs/lessons-learned/workflow.md` 新增两条——"打勾 MUST 在 reviewer findings approved 落档之后（时序不可门禁化，判卷器只查终态）"附复发实例 task 5.7/5.9/5.10/5.1；"体检发现 MUST NOT 当场修复，等人工点名"附复发实例 `scripts/README.md` 聚合命令句 minor；`INDEX.md` 同轮登记。验证: `pnpm check:md`
- [ ] 6.4 `双管道并存`：health-check delta 的「三级去重与归属一处」口径正文补一句——`.findings/`（判卷证据）与 `Plan/体检-*.md`（待点名清单）并存非二选一。验证: `pnpm check:md`
- [ ] 6.5 `delta口径同步`：`specs/project-governance/spec.md` 与 `specs/health-check/spec.md` 两 delta 的维度口径句由"①-④/①-⑤"改为"圈号五维 + 语义考古维（两态通用）"，与 6.1 改后的判卷器口径一致。验证: `pnpm check:md`
- [ ] 6.6 `旧findings不豁免`：按 6.1 新口径重跑 apply 态体检 r3（四维 + 语义考古维逐维结论），结论落 `.findings/task-5.6-r3.md`，旧 r2 不享时间豁免。验证: `pnpm check:tasks`
- [ ] 6.7 `check:outdated`：补修改动落地后复跑 `pnpm check:outdated` 并按 dependency-upgrade spec 消化所报 LAG 至 SUMMARY 归零。验证: `pnpm check:outdated`
