# 安全政策 / Security Policy

## 中文

### 支持版本

我只为最新公开版本提供主动安全修复。旧 Runtime 和宿主包保持不可变，以便审计和回滚，但不属于主动维护目标。

### 漏洞报告

请使用仓库的 GitHub 私有漏洞报告。如果该功能不可用，请先通过我 GitHub 主页上经过验证的联系方式联系我，再披露细节。

公开 Issue 不得包含凭据、Token、签名或自举 Secret、客户或监管数据、私有项目需求/架构/源码/缺陷/证据、本机路径、Runtime receipt、数据库、完整日志或可能危害现有安装的利用方式。

报告应包含受影响版本和宿主、影响、前置条件、最小复现、项目边界影响、完整性证据和安全确认修复的方法。我会按严重度确认和分级，并在修复得到验证后协调披露时间。

### 安全边界

支持的本地执行面是 Claude Code 与 OpenAI Codex。Runtime 不使用 MCP、模型供应商配置、远程执行代理或用户提供的启动命令。任何削弱项目隔离、Manifest 校验、沙箱、批准门禁、证据绑定、记忆脱敏、语义保真或回滚的变更都属于安全敏感变更。

## English

### Supported version

I provide active security fixes only for the latest published release. Older Runtime and host-package versions remain immutable for audit and rollback but are not active maintenance targets.

### Reporting a vulnerability

Use GitHub private vulnerability reporting. If it is unavailable, contact me through the verified method on my GitHub profile before disclosing details.

Do not place credentials, Tokens, signing or bootstrap secrets, customer or regulated data, private project requirements/architecture/source/defects/evidence, local paths, Runtime receipts, databases, full logs, or dangerous exploit details in a public Issue.

Include the affected version and host, impact, prerequisites, minimal reproduction, project-boundary implications, integrity evidence, and a safe verification method. I acknowledge and triage reports by severity and coordinate disclosure after a verified fix is available.

### Security boundaries

Supported local execution surfaces are Claude Code and OpenAI Codex. The Runtime does not use MCP, model-provider configuration, remote execution proxies, or user-supplied startup commands. Any change that weakens project isolation, Manifest verification, sandboxing, approval gates, evidence binding, memory redaction, semantic preservation, or rollback is security-sensitive.
