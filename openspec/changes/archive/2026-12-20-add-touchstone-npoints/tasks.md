# Tasks

## 1. core 实现与测试

- [x] 1.1 `npoints`：先写 `Touchstone::npoints` 返回 `Result<u32>` 的失败测试，覆盖普通轴、空轴和零分配；验证: `pnpm test:rs`
- [x] 1.2 `core`：实现直接读取内部轴长度并返回 `Result<u32>`，不新增缓存字段；验证: `pnpm test:rs`
- [x] 1.3 `overflow`：实现 core 统一频点数溢出错误和私有 checked 转换，用合成值测试超限报错；验证: `pnpm test:rs`
- [x] 1.4 `overflow`：修复 `Frequency.npoints` 的静默截断，保持调用形态不变；验证: `pnpm test:rs`

## 2. 四端公开接口

- [x] 2.1 `npoints`、`len`、`drop`：Python 新增 `Touchstone.npoints` 属性和 `len(ts)`，释放后报错；验证: `pnpm test:py`
- [x] 2.2 `npoints`、`drop`：Node 新增 `Touchstone.npoints` getter，释放后抛错；验证: `pnpm test:node`
- [x] 2.3 `npoints`、`drop`：browser 新增异步 `Touchstone.npoints` getter，释放后 reject；验证: `pnpm test:browser`
- [x] 2.4 `scope`：替换四处通过频率轴复制取得长度的调用，不迁移其他接口形态；验证: `pnpm test`
- [x] 2.5 `gates`：更新生成类型声明和动词名单，并补充四端调用形态测试；验证: `pnpm check`

## 3. cross-binding 与性能验证

- [x] 3.1 `cross-binding`：四端 dump 写 `npoints.txt`，compare 精确比较并参加负向验证；验证: `pnpm test:cross`
- [x] 3.2 `performance`：本地补充大轴基准，不接入 CI 基线；验证: `pnpm test:rs`

## 4. 规划收尾

- [x] 4.1 `docs`、`split`：删除 Plan 中已推翻的内部桥表述，不新增替代说明；`from_data` 的 dropped 输入 panic 单独 change；验证: `pnpm check:md`
- [x] 4.2 `Plan/`：逐条核对 Plan 中已完成或已定案的章节，只删除本 change 对应文字，保留未完成任务；验证: `pnpm check:md`
- [x] 4.3 apply 全部任务完成后、三轴 review 之前 MUST `pnpm test` 全绿；验证: `pnpm test`
- [x] 4.4 `旧名清零`：若含改名、移动、删除文件或公开符号，跑 `pnpm check` 至退出码 0；验证: `pnpm check`
- [x] 4.5 `引用归位`：若含改名、移动、删除文件，逐条更新 spec 与文档中的位置/职责散文；验证: `pnpm check`
- [x] 4.6 `三轴`：按 governance spec「元规则 review 三轴」对照本 change 工件审实现 diff，硬伤清零；验证: `pnpm check`
- [x] 4.7 `迟到追加`：apply 中途新拍板的决定追加进 proposal.md「已定裁决」并补任务行；验证: `python3 scripts/check_proposal.py`
- [x] 4.8 `check:outdated`：最后跑 `pnpm check:outdated` 并消化所报 LAG 至 SUMMARY 归零；验证: `pnpm check:outdated`
