# 贡献指南 / Contributing

## 中文

Enterprise Agent Team 是我维护的专有软件。公开仓库不授予复制、修改、再分发、再许可或销售代码的权利。提交实现类贡献前，请先取得版权所有者 Leo-sail 的书面授权。

### 提交变更前

1. 搜索现有 Issue 和项目文档。
2. 安全缺陷使用 GitHub 私有漏洞报告。
3. 不要在 Issue 或补丁中包含凭据、客户数据、项目源码、本机状态、数据库、Runtime receipt 或私人路径。
4. 明确目标宿主是 Claude Code 还是 OpenAI Codex；普通 Claude/ChatGPT 聊天不在当前无 MCP 执行边界内。
5. 保持无 MCP、无供应商配置、项目隔离、不可变证据、显式批准、自动回滚和语义保真合同。

### 变更要求

- 变更必须范围明确、最小充分且可审核。
- 删除无用代码、重复逻辑、推测性抽象和不必要依赖，但不得削弱功能、性能、安全、可维护性、可观测性、兼容性、回滚或测试。
- 锁定文档、治理哈希、Manifest、Notice 和版本化合同必须一起更新。
- 不得添加模型供应商凭据、API 供应商设置、可配置远程控制端点、任意 Shell 执行或跨项目记忆。
- Skill 和 Plugin 必须通过仓库内建原创 Extension Factory 创建和验证。
- 作者、Reviewer、Evaluator 和批准者必须保持职责分离。
- 必须验证自包含 Runtime、Claude/Codex 宿主包、首次安装、幂等复用、篡改拒绝和真实 Build/Test/Review 证据路径。

### Pull Request

PR 必须关联 Issue 或取得我事先同意，并完整填写仓库模板，列出准确命令、版本、Digest 和证据。模型返回“通过”不能替代确定性验证。

提交贡献即表示你有权提供该内容，并同意除非另有书面协议，接受贡献不会改变本项目的专有许可证。

## English

Enterprise Agent Team is proprietary software maintained by me, Leo-sail. A public repository does not grant permission to copy, modify, redistribute, sublicense, or sell the code. Obtain my written authorization before submitting an implementation contribution.

### Before opening a change

1. Search existing Issues and project documentation.
2. Use GitHub private vulnerability reporting for security defects.
3. Do not include credentials, customer data, project source, local state, databases, Runtime receipts, or private paths.
4. State the target host: Claude Code or OpenAI Codex. Consumer Claude and ChatGPT chat are outside the current no-MCP boundary.
5. Preserve no-MCP, no-provider-configuration, project isolation, immutable evidence, explicit approval, automatic rollback, and semantic-preservation contracts.

### Change requirements

- Keep changes scoped, minimally sufficient, and reviewable.
- Remove unused code, duplication, speculative abstraction, and avoidable dependencies without weakening functionality, performance, security, maintainability, observability, compatibility, rollback, or tests.
- Update locked documents, governance hashes, Manifests, notices, and versioned contracts together.
- Do not add model-provider credentials, API supplier settings, configurable remote control endpoints, arbitrary shell execution, or cross-project memory.
- Create and validate Skills and Plugins through the bundled original Extension factories.
- Preserve separation between author, Reviewer, Evaluator, and approver.
- Verify the self-contained Runtime, Claude/Codex host packages, fresh install, idempotent reuse, tamper rejection, and real Build/Test/Review evidence path.

### Pull requests

A PR requires a linked Issue or my prior agreement. Complete the repository template and include exact commands, versions, Digests, and evidence. A model response that says “pass” is not deterministic verification.

By contributing, you confirm that you have the right to provide the material and agree that acceptance does not change the proprietary license unless a separate written agreement says otherwise.
