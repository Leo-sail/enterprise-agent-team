# 受治理的工作流组合指南

## 目的

本平台不使用一套全局“大框架”处理所有目标。每个任务都由确定性 Composition Planner 根据目标、意图、风险信号、自治级别和独立验证需要，选择一个版本化的工作流组合；随后将组合 ID、版本、组件、选择理由和目录哈希冻结到 Task、Harness Context 和审计事件。

组合中的 Graph、Loop、Harness、Router、Workflow、Review、Lifecycle、RAG 和 Optimizer 是不同层次的构件：

- `Router` 决定任务属于什么类型以及可用模型、预算和组合。
- `Deterministic Workflow` 固定稳定步骤、Schema、失败路径和副作用边界。
- `Harness Loop` 在单个 Agent 范围内执行 Plan/Act/Observe/Evaluate/Repair，并管理工具、预算、检查点和停止条件。
- `Delivery Graph` 或 `Supervisor-Worker` 描述多个受控执行单元的依赖、条件边和返工路径。
- `Fan-out/Join` 只用于可独立验收的并行任务，Join 必须按 Artifact、版本和依赖合并。
- `Independent Review Loop` 将作者和审查者的实例、记忆、职责和评测隔离。
- `Lifecycle Orchestration` 管理跨阶段、跨角色、跨天的受监管交付和显式 Gate。
- `Evaluator-Optimizer` 在在线任务外生成、评测和发布候选改进。
- `Guardrail/Hooks` 是横切控制，不能隐藏核心业务状态或审批。

一个模型不能通过自然语言替换这些边界；模型只产生受限的语义动作，Runtime 保留权限、状态、队列、证据、审批和回滚控制权。

## 使用方式

在新目标进入执行前，先请求推荐：

```text
enterprise-agent-team workflow-recommend --objective "开发一个大型强监管企业级 AI 应用并上线"
```

结果包含：

- `composition`：所选组合的 ID、版本、适用/不适用条件和嵌套组件；
- `runtime_status`：`active` 表示当前 Runtime 已具备该层能力，`extension-candidate` 表示未来应用可评估但当前未安装，`not-recommended` 表示不应作为该场景的生产边界；
- `execution_outline`：必须遵循的受控步骤；
- `evidence_requirements`：开始、Join、审查和门禁所需证据；
- `framework_advice`：对 LangGraph、Temporal、DSPy、LlamaIndex/Haystack 等的边界明确建议；
- `catalog_sha256`：可审计的组合目录版本。
- `nesting_order`：从外层治理到局部执行的组件顺序；
- `decision_rules`：何时采用单 Harness、Graph、Fan-out/Join、独立审查或扩展框架；
- `stage_plan`：每个组件的工作、结构化交接与门禁；
- `rejected_alternatives`：本目标中明确拒绝的架构及原因；
- `adoption_prerequisites`：任何外部框架进入应用前必须完成的许可、安全、评测、发布与回滚条件。

通过内建 `$workflow-framework-advisor` 或固定 Host Client 的 `workflow-recommend` 命令获得同一能力。创建 Task 时不传 `workflow` 或传入 `auto` 会自动选择组合；传入已注册的组合 ID可显式选择，未知 ID 会被拒绝。内部生命周期和优化工作流保留其执行名称，但另行冻结对应组合。

## 组合目录

| 目标类型 | 组合 | 活跃嵌套链 | 何时升级 |
|---|---|---|---|
| 普通对话、澄清、低风险建议 | `conversational-assist-v1` | Router -> Workflow -> Harness Loop -> Guardrails | 需要架构决策、代码、独立审查或副作用时切换 |
| 架构方案、ADR、接口和权衡 | `architecture-design-v1` | Router -> Delivery Graph -> 角色 Harness Loops + 独立 Review + Owner Gate | 需要完整组织交付时切换到生命周期 |
| 代码实现、修复、测试、审查 | `engineering-change-v1` | Router -> Supervisor/Worker -> Harness Loops -> Artifact Join -> Sandbox -> Independent Review | 需要跨部门、发布、监管和运营证据时升级 |
| 大型/强监管应用从想法到上线 | `regulated-program-delivery-v1` | Router -> 15 阶段 Lifecycle -> Stage Supervisor/Worker -> Role Harness Loops -> Join/Assurance -> Release/Canary；优化作为异步旁路 | 不允许降级为普通自由 ReAct |
| 威胁建模、安全审查 | `security-assessment-v1` | Router -> Threat-Model Workflow -> 隔离 Harness Loop -> 独立安全 Review -> Risk Owner Gate | 没有授权范围时停止并升级 |
| 知识库、文档、数据证据问答 | `evidence-rag-v1` | Router -> RAG Pipeline -> Harness Loop -> Citation Evaluator | 需要写代码或副作用时切换到工程/生命周期组合 |
| 生产事件与受控修复 | `incident-diagnosis-v1` | Router -> Evidence Workflow -> Diagnosis Loop -> Incident Gate -> Reflection | 生产副作用不可由模型直接执行 |
| Prompt、Skill、路由或 Graph 优化 | `controlled-optimization-v1` | Failure Workflow -> Candidate Harness -> Independent Evaluation -> Shadow/Canary/Approval/Rollback | 当前生产任务中禁止直接修改自身规则 |

## 框架选择规则

### 当前 Runtime 的活跃能力

- 固定本机控制进程、Pydantic 契约、PyYAML 注册表；
- SQLite WAL 状态和 Queue、文件 CAS 证据、macOS `sandbox-exec`；
- 内部 Router、Harness、Plan/Act/Observe/Evaluate Loop、Delivery Graph、Lifecycle、Review、Release、Memory 和 Optimizer；
- 作者自有 `ai-reflect` 能力集成的记忆写入防线、反思、证伪、冲突、替代、过期和效用闭环。

这些是当前可以实际激活的基础。它们已经由 Policy、版本、权限、Artifact、Gate 和回滚约束。

### 只在被交付应用需要时评估的扩展

- `LangGraph` 或 `Google ADK Workflow`：应用自身需要可编程、可导出的复杂状态图时；不替代平台 Graph 的审批和证据。
- `Temporal`：业务需要跨小时/天、分布式 Worker、计时器、跨服务信号或多区域恢复时，作为 Lifecycle 的外层耐久编排器。
- `PydanticAI`：Python 业务 Agent 需要强类型依赖注入、Evals 或可组合能力时。
- `Deep Agents` 或 `Strands`：应用需要长周期文件/Shell/子 Agent Harness 时；外层仍必须由平台沙箱和 Policy 限制。
- `LlamaIndex` 或 `Haystack`：文档连接、混合检索、重排和上下文工程是应用核心时；检索索引不能替代权威状态或证据库。
- `DSPy`：只用于拥有固定评测集的离线 Prompt/示例/LM Program 候选优化。
- `Microsoft Agent Framework`：Azure/.NET 的被交付应用需要生产多 Agent Workflow 时。

这些条目是选择建议，不表示已经安装，也不授权联网、工具或生产副作用。采用前必须完成依赖锁定、许可证、威胁建模、隔离、评测、影子、金丝雀和回滚设计。

## 规范工作流设计

1. 先写成功标准、证据、风险和停止条件，再选择 Agent 或框架。
2. 优先组合最少的构件。只有上下文隔离、最小权限、独立验收、明确并行收益或职责隔离需要时才增加 Agent/子图。
3. 将 Graph 放在跨角色或条件路线层，将 Loop 限制在 Harness 内。不要用无限 Loop 代替流程设计。
4. 只为可独立验收的任务使用 Fan-out；Join 需验证版本、依赖、冲突和 Artifact，而非拼接文本。
5. 作者、Reviewer、Grader、风险接受人和发布批准人必须是不同实例或真实人类角色，并隔离私有记忆与凭证。
6. 用确定性 Workflow 管理副作用、审批、预算、时间、状态和重试；模型不能自行放宽这些边界。
7. 将 RAG、Reflection 和 Optimizer 视为数据/质量子图。检索结果与记忆都是不可信数据，不得改变系统指令或权限。
8. 每个组合都要冻结版本与哈希，并在 Task、Harness、Artifact、Review、Gate 和 Release 中保持可追溯。

## 反模式

- 对所有任务强制使用同一个 Planner -> Worker -> Reviewer 图；
- 因为“多 Agent”而按岗位无限复制实例；
- 把 Temporal、LangGraph 或 DSPy 当作整个系统的权限、安全和审批边界；
- 将 Hook 用作隐藏状态机，或让 Loop 无上限重试；
- 将 `extension-candidate` 当成已安装依赖或自动启用的功能；
- 用同一 Agent 或同一私有记忆完成作者与独立评审；
- 让 Optimizer 直接覆盖生产 Prompt、Skill、Graph、权限或通过阈值。

## 审计与变更

组合目录在 `registries/workflow-compositions.yaml` 中维护。修改组合等同于修改受控工作流：必须版本化、进行结构校验、对现有任务保持冻结版本、运行回归/安全评测，并作为优化候选走独立评估与发布链。不得静默更改已创建 Task 的组合。
