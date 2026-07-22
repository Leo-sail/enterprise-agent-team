# Claude Code 与 Codex 原生 Skill 分发规范

## 目标与边界

`1.5.0` 允许用户从一个本地仓库把 Enterprise Agent Team 直接安装为 Claude Code 或 Codex 原生 Skill，不依赖 MCP、远程代理、ChatGPT Apps SDK、API 供应商配置或插件 Marketplace，并通过同一 Host Client 驱动可持久化的15阶段 Lifecycle、宿主中介 Harness、不可变 Release、显式 Go/No-Go、Loopback Canary、健康监控、长期记忆反思/冲突/遗忘/效用闭环，以及优化自动回滚。

支持的宿主严格限定为：

- Claude Code；
- Codex CLI、Codex app 及兼容 Codex Skill 的开发界面。

普通 `claude.ai`、Claude 消费版桌面聊天、`chatgpt.com` 和普通 ChatGPT 桌面聊天不在支持范围内。

## 单一规范源

原生包不维护第二套岗位 Prompt 或工作流：

```text
plugin/enterprise-agent-team/skills/enterprise-delivery
plugin/enterprise-agent-team/runtime
                    |
                    v
packaging/host-adapters.json
                    |
                    v
scripts/host_distribution.py
          |                         |
          v                         v
Claude Code package          Codex package
```

岗位 Prompt、86 个岗位 Skill、15 阶段生命周期、模型路由、Graph、Reviewer、Sandbox 和审批门禁仍由同一个 Runtime 执行。宿主加载主交付 Skill、原创 Skill/Plugin 工厂和框架组合顾问；86 个岗位说明仍按需由 Runtime 加载，避免同时占用宿主上下文。

## Host Adapter

`packaging/host-adapters.json` 为每个宿主声明：

- 宿主名称和 CLI 探测命令；
- 全局 Skill 发现路径；
- 是否生成 `agents/openai.yaml`；
- 原生调用提示；
- 支持与不支持的产品边界。

Claude 和 Codex 的差异只能进入该注册表或确定性生成器，不能散落在岗位 Prompt 中。

## 构建

```bash
.venv/bin/python scripts/manage_host_skills.py build \
  --host all \
  --output dist/host-packages
```

每个生成包包含：

```text
enterprise-agent-team/
├── SKILL.md
├── agents/openai.yaml       # 仅 Codex
├── bundled-skills/          # 两个原创工厂与框架顾问
├── bin/enterprise-agent-team
├── scripts/agent_team_client.py
├── references/
├── runtime/runtime-manifest.json
├── runtime/payload/
└── host-package.json
```

`host-package.json` 记录宿主、Package 版本、Runtime 版本、Runtime Bundle Digest、Adapter 配置哈希、所有文件的大小和 SHA-256，并固定：

```json
{
  "network_required_at_install": false,
  "mcp_used": false
}
```

## 安装与升级

自动检测已安装宿主：

```bash
./setup
```

指定宿主：

```bash
./setup --host codex
./setup --host claude
```

安装顺序：

1. 验证 Host Adapter、插件版本和 Runtime Manifest；
2. 重新验证 Runtime 完整文件集、大小、SHA-256 和 Bundle Digest；
3. 在状态目录内生成一次性 Staging Package；
4. 验证 Skill 名称、Codex 元数据、Package 文件集和 Package Digest；
5. 将 Package 原子移动到版本化目录并设为只读；
6. 拒绝覆盖任何非本系统管理的宿主 Skill 目录或链接；
7. 原子更新主 Skill 和三个内建配套 Skill 的宿主发现链接；
8. 写入安装收据，并返回 `network_used: false`、`mcp_used: false`；
9. 要求新建宿主会话重新加载 Skill 目录。

相同 Package 重复安装是幂等操作。内容变化会产生新 Digest 和新目录，不会就地修改已安装包。

## 验证

```bash
.venv/bin/python scripts/manage_host_skills.py verify --host codex
.venv/bin/python scripts/manage_host_skills.py verify --host claude
```

验证会拒绝：

- 发现路径不是受管理符号链接；
- 链接指向平台状态目录之外；
- 缺失、额外、篡改或符号链接文件；
- Package Digest 或 Runtime Bundle Digest 不一致；
- Codex 缺少 `agents/openai.yaml`；
- Claude 包错误携带 Codex 元数据；
- `.mcp.json`、`.app.json` 或其他 App Manifest。

## 安全卸载

默认仅预览：

```bash
.venv/bin/python scripts/manage_host_skills.py uninstall --host codex
```

显式执行：

```bash
.venv/bin/python scripts/manage_host_skills.py uninstall --host codex --apply
```

卸载只移除受管理发现链接和收据，不删除 Runtime 状态、交付证据或历史不可变 Package。
