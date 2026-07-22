# Enterprise Agent Team

[中文](#中文说明) | [English](#english)

## 中文说明

我是 Leo-sail，这是我为单一真实 Owner 设计和维护的强监管级多 Agent 软件交付系统。我的目标不是让多个模型自由聊天，而是把产品、设计、架构、开发、测试、安全、审核、发布、运维和最终分发放进可审计、可停止、可恢复、可复验的控制平面，让一个人在 Claude Code 或 OpenAI Codex 中把想法推进为成熟应用。

当前版本是 `1.5.0`。它包含 86 个强监管责任岗位、90 个 Agent Template、86 个岗位 Skill、15 阶段生命周期、受治理的 Graph/Loop/Harness 组合、独立代码审核、不可变 Build/Test 证据、显式 Owner 门禁、项目硬隔离、非项目长期记忆、自包含 CPython 3.12 Runtime、原创 Skill/Plugin 扩展工厂，以及 Claude Code/Codex 原生 Skill 分发。系统不使用 MCP，不要求用户配置模型供应商或 API 凭据。

> 我不承诺软件在所有未来环境中永久“零错误”。我只对具体版本、具体平台和已记录证据作可复验声明。`1.5.0` 当前发布候选已完成本文列出的源码、Runtime、宿主包和隔离验证；任何具体项目仍需完成自己的验收 Dossier、运行验证、运维移交、最终分发包和 Owner 明确接受。

### 支持边界

支持：

- macOS arm64 上的 Claude Code；
- macOS arm64 上的 OpenAI Codex app/CLI；
- 仓库维护、离线 Runtime 构建和本地受控运行。

不宣称支持：

- 普通 Claude 消费版聊天；
- 普通 ChatGPT 网页或桌面聊天；
- 需要 MCP、远程执行代理或用户配置模型 API 的安装方式；
- 未经目标项目验收的云、容器、服务器、桌面、移动端或应用商店生产部署。

### 系统运行架构

```mermaid
flowchart TB
    Owner["唯一真实 Owner"] --> Host["Claude Code / Codex Host Skill"]
    Host --> Client["固定 Host Client"]
    Client --> Runtime["自包含本地 Runtime"]

    Runtime --> Boundary["Tenant + Actor + Project Boundary"]
    Boundary --> Intent["意图分类与模型用途路由"]
    Intent --> Composer["Workflow Composition Planner"]
    Composer --> Lifecycle["15 阶段 Durable Lifecycle"]
    Lifecycle --> Graph["Planner(A) -> Worker(B) -> Reviewer(C)"]
    Graph --> Harness["角色隔离 Harness Loop"]
    Harness --> Tools["Allowlisted Tool Gateway"]
    Tools --> Sandbox["不可变 Bundle + 隔离 Build/Test"]
    Sandbox --> Review["独立证据审核"]
    Review --> Gate["Owner 显式 Gate / Go-No-Go"]
    Gate --> Release["Release Manifest + Canary + Rollback"]
    Release --> Acceptance["13 域综合验收与最终分发"]

    Runtime --> Store["SQLite WAL Durable Store"]
    Runtime --> Queue["Lease / Retry / Dead Letter Queue"]
    Runtime --> Memory["去标识化非项目长期记忆"]
    Runtime --> Optimize["离线评测 -> Shadow -> Canary -> 回滚"]
```

完整交互式运行架构见 [ENTERPRISE_AGENT_RUNTIME_ARCHITECTURE.html](docs/ENTERPRISE_AGENT_RUNTIME_ARCHITECTURE.html)。

### 不同环节使用不同框架

平台不会用一个大 Harness 处理所有工作。每个目标先由 Workflow Composition Planner 选择并冻结最小充分组合：

```mermaid
flowchart LR
    R["Router\n识别真实意图"] --> L["Lifecycle Graph\n控制15阶段"]
    L --> S["Supervisor/Worker\n并行责任工作流"]
    S --> H["Harness Loop\n单角色受控执行"]
    H --> J["Join\n收齐工作流证据"]
    J --> V["Independent Review\n独立挑战"]
    V -->|revise| H
    V -->|pass| G["Owner Gate"]
    G --> C["Release Canary"]
    C --> O["Monitor / Reflect / Optimize"]
```

- `Router`：判断对话、架构、复杂项目、代码、审核、安全或测试意图。
- `Graph`：负责状态、分支、并行、Join、返工边和确定性终止。
- `Loop`：只在一个角色、一个 TaskPacket 和一个预算内迭代。
- `Harness`：固定 Prompt 前置规则、上下文、工具白名单、预算、证据和停止条件。
- `Hook/Guardrail`：记录事件、阻断越权、Secret、跨项目访问和不可信指令。
- `Reviewer/Evaluator`：与作者实例隔离，只读证据并返回结构化决策。
- `Release/Canary`：在独立 Owner 批准后启动固定本地入口，连续健康检查失败时自动回滚。
- `Reflection/Optimization`：只生成候选，不直接修改生产 Prompt、Skill、策略或部署指针。

LangGraph、Temporal、DSPy、LlamaIndex/Haystack 等只会在被交付应用确实需要时作为建议出现；它们不是当前 Runtime 已安装依赖，也不会因为推荐就获得执行权限。

### 15 阶段生命周期

1. 法规与义务识别
2. 立项与投资治理
3. 用户、服务与业务研究
4. 数据、隐私与第三方范围
5. 需求和受控验收标准
6. UX、UI、设计系统、内容与无障碍
7. 企业、解决方案、安全、数据、集成与韧性架构
8. 质量、验证、配置和测试策略
9. 工程实现与受控集成
10. 独立验证、性能、安全、模型和可访问性测试
11. UAT、培训、支持和业务准备
12. 数据迁移、恢复和对账演练
13. 发布、变更、合规与 Go/No-Go
14. 上线、观察、事件响应和稳定化
15. 持续运营、问题管理、审计、优化和退役

阶段内可以并行创建多个责任 Agent Instance，但每个 Workstream 始终绑定自己的项目、阶段修订、角色、TaskPacket、Harness、证据和 Reviewer。全部 Workstream 完成并通过 Join 后只能进入 `waiting_gate`，系统不会替 Owner 签名。

### 代码生成与独立审核

系统内置真实代码审核：

```text
Solution Planner / Model A
  -> Engineering Worker / Model B
  -> immutable source Bundle
  -> fixed BuildRun
  -> fixed TestRun
  -> Independent Reviewer / Model C
  -> pass | revise | escalate
  -> explicit Owner approval
```

Worker 和 Reviewer 是不同 Agent Instance。Reviewer 不能修改 Bundle，也不能读取 Worker 私有记忆。`pass` 前必须重新验证：

- Reviewer 的持久化结论直接记录 BuildRun/TestRun ID、证据 SHA-256、源 Bundle SHA-256、状态和沙箱清理结论；
- 同一个 Bundle ID、Bundle SHA-256 和逐文件哈希；
- 匹配且通过、已清理的 BuildRun；
- 匹配且通过、已清理的 TestRun；
- Worker 提交的 Build/Test ID 与持久化证据一致；
- Build/Test 证据 SHA-256 一致；
- Schema、计划步骤、Review 问题、Bundle、Build、Test 六项验证全部为真；
- 无精确重复源文件、无空的非 `__init__.py` 源文件；
- 功能、性能、安全、可维护性、可观测性、兼容性、迁移、回滚和测试没有因缩短代码而下降。

作者不能批准自己的代码。Reviewer 的 `pass` 也不是生产批准、综合验收或最终交付完成。

### 最小充分代码原则

我要求 Agent 优先写满足完整合同的最少代码，而不是追求机械行数下降。必须删除或拒绝：

- 未使用的代码、依赖、配置、文件和入口；
- 精确重复逻辑与源文件；
- 没有当前需求依据的抽象、服务、适配层和扩展点；
- 可由已批准标准能力安全替代的重复实现；
- 无效兼容层、不可到达分支和只增加维护面的样板。

不得为了代码更短而删除功能、性能预算、校验、类型、安全控制、日志、错误处理、超时、幂等、对账、迁移、回滚、测试或用户文档。晦涩压缩和隐藏副作用不属于优化。

### Token 与上下文效率

平台减少的是重复和无效上下文，不是用户含义：

- 完整保留每个不同的用户事实、信息、要求、约束、解释需求、证据和未解决问题；
- 只对规范化后完全相同的 Observation 做精确去重；
- 用稳定对象 ID、内容哈希和证据引用按需读取权威内容；
- 已经结论明确且没有新证据的分析不重复展开；
- 不会改变决策或交付结果的发散分支不进入执行上下文；
- Skill 采用渐进披露，需要时才读取 Reference 或执行 Script；
- 每次 Model Invocation 记录策略版本、字符数、估算输入 Token、去重前后 Observation 数和语义保真标志。

禁止语义截断、遗漏低频要求、只保留摘要、删除说明、跨项目复用上下文或用更短输出掩盖证据不足。Token 估算只用于容量和回归比较，不代表供应商账单。

### 多项目硬隔离

每个项目必须先创建独立 `project_id`。Task、Graph、Lifecycle、Agent Instance、Harness、Model Invocation、队列、Artifact、Sandbox、Release、Evidence、Checkpoint 和项目规则都绑定该 ID。任何对象 ID 脱离项目边界使用都会被拒绝。

项目目录可以创建 `.enterprise-agent/project-rules.yaml` 保存该项目的架构、数据、交付和操作规则。项目需求、源码、缺陷、路径、客户数据和原始证据不会进入跨项目长期记忆，也不能被另一个项目检索或复用。

### 长期记忆与 ai-reflect

长期记忆只允许保存与具体项目开发内容无关的内容，例如：用户明确确认的信息、开发偏好、能力边界、全局系统规则、通用失败模式和去标识化项目完成复盘。`Leo-sail/ai-reflect` 与本项目同属我的作者资产，相关反思、证伪、冲突、替代、保留、删除证明和效用能力继续受版本与供应链审计。

反思只生成候选，不直接写入 Confirmed Memory。候选必须有来源、置信度、有效期、内容哈希、反例和独立确认。争议、过期、已替代或已删除记忆不会进入普通任务上下文。

### 自包含运行环境

最终用户不需要预装 Python、pip、uv 或项目依赖。仓库携带固定 CPython 3.12、标准库、Runtime 依赖、测试依赖和启动桥。安装时先验证 Manifest；匹配版本已经存在时复用，缺失或损坏时才从仓库内离线安装。

`1.5.0` macOS arm64 候选：

```text
Runtime version:        1.5.0
CPython:                3.12.12 arm64
Runtime files:          2198
Runtime bundle digest:  c06c712c2ba09914ab3576b321020da25492756664a8741566ada2aec0478ebf
Runtime manifest SHA:   a490ac55f6263a159bd8d594650e682c6e0d53e4de62a49dc62bb4b8c185ea87
Architecture SHA-256:   ca66aef6c83b4ceed6f9c54cbae8bc999675afbf3c7ffb4261d967e7435b6d45
Product goal SHA-256:   f8200cd9f317f4faf689a1bfc6b44070b820881185678a78c1b2e07b9ffebd75
Claude package digest:  f194f34560f5521c28b6bc686685cdfc61ecc765c3fb2f9e1e8fb0968a8af2a1
Codex package digest:   9e7bed9267d5bc0caa5a3971f3d528c3a7b5ca9f8c6493ee8df7b0f42821b40e
```

单个发布包是架构专用包，不是 universal binary。x86_64 必须在对应目标上单独构建并完成同等验收。

### 安装

在仓库根目录执行：

```bash
./setup --host codex
./setup --host claude
```

自动检测已安装宿主：

```bash
./setup
```

安装器会：

1. 校验 Runtime Manifest、完整文件集合、大小、哈希、平台和 ABI；
2. 生成目标宿主格式的原生 Skill 包；
3. 把不可变包安装到 `~/.enterprise-agent-team/host-packages/<host>/`；
4. 原子更新 Claude Code 或 Codex 的 Skill 发现路径；
5. 复用内容完全一致的既有安装。

### 第一个项目

在 Claude Code 或 Codex 中调用 `$enterprise-agent-team`，先建立项目边界：

```text
为“企业审计案件管理系统”创建独立项目，project_id 使用 audit-case-management。
分析我的真实目标，推荐最小充分的框架组合，并说明每个 Gate 需要我决定什么。
```

随后执行：

```text
按推荐组合开始交付。完整保留我的要求，不重复已经确定的分析；代码采用最小充分实现，必须经过独立 Build、Test 和代码审核。
```

系统在需要 Owner 决策时返回准确的 `next_action`。批准、拒绝、返工、生产 Go/No-Go、风险接受和最终验收必须由用户明确表达，不从“继续开发”或最初目标中推断。

### 使用技巧

- 每个新产品使用新的 `project_id`，不要复用旧项目目录。
- 把验收标准写成可观察结果，并明确性能、安全、数据和恢复要求。
- 要求系统先显示 Workflow Composition，再开始执行复杂项目。
- 在 `waiting_gate` 时检查 Workstream、Reviewer、证据哈希、停止条件和残余风险。
- 不把聊天中的“看起来正常”当成 Build、Test、Release 或生产证据。
- 对高风险扩展先用内建 Factory 创建候选 Skill/Plugin，再做结构验证、脚本验证、独立评测和受控提升。
- 长任务用状态查询恢复，不依赖聊天历史记住 Run ID 或版本。

### 关键命令

原生 Skill 通过固定 Host Client 提供：

```text
project-init
workflow-recommend
deliver
status
approve / reject
lifecycle-run-stage
lifecycle-gate / lifecycle-rework
model-invocations / model-submit / harness-resume
optimization-run-cycle / optimization-evaluate / optimization-decide
release-create / release-preflight / release-decide / release-deploy
release-monitor / release-rollback
memory-reflect / memory-dispute / memory-supersede / memory-tombstone
organization / lifecycle / role / stage
```

完整参数见 [HOST_PLUGIN_RUNTIME.md](docs/HOST_PLUGIN_RUNTIME.md) 和 Skill 自带的 `references/runtime-contract.md`。

### 开发者构建

只有维护仓库源码时需要 `uv` 与 Python 3.12：

```bash
uv sync --offline --extra plugin-runtime --python 3.12
uv lock --offline
env LC_ALL=C LANG=C .venv/bin/python -B scripts/build_plugin_runtime.py --offline
.venv/bin/python -B scripts/manage_host_skills.py build --host all --output <output-dir>
```

构建器拒绝 `.git`、`.venv`、本机状态、数据库、密钥、缓存、字节码、符号链接和未锁定文档。Runtime 与宿主包均按完整文件集合和 SHA-256 生成 Manifest。

### 安全与审批

- 默认只监听 `127.0.0.1`，不提供远程控制面。
- 不接受用户提供的 Shell 启动命令、Host、环境变量或健康路径。
- 工具必须在 Agent Template 和当前 Invocation 双重白名单内。
- 生产签名模式使用短期 HMAC 会话、租户绑定、重认证、撤销和不可变审计。
- Agent、Worker 和 Publisher 机器身份不能执行人类审批。
- Bundle 在只读制品库中保持不可变，Build/Test 使用临时网络禁用沙箱。
- Release 必须绑定同一个 Graph、Bundle、BuildRun 和 TestRun。
- Canary 失败自动回滚，不等待模型决定。

安全问题请按 [SECURITY.md](SECURITY.md) 私下报告，不要在公开 Issue 中提交凭据、客户数据、项目源码、数据库或完整日志。

### 故障排查

`setup` 报平台或 ABI 不匹配：使用与发布包一致的 macOS 架构，或为目标架构单独构建并验收。

Manifest 校验失败：不要手工修补安装目录。重新使用可信发布包安装；哈希不一致会故意失败关闭。

Sandbox unavailable：当前安全执行依赖 macOS `sandbox-exec` 或 Codex seatbelt。系统不会降级为不受控 Shell。

Harness 显示 `waiting_model`：这是保留原 TaskPacket、Agent、Work Item 和 Harness 绑定的可恢复等待，不是失败。读取准确的 pending Model Invocation，只提交一个符合允许工具列表的结构化 Action，再恢复对应 Harness；完成后 Runtime 自动验证证据并回填原 Workstream。

Lifecycle 显示 `waiting_gate`：这是正常控制点。检查证据后明确选择 `approve`、`reject` 或 `require_rework`。

Release 未完成：Graph 完成不等于最终产品完成。继续检查 13 域验收、运行验证、Operational Handover、Final Distribution Bundle 和最终 Owner 接受。

### 仓库结构

```text
agent-definitions/  90 个版本化 Agent Template 与 Prompt Contract
agent-skills/       86 个强监管岗位 Skill
docs/               架构、隔离、宿主、生命周期和产品完成合同
governance/         架构哈希、Prompt、Skill、记忆和运行治理
packaging/          固定启动器与 Host Adapter 注册表
plugin/             Claude Code/Codex Skill 源和自包含 Runtime
registries/         86 岗位、15 阶段和 Workflow Composition 注册表
schemas/            Host 与 Memory 对外结构合同
scripts/            目录同步、扩展工厂、Runtime 和宿主包构建器
src/agent_platform/ 控制面、Graph、Harness、队列、沙箱、审核、发布和记忆
```

文档索引见 [docs/README.md](docs/README.md)。

### 许可证与第三方组件

本项目是 Leo-sail 维护的专有软件。公开仓库不自动授予复制、修改、再分发、再许可或销售权利，具体条款见 [LICENSE](LICENSE)。完整依赖、版本、许可证和作者自有 `ai-reflect` 说明见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

---

## English

I am Leo-sail, the author and maintainer of Enterprise Agent Team. I built it for one real Owner who needs to drive product, design, architecture, engineering, testing, security, review, release, operations, and final distribution from Claude Code or OpenAI Codex. The system is not an unconstrained group chat between models. It is an auditable, stoppable, recoverable, and evidence-bound delivery control plane.

Version `1.5.0` contains 86 regulated responsibility roles, 90 Agent Templates, 86 role Skills, a 15-stage lifecycle, governed Graph/Loop/Harness compositions, independent code review, immutable Build/Test evidence, explicit Owner gates, hard project isolation, non-project long-term memory, a self-contained CPython 3.12 Runtime, original Skill/Plugin factories, and native Claude Code/Codex Skill distributions. It does not use MCP and does not ask users to configure model providers or API credentials.

> I do not claim that software can remain permanently error-free in every future environment. I make reproducible claims only for a specific version, platform, and recorded evidence. The `1.5.0` candidate passed the source, Runtime, host-package, and isolation checks described here. Each delivered project must still complete its own acceptance dossier, runtime validation, operational handover, final distribution bundle, and explicit Owner acceptance.

### Supported boundary

Supported surfaces are Claude Code and OpenAI Codex app/CLI on macOS arm64, plus repository maintenance and local offline Runtime builds. Ordinary consumer Claude or ChatGPT chat, MCP-based installation, remote execution proxies, user-supplied model API configuration, and unvalidated cloud/container/server/desktop/mobile/app-store deployment are outside the current product claim.

### Runtime architecture

The architecture diagram in the Chinese section is normative for both languages. The execution chain is:

```text
Owner -> Host Skill -> fixed Host Client -> verified local Runtime
      -> project boundary -> intent routing -> workflow composition
      -> 15-stage lifecycle -> role Harnesses -> immutable Bundle
      -> Build -> Test -> independent review -> explicit Owner gate
      -> Release/Canary/Rollback -> acceptance/handover/distribution
```

The Runtime also owns durable state, leases, retries, dead letters, evidence, project-scoped artifacts, de-identified reflection, and controlled optimization. See the [interactive architecture](docs/ENTERPRISE_AGENT_RUNTIME_ARCHITECTURE.html).

### Framework composition

I do not force every task through one large Harness. The planner freezes the smallest sufficient composition for the objective:

- Router for intent and logical model-purpose selection;
- Graph for states, branches, parallel work, joins, rework edges, and deterministic termination;
- Loop for bounded iteration inside one role and one TaskPacket;
- Harness for fixed policy, context, tool allowlists, budgets, evidence, and stop conditions;
- Hooks and Guardrails for audit events and fail-closed security controls;
- independent Reviewer/Evaluator instances for read-only challenge;
- Release/Canary for explicit promotion and deterministic rollback;
- Reflection/Optimization for versioned candidates that cannot self-promote.

External frameworks such as LangGraph, Temporal, DSPy, LlamaIndex, or Haystack may be recommended only when the delivered application needs them. A recommendation is not an installed dependency or an execution authorization.

### Regulated lifecycle

The 15 stages cover regulatory obligations, investment governance, research, data/privacy/third-party scope, requirements, UX/UI/design systems/accessibility, architecture, quality strategy, implementation, independent verification, UAT/readiness, migration/recovery, release governance, production stabilization, and continuous operation/retirement.

Multiple role instances may run in parallel, but each Workstream keeps its own project, stage revision, role, TaskPacket, Harness, evidence, and Reviewer. A successful Join reaches only `waiting_gate`; the system never signs for the Owner.

### Independent code review

The default delivery chain is Planner Model A, Engineering Worker Model B, and Independent Reviewer Model C. The Worker and Reviewer are separate Agent Instances. Before `pass`, the Reviewer reloads the exact immutable Bundle, verifies every file hash, matches a passed and cleaned BuildRun and TestRun, compares durable evidence hashes, requires all deterministic verification fields to be true, checks exact duplicate and empty source files, and evaluates whether code reduction weakened any required quality attribute. Its persisted result directly records the BuildRun/TestRun IDs, evidence SHA-256 values, source Bundle SHA-256 values, statuses, and sandbox cleanup conclusions.

The author cannot approve its own output. Reviewer `pass` is not production approval, comprehensive acceptance, or final delivery completion.

### Smallest sufficient implementation

Agents must remove unused code, exact duplication, speculative abstractions, avoidable dependencies, unnecessary files, unreachable branches, and boilerplate without a current requirement. They must not reduce functionality, performance, validation, security, maintainability, observability, compatibility, migration, rollback, error handling, tests, or user documentation merely to reduce line count. Obscure compression and hidden side effects are not optimization.

### Token and context efficiency

The platform reduces repetition, not meaning. It preserves every distinct user fact, requirement, constraint, requested explanation, evidence item, and unresolved question. It removes only canonically exact duplicate observations, retrieves large authoritative objects by stable reference, avoids repeating settled analysis, excludes speculative branches that cannot affect a decision, and loads Skill references progressively. Each Model Invocation records policy version, character count, estimated input Tokens, observation counts before and after deduplication, and a semantic-preservation flag.

Semantic truncation, low-frequency requirement loss, summary-only replacement, explanation deletion, and cross-project context reuse are forbidden. Token estimates are capacity metrics, not provider invoices.

### Project isolation and memory

Every project receives a separate `project_id`. Tasks, Graphs, lifecycle runs, Agent Instances, Harnesses, model invocations, queues, artifacts, sandboxes, releases, evidence, checkpoints, and project rules are bound to it. Project requirements, architecture, source, defects, paths, customer data, and raw evidence cannot enter cross-project long-term memory.

Long-term memory may retain only non-project information such as confirmed user preferences, capabilities, global system rules, reusable failure patterns, and de-identified completion retrospectives. The author-owned `Leo-sail/ai-reflect` capability remains versioned and audited. Reflection creates candidates; it does not write confirmed memory directly.

### Self-contained Runtime and installation

End users do not need Python, pip, uv, or project dependencies. The repository includes fixed CPython 3.12, standard library, Runtime dependencies, sandbox test dependencies, and a fixed launcher. Install with:

```bash
./setup --host codex
./setup --host claude
```

The installer verifies the full Manifest, platform, ABI, file sizes, and hashes; builds the host-specific native Skill; installs an immutable package under `~/.enterprise-agent-team/host-packages/<host>/`; updates the discovery path atomically; and reuses an identical valid installation.

The exact `1.5.0` digests are listed in the Chinese section above. This release candidate targets macOS arm64. Build and validate x86_64 separately.

### First project and operating guidance

Invoke `$enterprise-agent-team`, create a new project boundary, ask for the smallest sufficient workflow composition, and then authorize delivery. State observable acceptance criteria and explicit performance, security, data, and recovery requirements. At every `waiting_gate`, inspect Workstreams, Reviewer decisions, evidence hashes, stop conditions, and residual risks.

Do not treat a convincing chat response as Build, Test, Release, or production evidence. Use status queries for long-running work. Explicitly decide approvals, rework, production Go/No-Go, risk acceptance, and final acceptance; the system does not infer them from “continue” or from the original request.

### Security and troubleshooting

The Runtime uses loopback only, fixed tool allowlists, immutable Bundles, network-denied temporary sandboxes, short-lived signed sessions when enabled, reauthentication, revocation, explicit human approvals, fixed Release commands, consecutive Canary checks, and automatic rollback. It does not accept arbitrary startup commands or silently fall back to an unsafe shell.

An ABI mismatch requires the correct architecture-specific package. A Manifest failure requires reinstalling from a trusted release rather than editing the installed tree. `waiting_model` is a recoverable wait that preserves the original lifecycle binding and requires one structured action for the exact pending invocation; completion is revalidated and settled into that Workstream. `waiting_gate` is a normal human control point. A completed Graph is not a completed product until acceptance, runtime validation, handover, distribution, and final Owner acceptance are complete.

### Development, documentation, and licensing

Repository maintainers use the locked offline commands shown in the Chinese developer section. Builders reject local state, caches, bytecode, secrets, databases, symbolic links, and stale document hashes. Documentation starts at [docs/README.md](docs/README.md).

Enterprise Agent Team is proprietary software maintained by Leo-sail. A public repository does not automatically grant rights to copy, modify, redistribute, sublicense, or sell the code. See [LICENSE](LICENSE), [SECURITY.md](SECURITY.md), and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
