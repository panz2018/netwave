# lessons-learned Specification Delta

## MODIFIED Requirements

### Requirement: 账本为坑与实现决策的唯一汇集地

全仓的环境坑、实现决策记录、人工纠正教训 MUST 只存于
`openspec/specs/lessons-learned/`；各子 README MUST NOT 再设 Implementation
notes / Gotchas 节，只保留本目录的编译/测试命令。账本 MUST 按 scope 分片为
小文件（scope 名即分片文件名）+ `INDEX.md` 一行一条索引（LL 编号 | scope |
一句话规则），AI 检索 MUST 先扫 INDEX 再按需打开对应 scope 文件。每条条目
MUST 含四要素：编号 `LL-NNN`、scope 标签、犯过证据（commit/session 可追溯）、
规则与复发检测方式。

#### Scenario: 条目格式完整

- **WHEN** 新增任一 LL 条目
- **THEN** 四要素齐备且 INDEX.md 同步增一行，缺任一项 review 判不完成
