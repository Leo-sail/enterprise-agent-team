## 目的 / Purpose

说明问题、授权范围和用户可见结果。Describe the problem, authorized scope, and user-visible outcome.

## 受控变更 / Controlled changes

- 版本化合同 / Versioned contracts:
- 项目隔离影响 / Project-isolation impact:
- 模型路由或 Harness / Model routing or Harness:
- Skill/Plugin Factory:
- Build/Test/Review/Release/Acceptance:
- 依赖、许可证和 Notice / Dependencies, licenses, and notices:
- 最小充分实现说明 / Smallest-sufficient implementation rationale:
- Token 与语义保真影响 / Token and semantic-preservation impact:

## 验证 / Verification

列出准确命令、版本、Digest 和证据，覆盖适用的源码语法、Runtime 构建、两个宿主包、首次安装、幂等复用、篡改拒绝、项目隔离、真实 Build/Test/Review 和残留文件审计。

List exact commands, versions, Digests, and evidence for source syntax, Runtime build, both host packages, fresh install, idempotent reuse, tamper rejection, project isolation, real Build/Test/Review, and residual-file audit as applicable.

## 必须确认 / Required confirmations

- [ ] 不包含凭据、客户数据、私有项目内容、状态数据库、Runtime receipt 或本机绝对路径。 / No credentials, customer data, private project content, state databases, Runtime receipts, or local absolute paths are included.
- [ ] 未添加 MCP、模型供应商配置、可配置远程端点或任意 Shell 桥。 / No MCP, model-provider configuration, configurable remote endpoint, or arbitrary shell bridge was added.
- [ ] 跨项目状态与长期记忆边界保持失败关闭。 / Cross-project state and long-term-memory boundaries remain fail-closed.
- [ ] 作者、Reviewer、Evaluator 和批准权限保持分离。 / Author, Reviewer, Evaluator, and approval authorities remain separated.
- [ ] 未以减少功能、性能、安全、回滚或测试换取更短代码。 / Code reduction did not weaken functionality, performance, security, rollback, or tests.
- [ ] 用户原文含义和全部不同要求得到保留。 / Original user meaning and every distinct requirement are preserved.
- [ ] 锁定文档、治理哈希、Manifest、Notice 和版本一致。 / Locked documents, governance hashes, Manifests, notices, and versions are consistent.
