# Tasks

## 1. 账本口径修订

- [ ] 改 `openspec/specs/lessons-learned/ci.md` LL-011「复发检测」行：删
      "可门禁化——shellcheck/审查 CI 中 GITHUB_PATH 写入格式"，改为
      "通用 linter 不可达（shellcheck 只检 shell 正确性，检不出 Windows
      `GITHUB_PATH` 平台路径语义）——留 review 三轴人工核对"（载体：`linter-证伪`）
- [ ] 改 `openspec/specs/lessons-learned/ci.md` LL-013「复发检测」行：删
      "可门禁化——yamllint/CI 审查规则"，改为"通用 linter 不可达（yamllint
      只校验 YAML 语法，报不出运行时缺认证）——留 review 三轴人工核对"
      （载体：`linter-证伪`）

## 2. 死代码白名单登记

- [ ] 在 `scripts/dead_symbols_allowlist.txt` 加一行
      `liveCount # rule15 free verb, cross-end Drop witness tested on all three ends`
      （载体：`liveCount-保留`）

## 3. Plan 清理

- [ ] 删除 `Plan/体检-2026-12-01.md`（结论已全部吸收进本 change 与账本）
      （载体：`Plan-清理`，锚点 `Plan/`）

## 4. 闸门验证

- [ ] 跑 `pnpm check:md` 至退出码 0（改 md 后必跑）
- [ ] 跑 `pnpm check` 至退出码 0（治理闸全绿）

## 5. apply 收尾八锚点

- [ ] `三态时效`：扫 `openspec/specs/` 全目录，对照本次改动给出
      更新/新增/退役三态时效结论留痕（预期：仅 lessons-learned/ci.md 内容
      更新，无 spec 新增/退役）
- [ ] `旧名清零`：跑 `pnpm check`（check_proposal.py 从本 change 首提交父起
      diff 推导退役清单并全仓 grep；本次含删除文件 `Plan/体检-2026-12-01.md`，
      须确认无活文件残留旧引用）至退出码 0
- [ ] `引用归位`：对搬动文件清单（删除的 `Plan/体检-2026-12-01.md`）grep 全仓
      spec/文档中描述其位置/职责的散文，确认无死引用；跑 check_proposal.py
      至退出码 0
- [ ] `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审
      实现 diff，diff 文件集逐文件对上 tasks.md，硬伤清零
- [ ] `体检`：对被触碰文件（ci.md、dead_symbols_allowlist.txt）执行 apply 态
      只读体检（语义考古维 + 四维），发现附文件+行号+证据落 Plan/ 等点名
- [ ] `迟到追加`：复查 proposal.md「已定裁决」每个关键词的载体任务行均已打勾，
      未打勾即红
- [ ] `check:outdated`：跑 `pnpm check:outdated` 并按 dependency-upgrade spec
      消化所报 LAG，复跑至退出码 0（SUMMARY 归零）
