# 86岗位与15阶段强监管目录

## 权威来源

`scripts/sync_regulated_catalog.py` 从已确认的强监管 operating model 中使用受限 JavaScript Literal Parser 提取数据，不执行页面脚本。源文件 SHA-256 为：

```text
8107e01d1e5f25c2703f398fa5e0688eebd3881b07bc8ea666ce8496d16d3b71
```

生成结果包括：

- `registries/core-roles.yaml`：86个责任岗位与兼容系统角色；
- `registries/regulated-lifecycle.yaml`：15阶段、RACI、证据、停止条件和阶段边；
- `agent-definitions/regulated-*/`：86个独立企业级 Agent Prompt 和 Template；
- `agent-skills/regulated-*/`：86个通过原创 `Extension Skill Factory` 脚手架建立的岗位 Skill、角色资料和 UI 元数据。

## 组织覆盖

| 分区 | 防线 | 岗位数 |
|---|---|---:|
| 最高治理与责任 | 治理 | 12 |
| 第一道防线·建设 | 第一道 | 31 |
| 第一道防线·运营 | 第一道 | 16 |
| 第二道防线·监督挑战 | 第二道 | 12 |
| 第三道防线·独立保证 | 第三道 | 15 |
| 合计 |  | 86 |

平台启动时要求86个责任岗位全部具备 Agent Template 和岗位 Skill，并验证 Reviewer 不缺失、岗位阶段引用有效、生命周期边与阶段契约一致。系统兼容角色不计入86岗位责任覆盖。

## 生命周期

阶段代码为 `00` 至 `14`：

1. 法规适用性与责任分类
2. 商业论证与风险偏好
3. 用户、流程与人因发现
4. 数据分类、隐私与第三方
5. 需求、控制与验收基线
6. 体验、视觉与无障碍基线
7. 架构、威胁与连续性设计
8. 验证、质量与工具准备
9. 受控工程与持续控制
10. 独立系统与控制验证
11. 业务验收、培训与运营就绪
12. 迁移、对账与灾备演练
13. CAB、监管发布与Go/No-Go
14. 分批发布、Hypercare与稳定退出
15. 持续控制、再验证、审计与退役

当前版本既提供经过验证的生命周期定义 Graph 和目录 API，也提供跨15阶段的持久 Run、阶段签署、并行 Workstream Join、受控返工和自动责任 Agent 执行。每个 Workstream 按阶段修订建立独立 Agent Instance、结构化 TaskPacket、Task、幂等 Queue WorkItem 和岗位 Harness；只有角色、修订、Harness、候选交付物、证据和独立 Reviewer 校验全部一致时才能自动完成。自动执行只推进到 `waiting_gate`，不能把候选证据误报为 Accountable Role 已批准，也不能替代三节点软件制品 Graph 的 Build/Test/Reviewer/Owner Approval 链路。

## Agent与Skill边界

每个岗位 Prompt 包含使命、受控输入、权限、流程、质量、输出、停止升级、证据和记忆规则。每个岗位 Skill 引用独立角色资料。所有岗位共用确定性 Harness 和最小工具边界，但职责、专业能力、交付物、协作接口、决策权、职责隔离、阶段和 Reviewer 均按岗位独立生成。

`record-role-deliverable` 只能记录候选交付物，并强制：

- 调用角色等于当前 Agent Template 角色；
- 角色被分配到目标生命周期阶段；
- 摘要通过敏感数据检查；
- 至少提供一个证据引用；
- 输出状态固定为 `candidate_pending_independent_review`；
- Reviewer 仍由 Agent Template 和阶段门禁决定。
