# 内建扩展工厂

系统自带三项宿主原生能力，不依赖用户电脑存在外部创建器：

- `extension-skill-factory`：创建和验证 Claude Code/Codex Skill；
- `extension-plugin-factory`：创建和验证包含一个或多个 Skill 的 Claude Code/Codex 本地插件；
- `workflow-framework-advisor`：为软件或 AI 应用目标选择并解释框架类型、嵌套结构、规则与工作流。

两个工厂均由本项目原创 `scripts/extension_factory.py` 驱动。它们不导入、调用或分发外部 `skill-creator`、`plugin-creator`，也不创建 Marketplace、MCP、远程代理、模型供应商或凭据配置。

## 创建保证

1. 输出根必须由用户或当前受控项目明确指定。
2. 名称归一化为最长 64 字符的 lowercase hyphen-case。
3. 目标已存在时失败，不覆盖。
4. 先在同一文件系统的临时目录生成和验证，再原子移动到最终路径。
5. 拒绝符号链接、路径逃逸、密钥/证书、数据库、远程扩展清单和未完成占位符。
6. Skill 必须具有精确 frontmatter、有效正文和对应宿主元数据。
7. Plugin 必须具有同步宿主清单、语义版本和至少一个通过校验的 Skill。
8. 输出包含逐文件 SHA-256 和规范化内容摘要，用于独立审查与发布证据。

## 环境策略

`environment-probe` 显示当前执行器、版本、自包含状态和网络要求。宿主安装器会验证已安装包的 manifest、ABI、全部文件哈希与自检回执；全部一致时复用现有环境。只有缺失、损坏或版本不匹配时，才从插件内离线包创建新版本目录。旧版本保留用于审计和回滚，不会被静默覆盖。

## 完成边界

结构校验代表扩展包完整，不代表业务行为正确。复杂 Skill/Plugin 仍需真实任务评测、独立 Reviewer、安全测试、宿主发现测试和必要的回滚演练。宿主必须开启新会话后确认发现，才能声称安装成功。
