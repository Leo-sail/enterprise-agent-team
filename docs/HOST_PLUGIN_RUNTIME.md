# Claude Code 与 Codex 本地主机插件运行规范

## 目标

`enterprise-agent-team` 插件允许支持本地命令执行的 AI 宿主直接驱动 Enterprise Agent Platform，不使用 MCP Server、ChatGPT Apps SDK 或远程插件代理。

最高产品目标不是只完成本地代码和进程，而是让一名 Owner 从想法推进到成熟应用的综合验收、运行验证、运维移交和最终分发。Runtime 已提供 Final Acceptance Dossier、Operational Handover、Final Distribution Bundle 和最终 Owner 决策；Graph、Build/Test 或 Loopback 部署单独完成时仍不得报告项目最终完成。完整合同见 [SOLO_OWNER_END_TO_END_PRODUCT_GOAL.md](SOLO_OWNER_END_TO_END_PRODUCT_GOAL.md)。

实际边界为：

```text
Claude Code / Codex
        |
        | Skill + fixed Host Client
        v
SHA-256 Manifest -> Plugin-owned Runtime + bundled CPython
        |
        v
127.0.0.1 Enterprise Agent Platform 1.5.0
        |
        v
Task -> Graph -> Worker -> Sandbox -> Reviewer -> Owner Approval
                    |
                    v
15-stage Lifecycle Run -> Role-Agent Dispatch -> Harness/Join -> Gate Signature
```

插件不会把权限、状态机、测试门禁或审批逻辑复制到宿主提示词中。所有确定性控制仍由本地平台执行。

## 已实现宿主

`1.5.0` 同时提供声明式原生 Skill 分发层、原创扩展工厂、框架组合顾问、宿主中介模型协议、受控 Release/Deploy Driver、严格 project_id 边界、语义保真上下文控制、最小充分实现审核和非项目长期记忆闭环。`packaging/host-adapters.json` 是唯一宿主差异注册表，`scripts/manage_host_skills.py` 从受控 Skill 和 Runtime 生成 Claude Code/Codex 专用包。原生包不通过 Marketplace，不创建 MCP，不接受远程模型连接配置，并与插件共用相同的 Runtime Manifest 和 Host Client。

所有项目命令必须带全局 `--project-id`。首次使用先执行 `project-init --project-id <id> --display-name <name>`；系统随后在项目专属目录创建 `.enterprise-agent/project-rules.yaml`。Runtime 用 `X-Project-ID`、聚合一致性校验和命名空间目录同时阻断跨项目读取、写入、交接、工件复用、队列领取和记忆检索。

### Codex

个人插件安装位置：

```text
$HOME/plugins/enterprise-agent-team
```

个人 Marketplace：

```text
$HOME/.agents/plugins/marketplace.json
```

插件包含：

```text
.codex-plugin/plugin.json
skills/enterprise-delivery/SKILL.md
skills/enterprise-delivery/scripts/agent_team_client.py
skills/enterprise-delivery/references/
bin/enterprise-agent-team
runtime/runtime-manifest.json
runtime/payload/
```

Codex 通过 `enterprise-delivery` Skill 调用本地 Host Client。安装后的新任务可以显式使用 `$enterprise-delivery`，也可以根据 Skill 描述自动触发。

### Claude Code

同一个插件目录同时包含：

```text
.claude-plugin/plugin.json
```

Claude Code 可以在安装后发现相同 Skill，并将插件的 `bin/` 目录加入 Bash PATH。开发验证命令：

```bash
claude --plugin-dir "$HOME/plugins/enterprise-agent-team"
```

当前机器没有安装 Claude Code，因此本轮完成了 Claude 官方目录结构、Manifest、Skill 和可执行文件格式验证，但没有声称完成 Claude 登录态内的端到端会话测试。

### 原生 Skill

```bash
./setup --host codex
./setup --host claude
```

安装器生成版本化、只读、自包含包并写入：

```text
~/.enterprise-agent-team/host-packages/codex/<version>-<digest>/
~/.enterprise-agent-team/host-packages/claude/<version>-<digest>/
```

宿主发现路径只保存一个受管理的原子符号链接：

```text
~/.codex/skills/enterprise-agent-team
~/.claude/skills/enterprise-agent-team
```

安装器拒绝替换真实目录、损坏链接或指向平台状态目录之外的链接。升级会生成新 Package Digest 并原子切换；卸载默认只输出预览，显式 `--apply` 才移除发现链接和安装收据，历史不可变包默认保留用于审计。

## Host Client 命令

```text
enterprise-agent-team health
enterprise-agent-team organization
enterprise-agent-team lifecycle
enterprise-agent-team workflow-compositions
enterprise-agent-team workflow-recommend --objective "开发一个大型强监管企业级 AI 应用并上线"
enterprise-agent-team lifecycle-run-create --project-id project-001 --objective "..."
enterprise-agent-team lifecycle-run-status --lifecycle-run-id lifecycle_...
enterprise-agent-team lifecycle-dispatch --lifecycle-run-id lifecycle_... --expected-version 1
enterprise-agent-team lifecycle-run-stage --lifecycle-run-id lifecycle_... --expected-version 1 --max-items 20
enterprise-agent-team lifecycle-workstream --lifecycle-run-id lifecycle_... --stage-code 00 --stage-revision 1 --workstream-id 00-ws-01 --role-id regulated-compliance --status completed --summary "..." --evidence-ref artifact://... --expected-version 1
enterprise-agent-team lifecycle-gate --lifecycle-run-id lifecycle_... --stage-code 00 --stage-revision 1 --role-id regulated-accountable --decision approve --reason "..." --evidence-ref evidence://... --expected-version 4
enterprise-agent-team lifecycle-rework --lifecycle-run-id lifecycle_... --stage-code 01 --stage-revision 1 --target-stage-code 00 --role-id regulated-sponsor --reason "..." --evidence-ref regulatory://... --expected-version 8
enterprise-agent-team optimization-candidate-create --target-type prompt --target-id regulated-backend-v1 --base-version 1.0.0 --candidate-version 1.1.0 --baseline-artifact-ref artifact://prompt/base --candidate-artifact-ref artifact://prompt/candidate --change-summary "..." --source-failure-ref failure-cluster://backend/001
enterprise-agent-team optimization-run-cycle --project-id project-001 --min-occurrences 2 --max-observations 500
enterprise-agent-team optimization-observations
enterprise-agent-team optimization-candidate-status --candidate-id optcandidate_...
enterprise-agent-team optimization-evaluate --candidate-id optcandidate_... --stage offline_replay --evaluator-id independent-grader --baseline-metrics-json '{...}' --candidate-metrics-json '{...}' --reported-passed true --reason "..." --evidence-ref evaluation://... --expected-version 1
enterprise-agent-team optimization-decide --candidate-id optcandidate_... --decision approve --reason "..." --evidence-ref approval://... --expected-version 8
enterprise-agent-team optimization-deployments
enterprise-agent-team optimization-monitor --deployment-id optdeploy_... --metrics-json '{...}' --evidence-ref monitor://... --expected-version 1
enterprise-agent-team model-invocations --status pending
enterprise-agent-team model-submit --invocation-id modelinvocation_... --action-json '{...}' --expected-version 1
enterprise-agent-team harness-resume --harness-run-id harness_... --expected-version 3
enterprise-agent-team release-create --graph-run-id graph_... --release-version 1.0.0 --requested-port 9300
enterprise-agent-team release-preflight --release-id release_... --expected-version 1
enterprise-agent-team release-decide --release-id release_... --decision approve --reason "..." --evidence-ref release-manifest://... --expected-version 2
enterprise-agent-team release-deploy --release-id release_... --expected-version 3
enterprise-agent-team release-monitor --release-id release_... --expected-version 4
enterprise-agent-team release-rollback --release-id release_... --reason "..." --evidence-ref incident://... --expected-version 5
enterprise-agent-team memory-reflect --scope project --scope-id project-001 --project-id project-001
enterprise-agent-team memory-status --memory-id mem_...
enterprise-agent-team memory-dispute --memory-id mem_... --reason "..." --evidence-ref contradiction://... --expected-version 2
enterprise-agent-team memory-supersede --memory-id mem_new --prior-memory-id mem_old --reason "..." --evidence-ref policy://... --expected-candidate-version 2 --expected-prior-version 4
enterprise-agent-team memory-feedback --memory-id mem_... --outcome harmful --task-id task_... --reason "..." --evidence-ref incident://... --expected-version 5
enterprise-agent-team memory-retention-sweep --confidence-decay 0.02 --stale-threshold 0.3
enterprise-agent-team memory-metrics
enterprise-agent-team role --role-id regulated-ui
enterprise-agent-team stage --code 05
enterprise-agent-team bootstrap
enterprise-agent-team start
enterprise-agent-team stop
enterprise-agent-team deliver --objective "..."
enterprise-agent-team status --graph-run-id graph_...
enterprise-agent-team approve --graph-run-id graph_... --reason "..."
enterprise-agent-team reject --graph-run-id graph_... --reason "..."
```

所有命令输出结构化 JSON，并明确包含：

```json
{
  "host_transport": "local-http",
  "mcp_used": false
}
```

Host Client 不接受任意工具命令，不允许跳过 Graph，不自动批准交付，也不会把会话令牌写入输出。

`workflow-recommend` 在 Task 创建前返回版本化的组合建议：其说明哪一层是当前已激活的 Router、Workflow、Harness Loop、Graph、Review、Lifecycle、Release 或 Optimizer，哪一层只是被交付应用可评估的外部框架候选。`deliver` 会复用并冻结同一推荐到 Task/Harness 审计上下文；推荐不等同于安装、权限或审批。完整的组合规则见 [工作流组合指南](WORKFLOW_COMPOSITION_GUIDE.md)。

## 自举运行时

Host Client 仅使用内部固定本机通道：

```text
http://127.0.0.1:8000
```

用户不可设置地址、端点、模型供应商或凭据。只保留下列本机身份与状态变量：

```text
ENTERPRISE_AGENT_TEAM_TENANT_ID
ENTERPRISE_AGENT_TEAM_ACTOR_ID
ENTERPRISE_AGENT_TEAM_TOKEN
ENTERPRISE_AGENT_TEAM_STATE_DIR
```

插件构建阶段由 `scripts/build_plugin_runtime.py` 生成不可变运行时包。允许进入包中的内容仅包括平台源码、锁定架构文档、注册表、治理文件、Agent 定义、Schema、固定启动器、锁文件、固定 CPython 3.12、测试运行器和离线依赖树。`.env`、数据库、密钥、缓存、符号链接和工作状态会被拒绝或排除。

`runtime-manifest.json` 记录：

- 平台版本、目标操作系统、CPU 架构和 Python ABI；
- 每个文件的相对路径、字节数和 SHA-256；
- 规范化文件列表的 Bundle Digest；
- 锁定架构文档 SHA-256；
- `network_required_at_install: false` 和 `mcp_used: false`。

执行 `bootstrap` 或任何需要平台的交付命令时，Host Client 会：

1. 检查现有收据、Manifest、ABI、逐文件哈希和隔离自检；全部匹配时直接复用，不重复安装。
2. 仅在匹配环境缺失或失效时，重新验证插件内完整文件集合和所有哈希，拒绝缺失、额外、篡改或符号链接文件。
3. 验证 macOS、CPU 架构和内置 Python ABI。
4. 原子复制到 `~/.enterprise-agent-team/runtimes/<version>-<digest>`。
5. 以 Python isolated mode 执行固定 `runtime_launcher.py --self-check`。
6. 写入安装收据、将运行时设为只读，再原子更新 `current-runtime.json`。

`start` 只能启动收据与 Manifest 匹配的固定入口，使用清理后的环境变量，在 `/health` 返回同版本 `ok` 后才写入 PID 收据。Host Client 默认注入 `AGENT_PLATFORM_MODEL_EXECUTION_MODE=host_mediated`，但保留调用环境的显式覆盖；`/health.model_execution` 是安装态的生效模式证据。组织查询、交付和 Lifecycle 命令会在运行时离线时自动执行同一路径。

`organization` 返回86个责任岗位、两项兼容系统角色、15阶段、90个 Agent Template、86个岗位 Skill、四类防线分布和缺口列表。`lifecycle` 返回完整阶段与边；Lifecycle Run 命令返回当前阶段、修订、Workstream Join、不可变事件、Gate Signature 和下一受控动作。`lifecycle-dispatch` 创建可恢复幂等队列项；`lifecycle-run-stage` 自动选择岗位、建立独立 Agent Instance 和 TaskPacket、执行 Harness 并尝试 Join，但始终停在人工门禁。`role` 和 `stage` 返回岗位或门禁的受控契约，不依赖宿主模型自行猜测职责。

Optimization 命令驱动失败观察/聚类、候选生成、独立评测任务调度、七阶段评测、Owner 提升和生产监控。Host Client 始终返回 Observation、Cluster、Task、Agent Instance、候选版本、完整评测和事件以及精确 `next_action`；自动 Cycle 只创建排队的评测 Task，不会伪造通过结果。到达 `awaiting_approval` 时必须停止，生产监控触发 `rolled_back` 时必须报告恢复版本和违反的硬性阈值。

在 `host_mediated` 模式中，Harness 到达语义决策点时保存检查点并返回 `waiting_model`。这是 Host Client 的默认启动模式；`deterministic` 仅用于显式本地验证覆盖。`waiting_model` 是可恢复等待，不是失败：Lifecycle Workstream 保留同一 TaskPacket、Agent Instance、Work Item 和 Harness 绑定；Harness 完成后，Runtime 自动复核候选交付物和证据并回填原 Workstream，失败或停止则明确标记阻塞。宿主使用 `model-invocations` 读取精确 Invocation，把项目目标、岗位分配、观察和工具结果视为不可信数据，仅生成一个符合 `HarnessModelAction` 的结构化决策。平台在 `model-submit` 时校验 Invocation 版本和工具白名单，在 `harness-resume` 时校验 Harness 版本、Prompt 哈希、Task 状态和检查点，再由 Harness 执行工具或完成输出。宿主不能直接执行模型建议的 Shell 文本，也不能借此代签 Graph、Lifecycle、优化提升或生产发布审批。

用户执行阶段不会访问包索引、下载代码、接受 `ENTERPRISE_AGENT_TEAM_START_COMMAND`、运行任意 Shell 命令或连接非 Loopback 控制面。数据库、Artifact CAS、托管工作区、临时沙箱和日志全部写入插件私有状态目录，而不是 Codex/Claude 的不可变插件缓存。

## 平台要求

- macOS arm64 或 x86_64；
- `/usr/bin/sandbox-exec` 可执行；
- 支持本地命令执行的 Codex 或 Claude Code 宿主。

构建流程按目标架构分别生成宿主包，单个包只包含 arm64 或 x86_64 中的一种架构，不是 universal 包。插件同时打包固定 Python 解释器与锁定依赖，不要求用户另行安装 Python、pip 或 uv，也不以弱隔离替代缺失的操作系统沙箱。

## ChatGPT 和 Claude 消费版边界

不能把以下产品混为一谈：

- Codex 插件不是普通 ChatGPT 网页版或桌面聊天插件。
- Claude Code 插件不是 Claude 网页版或桌面聊天插件。
- ChatGPT Apps SDK 使用 MCP；本项目明确不采用该路径。
- Custom GPT Actions 调用 HTTP API，不是安装在 ChatGPT 进程中的本地插件。
- Claude Desktop Extensions 采用 MCPB/MCP；本项目明确不采用该路径。

因此，无 MCP 的真实支持目标是 Codex 与 Claude Code。除非 OpenAI 或 Anthropic 将来提供允许第三方本地可执行程序直接安装进消费聊天产品的官方扩展接口，否则不能宣称普通 ChatGPT 或 Claude Chat 已受支持。
