# LL-011/LL-013 闸门立项前置实测证据

裁决 `先实测后立项`（grilling Q6）要求：构造两条 LL 的失败样本，实测现有闸门
是否拦截，拦不住才另开 change 装闸门。本文件记录实测过程与结论。

## 实测方法

1. 基线核对：`grep shellcheck|yamllint .github/workflows/*.yml package.json`
   → 无命中（现有 CI/根脚本均无 shellcheck/yamllint 闸）。
2. 向 `.github/workflows/ci.yml` 注入两个失败样本（测后已还原，diff 空）：
   - LL-011 样本：`run: echo "/usr/local/bin" >> $GITHUB_PATH`（unix 路径写
     GITHUB_PATH，正是 LL-011 犯过的错）。
   - LL-013 样本：`run: curl https://api.github.com/repos/x/y/releases`
     （API 调用不带 token，正是 LL-013 犯过的错）。
3. 跑 `pnpm check`（含 check_ci/check_dead_paths/check_proposal 等全部治理闸）
   → **EXIT=0，全绿**：现有闸门对两个样本零拦截。

## 关键发现：拟议的通用 linter 也拦不住这两个模式

LL-011/LL-013 登记的"可门禁化"方案是 shellcheck / yamllint。实测判断（本机
未装二者，但结论不依赖安装）：

- **shellcheck 拦不住 LL-011**：`echo "/usr/local/bin" >> $GITHUB_PATH` 是
  完全合法的 shell，shellcheck 检查 shell 正确性（引号/未用变量/子 shell），
  不会报。LL-011 的真实缺陷是"Windows runner 上该写 `cygpath -w` 原生路径却
  写了 unix 路径"——这是 GitHub Actions 平台语义，shellcheck 无从知晓。
- **yamllint 拦不住 LL-013**：`curl https://api.github.com/...`（不带 token）
  是合法 YAML + 合法 curl 命令，yamllint 只校验 YAML 语法/结构，报不出
  "缺认证头"。LL-013 的真实缺陷是运行时 401/限流，非语法错误。

## 结论（提请人工拍板，本 change 不自行立项）

- 现有闸门**确实拦不住**——按裁决 Q6，"拦不住才另开 change 装闸门"的条件成立。
- 但**装 shellcheck/yamllint 无效**：这两个通用 linter 对 LL-011/LL-013 的
  具体失败模式（平台路径语义、运行时认证）无检出能力。原 LL 登记的"可门禁化
  ——shellcheck/yamllint"口径经实测证伪。
- 真正可门禁化的是**专用审查规则**（如：CI 中凡 `>> $GITHUB_PATH` 的 run step
  须含 `cygpath`/Windows job 标记；凡 `api.github.com` 的 curl 须带
  `Authorization`/`GITHUB_TOKEN`），属自定义 grep 闸，非通用 linter。
- **待人工拍板**：(a) 是否另开 change 写上述专用审查闸（扩展
  `scripts/check_ci.py`）；(b) 还是判定这两条 LL 的"可门禁化"应更正为
  "通用 linter 不可达，留 review 三轴人工核对"并修订账本登记口径。
  本 change 仅完成实测与销案，不含立项（见 proposal Non-goals）。
