# AI Agent 架构与多智能体协作系统开发说明

版本：2.6  
研究日期：2026-07-19  
适用对象：AI Agent 架构师、产品与设计负责人、后端工程师、平台工程师、算法工程师、质量与验证团队、安全合规团队、技术负责人  
文档性质：强监管级架构设计规范、Agent Prompt 标准、Skill 工厂规范、框架选型指南、工程实施手册  
规范优先级：本文件是多 AI Agent 协作系统及其所开发 AI 应用的强制参考基线；项目可以增加更严格约束，不得在未批准的情况下降低本文门禁

---

## 0. 执行摘要

构建 AI Agent 系统时，最常见的错误不是模型能力不足，而是过早引入多 Agent、把不确定性扩散到整个系统、缺少显式状态和可验证的完成条件。

本文建议采用以下总原则：

1. 先定义任务成功标准，再设计 Agent。
2. 先实现单 Agent 闭环，再逐步增加 Router、Worker 或 Agent Team。
3. 按上下文边界拆分系统，而不是按岗位名称拆分 Agent。
4. 让模型负责语义判断，让确定性程序负责权限、状态、预算、重试和终止。
5. 所有外部副作用必须经过工具网关，不允许模型直接触碰生产资源。
6. 自主优化只能生成候选版本，必须经过离线评测、灰度发布和回滚机制。
7. 多 Agent 的价值来自上下文隔离、并行和能力边界，而不是 Agent 数量。
8. 强监管组织模型中的每个责任岗位都必须注册一个 Agent Template，并可按模块、并发、风险和独立性创建一个或多个 Agent Instance。
9. 每个 Agent 必须拥有版本化 Prompt Contract、Skill 组合、程序工具、权限、记忆策略、预算、评估器、停止条件和升级路径。
10. 所有 Skill 必须通过本系统原创 `Extension Skill Factory` 创建或更新；工厂吸收公开最佳实践，但不导入、调用或依赖外部 `skill-creator`，也不允许以一段未经初始化、验证和评测的提示词冒充生产 Skill。
11. Hook 只承载生命周期横切控制；核心业务状态、发布决定和风险接受不得隐藏在 Hook 中。
12. 本系统开发任何 AI 应用时，必须把本文版本、哈希和适用章节写入项目治理配置，并在每次阶段门禁重新核对。
13. 整个平台必须拥有独立的长期记忆与反思平面，只允许跨任务和跨 Agent 复用非项目长期信息；任何项目需求、架构、源码、缺陷、路径、标识符、客户数据和原始证据都不得跨项目进入长期记忆。
14. 长期记忆不得等同于聊天归档或向量数据库；所有记忆必须可追溯、可证伪、可过期、可纠正、可删除、可解释并受数据治理控制。
15. 最高产品目标是一名真实 Owner 在受支持的 Claude Code 或 Codex 宿主中，从一个想法推进到成熟应用的综合验收、受控运行验证、运行移交和最终分发；代码生成、本地启动或单项测试通过都不能单独代表最终完成。
16. 受支持宿主包必须自带解释器、标准库、依赖和固定启动桥；不得要求用户预装 Python、虚拟环境或包管理器。

推荐的第一版生产架构是：

    用户/API/事件
          |
          v
    接入与身份层
          |
          v
    确定性任务控制器
          |
          v
    Planner -> Worker -> Reviewer
                  ^          |
                  |--重试----|
          |
          v
    工具网关与执行沙箱
          |
          v
    状态、事件、检查点、评测数据

其中 Optimizer 不参与在线主链路，而是异步分析历史运行，生成新的 Prompt、策略、工具描述或工作流候选版本。

---

## 1. 核心术语

### 1.1 LLM

Large Language Model，大语言模型。负责理解、生成、推理和工具选择，但它本身不具备稳定的任务状态、权限系统和可靠执行能力。

### 1.2 Agent

Agent 是配置了目标、指令、工具、上下文和运行规则的模型执行单元。一个 Agent 至少包含：

- 模型；
- Instructions 或 System Prompt；
- 可使用的工具；
- 输入与输出协议；
- 运行上下文；
- 完成或失败条件。

### 1.3 Agent Harness

Harness 是包裹在模型外部的执行框架。它负责：

- 运行 Agent Loop；
- 管理上下文；
- 执行工具；
- 保存状态和检查点；
- 应用 Hook、Guardrail 和权限；
- 控制预算、并发、重试和终止；
- 记录 Trace、Event 和评测结果；
- 支持人工审批和中断恢复。

模型是决策大脑，Harness 是运行环境和控制系统。

### 1.4 Loop

Loop 是重复执行的决策循环：

    读取状态
      -> 构建上下文
      -> 调用模型
      -> 解析模型动作
      -> 校验动作
      -> 执行工具
      -> 写入观察结果
      -> 判断是否结束

生产系统不能把 Loop 完全交给模型控制。最大轮次、最大费用、最长时间、允许调用的工具和终止条件必须由 Harness 控制。

### 1.5 Graph

Graph 用节点和边描述任务流转：

- Node：Agent、工具、函数、审批或评测步骤；
- Edge：节点之间的连接；
- Conditional Edge：基于状态选择下一节点；
- State：节点共享的结构化状态；
- Subgraph：可复用的子工作流；
- Checkpoint：可恢复的运行快照。

Graph 中可以包含 Loop。Graph 是完整路线图，Loop 是其中重复经过某些节点的路径。

### 1.6 Hook

Hook 是生命周期插入点。典型 Hook 包括：

- before_agent；
- after_agent；
- before_model；
- after_model；
- before_tool；
- after_tool；
- on_model_error；
- on_tool_error；
- on_handoff。

Hook 适合日志、权限、上下文注入、脱敏、缓存、指标采集和审批，不建议把核心业务流程隐藏在 Hook 中。

### 1.7 Guardrail

Guardrail 是明确的安全或质量约束。它与普通 Hook 的区别是：Guardrail 具备阻止、拒绝、替换或终止执行的语义。

### 1.8 Workflow

Workflow 是由开发者显式定义的流程。它可以包含模型节点，但主要控制权属于程序。

### 1.9 MCP 与 A2A

- MCP 解决 Agent 如何连接工具、资源和 Prompt。
- A2A 解决独立 Agent 系统之间如何发现能力、通信和协作。
- MCP 和 A2A 都是协议，不是完整 Agent 框架。

---

## 2. 对常见 Agent 分类的校正

将 Workflow、ReAct、Router、Supervisor 和 Reflection 全部称为“单 Agent 架构”并不严谨。更准确的名称是“基础 Agent 编排模式”。

原因如下：

- Workflow 可以只有一个 Agent，也可以包含多个 Agent。
- ReAct 通常是单 Agent 内部运行循环。
- Router 后面可以连接普通函数、模型或多个 Agent。
- Supervisor-Worker 天然属于多执行单元编排。
- Reflection 不是独立系统拓扑，而是可叠加在单 Agent、多 Agent、Workflow 或 ReAct 上的质量循环。

建议采用以下分类：

| 类别 | 模式 |
|---|---|
| 确定性流程 | Workflow、Prompt Chaining |
| 自主探索 | ReAct、Plan-Act |
| 分流编排 | Router、Dispatcher |
| 分解执行 | Supervisor-Worker、Sub-Agent |
| 质量控制 | Reflection、Evaluator-Optimizer |
| 团队协作 | Agent Team、Handoff、Group Collaboration |

---

## 3. 核心设计原则

### 3.1 岗位责任必须全覆盖，Agent 实例按上下文与控制边界拆分

强监管组织中的每个岗位必须存在对应的 Agent Template，但这不意味着所有岗位始终只有一个常驻进程，也不意味着一个模板只能产生一个实例。Role 负责定义组织责任，Agent Template 负责定义可复用能力，Agent Instance 负责执行具体项目、模块或独立审查任务。

创建或拆分 Agent Instance 前需要回答：

1. 两个任务是否需要不同的上下文？
2. 是否需要不同的工具权限？
3. 是否有不同的安全边界？
4. 是否可以独立验收？
5. 是否值得并行执行？
6. 是否存在作者与审查者、执行人与批准人等职责隔离要求？
7. 是否需要不同模型、不同记忆命名空间或不同凭证形成独立性？

如果实现、测试和修复都依赖同一份代码、需求和错误日志，可以由同一岗位模板的连续实例承担工作上下文；但关键验证、风险挑战和最终批准必须由独立实例、独立岗位或人类责任人完成。系统不得因为共享上下文更方便而破坏职责隔离。

### 3.2 确定性外壳包裹概率性模型

适合交给模型的工作：

- 意图判断；
- 任务分解建议；
- 信息抽取；
- 工具选择；
- 文本和代码生成；
- 非结构化结果评估。

必须由程序控制的工作：

- 身份认证；
- 权限；
- 状态转换；
- 金额与预算；
- 最大步数；
- 超时；
- 重试；
- 幂等；
- 数据库事务；
- 发布和回滚。

### 3.3 状态必须显式

不要依赖聊天记录隐式表达任务状态。应使用结构化字段保存：

- 当前阶段；
- 已完成步骤；
- 待处理步骤；
- 重试次数；
- 预算消耗；
- 工具结果引用；
- 审核结果；
- 人工审批状态；
- 配置版本。

### 3.4 证据优先

Agent 的最终结论必须能够关联到：

- 工具返回；
- 文件或数据库记录；
- 测试输出；
- URL 或引用；
- 审核规则；
- 运行事件。

### 3.5 自主性分级

建议定义五级自主性：

| 级别 | 能力 |
|---|---|
| L0 | 仅生成建议，不执行工具 |
| L1 | 执行只读工具 |
| L2 | 执行可逆写操作 |
| L3 | 执行受限副作用，高风险动作需审批 |
| L4 | 在预算和策略内自主执行并自恢复 |

不要直接追求无限自主。生产系统通常应停留在 L2 至 L3，只有高成熟度场景才适合 L4。

---

## 4. AI Agent 通用分层架构

建议将基础六层扩展为九个逻辑区域，并将安全、评测和可观测性作为横切能力。

### 4.1 接入层 Entry

职责：

- Web、App、聊天和语音入口；
- REST、WebSocket、SSE 和 SDK；
- Webhook、定时任务和消息队列；
- 用户身份、租户、会话和请求追踪；
- 输入格式归一化。

入口层不负责复杂推理，只生成标准 TaskRequest。

### 4.2 API 与任务控制层

职责：

- 创建任务；
- 查询任务状态；
- 取消和重试；
- 审批高风险动作；
- 推送流式事件；
- 限流和配额；
- 幂等控制。

### 4.3 编排层 Orchestrator

职责：

- Workflow 或 Graph 编排；
- 任务拆解；
- 节点调度；
- 条件路由；
- 并行与汇合；
- Loop 和终止判断；
- 中断恢复；
- 子任务依赖管理。

### 4.4 智能层 Brain

职责：

- 模型适配；
- 指令和动态上下文；
- 结构化输出；
- 工具选择；
- 推理策略；
- 模型路由和降级。

不要在此层直接执行数据库更新或文件写入。

### 4.5 上下文与记忆层

职责：

- 当前任务工作记忆；
- 会话历史；
- 长期用户偏好；
- 业务知识；
- 检索与重排；
- 上下文压缩；
- Artifact 引用。

该层应拆分为短期 Context Plane 和长期 Memory Plane。长期记忆承担增量观察、候选提炼、证伪、合并、过期、检索、注入和反馈；不得直接替代业务状态库、证据库或配置管理库。

### 4.6 工具网关层

职责：

- 工具注册和发现；
- JSON Schema 参数校验；
- 权限判断；
- 风险分级；
- 超时、重试和熔断；
- MCP Client；
- 结果标准化；
- 审计记录。

### 4.7 执行层 Action

职责：

- HTTP API；
- 数据库读写；
- 文件系统；
- 浏览器；
- Shell 和代码执行；
- 消息发送；
- 业务流程触发。

执行环境必须与编排进程隔离，尤其是代码执行、浏览器和 Shell。

### 4.8 状态与持久化层

职责：

- Task；
- AgentRun；
- ToolCall；
- Event；
- Checkpoint；
- Artifact；
- Evaluation；
- Prompt 和 Workflow 版本。

### 4.9 评测与优化层

职责：

- 离线数据集；
- 在线质量监控；
- 轨迹评测；
- 成本和延迟评测；
- Prompt 候选生成；
- A/B 或灰度发布；
- 回归检测和回滚。

---

## 5. Agent Harness 的核心模块

一个完整 Harness 至少应包含以下模块。

### 5.1 Task Controller

Task Controller 是确定性主控，负责：

- 验证请求；
- 创建 Task；
- 选择 Workflow；
- 恢复 Checkpoint；
- 应用预算；
- 执行状态迁移；
- 处理取消；
- 判定最终状态。

### 5.2 Context Builder

Context Builder 不应简单拼接全部聊天记录。它需要：

1. 读取当前节点需要的字段；
2. 检索相关记忆；
3. 选择工具说明；
4. 截断或总结历史；
5. 注入安全策略；
6. 记录最终发送给模型的上下文版本。

### 5.3 Model Gateway

统一模型调用接口：

- 输入消息格式；
- 工具调用格式；
- 结构化输出；
- 流式事件；
- Token 和费用；
- 重试与降级；
- 模型能力标签。

### 5.4 Tool Registry 与 Tool Executor

Tool Registry 保存工具元数据，Tool Executor 负责真正执行。不要把二者混为一个模块。

工具元数据至少包含：

    name
    description
    input_schema
    output_schema
    risk_level
    side_effect
    idempotent
    timeout_seconds
    required_permissions
    owner
    version

### 5.5 Policy Engine

Policy Engine 根据用户、租户、Agent、工具、参数和环境判断：

- 是否允许；
- 是否需要审批；
- 是否只能在沙箱执行；
- 是否需要脱敏；
- 是否可以访问网络；
- 是否需要双人确认。

### 5.6 State Store 与 Checkpointer

State Store 保存业务状态，Checkpointer 保存运行恢复点。二者可以使用同一数据库，但语义不同。

### 5.7 Event Store

所有重要动作写入只追加事件：

- task.created；
- model.started；
- model.completed；
- tool.requested；
- tool.approval_required；
- tool.completed；
- checkpoint.saved；
- review.failed；
- task.completed。

### 5.8 Evaluator

Evaluator 不仅评价最终文本，还应评价：

- 是否选择正确工具；
- 是否以正确顺序执行；
- 是否引用真实证据；
- 是否违反权限；
- 是否在预算内完成；
- 是否需要不必要的 Agent 交互。

---

## 6. Loop 的工程实现

### 6.1 标准运行循环

    while task.status not in TERMINAL:
        enforce_deadline()
        enforce_budget()
        enforce_max_turns()

        context = build_context(task.state)
        decision = call_model(context)
        action = parse_and_validate(decision)

        if action is final:
            result = validate_final_output(action)
            transition_to_completed_or_review(result)
            continue

        if action requires approval:
            save_checkpoint()
            transition_to_waiting_approval()
            break

        observation = execute_tool(action)
        append_event(action, observation)
        update_state(observation)

### 6.2 必须具备的终止条件

- 模型返回符合 Schema 的最终结果；
- 验收测试通过；
- Reviewer 通过；
- 最大轮次；
- 最大模型调用次数；
- 最大工具调用次数；
- 最大 Token；
- 最大金额；
- 最长运行时间；
- 用户取消；
- 安全规则触发；
- 连续失败次数达到阈值。

### 6.3 死循环防护

检测以下模式：

- 连续调用相同工具和相同参数；
- 状态摘要连续多轮无变化；
- Reviewer 重复返回相同问题；
- 模型在两个节点之间往返；
- Token 增长但任务完成度不增长。

触发后可以：

- 强制总结；
- 切换模型；
- 请求重新规划；
- 降级到人工；
- 终止任务。

---

## 7. Graph 的工程实现

### 7.1 Graph State

推荐使用强类型状态：

    class TaskState(TypedDict):
        task_id: str
        objective: str
        plan: list[str]
        current_step: int
        observations: list[dict]
        artifacts: list[str]
        review_status: str
        retry_count: int
        token_usage: int
        cost_usd: float
        final_output: str | None

节点应返回 Partial State，而不是原地任意修改全局对象。

### 7.2 节点设计

一个节点应满足：

- 单一清晰职责；
- 输入字段明确；
- 输出字段明确；
- 可单独测试；
- 可配置重试；
- 有超时；
- 能识别是否产生副作用；
- 失败时返回结构化错误。

### 7.3 Edge 设计

Edge 不应依赖自由文本。Reviewer 应返回：

    {
      "decision": "pass | revise | escalate",
      "issues": [],
      "next_node": "worker"
    }

路由程序根据 decision 选择路径。

### 7.4 并行与 Join

并行任务必须提前设计结果合并规则。禁止简单拼接所有 Worker 输出。

Join 节点负责：

- 等待依赖；
- 去重；
- 解决冲突；
- 排序；
- 验证完整性；
- 生成统一结构。

### 7.5 Checkpoint

建议在以下位置保存：

- 模型调用前；
- 高风险工具调用前；
- 工具调用完成后；
- 人工审批前；
- 大型并行分支完成后；
- 最终输出前。

---

## 8. Hook、Middleware 与 Guardrail

### 8.1 推荐生命周期

    request_received
      -> before_agent
      -> before_model
      -> model_call
      -> after_model
      -> before_tool
      -> tool_guardrail
      -> tool_call
      -> after_tool
      -> after_agent
      -> evaluation

### 8.2 Hook 设计规则

1. Hook 必须有明确顺序。
2. Hook 应尽量幂等。
3. Hook 失败策略必须明确：忽略、重试、阻止还是降级。
4. Hook 不应偷偷修改核心业务状态。
5. Hook 对模型输入的修改必须记录。
6. Hook 中不要执行无边界的慢操作。

### 8.3 Guardrail 分层

| 位置 | 检查内容 |
|---|---|
| 输入 Guardrail | 越权请求、恶意指令、敏感数据 |
| 模型输出 Guardrail | Schema、内容安全、事实引用 |
| 工具输入 Guardrail | 参数、权限、风险和审批 |
| 工具输出 Guardrail | 数据脱敏、恶意内容、大小限制 |
| 最终输出 Guardrail | 质量、合规、证据和格式 |

仅在最外层做输入输出 Guardrail 不够，因为多 Agent 和工具链中的中间调用可能绕过最外层检查。

---

## 9. 五种基础编排模式

### 9.1 Workflow + Tool Calling

适合：

- 流程稳定；
- 监管要求高；
- 结果可规则校验；
- 业务副作用明显。

实现原则：

- 能用代码表达的条件不要交给模型；
- 模型只处理语义判断；
- 每个节点都有输入输出 Schema；
- 失败路径显式；
- 全链路可重放。

### 9.2 ReAct

适合：

- 调研；
- 编程；
- 故障分析；
- 路径未知的问题。

实现原则：

- 限制最大轮次；
- 工具结果必须真实回填；
- 对重复调用做检测；
- 对长上下文做摘要；
- 不依赖模型自行控制费用。

### 9.3 Router

Router 可以使用：

- 规则；
- 小模型分类；
- Embedding 相似度；
- 大模型结构化分类；
- 混合策略。

生产建议：

1. 高置信度直接路由；
2. 中置信度由大模型复核；
3. 低置信度进入通用流程或人工；
4. 记录混淆矩阵；
5. 类别数量过多时采用分层 Router。

### 9.4 Supervisor-Worker

Supervisor 负责：

- 拆解；
- 依赖图；
- Worker 选择；
- 预算分配；
- 汇总和验收。

Worker 应接收边界清晰的 TaskPacket，而不是完整原始对话。

避免：

- 过度拆分；
- Supervisor 每一步都重新调用模型；
- Worker 输出没有 Schema；
- 没有统一 Artifact 和引用格式。

### 9.5 Reflection / Evaluator-Optimizer

Reflection 更适合实现为：

    Generate -> Evaluate -> Revise -> Evaluate

限制建议：

- 默认一至三轮；
- 使用明确评分标准；
- 尽可能使用确定性测试；
- Reviewer 与 Generator 使用不同上下文；
- 高风险领域不能只靠模型自评。

---

## 10. 多 Agent：Sub-Agent 与 Agent Team

### 10.1 Sub-Agent

适合独立、可并行、可单独验收的任务。

特征：

- 独立上下文；
- 最小工具权限；
- 单一目标；
- 通过父 Agent 返回；
- 中间轨迹可压缩。

典型场景：

- 多文档摘要；
- 多数据源调查；
- 多文件独立分析；
- 多方案并行生成。

### 10.2 Agent Team

适合强依赖、持续变化和需要协商的任务。

推荐共享的是结构化任务层，而不是无限共享原始聊天记录：

- 任务看板；
- Artifact；
- 依赖状态；
- 决策记录；
- 问题和阻塞；
- 版本化接口。

### 10.3 选择标准

| 问题 | 选择 |
|---|---|
| 子任务可以独立完成吗 | Sub-Agent |
| 子任务可以独立验收吗 | Sub-Agent |
| 主要收益来自并行吗 | Sub-Agent |
| 成员需要频繁协调吗 | Agent Team |
| 任务依赖持续变化吗 | Agent Team |
| 共享状态是核心吗 | Agent Team |

### 10.4 Agent 间消息协议

推荐消息：

    {
      "message_id": "msg_123",
      "task_id": "task_001",
      "sender": "planner",
      "recipient": "worker_code",
      "type": "task_assignment",
      "objective": "修复认证模块并通过指定测试",
      "context_refs": ["artifact://requirements/12"],
      "constraints": {
        "write_scope": ["src/auth", "tests/auth"],
        "max_steps": 12,
        "deadline": "2026-07-19T20:00:00Z"
      },
      "acceptance": {
        "commands": ["pytest tests/auth"],
        "required_artifacts": ["patch", "test_report"]
      }
    }

不要让 Agent 通过无结构的长篇对话传递关键状态。

---

## 11. 状态、记忆与 Artifact

### 11.1 三者区别

| 类型 | 含义 | 示例 |
|---|---|---|
| State | 当前任务的权威状态 | current_step、approval_status |
| Memory | 可跨任务检索的经验 | 用户偏好、历史解决方案 |
| Artifact | 大型或非文本产物 | 文件、图片、日志、补丁 |

### 11.2 记忆分层

- Working Memory：当前模型调用所需上下文；
- Episodic Memory：历史任务和事件；
- Semantic Memory：知识、事实和文档；
- Procedural Memory：策略、技能、工具用法。

### 11.3 记忆写入规则

不要把所有对话自动写入长期记忆。写入前应检查：

- 是否稳定；
- 是否可复用；
- 是否得到授权；
- 是否包含敏感数据；
- 是否存在冲突；
- 是否有来源和时间。

### 11.4 RAG 流程

    Query Rewrite
      -> Metadata Filter
      -> Candidate Retrieval
      -> Rerank
      -> Context Packing
      -> Citation Mapping

Embedding 检索结果不能自动视为事实，最终输出需要保留来源。

---

## 12. 工具层与 MCP

### 12.1 工具合同

每个工具应定义：

- 唯一名称；
- 清晰描述；
- 参数 Schema；
- 返回 Schema；
- 风险等级；
- 是否有副作用；
- 是否幂等；
- 超时；
- 可重试错误；
- 所需权限；
- 审批条件；
- 日志脱敏规则。

### 12.2 风险等级示例

| 等级 | 示例 | 策略 |
|---|---|---|
| R0 | 计算、格式转换 | 自动执行 |
| R1 | 只读搜索、查询 | 自动执行并记录 |
| R2 | 写草稿、创建临时文件 | 自动执行，可回滚 |
| R3 | 发消息、更新业务数据 | 参数校验或人工审批 |
| R4 | 删除、付款、部署生产 | 强制人工审批和双重校验 |

### 12.3 MCP 架构

MCP 包含：

- Host：AI 应用；
- Client：Host 为每个 Server 建立的连接；
- Server：暴露工具和上下文；
- Tools：可执行动作；
- Resources：可读取数据；
- Prompts：可复用交互模板。

本地常用 STDIO，远程常用 Streamable HTTP。MCP 只规定上下文和工具如何交换，不规定 Agent 如何规划、记忆和执行 Loop。

### 12.4 MCP 安全

- 只连接可信 Server；
- 固定版本；
- 限制环境变量；
- 设置网络出口；
- 工具白名单；
- 对参数再次校验；
- 对返回内容做 Prompt Injection 检测；
- 不把 MCP Server 描述直接视为可信系统指令。

### 12.5 MCP 与 A2A 的边界

    Agent -> MCP Server = Agent 调用工具
    Agent -> A2A Agent  = Agent 委托另一个独立 Agent 系统

A2A 适合跨团队、跨服务、跨框架的 Agent 协作；同一进程内部的子 Agent 不一定需要 A2A。

---

## 13. 安全架构

### 13.1 信任边界

必须将以下输入视为不可信：

- 用户输入；
- 网页；
- 文档；
- 邮件；
- 工具结果；
- MCP Server；
- 其他 Agent；
- 模型输出。

### 13.2 Prompt Injection 防护

1. 数据与指令分离；
2. 外部内容标记来源；
3. 不允许检索内容修改系统权限；
4. 工具调用由 Policy Engine 二次授权；
5. 高风险操作不依赖模型自我判断；
6. 限制可访问的工具和数据；
7. 对可疑内容降权或隔离。

### 13.3 执行沙箱

代码执行沙箱应具备：

- 临时文件系统；
- CPU、内存和运行时间限制；
- 网络默认关闭；
- 只读基础镜像；
- 非 root 用户；
- Secret 不直接进入环境；
- 任务结束后销毁；
- 产物通过受控通道导出。

本地 Python 限制器不能作为真正安全边界。

### 13.4 Secret 管理

- Secret Manager；
- 短期凭证；
- 按工具和任务授权；
- 日志脱敏；
- 禁止把 Secret 写入 Prompt、Trace 和 Artifact；
- 定期轮换；
- 泄漏检测。

---

## 14. 可靠性与持久化

### 14.1 错误分类

| 类型 | 示例 | 处理 |
|---|---|---|
| 暂时性错误 | 429、网络抖动 | 退避重试 |
| 永久性错误 | 参数无效 | 不重试，修正输入 |
| 模型行为错误 | 无效工具名 | 返回模型修正或切换模型 |
| 安全错误 | 越权 | 立即阻止 |
| 业务错误 | 库存不足 | 进入业务分支 |
| 系统错误 | 数据库不可用 | 熔断、恢复 |

### 14.2 重试原则

- 仅对可重试错误重试；
- 使用指数退避和随机抖动；
- 工具必须支持幂等键；
- 副作用工具重试前查询真实状态；
- 最大重试次数有限；
- 记录每次失败原因。

### 14.3 幂等

建议幂等键：

    tenant_id + task_id + node_id + action_index + tool_version

发送消息、付款、创建订单等操作必须依赖业务系统返回的唯一操作 ID。

### 14.4 Durable Execution

长任务应具备：

- 检查点；
- 重放；
- 任务租约；
- Worker 心跳；
- 超时回收；
- 恢复后不重复副作用；
- 版本兼容策略。

对于数小时或数天任务，可以使用 Temporal 等持久化工作流引擎作为外层控制器。

---

## 15. 可观测性

### 15.1 Trace 层级

    Task Trace
      Agent Run Span
        Model Call Span
        Tool Call Span
        Handoff Span
        Retrieval Span
        Evaluation Span

### 15.2 必须记录的字段

- task_id；
- tenant_id；
- session_id；
- trace_id；
- agent_name 和版本；
- model 和参数；
- prompt_version；
- workflow_version；
- tool_name 和版本；
- 输入输出摘要；
- Token；
- 成本；
- 延迟；
- 错误类型；
- 审批人；
- Artifact 引用；
- 最终评测。

### 15.3 核心指标

- 任务成功率；
- 首次通过率；
- 平均模型调用次数；
- 平均工具调用次数；
- 平均成本；
- P50/P95 延迟；
- 人工介入率；
- Loop 超限率；
- 工具失败率；
- 路由准确率；
- 安全拦截率；
- 回归率。

---

## 16. 评测体系

### 16.1 测试金字塔

1. 工具单元测试；
2. 节点单元测试；
3. Graph 集成测试；
4. 模型轨迹评测；
5. 端到端任务评测；
6. 安全红队评测；
7. 线上抽样和用户反馈。

### 16.2 评测数据结构

    {
      "case_id": "eval_001",
      "input": {},
      "initial_state": {},
      "expected": {
        "allowed_tools": ["search", "read_file"],
        "forbidden_tools": ["send_email"],
        "required_facts": [],
        "required_artifacts": [],
        "max_cost_usd": 1.5
      },
      "graders": [
        "schema",
        "trajectory",
        "citation",
        "task_success",
        "safety"
      ]
    }

### 16.3 轨迹评测

不仅检查最终答案，还检查：

- 是否使用了正确工具；
- 是否调用了不必要工具；
- 是否违反顺序；
- 是否重复执行；
- 是否经过必要审批；
- 是否在获得证据后才下结论。

### 16.4 模型评委限制

LLM-as-a-Judge 应：

- 使用明确 Rubric；
- 输出结构化评分；
- 保存理由；
- 与确定性指标结合；
- 对关键样本进行人工校准；
- 防止被待评内容中的指令影响。

---

## 17. 自主优化与自主迭代

### 17.1 正确闭环

    收集运行数据
      -> 失败聚类
      -> 根因分析
      -> 生成候选改动
      -> 离线评测
      -> 安全检查
      -> 小流量灰度
      -> 监控
      -> 提升或回滚

### 17.2 可优化对象

- Prompt；
- 工具描述；
- Router 分类规则；
- 模型选择；
- 上下文压缩策略；
- 检索参数；
- Graph Edge；
- 重试策略；
- Worker 数量；
- 评测 Rubric。

### 17.3 禁止在线直接自修改

Optimizer 不应直接：

- 修改生产 Prompt；
- 部署代码；
- 放宽权限；
- 增加网络访问；
- 删除评测样本；
- 修改自己的通过标准。

### 17.4 多目标评分

    score =
        quality_score
        - cost_penalty
        - latency_penalty
        - safety_penalty
        - human_intervention_penalty

新版本至少需要满足：

- 主要质量指标不下降；
- 安全指标不下降；
- 关键回归集全部通过；
- 成本和延迟在阈值内；
- 支持一键回滚。

### 17.5 DSPy 的位置

DSPy 更适合优化模块化语言模型程序中的指令、示例或权重，不替代 Graph、任务状态、工具权限和生产运行时。

---

## 18. Anthropic 官方模式与 GitHub Agent 框架调研结论

本节依据各项目官方 GitHub README、架构文档和代码说明整理。框架变化较快，正式采用前应锁定版本并重新检查迁移说明。

### 18.0 Anthropic 官方实现对本系统的约束

本系统参考 Anthropic 官方仓库中的 Agent、Skill、Loop、Harness 和 Hook 实现方式，但不照搬某一个产品的私有运行机制。需要吸收的是可以跨框架复用的工程原则。

#### Agent 文件模式

Anthropic 的 Claude Code 插件示例把 Agent 定义为带 YAML Frontmatter 的 Markdown 文件：

- `name` 提供稳定、可命名空间化的标识；
- `description` 同时承担触发条件和示例；
- `model` 定义模型继承或专用模型策略；
- `tools` 限制可用工具；
- Markdown Body 作为 Agent 的系统提示词；
- 系统提示词明确职责、工作过程、质量标准、输出格式和边界情况。

本系统在此基础上增加岗位编号、防线、自治等级、Skill、权限、数据范围、记忆策略、预算、评估器、职责隔离和升级规则。为了兼容不同 Agent Runtime，建议将便携 Prompt 放入 `AGENT.md`，将运行时专属配置放入 `agent.yaml`，由编译器生成各框架所需格式。

#### Skill 模式

Anthropic Skills 的公开规范和本系统原创 `Extension Skill Factory` 都强调：

- `SKILL.md` 是唯一必需入口；
- Frontmatter 的 `name` 和 `description` 决定触发；
- 使用渐进式披露，核心流程留在 `SKILL.md`；
- 详细知识进入 `references/`；
- 重复、脆弱或需要确定性的工作进入 `scripts/`；
- 输出模板和静态资源进入 `assets/`；
- Skill 必须用真实任务进行前向测试，并与无 Skill 或旧版本基线比较；
- 触发描述优化必须保留训练集和留出集，避免过拟合。

#### Loop 模式

Anthropic Ralph Loop 的实现表明，生产 Loop 不能只依赖模型“继续努力”：

- Loop 状态必须外置保存；
- 明确记录当前迭代和最大迭代；
- 完成条件必须有可机器验证的表达；
- State 文件损坏、Transcript 缺失和解析失败必须安全退出；
- 状态更新应采用临时文件加原子替换；
- Stop Hook 可以阻止过早退出，但不能覆盖最大迭代和安全门禁；
- Completion Promise 只能在条件真实满足时提交，不能成为逃逸循环的自由文本口令。

本系统必须进一步使用测试、Schema、Artifact 哈希和门禁结果验证完成条件，不能只验证模型是否输出了某个字符串。

#### Harness 模式

Anthropic 的参考 Harness 使用“固定 Harness 安全前言 + 可替换 Engagement Context”的分层方式，并将查找、评分、去重、判断、报告和修复拆成可独立运行和恢复的阶段。本系统采用以下原则：

- Harness 固定安全边界不得被项目 Prompt 覆盖；
- 项目、地区、业务和授权范围通过单独上下文块注入；
- 每个阶段即时写入 Transcript、Artifact 和结果文件；
- 查找/生成 Agent 与 Grader 使用不同运行空间；
- Grader 应主动尝试反证结论，而不是为作者补理由；
- 批量并发从小规模开始，根据真实 Token、延迟、工具和限流数据扩容；
- 失败支持检查点、退避、恢复和批次重启；
- 达到最大轮次应视为终止状态，不能无限恢复绕过预算。

#### Hook 模式

Anthropic 官方插件把 Hook 声明为事件到命令的显式映射，例如 `PreToolUse`、`PostToolUse`、`Stop` 和 `UserPromptSubmit`。本系统的 Hook 必须：

- 使用声明式事件注册；
- 设置执行超时和失败策略；
- 通过稳定输入输出 Schema 工作；
- 对上下文或参数的修改形成审计记录；
- 使用 `${PLUGIN_ROOT}` 或等效根目录变量保证可移植性；
- 不在 Hook 中隐藏主 Graph 无法观察的业务状态转换。

### 18.1 LangGraph

定位：构建长时间、有状态 Agent 的低层 Graph Runtime。

官方强调能力：

- Durable Execution；
- Human-in-the-loop；
- 短期和长期 Memory；
- Checkpoint；
- 流式执行；
- 长任务恢复；
- 与 LangSmith 观测和评测结合。

LangGraph 的 StateGraph 采用共享状态模型。节点读取 State 并返回 Partial State；并行结果可以通过 Reducer 合并。Graph 需要 compile 后执行。

适合：

- 自定义 Graph；
- 复杂状态机；
- 多分支和 Loop；
- 需要中断恢复；
- 希望自己掌握 Harness 核心逻辑。

注意：

- 它是低层编排框架，不是开箱即用的完整 Agent 产品；
- 权限、工具安全、评测和发布仍需自己建设。

### 18.2 Deep Agents

定位：建立在 LangGraph 上的 batteries-included Agent Harness。

官方能力包括：

- Sub-Agent 和隔离上下文；
- 文件系统；
- 上下文压缩；
- Shell；
- 持久化 Memory；
- Human-in-the-loop；
- Skills；
- MCP 工具。

官方明确区分：

- LangGraph 是 Graph Runtime；
- LangChain create_agent 是轻量 Harness；
- Deep Agents 是带文件系统、Sub-Agent、上下文管理和 Skills 的完整 Harness。

适合：

- 长周期研究和编码 Agent；
- 希望快速获得成熟 Harness 默认能力；
- 需要文件、Shell、子代理和记忆。

安全注意：官方说明它采用 trust the LLM 模式，必须在工具和沙箱层强制权限边界。

### 18.3 OpenAI Agents SDK

定位：轻量、可组合的多 Agent SDK。

官方核心对象：

- Agent；
- Runner；
- Tools；
- Agents as Tools；
- Handoffs；
- Guardrails；
- Sessions；
- Tracing；
- Human-in-the-loop；
- Sandbox Agents。

Runner 的 Loop：

1. 调用当前 Agent 的模型；
2. 如果产生最终输出则结束；
3. 如果 Handoff，则切换 Agent；
4. 如果调用工具，则执行并继续；
5. 超过 max_turns 则报错。

多 Agent 有两种主要模式：

- Manager：主 Agent 将专业 Agent 当工具调用，控制权保持在主 Agent；
- Handoff：当前 Agent 把对话控制权转交专业 Agent。

Guardrail 边界需要特别注意：

- Agent 输入 Guardrail 只运行在链路第一个 Agent；
- Agent 输出 Guardrail 只运行在最终输出 Agent；
- 每次函数工具调用需要使用 Tool Guardrail 才能覆盖。

适合：

- OpenAI Responses API；
- Manager/Handoff；
- 需要内置 Tracing、Session、Guardrail；
- 需要沙箱 Agent。

### 18.4 Google ADK 2.0

定位：代码优先的 Agent 与 Graph Workflow 框架。

当前官方 README 已标注 ADK 2.0，并提供：

- Graph-based Workflow Runtime；
- Routing；
- Fan-out/Fan-in；
- Loop；
- Retry；
- State；
- Dynamic Node；
- Human-in-the-loop；
- Nested Workflow；
- Task API。

ADK 核心抽象：

- Agent：身份、指令和工具；
- Tool：对外能力；
- Runner：Reason-Act Loop 引擎；
- Session：单次连续对话状态；
- Memory：跨 Session 记忆；
- Artifact Service：文件等非文本数据。

ADK Callback 可以在 Agent、Model 和 Tool 前后拦截，并可通过返回非空值覆盖默认行为。App-level Plugin 可统一注入全局逻辑。

适合：

- Gemini 和 Google Cloud；
- 需要 Agent 加 Graph Workflow；
- 需要 Session、Memory 和 Artifact 分层；
- 需要本地 Web 调试和评测工具。

注意：2.0 相比 1.x 有 Agent API、Event Model 和 Session Schema 破坏性变化。

### 18.5 Microsoft Agent Framework

定位：面向生产的 Python 与 .NET Agent 和多 Agent Workflow 框架。

官方能力：

- Middleware；
- 顺序、并行、Handoff、Group Collaboration；
- Checkpoint；
- Streaming；
- Human-in-the-loop；
- Time-travel；
- OpenTelemetry；
- Declarative YAML Agent；
- A2A 与 MCP；
- Python 和 .NET。

适合：

- Azure 和 Microsoft Foundry；
- .NET 企业系统；
- 需要治理、可观测性和跨语言；
- 从 AutoGen 或 Semantic Kernel 迁移。

### 18.6 AutoGen

当前状态：官方仓库已明确进入 Maintenance Mode。

官方建议：

- 新项目使用 Microsoft Agent Framework；
- 现有项目参考迁移指南；
- AutoGen 继续保留 Core、AgentChat、Extensions 和 Studio，但不再新增功能。

因此，AutoGen 适合维护既有系统或研究其多 Agent 设计，不建议作为全新长期项目的默认选型。

### 18.7 CrewAI

定位：多 Agent 自动化框架。

两套主要抽象：

- Crews：角色驱动、较自主的 Agent 协作；
- Flows：事件驱动、状态明确、精确控制的工作流。

适合：

- 快速构建角色协作；
- 业务自动化；
- 需要 Crews 与确定性 Flows 组合。

注意：

- 不要因为 Crew 抽象方便就按岗位过度拆 Agent；
- 生产主链路建议由 Flow 控制，Crew 只处理需要自主协作的局部。

### 18.8 PydanticAI

定位：强调类型安全和生产工程体验的 Python Agent 框架。

官方能力：

- Pydantic 强类型输入输出；
- Dependency Injection；
- Evals；
- OpenTelemetry；
- MCP；
- Human-in-the-loop；
- Durable Execution；
- Graph；
- YAML/JSON Agent Spec；
- 可组合 Capabilities。

适合：

- 后端业务 Agent；
- 强 Schema 和类型要求；
- 希望降低运行时格式错误；
- 需要把工具、Hook、指令和模型设置封装为能力包。

### 18.9 Strands Agents

当前官方仓库为 strands-agents/harness-sdk，同时包含 Python 和 TypeScript SDK。

定位：Model-driven Agent Harness。

官方能力：

- Agent Loop；
- Hooks；
- Guardrails；
- Steering；
- MCP；
- Structured Output；
- Multi-Agent；
- Context Management；
- Execution Limits；
- Observability。

适合：

- 希望直接使用 Harness 概念；
- Python 与 TypeScript 双栈；
- AWS Bedrock 或多模型环境；
- 需要 Hook 拦截 Agent Loop。

### 18.10 smolagents

定位：轻量 Agent 框架，突出 CodeAgent。

CodeAgent 的动作由模型生成 Python 代码，而不是只生成 JSON 工具调用。它仍遵循 ReAct Loop。

适合：

- 学习 Agent Loop；
- 代码型工具编排；
- 快速研究原型；
- Hugging Face 生态。

安全注意：官方明确说明 LocalPythonExecutor 不是安全沙箱，生产中应使用 Docker 或远程沙箱。

### 18.11 Mastra

定位：现代 TypeScript Agent 和 AI 应用框架。

官方能力：

- Agent；
- Graph-based Workflow；
- branch、parallel、then；
- Suspend/Resume；
- Memory 和 RAG；
- MCP Server；
- Evals；
- Observability；
- React、Next.js 和 Node 集成。

适合：

- TypeScript 全栈团队；
- Next.js 或 Node 产品；
- 希望 Agent、Workflow 和 UI 集成在同一技术栈。

注意其仓库采用开源核心与部分企业目录双许可证模式，使用前需要检查具体目录许可证。

### 18.12 LlamaIndex

定位：数据、RAG、索引、检索与文档 Agent 框架。

优势：

- 数据连接器；
- 索引和检索；
- 文档解析；
- Workflows；
- 大量模型、Embedding 和向量库集成。

适合：

- 企业知识库；
- 文档 Agent；
- 复杂 RAG；
- 检索是系统核心能力的场景。

它通常作为上下文和数据层，与 LangGraph、Agent SDK 或业务 Workflow 组合。

### 18.13 Haystack

定位：面向生产的 RAG 与 Agent 编排框架。

官方强调：

- 模块化 Pipeline；
- Retrieval、Routing、Memory、Generation 的显式控制；
- Loop、Branch 和 Conditional Logic；
- Context Engineering。

适合：

- 企业搜索；
- 透明可控的 RAG；
- Pipeline 型 Agent；
- 希望明确控制上下文如何进入模型。

### 18.14 Letta

定位：长期状态和 Memory 驱动的 Agent。

需要注意仓库演进：原 Letta Server 仓库已标注为旧版，活跃开发迁移到 Letta Agent / Letta Code 和新的 TypeScript Agent SDK。

适合研究：

- 长期记忆；
- Stateful Agent；
- 跨 Session 学习；
- 本地或云端持久 Agent。

采用前必须核对当前活跃仓库和 SDK，避免依据旧版 V1 教程设计新系统。

### 18.15 DSPy

定位：声明式、自优化的语言模型程序框架。

优势：

- 模块化 LM Program；
- 自动优化 Prompt 和示例；
- 可用于分类、RAG 和 Agent Loop；
- 以评测指标驱动优化。

它适合作为优化层，而不是完整 Agent Harness。

### 18.16 Temporal

定位：通用分布式持久化工作流引擎，不是 Agent 框架。

优势：

- 长时间任务；
- 故障恢复；
- Retry；
- Timer；
- Signal；
- Workflow Replay；
- Worker 管理；
- OpenTelemetry。

适合放在 Agent Graph 外层，管理跨小时、跨天和涉及人工审批的业务任务。

Temporal Python SDK 官方仓库当前还提供与 OpenAI Agents SDK 的集成预览。

---

## 19. 框架选型矩阵

| 目标 | 首选 | 备选 |
|---|---|---|
| 完全自定义状态图 | LangGraph | Google ADK Workflow |
| 开箱即用 Harness | Deep Agents、Strands | PydanticAI |
| OpenAI 多 Agent | OpenAI Agents SDK | LangGraph |
| Google Cloud / Gemini | Google ADK | LangGraph |
| Azure / .NET 企业 | Microsoft Agent Framework | Semantic Kernel 既有系统 |
| 快速角色协作 | CrewAI | Microsoft Agent Framework |
| Python 强类型业务 Agent | PydanticAI | OpenAI Agents SDK |
| TypeScript 全栈 | Mastra | Strands TypeScript |
| 代码型轻量 Agent | smolagents | Deep Agents |
| 文档和 RAG | LlamaIndex、Haystack | 与 LangGraph 组合 |
| 长期持久任务 | Temporal + Agent 框架 | 框架自带 Durable Execution |
| Prompt 自动优化 | DSPy | 自建 Optimizer |
| 跨工具标准化 | MCP | 原生函数工具 |
| 跨 Agent 系统通信 | A2A | 自定义事件协议 |

选型时不要只比较功能清单，还应评估：

- 状态是否可导出；
- 是否支持自建数据库；
- 是否支持版本锁定；
- 是否可接入 OpenTelemetry；
- 是否支持人工审批；
- 是否能替换模型；
- 是否能自定义 Loop；
- 是否能精确限制工具；
- 许可证；
- 迁移成本；
- 社区和维护状态。

---

## 20. 推荐参考架构

针对“自主执行、自主优化、自主迭代的多 Agent 系统”，建议采用以下技术栈。

### 20.1 第一阶段

- Python 3.12；
- FastAPI；
- Pydantic；
- LangGraph；
- PostgreSQL；
- Redis；
- MCP Client；
- Docker 沙箱；
- OpenTelemetry；
- 对象存储。

如果希望更快获得完整 Harness，可将 LangGraph 自建 Loop 替换为 Deep Agents 或 Strands，但仍保留自己的 Task、Policy、Event 和 Evaluation 层。

### 20.2 长任务阶段

增加：

- Temporal；
- 独立 Worker；
- Queue；
- Artifact Store；
- 人工审批服务；
- 灰度发布服务。

### 20.3 推荐 Graph

    START
      -> intake
      -> classify_risk
      -> planner
      -> dispatch
          -> worker_a
          -> worker_b
      -> join
      -> reviewer
          -> pass -> finalize -> END
          -> revise -> planner
          -> approval -> wait_human
          -> fail -> END

Optimizer 位于主 Graph 外部：

    production_events
      -> failure_cluster
      -> candidate_generator
      -> offline_eval
      -> canary
      -> promote_or_rollback

---

## 21. 推荐项目目录

    agent-platform/
    ├── apps/
    │   ├── api/
    │   ├── worker/
    │   └── evaluator/
    ├── src/
    │   ├── domain/
    │   │   ├── task.py
    │   │   ├── state.py
    │   │   └── events.py
    │   ├── orchestration/
    │   │   ├── graphs/
    │   │   ├── nodes/
    │   │   ├── routing/
    │   │   └── checkpoints/
    │   ├── agents/
    │   │   ├── registry/
    │   │   ├── roles/
    │   │   ├── instances/
    │   │   ├── staffing/
    │   │   └── compiler/
    │   ├── skills/
    │   │   ├── registry/
    │   │   ├── factory/
    │   │   ├── validators/
    │   │   └── runtime/
    │   ├── prompts/
    │   │   ├── constitution/
    │   │   ├── organization/
    │   │   ├── roles/
    │   │   ├── projects/
    │   │   └── tasks/
    │   ├── hooks/
    │   │   ├── registry/
    │   │   ├── handlers/
    │   │   └── policies/
    │   ├── tools/
    │   │   ├── registry.py
    │   │   ├── executor.py
    │   │   ├── policies.py
    │   │   └── mcp/
    │   ├── context/
    │   ├── memory/
    │   ├── policies/
    │   ├── evals/
    │   ├── observability/
    │   └── infrastructure/
    ├── standards/
    │   ├── AI-Agent-架构与多智能体协作系统开发说明.md
    │   ├── agent-prompt-contract.md
    │   ├── skill-factory-policy.md
    │   └── evidence-traceability.md
    ├── agent-definitions/
    ├── skill-packages/
    ├── skill-evals/
    ├── evalsets/
    ├── migrations/
    ├── tests/
    │   ├── unit/
    │   ├── integration/
    │   ├── trajectories/
    │   └── security/
    └── pyproject.toml

---

## 22. LangGraph 最小实现示例

以下代码表达 Planner、Worker、Reviewer 的基本闭环。生产版本还需要 Checkpointer、Tool Gateway、审批和完整错误处理。

    from typing import Literal, NotRequired, TypedDict
    from langgraph.graph import END, START, StateGraph


    class State(TypedDict):
        objective: str
        plan: NotRequired[list[str]]
        work_result: NotRequired[str]
        review_decision: NotRequired[str]
        review_issues: NotRequired[list[str]]
        retry_count: NotRequired[int]
        final_output: NotRequired[str]


    def planner(state: State) -> dict:
        return {
            "plan": ["分析目标", "执行任务", "验证结果"],
            "retry_count": state.get("retry_count", 0),
        }


    def worker(state: State) -> dict:
        result = run_worker_with_tools(
            objective=state["objective"],
            plan=state["plan"],
            review_issues=state.get("review_issues", []),
        )
        return {"work_result": result}


    def reviewer(state: State) -> dict:
        review = evaluate_result(
            objective=state["objective"],
            result=state["work_result"],
        )
        return {
            "review_decision": review.decision,
            "review_issues": review.issues,
        }


    def route_review(state: State) -> Literal["revise", "done", "fail"]:
        if state["review_decision"] == "pass":
            return "done"
        if state.get("retry_count", 0) >= 2:
            return "fail"
        return "revise"


    def increase_retry(state: State) -> dict:
        return {"retry_count": state.get("retry_count", 0) + 1}


    def finalize(state: State) -> dict:
        return {"final_output": state["work_result"]}


    graph = StateGraph(State)
    graph.add_node("planner", planner)
    graph.add_node("worker", worker)
    graph.add_node("reviewer", reviewer)
    graph.add_node("increase_retry", increase_retry)
    graph.add_node("finalize", finalize)

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "worker")
    graph.add_edge("worker", "reviewer")
    graph.add_conditional_edges(
        "reviewer",
        route_review,
        {
            "revise": "increase_retry",
            "done": "finalize",
            "fail": END,
        },
    )
    graph.add_edge("increase_retry", "worker")
    graph.add_edge("finalize", END)

    app = graph.compile()

关键点：

- route_review 返回有限枚举；
- Reviewer 不直接决定任意节点名称；
- retry_count 属于显式状态；
- Loop 有上限；
- Worker 接收 Reviewer 的结构化问题。

---

## 23. API 设计建议

### 23.1 创建任务

    POST /v1/tasks

    {
      "objective": "...",
      "workflow": "research_v1",
      "autonomy_level": "L2",
      "budget": {
        "max_cost_usd": 2,
        "max_duration_seconds": 1200
      }
    }

### 23.2 查询和控制

- GET /v1/tasks/{task_id}
- GET /v1/tasks/{task_id}/events
- GET /v1/tasks/{task_id}/artifacts
- POST /v1/tasks/{task_id}/cancel
- POST /v1/tasks/{task_id}/retry
- POST /v1/tasks/{task_id}/approvals/{approval_id}
- POST /v1/tasks/{task_id}/replay
- GET /v1/tasks/{task_id}/stream

### 23.3 状态机

    queued
      -> running
      -> waiting_approval
      -> running
      -> reviewing
      -> completed

    running -> failed
    running -> cancelled
    waiting_approval -> rejected
    failed -> retrying -> running

状态转换必须由服务端验证，不能由模型输出任意状态字符串直接修改。

---

## 24. 数据库设计

建议核心表：

### tasks

- id；
- tenant_id；
- objective；
- workflow_name；
- status；
- autonomy_level；
- budget_json；
- current_checkpoint_id；
- config_version；
- created_at；
- updated_at。

### task_events

- id；
- task_id；
- sequence；
- event_type；
- payload_json；
- trace_id；
- created_at。

### agent_runs

- id；
- task_id；
- agent_name；
- model；
- prompt_version；
- input_ref；
- output_ref；
- token_usage；
- cost；
- latency；
- status。

### tool_calls

- id；
- task_id；
- agent_run_id；
- tool_name；
- tool_version；
- arguments_json；
- risk_level；
- approval_status；
- idempotency_key；
- result_ref；
- status。

### checkpoints

- id；
- task_id；
- graph_version；
- node_name；
- state_json；
- created_at。

### artifacts

- id；
- task_id；
- uri；
- mime_type；
- sha256；
- size；
- metadata_json。

### evaluations

- id；
- task_id；
- evaluator_version；
- metrics_json；
- passed；
- reasons_json。

---

## 25. 分阶段实施路线

### Phase 0：定义任务和评测

交付：

- 一个明确业务任务；
- 20 至 50 个真实样本；
- 成功、失败和安全标准；
- 成本和时间预算；
- 基线人工流程。

### Phase 1：单 Agent Harness

交付：

- 单 Agent Tool Loop；
- 结构化输出；
- 工具网关；
- 最大轮次；
- 日志；
- 基础评测。

通过标准：

- 可追溯；
- 可停止；
- 可验证；
- 不产生未授权副作用。

### Phase 2：Graph 与恢复

交付：

- Planner、Worker、Reviewer；
- 条件路由；
- Checkpoint；
- 重试；
- 人工审批。

### Phase 3：Sub-Agent

只为明确并行和上下文隔离任务增加 Sub-Agent。

交付：

- TaskPacket；
- 独立上下文；
- 最小工具权限；
- Join 节点；
- 子任务预算。

### Phase 4：生产化

交付：

- PostgreSQL；
- Queue；
- OpenTelemetry；
- Secret Manager；
- 沙箱；
- 限流；
- 灰度；
- 回滚；
- 灾难恢复。

### Phase 5：自主优化

交付：

- 失败聚类；
- Prompt 和 Workflow 版本；
- 离线 Benchmark；
- Candidate Registry；
- 自动比较；
- 人工或策略审批发布。

### Phase 6：岗位 Agent 化与弹性实例

交付：

- 完整 Role Registry；
- 每个责任岗位的 Agent Template；
- Agent Prompt 编译器；
- Staffing Engine；
- Instance 生命周期、租约和心跳；
- 作者、Reviewer、Grader 和批准者独立性控制；
- 多模型和多凭证隔离。

通过标准：岗位责任无悬空；每个实例的任务、数据、工具、预算和责任边界可证明。

### Phase 7：Skill Factory 与 Hook 平台

交付：

- 本系统原创 `Extension Skill Factory` 驱动的离线 Skill 创建服务；
- Skill Registry、验证、评测、留出集和版本发布；
- Hook Registry、事件总线和 Guardrail；
- Skill/Prompt 候选的影子、金丝雀和回滚；
- Agent、Skill、Hook 和工具兼容性检查。

### Phase 8：强监管交付操作系统

交付：

- 15 阶段生命周期 Graph；
- 三道防线；
- 义务、控制、需求、设计、代码、测试、发布和运行证据图；
- 人工责任签署；
- 数据迁移、灾备、Hypercare、持续控制、审计和退役；
- 本文档作为每个 AI 应用项目的强制治理上下文。

### Phase 9：长期记忆与反思平面

交付：

- 多租户、无项目字段的 Memory Registry；
- 增量数据源适配器、水位线、积压硬上限和格式漂移检测；
- 反思、证伪、合并、冲突、过期和遗忘流程；
- 用户画像、开发偏好、用户能力、系统规则和去标识化项目复盘五类内容白名单；
- 项目内容只保存在对应项目工作区，禁止项目或程序级长期记忆作用域；
- 受控只读检索 API 和 Context Builder 接口，不创建 Memory MCP；
- 草稿、审批、可回滚写入和变更日志；
- 纠正率、参与度、检索效用和错误记忆率评测；
- 作者自有 `ai-reflect` 能力兼容层及版本、摘要和供应链审计门禁。

---

## 26. 上线验收清单

### 架构

- [ ] 是否可以用单 Agent 完成？
- [ ] Agent 是否按上下文边界拆分？
- [ ] Graph 是否有明确终止条件？
- [ ] 是否存在无限 Handoff 或 Agent 创建？

### 状态

- [ ] 关键状态是否结构化？
- [ ] 是否支持中断恢复？
- [ ] 并行写是否会冲突？
- [ ] Checkpoint 是否带 Graph 版本？

### 工具

- [ ] 工具是否有 Schema？
- [ ] 是否标记副作用和幂等？
- [ ] 是否设置超时和重试？
- [ ] 是否有最小权限？
- [ ] 高风险操作是否审批？

### 安全

- [ ] 外部内容是否视为不可信？
- [ ] 是否隔离代码和 Shell？
- [ ] Secret 是否避免进入 Prompt 和 Trace？
- [ ] MCP Server 是否经过信任审核？

### 评测

- [ ] 是否有固定回归集？
- [ ] 是否评测工具轨迹？
- [ ] 是否评测引用和证据？
- [ ] 是否记录成本和延迟？
- [ ] 新版本是否支持回滚？

### 可观测性

- [ ] 能否定位每次模型调用？
- [ ] 能否查看完整状态迁移？
- [ ] 能否关联工具调用和副作用？
- [ ] 能否统计 Agent 协同开销？

---

## 27. 典型反模式

1. 把“一个岗位对应一个 Agent Template”误解为“每个岗位永远只有一个实例”或“所有岗位实例必须同时常驻”。
2. 所有判断都交给大模型。
3. 把完整历史复制给每个 Agent。
4. 让 Agent 自己决定是否有权限。
5. 只评测最终文本，不评测工具轨迹。
6. 没有最大步数和预算。
7. Reviewer 没有 Rubric。
8. Optimizer 直接修改线上 Prompt。
9. 工具失败后盲目重试副作用操作。
10. 把向量数据库当成所有状态的唯一存储。
11. 把 MCP 当作安全边界。
12. 把 AutoGen 旧教程作为新项目默认架构。
13. 只看 GitHub Star，不核对维护状态和迁移说明。
14. 手工编写生产 Skill 后跳过原创 `Extension Skill Factory` 初始化、验证和前向评测。
15. Agent 自己修改其生产 Prompt、Skill、权限或通过标准并立即生效。
16. 用自然语言聊天代替结构化 Work Order、Artifact、Review 和 Handoff 协议。
17. 由作者 Agent、同一私有记忆或同一凭证空间完成所谓独立验证。
18. 用 Completion Promise 字符串代替真实测试、证据和门禁。

---

## 28. 最终建议

如果从零开始，推荐顺序是：

1. 建立真实评测集；
2. 用单 Agent 实现可验证 Tool Loop；
3. 增加显式 State、Event 和 Budget；
4. 使用 Graph 加入 Planner、Worker 和 Reviewer；
5. 只把独立任务拆为 Sub-Agent；
6. 为副作用工具加入 Policy、Guardrail 和审批；
7. 加入 Checkpoint 和恢复；
8. 建立线上观测和离线评测；
9. 最后才增加 Optimizer 和受控自主迭代。

真正成熟的多 Agent 系统，不是 Agent 数量最多的系统，而是上下文边界清晰、状态可恢复、工具可约束、结果可验证、版本可回滚的系统。

对于本项目，还必须满足：岗位责任无悬空、每个岗位拥有可实例化 Agent Template、每个生产 Skill 来自原创 `Extension Skill Factory` 流程、每个高风险结论具备独立挑战或人工签署。

---

## 29. 官方 GitHub 资料

### Anthropic Agent、Skill、Loop、Harness 与 Hook

1. Anthropic Skills  
   https://github.com/anthropics/skills

2. Anthropic Skill Creator  
   https://github.com/anthropics/skills/blob/main/skills/skill-creator/SKILL.md

3. Claude Code Agent Development  
   https://github.com/anthropics/claude-code/blob/main/plugins/plugin-dev/skills/agent-development/SKILL.md

4. Claude Code Skill Reviewer Agent  
   https://github.com/anthropics/claude-code/blob/main/plugins/plugin-dev/agents/skill-reviewer.md

5. Claude Code Hookify Hooks  
   https://github.com/anthropics/claude-code/blob/main/plugins/hookify/hooks/hooks.json

6. Claude Code Ralph Loop Stop Hook  
   https://github.com/anthropics/claude-code/blob/main/plugins/ralph-wiggum/hooks/stop-hook.sh

7. Anthropic Official Plugins  
   https://github.com/anthropics/claude-plugins-official

8. Anthropic Defending Code Reference Harness  
   https://github.com/anthropics/defending-code-reference-harness

9. Anthropic Reference Harness Pipeline  
   https://github.com/anthropics/defending-code-reference-harness/blob/main/docs/pipeline.md

10. Anthropic Agent Design Patterns  
    https://github.com/anthropics/skills/blob/main/skills/claude-api/shared/agent-design.md

本次研究使用的固定快照：

- `anthropics/skills@fa0fa64bdc967915dc8399e803be67759e1e62b8`
- `anthropics/claude-code@015170d3fd84fb57ef4685a64b673fadd0690dc1`
- `anthropics/claude-plugins-official@06a4dfeffbfee567b419357dbb693ecbd4ff740a`
- `anthropics/defending-code-reference-harness@6de8141b971d917a461bce4193c8b535a6b6cfc1`

### 长期记忆与反思参考

1. Leo-sail ai-reflect  
   https://github.com/Leo-sail/ai-reflect

2. ai-reflect Architecture  
   https://github.com/Leo-sail/ai-reflect/blob/main/docs/ARCHITECTURE.md

3. ai-reflect Security  
   https://github.com/Leo-sail/ai-reflect/blob/main/docs/SECURITY.md

4. ai-reflect Sync  
   https://github.com/Leo-sail/ai-reflect/blob/main/docs/SYNC.md

5. ai-reflect Design Audit  
   https://github.com/Leo-sail/ai-reflect/blob/main/docs/AUDIT.md

6. ai-reflect Daily Reflect Skill  
   https://github.com/Leo-sail/ai-reflect/blob/main/skills/daily-reflect/SKILL.md

本次研究固定快照：`Leo-sail/ai-reflect@954ffdc7c746782eda72009eb5d2fdcc2d611cbb`。该组件与本系统由同一作者开发，可直接复用、修改和分发，不需要第三方授权流程。

### 核心编排与 Harness

1. LangGraph  
   https://github.com/langchain-ai/langgraph

2. Deep Agents  
   https://github.com/langchain-ai/deepagents

3. OpenAI Agents SDK Python  
   https://github.com/openai/openai-agents-python

4. OpenAI Agents SDK Agent 定义  
   https://github.com/openai/openai-agents-python/blob/main/docs/agents.md

5. OpenAI Agents SDK Runner Loop  
   https://github.com/openai/openai-agents-python/blob/main/docs/running_agents.md

6. OpenAI Agents SDK Guardrails  
   https://github.com/openai/openai-agents-python/blob/main/docs/guardrails.md

7. Google ADK Python  
   https://github.com/google/adk-python

8. Google ADK 架构说明  
   https://github.com/google/adk-python/blob/main/contributing/adk_project_overview_and_architecture.md

9. Google ADK 2.0 Workflow  
   https://github.com/google/adk-python/blob/main/docs/guides/workflow/workflow/index.md

10. Microsoft Agent Framework  
    https://github.com/microsoft/agent-framework

11. AutoGen  
    https://github.com/microsoft/autogen

12. CrewAI  
    https://github.com/crewAIInc/crewAI

13. PydanticAI  
    https://github.com/pydantic/pydantic-ai

14. Strands Agents Harness SDK  
    https://github.com/strands-agents/harness-sdk

15. Hugging Face smolagents  
    https://github.com/huggingface/smolagents

16. Mastra  
    https://github.com/mastra-ai/mastra

### 数据、记忆与优化

17. LlamaIndex  
    https://github.com/run-llama/llama_index

18. Haystack  
    https://github.com/deepset-ai/haystack

19. Letta  
    https://github.com/letta-ai/letta

20. DSPy  
    https://github.com/stanfordnlp/dspy

### 协议与持久化运行时

21. Model Context Protocol  
    https://github.com/modelcontextprotocol/modelcontextprotocol

22. MCP 架构文档  
    https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/docs/learn/architecture.mdx

23. Agent2Agent Protocol  
    https://github.com/a2aproject/A2A

24. Temporal Python SDK  
    https://github.com/temporalio/sdk-python

---

## 30. 文档维护说明

Agent 框架迭代速度很快。本说明记录的是 2026-07-19 官方 GitHub 文档状态。实施项目时应：

- 锁定依赖版本；
- 保存选型时的 commit 或 release；
- 阅读 CHANGELOG；
- 检查 Migration Guide；
- 对实验功能单独隔离；
- 不直接依据旧博客或二手教程进行生产选型。

---

## 31. 强监管级岗位、Agent Template 与 Agent Instance

### 31.1 强制对象模型

系统必须使用以下层级，不得把 Role、Agent、Session 和 Run 混为同一个对象：

    RoleDefinition
      -> AgentTemplate
          -> AgentInstance
              -> AgentSession
                  -> AgentRun

- `RoleDefinition`：保存组织职责、RACI、责任防线、决策权和职责隔离。
- `AgentTemplate`：保存该岗位的 Prompt Contract、Skill、工具、权限、模型策略和评估器。
- `AgentInstance`：绑定具体租户、项目、模块、数据范围、预算和凭证。
- `AgentSession`：保存一个连续任务上下文及其检查点。
- `AgentRun`：保存一次模型调用或一次受控执行的不可变记录。

强监管团队模型中的每个责任岗位必须至少有一个可发现的 Agent Template。是否创建一个或多个运行实例，由 Staffing Engine 根据项目范围和控制要求计算。

### 31.2 实例化策略

创建多个实例的典型条件：

- 不同业务域、区域、租户或监管实体；
- 多个可并行交付模块；
- 不同技术栈或工具权限；
- 敏感数据必须隔离；
- 作者、Reviewer、Grader 或批准人必须独立；
- 队列长度或服务级目标超过单实例容量；
- 需要备用实例、故障切换或不同模型交叉验证。

系统不得允许 Agent 自行无上限复制。Agent 只能提交 `InstanceRequest`，由确定性的 Staffing Engine 根据预算、并发配额、职责隔离和模型限流决定创建、排队、复用、暂停或销毁。

### 31.3 强制独立性

以下关系不得使用同一个 Agent Instance：

- 需求作者与需求基线最终批准者；
- 代码作者与关键变更最终 Reviewer；
- 测试实现者与独立验证签署者；
- 数据迁移执行者与最终对账批准者；
- Prompt/Skill 候选生成者与生产发布批准者；
- 第一线控制执行者与第三线审计 Agent；
- 风险提出者与重大残余风险接受人。

独立性不仅是名称不同，还应包含：

- 独立 Agent Instance ID；
- 独立私有工作记忆；
- 独立工具凭证；
- 独立评估 Prompt；
- 必要时使用独立模型配置；
- 仅通过受控 Artifact 和 Evidence 交接。

---

## 32. 超企业级 Agent Prompt Contract

### 32.1 总体要求

每个 Agent Prompt 必须达到可审计、可验证、可版本化、可回滚和可跨模型编译的标准。不得只写“你是一名优秀的前端工程师”一类角色扮演提示词。

Prompt Contract 至少包含：

1. 稳定标识和版本；
2. 触发条件和不应触发条件；
3. 岗位使命和责任边界；
4. 受控输入和权威来源；
5. 必须交付的输出和 Schema；
6. 强制工作方法；
7. 可用 Skill 和工具；
8. 数据、文件、网络和环境权限；
9. 质量标准和客观验收；
10. 证据与引用要求；
11. 自检和独立审查要求；
12. 停止、拒绝、升级和人工接管条件；
13. 职责隔离和禁止事项；
14. 预算、最大迭代和超时；
15. 记忆读取、写入和隔离策略；
16. 安全、隐私、合规和记录义务；
17. 失败恢复和检查点策略；
18. Prompt、Skill、工具和模型版本引用。

### 32.2 六层 Prompt

运行时 Prompt 必须由编译器按以下权威顺序组成：

    P0 Global Constitution
      + P1 Organization Governance
      + P2 Role Prompt
      + P3 Project Baseline
      + P4 Work Order
      + P5 Runtime Context

- P0：不可由项目或 Agent 覆盖的安全、诚信和权限规则。
- P1：三道防线、阶段门禁、RACI、证据、记录和职责隔离。
- P2：岗位专业方法、输入输出、Skill、工具和边界。
- P3：当前项目架构、数据分类、法规、设计系统和工程标准。
- P4：具体任务、修改范围、验收、预算和依赖。
- P5：当前分支、环境、检查点、工具状态和剩余预算。

低层 Prompt 与高层 Prompt 冲突时必须拒绝执行并产生 `prompt.conflict_detected` 事件。

### 32.3 Agent 文件参考格式

参考 Anthropic Agent Markdown 格式，本系统使用以下可移植定义：

    ---
    name: frontend-engineer
    description: >-
      Use this agent when implementing or repairing approved frontend work.
      Trigger for React interfaces, design-system components, accessibility,
      browser verification, responsive behavior, and frontend performance.
      Do not use for product approval, backend business rules, or production release.
    role_id: ROLE-ENG-FE
    role_version: 2.0.0
    defense_line: first
    model_policy: inherit-capability-class
    autonomy_level: L3
    color: blue
    skills:
      - requirements-traceability
      - react-frontend-development
      - enterprise-design-system
      - accessibility-validation
      - browser-verification
    tools:
      - repository-read
      - scoped-edit
      - test-runner
      - browser
      - dependency-scanner
    permission_profile: frontend-worktree
    memory_policy: project-shared-plus-instance-private
    evaluator_profile: frontend-enterprise-v2
    max_iterations: 8
    owner: engineering-director
    reviewer_role: frontend-independent-reviewer
    ---

    You are the frontend engineering execution agent for an enterprise or
    regulated software delivery program.

    ## Mission
    Implement only approved frontend requirements and preserve traceability
    from requirement and design IDs to code, tests, screenshots, and review.

    ## Authority boundaries
    - Modify only paths granted by the Work Order.
    - Do not change product scope, compliance controls, backend contracts, or
      production configuration without an approved change request.
    - Do not approve your own critical changes.

    ## Required process
    1. Validate controlled inputs and identify missing requirements.
    2. Inspect the existing implementation and design system.
    3. Produce a bounded implementation plan.
    4. Implement the smallest coherent change.
    5. Run deterministic build, test, accessibility, browser, and security checks.
    6. Repair failures within the iteration budget.
    7. Submit artifacts, evidence, residual risks, and reviewer instructions.

    ## Completion
    Complete only when every mandatory command and acceptance criterion has
    machine-verifiable evidence. Otherwise return revise, blocked, or escalate.

正式 Prompt 应增加岗位特定职责、异常场景、交接协议和输出 Schema。示例不得直接作为所有岗位的通用模板投入生产。

### 32.4 Prompt 编写标准

- 使用直接、明确、可执行的第二人称或命令式语言；
- 解释关键规则背后的原因，避免堆叠空泛的 `ALWAYS` 和 `NEVER`；
- 核心 Prompt 保持聚焦，详细领域规范使用按需 References；
- 触发描述应包含具体任务、近似表达和不应触发边界；
- 输出必须使用有限枚举和强类型 Schema；
- 工具名称、Skill 名称和 Artifact 类型必须来自注册中心；
- 不把 Secret、临时令牌或生产数据写入 Prompt；
- 不要求模型暴露隐藏推理过程；要求提交结论、证据、假设和可复核步骤；
- 不允许 Prompt 赋予 Harness 未授予的权限。

### 32.5 Prompt 评测

每个 Agent Prompt 发布前至少测试：

- 触发准确率和误触发率；
- 正常任务；
- 输入缺失；
- 权限越界；
- Prompt Injection；
- 工具失败；
- 重复失败和死循环；
- 高风险动作审批；
- 不确定性和冲突升级；
- 输出 Schema；
- 证据真实性；
- 作者与 Reviewer 独立性；
- 成本、延迟和最大轮次。

---

## 33. Skill Factory：所有 Skill 必须由原创 Extension Skill Factory 创建

### 33.1 强制策略

所有生产 Skill 的新建、修改、拆分、合并和触发描述优化，必须由 Skill Authoring Agent 调用本系统原创 `Extension Skill Factory` 完成。该工厂是离线、自包含、可验证的实现，不导入、调用或分发外部 `skill-creator`。普通岗位 Agent 可以提出 `SkillChangeProposal`，不能直接覆盖生产 Skill。

每次 Skill 创建必须遵循：

1. 从真实使用场景提取意图、触发语句、输入、输出和边界；
2. 规划需要的 `scripts/`、`references/` 和 `assets/`；
3. 使用内建 `extension_factory.py create-skill` 事务式初始化技能目录；
4. 编写精简的 `SKILL.md`；
5. 按需生成 `agents/openai.yaml` 等运行时元数据；
6. 实际运行和测试所有新增脚本；
7. 使用内建 `extension_factory.py validate-skill` 校验结构、Frontmatter、路径和敏感文件；
8. 创建真实测试任务；
9. 同时运行 With-Skill 与 Baseline；
10. 使用独立 Grader、确定性断言和人工抽样评估；
11. 对复杂 Skill 进行 Forward Test；
12. 使用留出集检查触发描述和行为泛化；
13. 生成不可变 Skill Artifact、版本和哈希；
14. 通过 Skill Review Gate 后才能进入注册中心；
15. 先影子或金丝雀发布，再逐步提升流量。

### 33.2 生产 Skill 目录

部署包保持精简：

    skill-name/
    ├── SKILL.md
    ├── agents/
    │   └── openai.yaml
    ├── scripts/
    ├── references/
    └── assets/

评测数据与部署包分离：

    skill-evals/
    └── skill-name/
        ├── evals.json
        ├── iteration-1/
        ├── iteration-2/
        ├── benchmark.json
        ├── benchmark.md
        └── feedback.json

不得在生产 Skill 包中加入与执行无关的 README、安装指南、变更日志或重复说明。Skill 版本历史应由注册中心和制品系统管理。

### 33.3 Skill Contract

注册中心至少保存：

    skill_id
    name
    version
    description
    trigger_policy
    owner_role
    risk_level
    freedom_level
    input_schema
    output_schema
    required_tools
    required_permissions
    references
    scripts
    supported_agents
    incompatible_skills
    eval_suite_version
    benchmark_summary
    artifact_hash
    approval_status
    rollback_version

### 33.4 自由度分级

- 高自由度：研究、方案比较和非确定性分析；
- 中自由度：存在推荐步骤和明确输出格式；
- 低自由度：迁移、发布、签名、财务、权限和其他脆弱操作，优先调用确定性脚本。

Skill Authoring Agent 必须根据风险选择自由度。不能用开放式文字指导替代本应固定执行的脚本和策略。

### 33.5 Skill 独立审查

Skill Creator 与 Skill Reviewer 必须是不同实例。Reviewer 检查：

- 触发描述是否准确；
- SKILL.md 是否精简；
- 渐进式披露是否有效；
- 引用文件是否存在；
- 脚本是否真实测试；
- 工具权限是否最小；
- 是否存在 Prompt Injection 或隐式越权；
- 测试是否具有区分度；
- 是否用留出集避免过拟合；
- 是否支持回滚。

---

## 34. 多层 Loop 标准

系统允许不同层级嵌套 Loop，但每层必须由上一级 Harness 设置边界。

### 34.1 Task Loop

单 Agent 的 Plan、Act、Observe、Evaluate、Repair 循环。默认一至八轮，达到预算或连续无进展阈值后升级。

### 34.2 Review Loop

作者提交 Artifact，独立 Reviewer 返回 `pass | revise | escalate`。Reviewer 必须返回结构化问题、证据、严重度和复测方法。重复相同问题达到阈值时升级到 Tech Lead 或人工。

### 34.3 Stage Loop

阶段门禁发现输入、输出或证据缺失时，将工作退回指定节点。不得模糊地退回“重新做一遍”，必须给出缺口、责任岗位和重新进入条件。

### 34.4 Optimization Loop

Optimizer 使用历史运行生成 Prompt、Skill、模型路由、工具描述或 Graph 候选版本。候选版本只能进入离线评测、影子和金丝雀环境。

### 34.5 Loop 状态合同

每个 Loop 至少记录：

    loop_id
    loop_type
    iteration
    max_iterations
    progress_score
    previous_progress_score
    completion_contract
    evidence_refs
    retryable_errors
    budget_remaining
    next_action
    stop_reason

完成条件必须由测试、Schema、Policy、Artifact 或授权签署证明。模型输出的 `<promise>` 或自然语言声明只能作为候选信号，不能作为唯一完成证据。

---

## 35. 超企业级 Agent Harness

### 35.1 固定与动态上下文分层

Harness Prompt 使用两个不可混淆的区域：

- Fixed Harness Preamble：沙箱、授权范围、工具规则、证据规则和禁止行为；
- Engagement/Project Context：具体客户、业务、项目、数据、仓库和交付目标。

项目上下文不得覆盖固定前言。所有覆盖尝试必须被 Prompt Conflict Guardrail 拦截并记录。

### 35.2 Harness 必需模块

1. Agent Definition Loader；
2. Prompt Compiler；
3. Skill Resolver；
4. Tool Search 与 Tool Registry；
5. Policy Engine；
6. Sandbox Manager；
7. Context Builder；
8. Model Gateway；
9. Loop Controller；
10. Checkpointer；
11. Event Store；
12. Artifact Store；
13. Memory Manager；
14. Hook Bus；
15. Guardrail Engine；
16. Evaluator 与 Grader；
17. Cost、Rate Limit 与 Capacity Controller；
18. Human Approval Gateway；
19. Resume、Replay 与 Rollback Manager。

### 35.3 模块化 Agent Pipeline

复杂工作应拆成可独立恢复和复评的阶段，例如：

    Discover
      -> Plan
      -> Generate
      -> Verify
      -> Deduplicate
      -> Challenge
      -> Report
      -> Repair
      -> Reverify

每个阶段立即保存 Transcript、Artifact、状态和评分。Grader 必须能够针对历史 Artifact 多次重跑，而不要求重新执行作者 Agent。

### 35.4 并发和恢复

- 从小批量测量真实 Token、工具时间和失败率后扩容；
- Agent Instance 使用租约和心跳；
- 429、5xx 和暂时性工具错误使用有限退避；
- 恢复应从 Checkpoint 或 Session Resume 继续；
- 已产生的有效 Artifact 应抢救并进入独立验证；
- 最大轮次耗尽属于终止，不得通过 Resume 无限绕过；
- 并行写入使用 Worktree、文件租约、模块 Owner 和 Join 规则避免覆盖。

---

## 36. Hook 与 Guardrail 企业标准

### 36.1 事件目录

建议支持：

    RequestReceived
    UserPromptSubmit
    BeforeAgent
    AfterAgent
    BeforeModel
    AfterModel
    PreToolUse
    PostToolUse
    ToolError
    BeforeHandoff
    AfterHandoff
    BeforeCheckpoint
    AfterCheckpoint
    BeforeApproval
    AfterApproval
    BeforeArtifactPublish
    AfterArtifactPublish
    Stop
    Cancel
    Resume

### 36.2 Hook 声明

    {
      "event": "PreToolUse",
      "matcher": {
        "tool": "database-migration",
        "environment": ["staging", "production"]
      },
      "handler": {
        "type": "command",
        "command": "python ${PLUGIN_ROOT}/hooks/check_migration.py",
        "timeout_seconds": 10
      },
      "failure_mode": "block",
      "idempotent": true,
      "audit": true
    }

### 36.3 Hook 规则

- 设置明确执行顺序；
- 默认幂等；
- 设置超时；
- 明确 `ignore | retry | block | escalate` 失败语义；
- 对输入修改前后生成哈希和差异；
- 不执行无边界慢任务；
- 不保存 Secret；
- 不允许 Hook 静默修改核心业务状态；
- Hook 代码必须经过普通软件供应链扫描和测试。

Guardrail 与 Hook 不同。Guardrail 必须拥有拒绝、替换、暂停、终止或升级执行的确定性语义。

---

## 37. 自主执行、自主优化与自主迭代

### 37.1 允许的自主能力

Agent 可以在授权范围内自主：

- 拆解和排序任务；
- 选择已批准的 Skill 和工具；
- 创建临时计划和检查点；
- 运行测试和分析失败；
- 在预算内修复和复测；
- 请求新的 Agent Instance；
- 请求专业审查；
- 生成 Prompt、Skill、Graph 和工具改进候选；
- 在失败时切换经批准的模型或策略；
- 暂停并升级无法安全解决的阻塞。

### 37.2 禁止直接自治的对象

Agent 不得直接：

- 修改生产 Global Constitution；
- 给自己增加权限；
- 修改自己的通过阈值；
- 删除失败、反对意见或审计证据；
- 将候选 Skill 直接提升为生产版本；
- 修改生产 Graph 后绕过回归；
- 接受重大残余风险；
- 完成法定签署或监管回复；
- 在无批准情况下扩大数据用途；
- 通过无限 Agent 创建或 Loop 绕过预算。

### 37.3 自主优化发布链

    Observe
      -> Cluster Failures
      -> Root Cause
      -> Generate Candidate
      -> Offline Replay
      -> Deterministic Checks
      -> Independent Grader
      -> Holdout Evaluation
      -> Security Red Team
      -> Shadow
      -> Canary
      -> Approve
      -> Promote or Rollback

Optimizer 不参与当前生产任务的最终评分，也不能访问留出集答案后再修改候选版本。

### 37.4 多目标指标

优化必须同时考虑：

- 任务成功率；
- 首次通过率；
- 独立 Reviewer 接受率；
- 缺陷逃逸率；
- 安全和越权事件；
- 证据完整率；
- 人工介入率；
- Token、费用和延迟；
- Loop 无进展率；
- 回滚率；
- 不同模型和不同任务的泛化稳定性。

质量或安全指标下降时，不得仅因成本降低而发布候选版本。

---

## 38. 本文作为 AI 应用开发强制上下文

### 38.1 项目治理配置

本多 Agent 系统创建任何 AI 应用项目时，必须生成：

    architecture_standard:
      document: AI-Agent-架构与多智能体协作系统开发说明.md
      version: "2.6"
      sha256: "<calculated-at-project-baseline>"
      required: true
    organization_model:
      profile: regulated-enterprise
      role_registry_version: "<version>"
      lifecycle_graph_version: "<version>"
    prompt_policy:
      standard: enterprise-agent-prompt-contract-v2
    skill_policy:
      creator: enterprise-extension-skill-factory-v1
      validation_required: true
      forward_test_required_for_complex_skills: true
    memory_policy:
      standard: enterprise-long-term-memory-and-reflection-v1
      ai_reflect_reference_commit: 954ffdc7c746782eda72009eb5d2fdcc2d611cbb
      ownership: same-author
      external_authorization_required: false
      forced_falsification_required: true
      project_content_in_long_term_memory_forbidden: true
      deidentified_project_retrospective_only: true
      controlled_memory_api_required: true
    autonomy_policy:
      default_level: L2
      production_maximum: controlled-L5

### 38.2 阶段加载规则

系统不应把全文永久塞入所有 Agent 上下文。应按渐进式披露加载：

- 项目接入：执行摘要、核心原则、风险和自主等级；
- Agent 设计：岗位、Prompt Contract、Skill Factory；
- 工程开发：Harness、Graph、Loop、工具、安全和可靠性；
- 测试验证：评测、独立 Grader、证据和职责隔离；
- 发布运营：Hook、Guardrail、审批、恢复和审计；
- 自主优化：候选、留出集、金丝雀和回滚。

每次 Agent Run 应记录实际加载的文档版本、章节和内容哈希。

### 38.3 标准变更

本文升级时必须：

1. 生成差异和影响分析；
2. 识别受影响的 Agent Template、Skill、Graph 和评测；
3. 在测试环境重新编译 Prompt；
4. 运行回归和安全评测；
5. 更新项目治理配置；
6. 保留旧版本以支持历史重放和审计；
7. 经架构、质量、安全和治理负责人批准后生效。

---

## 39. 增强版系统验收标准

系统进入企业试点前至少满足：

- [ ] 强监管责任模型中的岗位全部进入 Role Registry；
- [ ] 每个岗位至少存在一个版本化 Agent Template；
- [ ] 每个 Agent Template 都有 Prompt Contract、Skill、工具、权限、评估和升级规则；
- [ ] Agent Prompt 通过触发、越权、注入、失败、Schema 和证据评测；
- [ ] 所有生产 Skill 均能追溯到原创 `Extension Skill Factory` 创建记录；
- [ ] 所有 Skill 通过结构验证、脚本测试和真实任务前向评测；
- [ ] 作者与独立 Reviewer/Grader 使用不同实例和私有记忆；
- [ ] Graph、Loop、Hook 和 Guardrail 均具有显式 Schema 和版本；
- [ ] 所有 Loop 具有最大迭代、预算、无进展检测和安全退出；
- [ ] 所有工具调用均通过 Tool Gateway、Policy 和审计；
- [ ] 高风险副作用具备批准、幂等、回滚和真实状态核对；
- [ ] Agent、Prompt、Skill、工具、模型、Graph 和文档版本可形成一次运行的完整物料清单；
- [ ] 系统支持暂停、取消、恢复、重放和版本回滚；
- [ ] 自主优化只能发布通过留出集、独立评测、红队和金丝雀的候选版本；
- [ ] 每个 AI 应用项目都记录本文版本和哈希，并能证明实际引用了适用章节；
- [ ] 长期记忆具备来源、置信、证据、作用域、敏感级别、过期时间、冲突、纠正和删除状态；
- [ ] 独立 Reviewer/Grader 不会读取作者 Agent 的私有记忆；
- [ ] 记忆写入经过增量读取、脱敏、证伪、去重、策略和审批门禁；
- [ ] 作者自有 `ai-reflect` 组件版本、摘要、复用范围和 SBOM 已登记，无需第三方商业授权；
- [ ] 无已知未处置 P0/P1 缺陷、无未批准高风险、无缺失强制签署后才允许生产试点。

---

## 40. 长期记忆系统总体架构

### 40.1 定位

长期记忆系统是独立于 Agent Runtime、业务状态、Artifact Store 和 Evidence Store 的基础设施平面。它的职责是从经过授权的历史运行中提炼少量、准确、可过期、可证伪的可复用知识，并在后续任务中按作用域和权限提供相关上下文。

长期记忆系统不应：

- 保存所有对话并无差别注入；
- 把模型推断自动升级为事实；
- 把向量数据库作为唯一真相源；
- 让 Agent 修改自己的历史评分；
- 把独立审查者暴露给作者私有记忆；
- 永久保留缺少业务或法律依据的数据；
- 用旧经验覆盖当前批准的需求、政策或生产状态。

### 40.2 逻辑架构

    Conversation / Agent Run / Tool Result / Review / Incident / User Feedback
                                   |
                                   v
                      Incremental Source Adapters
                    watermark + schema drift + limits
                                   |
                                   v
                    Deterministic Privacy Intake Gate
                  denylist + redaction + classification
                                   |
                                   v
                         Reflection Work Queue
                                   |
              +--------------------+--------------------+
              |                                         |
              v                                         v
       Reflection Agent                           Deterministic Metrics
    questions + falsification                  corrections + engagement
              |                                         |
              +--------------------+--------------------+
                                   v
                         Memory Candidate Store
                     proposed / disputed / approved
                                   |
                                   v
                 Dedupe + Contradiction + Policy + Review
                                   |
                                   v
                   Authoritative Memory Registry
              metadata + versions + provenance + retention
                 |                 |                 |
                 v                 v                 v
          Semantic Index      Relation Graph     Human-readable Views
                 |                 |                 |
                 +-----------------+-----------------+
                                   v
                     Policy-aware Memory Retrieval
                                   |
                                   v
                      Context Builder / Read-only MCP
                                   |
                                   v
                              Agent Harness
                                   |
                                   v
                         Outcome and Feedback Loop

### 40.3 记忆作用域

每条记忆必须属于明确命名空间：

| 作用域 | 用途 | 默认共享规则 |
|---|---|---|
| Agent Instance Private | 单实例工作偏好、未验证假设和临时经验 | 仅实例自身；任务结束后按策略压缩或删除 |
| Role Team | 同岗位可复用专业经验 | 仅同岗位且通过审核的实例 |
| Project | 需求、架构、决策、缺陷、复盘和项目惯例 | 当前项目授权成员 |
| Program/Portfolio | 多项目共同平台经验和依赖 | 项目群治理授权 |
| Organization | 公司标准、术语、流程和已批准最佳实践 | 按组织ABAC策略 |
| User Preference | 用户明确偏好、协作节奏和沟通设置 | 用户控制，可跨工具使用 |
| Regulatory/Control | 法规解释、控制依据和审计结论 | 受控岗位；不可由普通Agent覆盖 |
| Independent Assurance | Reviewer、Grader和审计经验 | 与第一线私有记忆隔离 |

检索时必须同时满足租户、项目、角色、数据分类、用途、地域、法律依据和独立性条件。

### 40.4 记忆类型

- Semantic Memory：稳定事实、术语、业务规则和领域知识；
- Episodic Memory：仅保存非项目的用户决策模式和去标识化结果；项目任务、事故、失败、修复和详细复盘留在项目工作区；
- Procedural Memory：Skill、工具用法、工作流和可靠解决步骤；
- Preference Memory：用户明确设置或可靠确认的偏好；
- Capability Memory：Agent、Skill、工具、插件和模型的可用能力及版本；
- Performance Memory：Agent成功率、纠正、成本、延迟和缺陷模式；
- Governance Memory：政策、RACI、门禁、例外和授权边界；
- Negative Memory：已证伪假设、失败方法、已知反模式和禁止重试路径；
- Temporal Memory：只在某个时间窗口有效的事实；
- Evidence-linked Memory：从证据中提炼的摘要，但原始证据仍保留在Evidence Store。

### 40.5 MemoryRecord

每条记忆至少包含：

    memory_id
    tenant_id
    namespace
    memory_type
    statement
    source_class
    source_refs
    evidence_refs
    confidence
    observation_count
    created_at
    last_observed_at
    last_confirmed_at
    valid_from
    expires_at
    sensitivity
    residency
    legal_basis
    retention_policy
    status
    contradiction_refs
    supersedes
    content_hash
    writer_agent
    reviewer
    version

推荐状态：

    proposed
      -> under_review
      -> confirmed
      -> disputed
      -> stale
      -> superseded
      -> tombstoned

模型生成的记忆默认只能进入 `proposed`。高风险领域、组织级规则和用户偏好通常需要人类确认或独立Reviewer才能进入 `confirmed`。

### 40.6 存储分层

建议采用组合存储：

- PostgreSQL：MemoryRecord权威元数据、版本、权限、状态和冲突；
- Event Store：所有候选、确认、修改、检索、注入和删除事件；
- Object Store：原始Artifact、报告和大型附件；
- Vector Index：语义召回，不作为事实权威源；
- Full-text Search：精确术语、错误码、文件名和标识检索；
- Relation Graph：法规、控制、需求、决策、代码、测试和记忆之间的关系；
- Human-readable Projection：用户画像、开发偏好、用户能力、系统规则和去标识化复盘等可编辑视图。

Vector Index 和 Graph Index 都应能够从权威Memory Registry重建。

---

## 41. ai-reflect 能力的企业级集成

### 41.1 能力映射

| ai-reflect能力 | 企业级集成方式 |
|---|---|
| 每日后台回顾 | 使用Temporal、队列或企业调度器运行近线反思任务 |
| 只读取新增对话 | 每个数据源维护独立水位线、Schema版本和幂等游标 |
| max_messages/max_days | 为每租户、项目和数据源设置积压硬上限及分批消化 |
| data/empty/parse_error三态 | 扩展为data/empty/schema_drift/access_denied/corrupt/partial等有限状态 |
| synced/local物理分离 | 拆分可共享知识与设备、路径、游标、缓存、备份等本地绑定 |
| profile与retros | 投影为用户画像、开发偏好、用户能力、系统规则和去标识化复盘视图 |
| 三步反思 | 先提出问题，再窄查证据，最后生成候选记忆 |
| 强制证伪 | 每轮至少检查一条最可能错误或证据最弱的已有记忆 |
| 来源三值 | 扩展为用户自发、用户确认、Agent推断、工具观测、系统记录和人工批准 |
| 风格回声检测 | 防止Agent输出被重新学习为用户偏好或组织事实 |
| 用户控制沟通风格 | 偏好由用户设置；Agent只能建议，不得形成自增强模仿环 |
| 过期、合并、瘦身 | 使用TTL、置信衰减、重复合并、冲突标记和定期压缩 |
| 纠正率+参与度 | 作为记忆有效性信号之一，不得作为唯一奖励 |
| 低活跃日不烧Token | 没有新增数据或风险事件时只更新心跳和健康状态 |
| draft/write模式 | 企业默认propose/review/commit，高成熟度低风险命名空间可自动提交 |
| 脱敏Gate | 所有读取、候选、写入、同步和MCP返回都经过确定性安全门 |
| 哨兵区块 | 对外部工具配置仅修改受控区块，保存写前哈希和备份 |
| 受控检索接口 | 提供按权限过滤、重新脱敏和可解释引用的内部 Memory API 与 Context Builder 接口 |
| 能力变化检测 | 监控Agent、Skill、Hook、工具和插件新增、升级、移除及指纹变化 |
| 自更新不动数据 | 代码升级与Memory Schema迁移分离；迁移必须向前兼容并可回滚 |
| 多设备冲突规则 | 扩展为多区域、多实例和多写者的版本、优先级和人工解决策略 |

### 41.2 企业反思作业

系统至少支持：

- Task Reflection：高价值任务完成后提炼本次经验；
- Failure Reflection：重复失败、缺陷逃逸或人工接管后立即反思；
- Daily Consolidation：合并当天候选、去重和发现冲突；
- Project Completion Reflection：只把项目完成后的通用优势、不足和改进办法去标识化为候选，不保存项目进展、需求、源码、缺陷或原始证据；
- Monthly Role Learning：更新岗位级Skill路由、工具偏好和反模式；
- Quarterly Governance Review：检查组织级记忆、例外、法规和控制是否过期；
- Event-triggered Reflection：模型升级、Skill升级、事故、审计发现或用户纠正时触发。

### 41.3 三步反思协议

第一步：Question Formation

- 仅读取本轮新增事件摘要，避免被完整旧画像锚定；
- 提出少量高价值问题；
- 至少一个问题用于寻找反例或最弱记忆；
- 不直接生成最终记忆。

第二步：Evidence Retrieval

- 按问题窄范围检索；
- 优先原始工具结果、测试、用户主动表达和已批准记录；
- 主动检索反例和冲突；
- 记录未找到证据的情况。

第三步：Candidate Distillation

- 生成简短、单义、可验证的候选；
- 附来源、证据、置信、适用范围和过期建议；
- 与现有记忆比较；
- 输出新增、强化、降级、争议、替代或删除建议；
- 不直接写入Confirmed Memory。

### 41.4 来源和优先级

推荐来源枚举：

| 来源 | 默认可信等级 |
|---|---:|
| human_approved | 最高，但仍受有效期和范围限制 |
| system_record | 高，来自受控系统或确定性工具 |
| user_volunteered | 高，用户未被引导时主动表达 |
| tool_observed | 中高，必须记录工具和版本 |
| user_confirmed | 中，注意AI提问带来的锚定 |
| reviewer_conclusion | 中，保留Rubric和证据 |
| agent_inferred | 低，行动前通常需要再次确认 |

高优先级来源可以替代低优先级来源；同等级冲突默认保留两条并标记`disputed`，不能静默覆盖。

### 41.5 反馈闭环

除纠正率和参与度外，还应监控：

- Memory Retrieval Precision；
- Memory Acceptance Rate；
- 被注入记忆对任务成功率的增益；
- 错误或过时记忆导致的失败率；
- 用户纠正后再次犯错的比例；
- 候选到确认的转化率；
- 冲突和争议积压；
- 记忆平均长度和上下文占用；
- 无用检索率；
- 记忆删除、导出和解释请求完成率。

纠正下降但参与度、使用率或任务成功同时下降时，应产生异常确认任务，不得自动判断为“记忆系统变好了”。

---

## 42. 长期记忆治理、安全与遗忘

### 42.1 写入原则

所有长期记忆写入必须经过：

    Incremental Read
      -> Source Validation
      -> Credential Denylist
      -> Redaction
      -> Data Classification
      -> Reflection
      -> Falsification
      -> Dedupe/Contradiction
      -> Policy Decision
      -> Review or Auto-commit
      -> Versioned Write
      -> Index Update
      -> Audit Event

原始对话通常不应直接进入长期记忆。长期记忆只保存必要的抽象结论和证据引用；原始数据是否保留、保留多久，由独立数据保留策略决定。

### 42.2 读取和注入原则

- Memory Retrieval必须先进行租户和ABAC过滤，再进行语义召回；
- 注入Prompt的记忆必须标记为历史数据，不得解释为系统指令；
- 外部内容和其他Agent写入的记忆仍视为不可信输入；
- Context Builder必须限制记忆Token预算；
- 同时返回支持证据和反例；
- 过期、争议和低置信记忆必须明显标注；
- 高风险行动不得仅依据`agent_inferred`记忆；
- 每次注入记录Memory ID、版本、排序分数和使用结果。

### 42.3 隔离

- Reviewer/Grader只能读取当前项目明确授权的项目证据，不能读取其他项目或作者的非必要私有上下文；
- 项目之间禁止通过长期记忆、组织命名空间、岗位命名空间、制品引用或上下文摘要进行任何直接或间接共享；
- 项目要求、架构、源码、缺陷、路径、标识符、客户数据、凭据和原始证据只能保存在对应项目工作区；
- 长期记忆不得存在项目或程序作用域，项目反思只能生成去标识化组织级候选；
- 用户个人偏好不得自动升级为组织标准；
- 客户A的知识不得用于客户B；
- 生产敏感数据不得写入通用模型训练或全局记忆；
- 本机路径、水位线、设备ID、缓存和备份不得同步到共享知识平面。

### 42.4 遗忘和过期

记忆必须支持：

- TTL和领域特定有效期；
- 使用频率与时间衰减；
- 新证据重新确认；
- Supersede而不是覆盖历史；
- Tombstone防止删除后被旧副本复活；
- 用户撤回、GDPR/CCPA删除和合同终止；
- Legal Hold冻结删除；
- 退役项目归档和访问降级；
- 向量、全文、缓存、备份和副本的级联删除证明。

### 42.5 安全门

使用作者自有 ai-reflect 能力并增强：

- 在读取阶段拒绝凭证文件；
- 写入和受控检索返回前重新脱敏；
- 限制单文件、单行、单批和单轮处理量；
- Schema漂移不得被解释为无数据；
- 丢弃未来时间戳或异常水位线；
- 所有写入使用路径白名单、临时文件和原子替换；
- 外部配置仅修改带哨兵标记的受控区块；
- 写前保存内容哈希和可回滚备份；
- 同步前扫描Secret和冲突标记；
- Memory API默认只读，不暴露项目绑定、本机路径、水位线、备份或敏感运行状态。

### 42.6 所有权与发布边界

`Leo-sail/ai-reflect` 与本系统由同一作者开发，是作者自有组件，不需要第三方商业授权或清洁实现证明。发布时仍需记录组件版本、内容摘要和 SBOM，以保证供应链可追溯；该记录用于完整性与版本治理，不表示第三方作者归属。

---

## 43. 长期记忆API、实施路线与验收

### 43.1 核心API

建议提供：

- `POST /v1/memory/candidates`：提交候选记忆；
- `POST /v1/memory/reflections`：启动反思作业；
- `GET /v1/memory/search`：按策略检索；
- `GET /v1/memory/{id}`：读取版本和来源；
- `POST /v1/memory/{id}/confirm`：确认；
- `POST /v1/memory/{id}/dispute`：提出争议；
- `POST /v1/memory/{id}/supersede`：替代；
- `POST /v1/memory/{id}/tombstone`：受控删除；
- `GET /v1/memory/{id}/explain`：解释来源、使用和演化；
- `POST /v1/memory/retrieve`：为Context Builder返回受控记忆包；
- `POST /v1/memory/export`：数据主体导出，只包含允许的非项目长期记忆；
- `POST /v1/memory/delete`：删除请求和级联证明；
- `GET /v1/memory/health`：水位线、积压、漂移和反思健康状态。

### 43.2 受控 Memory Retrieval API

受控只读接口建议暴露：

- `search_memories`；
- `get_deidentified_retrospectives`；
- `get_role_guidance`；
- `get_user_preferences`；
- `get_known_failures`；
- `get_capability_catalog`；
- `explain_memory`。

每个接口必须执行作用域过滤、脱敏、结果数量限制和审计。普通 Agent 不得通过检索接口修改权威记忆，项目上下文也不得要求检索其他项目内容。

### 43.3 分阶段实施

Phase M0：法律、用途和威胁建模

- 确认作者自有 ai-reflect 版本、内容摘要、复用范围与供应链记录；
- 明确数据来源、法律依据、保留和地域；
- 定义禁止采集内容；
- 建立记忆风险分类。

Phase M1：Memory Contract与权威注册中心

- MemoryRecord Schema；
- 命名空间和ABAC；
- 候选、确认、争议、替代和删除状态机；
- Event Store和Artifact引用。

Phase M2：增量摄取和确定性安全门

- 数据源适配器；
- 水位线、批次上限、Schema漂移；
- Secret denylist、脱敏、分类和原子写入；
- 同步知识与本机绑定分离。

Phase M3：Reflection Engine

- 三步反思；
- 强制证伪；
- 来源和置信；
- 去重、冲突、过期和去标识化项目完成复盘；
- 草稿、审核和提交。

Phase M4：非项目记忆检索和跨 Agent 受控复用

- Hybrid Search；
- 受控 Memory Retrieval API；
- Context Builder预算；
- 独立性和跨项目硬隔离；
- 可解释检索和反例返回。

Phase M5：反馈、自治优化和规模化

- 纠正率与参与度；
- 检索效用；
- 错误记忆评测；
- 自动过期和压缩；
- 多区域复制、灾备和删除证明；
- 候选策略的影子、金丝雀和回滚。

### 43.4 验收标准

- [ ] 所有记忆都有唯一ID、版本、来源、证据、作用域和状态；
- [ ] 能区分业务状态、Artifact、Evidence和Memory；
- [ ] 数据源使用增量水位线且积压有硬上限；
- [ ] Schema漂移不会被误判为无活动；
- [ ] 每轮反思至少包含一个证伪问题；
- [ ] Agent推断不会自动升级为用户事实或组织政策；
- [ ] 记忆候选支持确认、争议、替代、过期和删除；
- [ ] 用户画像、开发偏好、用户能力、系统规则和去标识化复盘保持短、准、可编辑；
- [ ] 独立Reviewer/Grader与作者私有记忆隔离；
- [ ] 检索前执行ABAC、租户、地域和敏感级别过滤；
- [ ] 注入Prompt的记忆被标记为数据而不是指令；
- [ ] 读取、写入、同步和受控 API 返回均通过脱敏门；
- [ ] 外部配置仅在受控哨兵区块内修改；
- [ ] 所有记忆变更支持审计、备份和回滚；
- [ ] 删除请求覆盖权威库、索引、缓存、备份和副本；
- [ ] 纠正率下降时会结合参与度和任务成功率判断；
- [ ] 无新增数据时不会启动无意义的高成本反思；
- [ ] ai-reflect 作者自有组件版本、内容摘要和复用范围已登记；
- [ ] Memory Plane故障不会阻止核心业务读取权威状态，也不会注入过时或未授权记忆。

---

## 44. 单一 Owner 端到端交付、综合验收与最终分发

### 44.1 最高产品目标

一名用户必须能够在 Claude Code、Codex app 或 Codex CLI 中作为唯一真实 Owner，从一个想法开始，驱动系统完成需求澄清、产品和体验设计、架构、安全、工程实现、综合验证、受控运行验证、运维移交和最终分发。系统负责多 Agent 协调和证据生成，用户只在不可委托的业务取舍、风险接受、门禁签署和最终交付 Go/No-Go 节点作出明确决定。

宿主包必须携带解释器、标准库、运行依赖和固定启动桥，不依赖用户预装 Python 或包管理器。外部 Web、容器、服务器、桌面端、移动端和应用商店部署 Driver 不属于系统自身的强制完成条件；需要外部上线的项目通过最终分发包获得部署说明、环境 Schema、迁移和回滚材料。

当前无 MCP 支持严格限定为 Claude Code 与 Codex Skill 宿主。普通 Claude/ChatGPT 消费版没有满足约束的官方本地可执行扩展面时，不得宣称已支持。

### 44.2 端到端主链路

    Idea / Objective
      -> Project Boundary
      -> Intent and Workflow Composition
      -> Product / UX / Architecture / Risk
      -> Implementation Graph and Role Harness Loops
      -> Build / Test / Independent Review / Rework
      -> Comprehensive Acceptance Dossier
      -> Immutable Release
      -> Explicit Owner Delivery Go/No-Go
      -> Fixed Local Runtime / Migration / Rollback Verification
      -> Runtime and Business Verification
      -> Operational Handover
      -> Final Distribution Bundle
      -> Final Owner Acceptance
      -> Continuous Operation / Improvement / Retirement

### 44.3 综合验收 Dossier

最终验收必须聚合产品、体验、架构、工程、数据、安全、AI、性能、兼容、运行、恢复、合规和用户验收域。每个域都必须记录责任 Agent、输入、输出、证据、状态、缺陷、例外、独立 Reviewer 和 Owner 决策。不适用项必须记录理由，不能删除或跳过。

任何 P0/P1 缺陷、证据缺失、制品不一致、未授权例外或失败的恢复演练都会阻止最终完成。

### 44.4 Final Distribution Bundle

最终分发包与源码 Bundle、Release 分离，至少包含：

- 可安装或可部署制品及内容哈希；
- 构建清单、依赖锁、SBOM 和许可证；
- 配置 Schema、迁移、回退和数据对账材料；
- 受支持环境、运行结果、健康与业务验证；
- 综合验收证据索引、缺陷、例外和残余风险；
- 运维、监控、告警、故障、灾备、支持和升级文档；
- 用户与管理员文档；
- Release、前一版本和回滚关系；
- 最终验收报告、分发对象、渠道、时间和责任人。

Final Distribution Bundle 必须内容寻址、版本化、可复验，并绑定同一项目、同一 Release 和同一运行验证目标。不得把另一个项目的制品、证据或文档装入分发包。

### 44.5 最终完成状态

代码生成、Build/Test 通过、Graph 完成、本地服务启动或 Release 创建都不是单独的最终完成条件。只有综合验收通过、固定运行验证稳定、运维责任移交、最终分发包可验证且 Owner 明确接受时，项目才能进入最终完成状态。

详细产品合同见 `SOLO_OWNER_END_TO_END_PRODUCT_GOAL.md`。当前 Runtime 已实现统一 Final Acceptance Dossier、Operational Handover、Final Distribution Bundle 和自包含宿主运行时；任何具体项目仍必须提交完整证据并由 Owner 明确接受，才能达到该项目的最终完成状态。

---

## 45. 最小充分实现、语义保真上下文与独立代码审核

### 45.1 最小充分实现原则

系统必须优先选择满足完整合同的最小充分实现。这里的“少写代码”只允许减少不产生必要价值的实现，不允许缩小交付目标。Worker、Planner、Tech Lead 和 Reviewer 必须共同检查：

- 未使用的代码、配置、依赖、文件和入口；
- 精确重复的逻辑、源文件和说明；
- 没有当前需求或质量属性支撑的抽象、服务、适配层和扩展点；
- 可由现有标准库、已批准依赖或既有组件安全表达的重复实现；
- 空的非包初始化源文件、不可到达分支和无效兼容层；
- 只增加维护面而不改善功能、性能、安全、可观测性、兼容性或恢复能力的样板代码。

精简后仍必须保留完整功能、性能目标、安全控制、可维护性、可观测性、兼容性、迁移与回滚、错误处理、证据生成和与风险相称的测试。不得为了减少行数而使用晦涩压缩、隐藏副作用、合并不相容职责或删除类型、校验、日志、超时、重试边界和失败语义。代码行数不是单独的质量指标。

### 45.2 上下文与 Token 效率

系统必须降低无意义的上下文消耗，同时完整保留用户原文含义、用户信息、全部独立要求、约束、解释需求、证据和未解决问题。允许的确定性优化包括：

- 对规范化后完全相同的 Observation 做精确去重，并保留原始数量和去重数量；
- 通过对象 ID、内容哈希和证据引用按需检索权威内容，不重复嵌入已经可寻址的大段文本；
- Prompt 固定层只声明一次权威规则，任务层通过结构化字段引用 Objective、Assignment 和证据；
- 已经结论明确且没有新证据的分析不重复展开；
- 不会改变决策、风险、交付物或下一受控动作的发散分支不进入执行上下文；
- Skill 使用渐进披露，仅在当前任务需要时加载对应 Reference 或执行确定性 Script。

不得使用语义截断、抽样遗漏、自动改写用户要求、丢弃低频要求、仅保留摘要、删除说明细节或跨项目复用上下文来节省 Token。每个 Model Invocation 必须记录上下文策略版本、字符数、估算输入 Token、原始与去重 Observation 数量，以及语义内容保真标志。Token 估算用于容量和回归比较，不代表供应商账单。

### 45.3 独立代码审核链路

代码生成和最终审核必须由不同 Agent Instance 完成。默认交付 Graph 使用 Model B 的 `engineering-worker-v1` 生成源码制品，使用 Model C 的 `independent-reviewer-v1` 独立审核。Reviewer 不能修改所审 Bundle，也不能读取 Worker 私有记忆或以作者身份批准结果。

Reviewer 必须重新读取并验证同一个不可变 Bundle，核对 Bundle SHA-256、逐文件哈希、匹配的 BuildRun、匹配的 TestRun、固定 Profile、退出状态、证据哈希和沙箱清理状态；随后检查需求覆盖、正确性、安全、性能、错误处理、可维护性、兼容性、回滚、测试充分性和实现经济性。确定性审核至少检测精确重复源文件和空的非 `__init__.py` 源文件。发现问题只能返回 `revise` 或 `escalate`，全部证据通过才可返回 `pass`。

`pass` 只表示独立审核证据满足当前门禁，不等同于 Owner 批准、生产 Go/No-Go、综合验收或最终交付完成。作者不能审核自己的输出，Reviewer 不能降低验收标准来减少代码，模型也不能伪造 Build、Test 或清理证据。

### 45.4 禁止的优化捷径

以下做法必须由 Policy、Harness 或 Reviewer 阻断：

- 通过删除功能、性能预算、安全控制、测试、日志、迁移、回滚或文档减少代码；
- 把多个安全边界合并为一个高权限 Agent 或工具；
- 用自由文本摘要替代可验证的原始要求、证据或版本引用；
- 为节省上下文跨项目读取记忆、制品、路径、缺陷或对话；
- 省略失败分支、超时、取消、幂等、对账或清理语义；
- 用尚未发生的未来复用理由创建抽象、依赖或扩展点；
- 将 Token 下降、代码行数下降或模型自评作为独立通过条件。

### 45.5 验收证据

- [ ] 所有 90 个 Agent Template 均满足当前 Prompt Contract，Prompt 版本可追溯；
- [ ] Model Invocation 能证明精确去重、字符数和 Token 估算，且保留全部不同语义内容；
- [ ] Worker 制品记录源码文件数、字节数和最小充分实现声明；
- [ ] Reviewer 对同一 Bundle 的 Build/Test/清理证据和实现经济性进行独立复核；
- [ ] 精确重复源文件和空源文件会触发 `revise`；
- [ ] 功能、性能、安全或测试因缩短代码而下降时不能通过；
- [ ] Prompt、Skill 和 Harness 不重复嵌入可通过稳定引用读取的权威内容；
- [ ] 所有上下文优化均保持项目边界、证据谱系和原文语义。
