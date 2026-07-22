# 变更日志 / Changelog

我在此记录所有重要变更。公开产品合同使用语义化版本；不可变 Runtime 与宿主包 Digest 标识准确分发内容。

I record all notable changes here. Public product contracts use semantic versioning; immutable Runtime and host-package Digests identify exact distributed content.

## 1.5.0 - 2026-07-21

中文：

- 修复宿主中介 Lifecycle Harness 的等待衔接：`waiting_model` 保留原 Workstream 绑定，恢复完成后自动复核并结算，停止或失败时明确阻塞。
- 让独立 Reviewer 的持久化输出直接包含 BuildRun/TestRun ID、证据 SHA-256、源 Bundle SHA-256、状态与清理结论，使审核结论无需依赖作者摘要即可复验。
- 增加语义保真上下文组装、精确 Observation 去重、字符数、输入 Token 估算和 Invocation 证据。
- 强制最小充分实现，并禁止以减少功能、性能、安全、可维护性、可观测性、兼容性、回滚、证据或测试深度换取更短代码。
- 增加实现经济性证据，以及对精确重复和空源文件的独立检查。
- 将全部核心与强监管 Agent Prompt Contract 升级到 `1.1.0`，同步 Harness、治理、Skill 与目录生成器。
- 明确阻止无关发散、重复既定分析、语义截断、推测性依赖和过早抽象。
- 修复原创 Skill 工厂的 Frontmatter 校验，使合法 YAML 字符串与生成器输出使用同一受控合同。

English:

- Fixed host-mediated Lifecycle Harness continuation: `waiting_model` now
  preserves the original Workstream binding, successful resume is revalidated
  and settled automatically, and stopped or failed runs explicitly block it.
- Made the persisted independent Reviewer result directly record BuildRun and
  TestRun IDs, evidence SHA-256 values, source Bundle SHA-256 values, statuses,
  and cleanup conclusions so the review can be reproduced without an author
  summary.
- Added semantic-preserving context assembly with exact observation
  deduplication, character counts, input Token estimates, and invocation
  evidence.
- Required the smallest sufficient implementation while forbidding reductions
  in functionality, performance, security, maintainability, observability,
  compatibility, rollback, evidence, or test depth.
- Added deterministic implementation-economy evidence and independent checks
  for exact duplicate and empty source files.
- Upgraded all core and regulated Agent Prompt contracts to `1.1.0` and
  propagated the policy through the Harness, governance, Skills, and catalog
  generator.
- Added explicit controls against irrelevant exploration, repeated settled
  analysis, semantic truncation, speculative dependencies, and premature
  abstractions.
- Fixed the original Skill factory Frontmatter validator so valid YAML strings
  and generated Skill output use the same controlled contract.

## 1.4.0 - 2026-07-21

中文：

- 建立 86 岗位、15 阶段强监管交付模型、框架组合、宿主中介模型动作和严格项目隔离。
- 增加作者自有长期记忆、不可变 Build/Test、独立审核、Release/Canary/回滚、综合验收、最终分发和原创扩展工厂。
- 提供无 MCP、无模型供应商配置的自包含 CPython 3.12 Claude Code/Codex 原生分发，并验证首次安装、复用和篡改拒绝。

English:

- Added the 86-role, 15-stage regulated delivery operating model.
- Added governed workflow composition selection and the Framework Advisor.
- Added host-mediated model actions with deterministic routing, allowlists,
  checkpoints, budgets, and optimistic versions.
- Added strict project isolation across state, queues, artifacts, sandboxes,
  releases, evidence, rules, and reflection.
- Added author-owned long-term memory reflection, falsification, conflict,
  supersession, retention, deletion proof, and utility controls.
- Added immutable Build/Test evidence, independent review, Release, Canary,
  rollback, operational handover, 13-domain acceptance, and final distribution.
- Added original offline Skill and plugin factories.
- Added self-contained CPython 3.12 Runtime and native Claude Code/Codex Skill
  distribution without MCP or model-provider configuration.
- Added Runtime and host-package manifest verification, fresh-install reuse, and
  fail-closed tamper detection.
- Removed unused pip, Tcl/Tk and CPython test-extension content from the bundled
  interpreter and added the complete native-runtime license archive.
