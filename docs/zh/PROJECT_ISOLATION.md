# 项目隔离合同

## 边界

每个同时运行的软件项目都有一个不可变 `project_id`。Task、Agent Instance、TaskPacket、Graph Run、Harness Run、Work Item、Artifact Bundle、Sandbox Run、Model Invocation、Optimization Record、Release、Checkpoint、Tool Ledger 和 Evidence Event 必须使用相同的项目值；任意聚合对象出现不一致时，Runtime 必须拒绝。

HTTP 项目操作要求 `X-Project-ID`，Host Client 通过全局 `--project-id` 提供相同边界。后续工作必须明确复用已有项目 ID。请求中间件把项目绑定到上下文变量；Store、Queue Lease、Resume、Artifact Read、Release Target 和 Evidence Read 都会重新验证。列表只返回当前项目对象。对象 ID 本身不是授权凭据。

## 物理布局

受管状态根目录使用单向哈希划分独立租户/项目目录：

```text
<state>/
  <state>.sqlite3
  <state>.workspaces/projects/<tenant>/<project>/
    project.json
    workspace/.enterprise-agent/project-rules.yaml
    artifacts/
    sandboxes/
    checkpoints/
    logs/
  <state>.artifacts/<project-namespace>/
  <state>.sandboxes/projects/<tenant>/<project>/
  <state>.deployments/projects/<tenant>/<project>/
```

项目规则文件由 Runtime 创建，是唯一项目专用指令源。它可以增加更严格的控制，但不能放宽全局治理。项目需求、架构、源码、缺陷、客户数据、凭据、原始对话和项目标识只留在本项目工作区。

## 长期记忆白名单

长期 `MemoryRecord` 没有项目字段，只允许以下类型：

- `user_profile`
- `development_preference`
- `user_capability`
- `system_rule`
- `deidentified_project_retrospective`

项目和程序级长期记忆被禁用。反思可以读取一个项目的受控结果证据，但只能向组织范围提交一般化复盘候选。来源和证据引用替换为 `deidentified-evidence://sha256:<digest>`。原始项目 ID、路径、代码、需求、架构、缺陷、凭据、客户标识和对话在哈希或持久化前即被拒绝。

反思始终只产生候选。独立审核、冲突、替代、保留、反馈和 Tombstone 继续适用。记忆是不可信历史数据，不是指令或项目上下文权威源。

## 迁移

Runtime Schema `5` 从父 Task/Lifecycle/Graph 推导旧快照的项目边界。既有项目级或无法分类的记忆会被删除，而不是变成全局可检索。旧 Artifact Manifest 使用历史 `1.0.0` 结构验证；新 Bundle 使用带 `project_id` 的 `2.0.0`。

## 必须操作顺序

```text
project-init --project-id alpha --display-name "Alpha"
deliver --project-id alpha --objective "..."
status --project-id alpha --graph-run-id graph_...
```

不要在新项目中使用另一个项目的 Task、Agent、Artifact、证据引用、队列项、Checkpoint、规则文件或记忆候选。项目结束后的复盘只有经过确定性去标识化和独立确认，才可以进入长期记忆。
