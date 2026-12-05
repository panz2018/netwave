# Design

## Context

见 `proposal.md` Why。当前实现状态（已实测）：`scripts/check_tasks.py` 已有
`exit_cache` 同串去重与 `run_command()`；根 `package.json` 的 `check`/`test` 为
&& 链聚合入口，子包（browser/node/typescript）各有自己的 package.json；
`.findings/` 不入 git（governance spec 既有裁决），随 change 目录在磁盘上移动
进 `archive/`；`.githooks/pre-commit` 已串 `pnpm check` + `pnpm check:tasks`。

## Goals / Non-Goals

**Goals:**

- 一条命令一次判卷运行内只真跑一遍（跨任务、跨嵌套层级）。
- 打勾与实作的机械绑定扩展到 findings 正文与归档 commit 时点。
- 全部新闸门逻辑受 `pyproject.toml` 既有覆盖率地板约束（source 列表已含
  `check_tasks`/`check_ci`/`check_proposal`），零额外测试策略。

**Non-Goals:**

- 设计级抽象：不引入命令解析框架、依赖注入层或新配置文件——全部改动落在
  三个既有脚本的既有函数内。
- 不防 reviewer 伪造退出码（governance spec 闸门边界已声明）。

## Decisions

### D1 极大命令集 = 脚本图展开 + 覆盖删除，而非环境变量哨兵/缓存

`check_tasks.py` 新增纯函数：读根与子包 `package.json`，把每条 `验证:` 命令
归一化为"叶子命令集合"——`pnpm <script>` 递归展开为该 script 的 && 链叶子集，
`pnpm -C <dir> <script>` 跟进 `<dir>/package.json`，非 pnpm 命令（含 `bash *.sh`）
本身即叶子。命令 A 覆盖 B 当且仅当 leaves(B) ⊆ leaves(A)；被覆盖者删除，
同串命令沿用既有 `exit_cache` 去重。备选（否决）：环境变量重入哨兵 + 结果
缓存文件（`Plan/判卷器重入哨兵-2026-12-04.md` 原方案 B）——引入跨进程状态与
新环境变量，复杂度未被实证需求支撑；字符串排除后报错——把"给判卷器加闸门"
的合法任务判死。

### D2 自身跳过按字符串识别，接受其残余风险

待跑命令含 `check_tasks.py` 或 `check:tasks` 子串即从列表删除（任务仍查
findings）。包装脚本变体防不住——LL-120 文字规矩留账本作兜底（人工裁决：
不为未发生的变体加机制）。

### D3 && 链逐段执行以定位失败段

极大命令若是 pnpm 聚合入口，判卷器按脚本图的 && 段逐段 `subprocess.run`，
首段非零即停——报错能写明"链断于 `check:md`，`check:meta` 未跑到"，被覆盖
任务一并判红。备选（否决）：整条交 shell 跑——拿不到断点，报错只能含糊。
非聚合命令仍整条跑。

### D4 体检类 findings 的维度标题清单由脚本持有、单测对账 spec

`check_tasks.py` 内置维度标题常量；`scripts/tests/` 单测 grep
`openspec/specs/health-check/spec.md` 的「五维度清单」scenario，断言常量与
spec 枚举一致——一致性由测试兜底而非散文复制（LL-121 的自反要求：本闸门
自身不得成为新漂移源）。任务是否"体检类"以任务描述含 `体检` 判定。

### D5 归档钩子查磁盘产物而非 commit 内容

`.findings/` gitignored，commit 里没有它——钩子用带移动检测的 git diff
检出向 `openspec/changes/archive/<change>/` 的移动，读该目录**磁盘上**的
`tasks.md` 找体检任务号，再校验其最新轮 findings 含全部维度标题行。报错
附补救命令（跑 archive 态体检、报告落 `.findings/` 目录）。备选（否决）：
把 `.findings/` 纳入 git——推翻 governance spec 既有裁决，影响面大。

### D6 `check_ci.py` 纳管键扩为精确名 `typecheck`

过滤处（现只留 `test:*`）加 `== "typecheck"` 精确匹配；spec 措辞与
`test_check_ci.py::test_non_test_scripts_ignored` 夹具同任务交付（LL-113
波及面同步）。

## Risks / Trade-offs

- [脚本图展开漏认命令变体（如 `pnpm run check`）] → 归一化覆盖
  `pnpm <script>`/`pnpm run <script>`/`pnpm -C <dir>` 三形态；认不出的命令
  当叶子独立跑——漏展开的代价是多跑一遍（慢），不是误判（错）。
- [逐段执行与 shell && 的语义差（env 传递）] → 各段本就是独立 pnpm 调用，
  无跨段状态；单测夹具覆盖"首段失败即停"。
- [归档移动被拆成多笔 commit] → 钩子只在检出向 archive/ 的新增/移动时校验；
  拆笔场景 findings 已在磁盘，首笔即查，不依赖 commit 完整性。
- [禁 `验证: none` 使起草 tasks.md 变严] → 判定型任务本就有可判产物
  （findings 存在性 + grep 计数），`config.yaml` tasks 规则同步给出改写模板。
- [browser typecheck 接线后暴露存量类型错] → 实证当前 `tsc --noEmit` 退出码
  0（体检档注入探针已回滚），零存量风险。

## Migration Plan

无数据迁移；全部改动为闸门收紧，回滚 = revert 本 change 提交。在途 change
零（当前 `openspec/changes/` 为空），无迁移对象。
