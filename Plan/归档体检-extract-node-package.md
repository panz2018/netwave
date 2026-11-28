# 归档体检发现（extract-node-package 归档后）

来源：change `extract-node-package` 归档完成后的 archive 态只读体检（health-check
spec）。本文件是体检输出载体，仅登记发现与建议处置；修复动作一律等人工点名后走
正常授权流程。

## 一、文档死引用（维度①，已实证）

1. `CONTRIBUTING.md:14`——仓库布局表把 typescript 行写成 "Single package, dual
   publish: napi native (node) + wasm (browser)"，描述为持有 napi+wasm 绑定；
   且整段缺 `browser/`、`node/` 两行（实测两目录均存在）。与 workspace-layout
   spec「typescript 退化为纯发布壳」冲突。建议：布局表补 browser/node 行、改写
   typescript 行为纯发布壳。已实证（`ls typescript/` 无 src/native/wasm）。
2. `openspec/specs/ci-matrix/spec.md:21`——doctest 豁免条款 grep 范围写
   `typescript/*/src`，本 change 后 typescript/ 下无含 src 的子目录，该 glob 恒空。
   建议：删该 glob 或改指实际源码目录。已实证。

## 二、Plan/ 过期（维度⑤）

3. `Plan/发布许可打包.md:10,12,23`——仍把 `typescript/native`、`typescript/wasm`
   当现行 cargo crate 清单，把许可 copy 归给 typescript 侧 `publish_shell.mjs`
   （实测该脚本住 `browser/scripts/publish_shell.mjs`，typescript 侧是
   `build-package.mjs`）。与 workspace-layout 主 spec 冲突。已实证。
   **去重**：本条已由 `Plan/收尾旧名残留机器闸门.md` 任务 8 登记，修复归该 change，
   不在此重复处置。
4. `Plan/总体计划.md:25`——「平铺 monorepo（core/python/typescript/oracle）」布局
   列举缺 browser/node，与 workspace-layout spec 冲突。建议：补全五目录。
5. `Plan/收尾旧名残留机器闸门.md:82`——任务 8 要求「回补
   `extract-node-package/tasks.md` 5.3/5.4 申报块」，但该 change 已归档、tasks.md
   迁入 `openspec/changes/archive/`（冻结区，且新闸门扫描域排除 archive），任务
   可执行对象已消失。**待人工改判**：改为不回补，或调整新闸门的负例验收方式
   （改用未归档样例验证闸门拦得住）。

## 三、语义考古维（代码/spec 正文里的历史归因）

6. `core/Cargo.toml:17-18`——注释「only napi remains here pending the node
   extraction change」：路线图归因写进代码注释，且 extract-node-package 已归档而
   napi 仍在 core，该句现指向一个已完成的 change，误导。违反 governance「代码只写
   使用信息」。建议：删该考古句，只留当前契约（napi 为 optional 依赖、待 core
   napi 归属重构 change 处理）。
7. `openspec/specs/ci-matrix/spec.md:164,212,314,318-320`——Scenario 用「不再手抄」
   「不再内联」「旧规则已退役」口径变更叙述。spec 应陈述现行契约，退役叙事归 git
   log/账本。建议：改写为正向断言。
8. `openspec/specs/workspace-layout/spec.md:54,63,84,227,235`——「不再持有」「旧
   `test_ts.sh` 因 typescript/src…」历史对比叙述混入主 spec 正文。建议同上。

## 四、可门禁化 LL 未落闸门（维度④，仅报告）

9. `lessons-learned/docs.md:60` LL-032 声称 `check_md.py` grep「方案[一二三]/阶段 N」，
   实测 `scripts/check_md.py:56` 只有 `阶段\s*[0-9]|stage|phase`，无「方案一二三」
   分支——账本措辞与门禁实现有出入。已实证。建议：补「方案一二三」分支或修正账本措辞。
10. 其余账本登记「可门禁化」但 `check:meta` 未见对应实现（ci.md:64/71/85/110、
    python.md:10/32 等），待人工逐条核对账本措辞后判定是否补闸门。

## 假阳性备案（不判违规）

- `browser/src/types.ts:66` "used to name the profraw file"（表用途非考古）。
- 根 `README.md:37` "formerly Agilent"（商标法务事实）。
