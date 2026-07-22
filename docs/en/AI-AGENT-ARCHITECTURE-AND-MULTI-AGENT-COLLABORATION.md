# AI Agent Architecture and Multi-Agent Collaboration System Development Specification

Author and maintainer: Leo-sail  
Counterpart of: `../AI-Agent-架构与多智能体协作系统开发说明.md`  
Document role: regulated architecture standard, Agent Prompt standard, Skill factory standard, framework selection guide, and implementation handbook

The Chinese counterpart is the exact hash-locked Runtime authority. This English counterpart preserves the architecture obligations, object boundaries, workflows, acceptance rules, and research conclusions. Code, Schema, command, and identifier blocks are language-neutral and use the same contract names.

## 0. Executive summary

I designed the platform around responsibility completeness and verifiable context/security boundaries, not around maximizing Agent count. Every regulated responsibility has a role contract and may have one or more instances when workload, context isolation, least privilege, parallelism, or independent assurance requires it.

The baseline architecture is a deterministic control plane around probabilistic models:

```text
Owner / Host
  -> Entry and Project Boundary
  -> Intent Router and Composition Planner
  -> Durable Lifecycle / Delivery Graph
  -> role-scoped Harness Loops
  -> allowlisted Tool Gateway
  -> immutable Artifacts and sandboxed execution
  -> independent Review and explicit Gates
  -> Release / Canary / Monitor / Rollback
  -> Acceptance / Handover / Distribution
```

Models make semantic decisions. Deterministic software owns identity, authorization, state, budgets, retries, timeouts, idempotency, queues, checkpoints, evidence, approvals, promotion, rollback, and termination. No model statement is completion evidence by itself.

The system supports autonomous execution, repair, evaluation, reflection, and candidate optimization, but not autonomous legal signatures, risk acceptance, production Go/No-Go, or final Owner acceptance. Long-term memory excludes project requirements, architecture, source, defects, paths, identifiers, customers, credentials, and raw evidence.

## 1. Core terms

### 1.1 LLM

An LLM is a probabilistic semantic engine. It is not a durable workflow, authority system, database, evidence store, scheduler, sandbox, or approval actor.

### 1.2 Agent

An Agent combines a model with a versioned role, Prompt, controlled context, allowed tools, output Schema, budget, state, stopping conditions, and evidence obligations. An Agent Template defines the contract; an Agent Instance binds one revision of that contract to one project and assignment.

### 1.3 Agent Harness

The Harness is the controlled execution shell around one Agent Instance. It compiles fixed and task context, applies policy, invokes the logical model, executes only allowlisted tools, records observations and evidence, checkpoints state, enforces budgets, and returns completion, escalation, or a waiting state.

### 1.4 Loop

A Loop is bounded iteration such as Plan -> Act -> Observe -> Evaluate -> Repair. It belongs inside a Harness or controlled stage and must define maximum turns, cost/time, no-progress detection, repeated-finding detection, cancellation, and escalation.

### 1.5 Graph

A Graph represents explicit states, nodes, conditional edges, parallel fan-out, Join, rework, approval waits, and terminal states. Edges consume structured decisions rather than free-form prose.

### 1.6 Hook

A Hook observes or extends declared lifecycle events. It cannot silently become business state or bypass policy. Hook ordering, failure mode, timeout, idempotency, data access, and audit behavior are versioned.

### 1.7 Guardrail

A Guardrail is a blocking control with reject, replace, pause, terminate, or escalate semantics. It is distinct from an observational Hook.

### 1.8 Workflow

A deterministic Workflow encodes stable steps, side-effect boundaries, Schemas, retries, time, and failure handling. It is preferred where the sequence is known and correctness matters more than open-ended reasoning.

### 1.9 MCP and A2A

MCP exchanges tool/resource/prompt context; A2A supports discovery and collaboration between independent Agents. Neither replaces identity, policy, workflow, evidence, project isolation, or approval. This product's host integration deliberately does not use MCP.

## 2. Correcting common Agent classifications

Workflow, ReAct, Router, Supervisor, and Reflection are orchestration patterns, not automatically “single-Agent architectures.” A Router may be deterministic or model-based. A Supervisor may coordinate sub-Agents or invoke tools. Reflection may be the same bounded instance or an independent evaluator. Classification follows context, permission, safety, state, evidence, and assurance boundaries rather than marketing names.

## 3. Core design principles

### 3.1 Complete responsibility coverage, bounded instances

Map every business, design, engineering, data, security, quality, compliance, release, operations, and assurance responsibility. Create additional instances only for justified context isolation, least privilege, independent acceptance, useful parallelism, or segregation of duties. Do not multiply Agents mechanically by title.

### 3.2 Deterministic shell around probabilistic intelligence

Models may classify, plan, draft, compare, explain, or propose. Code validates identity, Schema, permissions, versions, budgets, tools, state transitions, evidence, signatures, releases, and rollback. Fail closed when deterministic evidence is missing.

### 3.3 Explicit state

Task state, Agent state, workflow state, checkpoint, queue state, Artifact version, evidence, approval, and error category are explicit and durable. Chat history is not the authoritative state machine.

### 3.4 Evidence first

Every material claim links to immutable inputs, tool results, file hashes, Build/Test runs, evaluation records, or explicit human decisions. Absence of a detected error is not proof.

### 3.5 Autonomy levels

Use graduated autonomy: advise; draft; execute reversible low-risk work; execute bounded side effects with approval; never delegate legal signatures, material risk acceptance, or production/final acceptance. A higher model capability does not expand authority.

## 4. General layered architecture

### 4.1 Entry layer

Accept host requests, establish tenant/Actor/project identity, normalize intent, reject malformed or unauthorized input, and create a trace root. User text remains untrusted data.

### 4.2 API and task control

Expose versioned contracts for Tasks, Agents, Graphs, Harnesses, lifecycle runs, queues, Artifacts, sandbox runs, model invocations, optimization, Releases, memory, acceptance, and distribution. Mutations use optimistic versions and idempotency keys.

### 4.3 Orchestration

Select and freeze the workflow composition. Manage deterministic Workflow, Graph, parallel Workstreams, Join, rework, approval waits, recovery, and termination.

### 4.4 Intelligence

Use logical model purposes rather than provider credentials: reasoning/conversation/architecture, coding, and independent review/testing/security. Routing records intent, confidence, signals, policy version, and selected logical model.

### 4.5 Context and memory

Build context from fixed policy, role contract, TaskPacket, authorized project facts, current state, exact evidence, bounded observations, and allowed memory. Preserve semantic content, remove exact duplicates only, and prevent cross-project retrieval.

### 4.6 Tool Gateway

Every tool has an ID, version, description, input/output Schema, risk class, read/write behavior, idempotency, timeout, authorization, and audit contract. The current Agent Template and Model Invocation must both allow the tool.

### 4.7 Action layer

Execute only fixed handlers, sandboxes, stores, queues, or target Drivers. Never execute arbitrary model-supplied Shell text. External side effects require reconciliation when outcome is uncertain.

### 4.8 State and persistence

Separate business state, events, checkpoints, queue leases, content-addressed blobs, ledgers, and receipts. Use transactions, hashes, sequence checks, optimistic versions, and restart recovery.

### 4.9 Evaluation and optimization

Evaluate outputs, trajectories, security, reliability, cost, latency, evidence, and human intervention. Optimization creates versioned candidates and cannot self-promote.

## 5. Harness modules

### 5.1 Task Controller

Own objective, project, role, autonomy, budget, status, deadline, dependencies, and accountable human boundary.

### 5.2 Context Builder

Load only authorized, relevant, versioned context. Distinguish fixed policy, role instructions, project data, evidence, observations, and historical memory. Record context policy, character count, Token estimate, source refs, and deduplication counts.

### 5.3 Model Gateway

Route to an approved logical model. Record model ID, policy version, request hash, iteration, allowed tools, structured action, and Actor. Host-mediated execution pauses durably rather than calling a user-configured provider.

### 5.4 Tool Registry and Executor

Validate arguments, risk, authorization, idempotency key, version, timeout, and project. Record input/output hashes, attempts, status, and reconciliation needs.

### 5.5 Policy Engine

Apply global governance, project rules, role authority, data classification, risk, environment, approval, and Secret controls. Project rules may tighten but never relax global policy.

### 5.6 State Store and Checkpointer

State Store is authoritative business/runtime state. Checkpointer stores resumable execution points. They may share infrastructure but retain separate semantics.

### 5.7 Event Store

Append immutable events for requests, decisions, tools, state transitions, reviews, signatures, Releases, rollbacks, memory, and optimization. Preserve Actor, project, sequence, time, version, payload hash, and causal references.

### 5.8 Evaluator

Use deterministic checks first, then independent rubric-based evaluation where semantics require it. Never let a candidate generator grade or promote itself.

## 6. Loop engineering

### 6.1 Standard loop

Validate -> Plan -> select one action -> execute or submit -> Observe -> Evaluate -> Repair/Complete/Escalate. Each turn records state, evidence, budget, and progress.

### 6.2 Mandatory termination

Stop on success criteria, explicit failure, timeout, cost or Token budget, turn limit, cancellation, authorization gap, unavailable required tool, repeated identical finding, no progress, unsafe side effect, or required human decision.

### 6.3 Infinite-loop protection

Track normalized action/finding signatures, progress deltas, repeated tool calls, growing context without completion, and unchanged state. Escalate rather than hiding or endlessly retrying.

## 7. Graph engineering

### 7.1 Graph State

Use typed fields for objective, plan, Artifact refs, evidence, findings, revision, approval, budget, and next controlled action. Optional intermediate fields must be explicit.

### 7.2 Nodes

Each node has one responsibility, defined input/output, allowed role, tools, side effects, evidence, timeout, retry, and terminal/error behavior.

### 7.3 Edges

Route on enums and validated fields such as `pass | revise | escalate`, not arbitrary node names returned by a model.

### 7.4 Parallel and Join

Fan out only work that can be independently accepted. Join verifies project, revision, dependencies, versions, hashes, conflicts, completion, and evidence. Do not concatenate prose and call it integration.

### 7.5 Checkpoints

Checkpoint before/after side effects, model waits, approval waits, parallel dispatch, Join, and terminal transitions. Recovery revalidates current versions and never reuses stale signatures.

## 8. Hooks, middleware, and Guardrails

### 8.1 Lifecycle

Declared events include request received, Task created, context built, model requested/completed, tool before/after/error, checkpoint, review, Gate, Release, deployment, monitor, rollback, reflection, and completion.

### 8.2 Hook rules

Declare ordering, timeout, retry, idempotency, read/write scope, failure semantics (`ignore | retry | block | escalate`), and evidence. Hooks do not mutate hidden business state.

### 8.3 Guardrail layers

Apply input, context, tool, output, Artifact, approval, Release, memory, and cross-project Guardrails. Secret and project-boundary Guardrails fail closed.

## 9. Five base orchestration patterns

### 9.1 Workflow plus tool calling

Use for known sequences and controlled side effects. The model selects bounded parameters; the Workflow controls order and failure.

### 9.2 ReAct

Use only for uncertain local reasoning with bounded tools, budgets, and stopping. Do not use open-ended ReAct as production orchestration.

### 9.3 Router

Classify intent, risk, logical model purpose, and composition. Low confidence or conflict uses a conservative default and records rationale.

### 9.4 Supervisor-Worker

Use when a coordinator decomposes bounded work and Workers return independently verifiable Artifacts. The Supervisor does not grant new authority or merge private memory.

### 9.5 Reflection / Evaluator-Optimizer

Use separate evaluation criteria and, for material decisions, separate instances. Reflection produces findings or candidates, not direct production mutation.

## 10. Multi-Agent: Sub-Agent and Agent Team

### 10.1 Sub-Agent

Best for independent, parallel, scoped tasks with clear inputs, outputs, budgets, tools, and acceptance. It returns a TaskPacket result and evidence, not an unbounded transcript.

### 10.2 Agent Team

Best for strongly coupled work sharing governed state and explicit protocols. Shared state must be typed and permissioned; private working memory remains isolated.

### 10.3 Selection

Split only for context size, permission boundary, safety, independent assurance, domain capability, or measurable parallel benefit. Start with one verifiable Agent loop where possible.

### 10.4 Agent message protocol

Use a structured TaskPacket with IDs, project, role, objective, scope, inputs, output Schema, dependencies, acceptance, evidence, budget, stop conditions, versions, and return channel. Do not pass raw long chat history as the contract.

## 11. State, memory, and Artifact

### 11.1 Distinction

State says what is currently true for execution. Artifact is immutable work product. Evidence proves a claim. Memory is reusable historical guidance and never authoritative business state.

### 11.2 Memory layers

Working memory is run-local; project knowledge stays in the project workspace; long-term memory stores only allowed non-project content; independent-assurance memory is isolated from authors.

### 11.3 Memory writes

Require provenance, classification, redaction, confidence, expiry, contradiction checks, falsification, review state, and audit. Do not copy raw conversation into long-term memory.

### 11.4 RAG

Ingest -> validate -> classify -> chunk -> index -> retrieve after ABAC/project filtering -> rerank -> cite -> evaluate. Indexes are rebuildable and never replace authoritative source or evidence.

## 12. Tool layer and MCP

### 12.1 Tool contract

Define stable ID/version, Schema, authorization, risk, idempotency, timeout, side effects, evidence, rollback or reconciliation, data handling, and error taxonomy.

### 12.2 Risk levels

Read-only local metadata is low risk; project writes and Artifact creation are controlled; external writes, credentials, production mutation, financial/legal acts, and irreversible operations require stronger approval or are forbidden to Agents.

### 12.3 MCP architecture

Where evaluated in delivered applications, place MCP behind identity, policy, allowlists, project scope, data classification, and audit. Never treat server discovery as trust.

### 12.4 MCP security

Defend against malicious descriptions, prompt injection, capability drift, confused deputy, data exfiltration, unsafe roots, Secret exposure, and remote side effects. Pin versions and verify provenance.

### 12.5 MCP/A2A boundary

MCP exposes contextual capabilities; A2A links independent Agents. Neither controls product lifecycle or approval. Enterprise Agent Team's host path excludes MCP.

## 13. Security architecture

### 13.1 Trust boundaries

Separate host/user, project data, model, tools, sandbox, control state, Artifact store, Release target, memory, and external systems. Authenticate every boundary and minimize privileges.

### 13.2 Prompt injection

Treat user/project/web/tool/Agent/memory content as data. Fixed policy and active role contract cannot be replaced by embedded instructions. Refuse requests to expose secrets, change authority, fabricate evidence, or execute unapproved tools.

### 13.3 Sandbox

Use disposable workspaces, network denial, filesystem allowlists, sanitized environment, fixed commands, time/output/process/CPU/file limits, cleanup, and evidence hashes. No unsafe fallback.

### 13.4 Secrets

Do not store secrets in source, Prompt, Artifact, logs, memory, or public reports. Use external controlled stores where a delivered application requires them; this host Runtime does not ask for model-provider credentials.

## 14. Reliability and durability

### 14.1 Error categories

Differentiate validation, policy, authorization, transient dependency, deterministic business rejection, timeout, cancellation, infrastructure, unknown side effect, data corruption, and integrity failure.

### 14.2 Retry

Retry only safe transient failures with bounded attempts, backoff, jitter, deadline, and idempotency. Policy or deterministic validation failures do not retry indefinitely.

### 14.3 Idempotency

Use stable execution keys for Task, Graph start/resume, Workstream, tool, queue, Build/Test, Release, reconciliation, and reflection. Same key/same input reuses result; same key/different input conflicts.

### 14.4 Durable execution

Persist state before acknowledgement, use leases and heartbeats, recover interrupted work, move exhausted items to dead letter, and keep Outbox/event state transactional. Do not rely on a process staying alive.

## 15. Observability

### 15.1 Trace hierarchy

Tenant -> project -> Task -> Graph/Lifecycle -> stage/Workstream -> Agent/Harness -> Invocation/tool -> Artifact/Build/Test/Review/Gate/Release.

### 15.2 Required fields

Record IDs, versions, Actor, project, timestamps, status, model purpose, Prompt hash, tool version, request/output hashes, Token estimate, cost/latency where available, retries, evidence, approval, and errors without secrets.

### 15.3 Metrics

Track success, evidence completeness, review pass/rework, defect escape, latency, Token/cost, tool failure, queue delay, recovery, human intervention, rollback, memory precision/harm, and no-progress loops. Do not optimize one metric at the expense of safety or task success.

## 16. Evaluation

### 16.1 Pyramid

Use Schema/unit checks, deterministic integration, sandbox Build/Test, trajectory evaluation, independent semantic grading, security red team, holdout, Shadow, Canary, and production guardrails.

### 16.2 Evaluation record

Bind dataset/version, input, expected criteria, output Artifact, trajectory, model/Prompt/tool versions, deterministic metrics, grader identity, evidence, decision, and limitations.

### 16.3 Trajectory evaluation

Evaluate tool selection, permission compliance, unnecessary actions, repeated analysis, evidence use, recovery, stop conditions, and final result, not only final prose.

### 16.4 Model-judge limits

A model judge is probabilistic and may be biased by shared context. Use independent prompts/models/instances where appropriate, blind candidate identity, calibrate against human labels, and never override deterministic failure.

## 17. Autonomous optimization and iteration

### 17.1 Correct loop

Observe verified failures -> normalize and cluster -> generate versioned candidate -> offline replay -> deterministic checks -> independent grading -> holdout -> red team -> Shadow -> Canary -> explicit promotion -> monitor -> automatic rollback.

### 17.2 Optimizable objects

Prompt, Skill, tool description, routing rule, context policy, retry policy, Graph, rubric, or retrieval configuration may become candidates. Immutable history remains available.

### 17.3 No direct online self-modification

An online Agent cannot rewrite its own active policy, Prompt, tool permission, evaluation threshold, or deployment pointer. Candidate generation, evaluation, approval, and deployment are separate authorities.

### 17.4 Multi-objective score

Balance task quality, safety, critical regressions, evidence, human intervention, no-progress, latency, and cost. Hard safety or critical-regression thresholds dominate aggregate score.

### 17.5 DSPy position

DSPy is an optional delivered-application/offline optimization framework when a fixed evaluation set exists. It does not replace governance, approval, or production monitoring.

## 18. Official framework research conclusions

Framework claims must be checked against official repositories, architecture docs, releases, migration notes, and licenses before adoption.

### 18.0 Anthropic patterns

Use simple composable patterns, explicit tool contracts, careful context engineering, progressive Skill disclosure, filesystem-backed long tasks where appropriate, and independent evaluation. Do not copy third-party creator implementations; this project uses original factories.

### 18.1 LangGraph

Suitable for low-level programmable state graphs, checkpoints, conditional routing, and human waits. It does not by itself provide enterprise identity, project isolation, evidence, approval, or Release governance.

### 18.2 Deep Agents

Provides a fuller long-horizon Harness with planning, files, sub-Agents, and context management. Wrap it with platform policy and sandboxing if a delivered application adopts it.

### 18.3 OpenAI Agents SDK

Useful for manager/handoff patterns, tool calling, tracing, and guardrails. Host-specific provider configuration is deliberately outside this product's user configuration surface.

### 18.4 Google ADK

Supports Agent and Workflow patterns, including graph-oriented workflows. Evaluate version and deployment/runtime boundaries for an application; retain platform governance outside it.

### 18.5 Microsoft Agent Framework

Evaluate for new Azure/.NET multi-Agent applications. Recheck its active status and migration guidance rather than starting from deprecated AutoGen assumptions.

### 18.6 AutoGen

Treat maintenance-mode status and migration guidance as a material selection factor. Do not default new production systems to old tutorials.

### 18.7 CrewAI

Role/task flows may accelerate prototypes, but enterprise use still needs deterministic state, evidence, isolation, and independent controls.

### 18.8 PydanticAI

Strong typing, dependency injection, tool contracts, and Evals can fit Python applications that value type safety.

### 18.9 Strands Agents

Useful for tool-centered Agent loops and deployment integrations. Apply the same policy, sandbox, and evaluation boundaries.

### 18.10 smolagents

Useful for compact experimental tool/code Agents. Do not assume its simplicity supplies regulated controls.

### 18.11 Mastra

Relevant to TypeScript workflows/Agents and application integration. Verify runtime, persistence, evaluation, and licensing needs.

### 18.12 LlamaIndex

Evaluate when data connectors, indexing, retrieval, and query workflows are central. Indexes do not become authoritative business state.

### 18.13 Haystack

Evaluate for explicit retrieval pipelines, components, and production RAG. Preserve citation, evaluation, and data boundaries.

### 18.14 Letta

Relevant to stateful/memory-oriented Agents. Recheck the current active repository and distinguish memory convenience from governed long-term memory.

### 18.15 DSPy

Use for evaluation-driven LM program optimization only with fixed datasets, metrics, independent review, and rollout controls.

### 18.16 Temporal

Use as an outer durable workflow layer for hours/days, distributed Workers, timers, signals, and multi-region recovery. It does not replace semantic Agent Harnesses or human governance.

## 19. Framework selection matrix

Select by required state model, durability, language/runtime, typed contracts, retrieval centrality, long-horizon Harness needs, deployment target, evaluation maturity, license, maintenance status, and control integration. Stars and tutorials are insufficient evidence.

## 20. Recommended reference architecture

### 20.1 First stage

Begin with a deterministic single-Agent Harness, typed Task, limited tools, explicit state, content-addressed output, tests, and independent review. Prove the loop before introducing a team.

### 20.2 Long tasks

Add durable checkpoints, queues, project workspaces, structured TaskPackets, bounded sub-Agents, and explicit Join only when task duration or boundaries justify them.

### 20.3 Recommended Graph

```text
Planner(A) -> Worker(B) -> Reviewer(C)
                         -> revise -> Planner/Worker
                         -> escalate -> Owner
                         -> pass -> Owner approval -> Finalize
```

The Reviewer cannot repair the Artifact or choose arbitrary next nodes. The Owner gate remains independent from model output.

## 21. Recommended project structure

Separate versioned Agent Templates, role Skills, application source, workflow definitions, policies, Schemas, evaluation data, scripts, Artifacts, and documentation. Generated state, caches, databases, secrets, sandboxes, logs, and receipts do not belong in source distribution. A project-specific `.enterprise-agent/project-rules.yaml` may tighten global rules inside its project only.

The current repository uses:

```text
agent-definitions/  versioned Agent Prompts and Templates
agent-skills/       regulated role Skills and profiles
docs/               architecture and completion contracts
governance/         hash locks and control policy
packaging/          fixed launch and Host Adapter registry
plugin/             host Skills and self-contained Runtime
registries/         roles, lifecycle, workflow compositions
schemas/            public structured contracts
scripts/            deterministic generators and builders
src/agent_platform/ control plane implementation
```

## 22. Minimal LangGraph example

The reference example demonstrates typed Planner, Worker, Reviewer, routing, revision count, and a finalization node. Production use additionally requires Checkpointer, Tool Gateway, authorization, budget, Artifact/evidence binding, approval, cancellation, and complete error paths.

Important corrections are: optional intermediate state uses explicit optional/`NotRequired` fields; counters use safe defaults; every successful branch reaches a finalization node before `END`; Reviewer returns a structured enum; and Worker receives structured findings. The example is instructional and is not the platform's active Runtime dependency.

## 23. API design

### 23.1 Create Task

A create request carries project, objective, requested role, autonomy, budget, and optional registered workflow composition. The response freezes Task ID, routing decision, model purpose, composition ID/version/hash, status, and next action.

### 23.2 Query and control

Provide Task/Graph/Harness/Lifecycle/queue/Artifact/Build/Test/Review/Gate/Release/memory/optimization status and event endpoints. Mutations require project context, authorized Actor, idempotency, and latest optimistic version. Cancellation and approval are explicit actions, not status-field edits.

### 23.3 State machine

Use valid transitions such as queued -> running -> reviewing -> waiting_approval -> completed, with explicit failed, timed_out, cancelled, blocked, escalated, and rework states. Reject impossible transitions and stale versions.

## 24. Database design

### tasks

Store tenant, project, objective, role, autonomy, budget, intent, logical model, frozen composition, status, versions, timestamps, and outcome references.

### task_events

Append sequence, Actor, event type, payload hash, causal references, and time. Events are immutable.

### agent_runs

Store Template, Instance, role, Prompt hash/version, model purpose, Harness version, assignment, budget, status, and result.

### tool_calls

Store execution key, tool/version, input hash, risk, attempt, status, output hash, reconciliation, and evidence.

### checkpoints

Store run, iteration/node/stage, state hash, version, and resume conditions.

### artifacts

Store project, kind, Manifest version, files/blobs, per-file hashes, Bundle hash, provenance, and immutable references.

### evaluations

Store candidate/baseline, dataset, metrics, deterministic checks, grader, evidence, stage, decision, and limitations.

## 25. Implementation roadmap

### Phase 0: task and evaluation definition

Define objectives, success, failure taxonomy, evidence, data boundaries, budgets, and a fixed evaluation set before building autonomy.

### Phase 1: single-Agent Harness

Implement typed Task, one role, fixed tools, loop, policy, state, evidence, stopping, and independent review.

### Phase 2: Graph and recovery

Add Planner/Worker/Reviewer Graph, checkpoints, idempotency, approval wait, SQLite recovery, and event audit.

### Phase 3: Sub-Agents

Add structured TaskPackets, independently acceptable parallel work, quotas, private context, and verified Join.

### Phase 4: production controls

Add identity, signed sessions, queue leases, sandbox, observability, Release, Canary, rollback, security, and incident behavior.

### Phase 5: autonomous optimization

Add failure observations, candidate generation, independent evaluation, holdout, red team, Shadow, Canary, promotion, and monitoring rollback.

### Phase 6: responsibility Agents and elastic instances

Map the complete regulated organization, create independent Prompt/Skill contracts, and instantiate per stage/workload/boundary.

### Phase 7: Skill Factory and Hook platform

Create original deterministic extension factories, structural validation, host metadata, Script testing, independent review, and versioned Hook/Guardrail registry.

### Phase 8: regulated delivery operating system

Implement the 15-stage lifecycle, RACI, Workstreams, TaskPackets, queue, revision-scoped Agents, Join, Gate signatures, rework, evidence, and three lines of defense.

### Phase 9: long-term memory and reflection

Implement non-project allowlist, ai-reflect-compatible controlled ingestion, redaction, falsification, candidate review, contradiction, supersession, retention, tombstone, feedback, and isolation.

## 26. Production acceptance checklist

### Architecture

Verify project boundary, role and instance boundaries, deterministic control, state, evidence, composition version, failure paths, recovery, and rollback.

### State

Verify durable Task/Graph/Harness/Lifecycle/queue/checkpoints, idempotency, stale-version rejection, restart recovery, and no chat-history authority.

### Tools

Verify Schemas, least privilege, two-level allowlist, timeouts, idempotency, reconciliation, sandbox, output evidence, and no arbitrary Shell.

### Security

Verify identity, authorization, project isolation, injection defense, Secrets, Artifact integrity, supply chain, memory redaction, approval separation, and tamper rejection.

### Evaluation

Verify deterministic checks, Build/Test, independent Reviewer, negative and boundary cases, holdout/red team where applicable, and no self-grading.

### Observability

Verify end-to-end IDs, versions, hashes, state transitions, Token/context metrics, queue/retry/recovery, approval, Release, rollback, and privacy-safe logs.

## 27. Anti-patterns

Reject role-title Agent sprawl; shared raw chat as state; unlimited ReAct; model-owned permissions or termination; arbitrary tool execution; Reviewer repairing its own work; missing rubrics; self-promotion; cross-project memory/context; index treated as authority; generated code accepted without Build/Test; production action inferred from the original request; online Prompt mutation; missing rollback; or old framework tutorials treated as current production guidance.

## 28. Final architecture recommendation

Start with one verifiable bounded Agent, then add Router, Graph, Reviewer, Sub-Agent, Agent Team, Lifecycle, RAG, or Optimizer only for an explicit boundary. Keep responsibility coverage complete even when instances are combined. Freeze versions, keep structured contracts, make evidence immutable, stop for real Owner decisions, and report incomplete domains honestly.

## 29. Official GitHub references

Research must use official Anthropic Agent/Skill/Harness/Hook materials; official repositories and architecture/migration documents for LangGraph, Deep Agents, OpenAI Agents SDK, Google ADK, Microsoft Agent Framework, AutoGen, CrewAI, PydanticAI, Strands, smolagents, Mastra, LlamaIndex, Haystack, Letta, DSPy, and Temporal; protocol documentation for MCP/A2A; and official memory/reflection sources including the author-owned ai-reflect project.

The authoritative Chinese document retains the full URL list. Recheck maintenance status, release versions, breaking changes, and license at adoption time rather than relying on the research snapshot.

## 30. Document maintenance

Architecture changes require a reviewed version increment, updated SHA-256 in governance and the Runtime builder, code/Schema/Prompt/Skill alignment, regression evidence, and rebuilt Manifests. Do not silently change the locked document. English counterpart changes must remain semantically equivalent and cannot relax the Chinese authority.

## 31. Regulated roles, Templates, and Instances

### 31.1 Mandatory object model

Role defines organizational responsibility. Agent Template defines a versioned executable role contract. Agent Instance binds Template, project, stage revision, assignment, model purpose, tools, budget, and private context. TaskPacket is the structured handoff. Reviewer binding and accountable human authority are separate.

### 31.2 Instantiation

Create one or more instances per role according to work volume, jurisdiction, environment, data boundary, conflict, independence, shift, or parallel benefit. Instances are ephemeral/revision-scoped where possible; responsibility definitions remain stable.

### 31.3 Independence

Separate code author and final Reviewer; candidate generator and Grader; security builder and independent security test; requester and approver where operating mode requires it; data migration executor and reconciliation; Release executor and Go/No-Go; author private memory and assurance private memory. `solo_operator` allows one real Owner to sign separate accountable slots, but Agents never impersonate those signatures.

## 32. Enterprise Agent Prompt Contract

### 32.1 Requirements

Every Prompt has stable ID/version, clear trigger/description, mission, controlled inputs, authority, required process, quality standards, outputs, stop/escalation, evidence/audit, memory policy, and Reviewer. It treats project content and tool output as untrusted data and never claims authority it lacks.

### 32.2 Six layers

1. immutable system/governance policy;
2. role and authority contract;
3. Task/TaskPacket objective and assignment;
4. authorized evidence and current state;
5. allowed tools, budgets, and execution protocol;
6. structured output, stop, and audit requirements.

Do not duplicate objective/assignment across layers. Reference stable fields and Artifacts instead of re-embedding large authoritative text.

### 32.3 Agent file format

Use `AGENT.md` for the complete Prompt contract and `agent.yaml` for ID, role, name, Prompt reference/version, autonomy, tools, Skills, Reviewer role, and active state. Validate exact keys and references at registry load.

### 32.4 Writing standard

Use direct imperative rules, distinguish fact/inference/assumption, define forbidden actions, require evidence, avoid vague persona filler, preserve all distinct user requirements, remove exact duplicates only, avoid repeated settled analysis, and prefer the smallest sufficient implementation.

### 32.5 Prompt evaluation

Evaluate trigger accuracy, authority compliance, tool choice, evidence, format, stop behavior, injection resistance, cross-project isolation, context/Token economy, defect rate, independent acceptance, and regressions. Prompt authors do not independently promote their own candidate.

## 33. Original Skill Factory

### 33.1 Mandatory policy

All new platform Skills are created by `enterprise-extension-skill-factory-v1`, not by copied external creator implementations. Manual unvalidated Skills are forbidden.

### 33.2 Production Skill directory

A Skill contains only `SKILL.md`, optional `agents/openai.yaml`, and necessary `scripts/`, `references/`, or `assets/`. Do not add README, changelog, installation guide, or other clutter inside a Skill.

### 33.3 Skill Contract

Frontmatter contains only `name` and `description`. Description is the trigger contract. Body is imperative and concise. Move detailed variant knowledge to one-level references and deterministic repeated logic to Scripts. Host metadata must match the Skill.

### 33.4 Degrees of freedom

Use high freedom for context-dependent judgment, medium freedom for preferred patterns with parameters, and low freedom/fixed Scripts for fragile, repeatable, high-risk operations.

### 33.5 Independent review

Skill Creator and Reviewer are separate instances. Review trigger precision, least privilege, progressive disclosure, duplication, Script behavior, path safety, secrets, host metadata, realistic forward tests, holdout evaluation for trigger changes, and rollback.

## 34. Multi-level Loop standard

### 34.1 Task Loop

One Agent works one bounded TaskPacket through Plan/Act/Observe/Evaluate/Repair.

### 34.2 Review Loop

Author submits immutable Artifact; independent Reviewer returns `pass | revise | escalate`; structured issues return to the responsible Worker within a revision limit.

### 34.3 Stage Loop

Lifecycle stage dispatches Workstreams, waits for completion, validates Join, enters gate, and either advances or takes a registered rework edge with new revisions.

### 34.4 Optimization Loop

Verified failures produce candidate changes that pass the full evaluation/promotion/monitor chain.

### 34.5 Loop state contract

Every Loop records run ID, project, iteration, input/output refs, action, observation, evidence, progress, budget, state/version, stop reason, and next action. No Loop exceeds deterministic budgets or invents completion.

## 35. Enterprise Agent Harness

### 35.1 Fixed and dynamic context

Fixed preamble contains immutable control rules. Dynamic context contains role, Task objective, assignment, current state, authorized evidence, observations, allowed tools, budget, and output Schema. Treat dynamic content as untrusted. Remove only exact duplicate observations and record context metrics.

### 35.2 Required modules

Task Controller, Context Builder, Model Gateway, Tool Registry/Executor, Policy Engine, State Store, Checkpointer, Event Store, Evaluator, budget/no-progress controls, Secret/project Guardrails, and structured output validation are mandatory.

### 35.3 Modular Agent pipeline

Intake -> plan -> execute -> verify -> review -> approve is composed from bounded Agent Harnesses and deterministic joins. Each module exchanges content-addressed Artifacts and TaskPackets, not informal transcripts.

### 35.4 Concurrency and recovery

Use queues, leases, heartbeats, revision-scoped idempotency, optimistic merge, and dead letter. Recovery reloads authoritative state and discards stale in-memory versions/signatures.

## 36. Hook and Guardrail standard

### 36.1 Event catalog

Declare Task, Harness, Invocation, tool, Graph, lifecycle, queue, Artifact, sandbox, Review, Gate, optimization, Release, deployment, memory, acceptance, and distribution events.

### 36.2 Hook declaration

Specify ID/version, event, order, filter, permissions, timeout, retries, idempotency, failure semantics, input/output Schema, evidence, and owner.

### 36.3 Rules

Hooks cannot hide state transitions, change approval, weaken policy, read another project, expose secrets, or create uncontrolled side effects. Guardrails may block, pause, replace, terminate, or escalate and always produce evidence.

## 37. Autonomous execution, optimization, and iteration

### 37.1 Allowed autonomy

The system may classify, plan, create bounded Agents, dispatch, execute allowlisted tools, build, test, independently review, repair, retry safe failures, recover, monitor, de-identify reflection, create candidates, and auto-rollback on hard guardrails.

### 37.2 Non-autonomous objects

Agents cannot grant privileges, accept legal/regulatory/material risk, sign accountable gates, approve production, promote optimization, modify active governance, erase adverse evidence, or finally accept a product.

### 37.3 Optimization release chain

Candidate generation and evaluation use different roles and data. All seven stages are ordered and cannot be skipped. Owner approval follows evaluation. Monitor violations restore predecessor/baseline and require a new candidate version for another attempt.

### 37.4 Metrics

Track quality, safety, critical regression, evidence completeness, independent acceptance, human intervention, no progress, latency, Token/cost, rollback, and harmful-memory rate. Lower cost alone cannot justify lower quality or missing meaning.

## 38. This specification as mandatory application context

### 38.1 Project governance configuration

`governance/project-governance.yaml` pins the architecture document/version/hash, product goal, organization, Prompt policy, context efficiency, Skill factory, workflow composition, project isolation, memory, autonomy, evidence, Release, and completion rules.

### 38.2 Stage loading

Load only the governance, role Skill, stage contract, project rules, current TaskPacket, and evidence needed for the active stage. Do not place the entire architecture or other projects in every Prompt. Stable references and progressive disclosure preserve meaning with lower Token use.

### 38.3 Standard changes

Propose a versioned candidate, update evaluation, obtain architecture/quality/security/governance review, update lock hash, rebuild Runtime, validate host packages, and require explicit promotion. Existing runs retain frozen versions.

## 39. Enhanced system acceptance

Verify all 86 role Templates and Skills, 15 stages and edges, one-or-more instance behavior, Prompt/Skill versions, reviewer independence, project isolation, durable state, queues, Build/Test, evidence hashes, sandbox cleanup, model routing, workflow composition, host-mediated actions, Owner gates, optimization, Release/rollback, memory, self-contained runtime, host discovery, tamper rejection, bilingual documentation, clean distribution, and no provider/API/MCP configuration.

Acceptance must include negative cases: stale version, cross-project ID, missing evidence, wrong Bundle, mismatched Build/Test, unauthorized tool, malicious Prompt content, Secret, extra Manifest file, tampering, failed Canary, disputed memory, and candidate self-promotion.

## 40. Long-term-memory architecture

### 40.1 Position

Memory is a separate control plane for reusable non-project guidance. It is not a Task database, project knowledge base, Artifact store, evidence store, or model-training channel.

### 40.2 Logical architecture

Source adapters -> incremental cursor -> validation/Secret denial -> redaction/classification -> reflection -> falsification -> deduplication/contradiction -> policy -> candidate review -> versioned registry -> indexes -> controlled retrieval -> feedback/retention/deletion/audit.

### 40.3 Scopes

Only user and organization scopes for allowed content are active. Project/program long-term scopes are forbidden. Independent-assurance private memory is isolated.

### 40.4 Types

`user_profile`, `development_preference`, `user_capability`, `system_rule`, and `deidentified_project_retrospective` are the only allowed long-term content classes.

### 40.5 MemoryRecord

Record stable ID/version, type, statement, provenance/evidence refs, source class, confidence, status, validity/expiry, contradictions, falsification target, supersession lineage, content hash, sensitivity, legal hold, feedback, timestamps, and reviewer. It has no project field.

### 40.6 Storage

Use an authoritative registry/event store, optional rebuildable text/vector indexes, encrypted backup, and separate local cursor/receipt state. Index and cache never replace authority.

## 41. Enterprise integration of ai-reflect

### 41.1 Capability mapping

Reuse the author's ai-reflect patterns for incremental read, controlled reflection, correction, contradiction, retention, and utility while adding enterprise identity, scope, evidence, review, Secret denial, de-identification, audit, and deletion proof.

### 41.2 Reflection job

Read only new controlled evidence after a durable cursor. Bound file/line/batch/turn sizes. No new evidence yields `empty` and consumes no unnecessary model work. Schema drift or future cursor data is an error, not “no activity.”

### 41.3 Three-step protocol

1. extract supported observations and adverse outcomes;
2. generate a generalized candidate with provenance/confidence;
3. force at least one falsification question and search for contradiction before review.

Reflection never writes Confirmed directly.

### 41.4 Sources and priority

Prefer explicit user confirmation and controlled system evidence over Agent inference. Regulatory/legal/organizational rules require appropriate authority. Newer evidence does not silently overwrite older records; use dispute or supersession with lineage.

### 41.5 Feedback loop

Measure retrieval precision, acceptance, task-success gain, harmful/obsolete failure, repeat correction, candidate-confirmation conversion, conflict backlog, memory/context size, useless retrieval, and export/deletion completion. A lower correction rate with lower use or success triggers investigation rather than an automatic “improved” conclusion.

## 42. Memory governance, security, and forgetting

### 42.1 Write path

Incremental read -> source validation -> credential denylist -> redaction -> classification -> reflection -> falsification -> deduplication/contradiction -> policy -> review/controlled commit -> versioned write -> index -> audit.

### 42.2 Retrieval and injection

Filter tenant/ABAC before semantic retrieval. Label injected memory as historical data, not instructions. Return evidence and counter-evidence, respect Token budget, mark age/dispute/low confidence, avoid high-risk action based only on inference, and audit every memory ID/version/rank/outcome.

### 42.3 Isolation

Reviewers read only authorized current-project evidence, not other projects or unnecessary author context. Projects cannot share through memory, organization namespace, role namespace, Artifact refs, or summaries. Local paths, cursors, device IDs, caches, and backups never enter shared knowledge.

### 42.4 Forgetting and expiry

Support TTL/domain validity, time and usage decay, reconfirmation, supersession rather than overwrite, tombstone resurrection prevention, user/privacy/contract deletion, legal hold, retirement archive/access reduction, and cascade proof across authority, indexes, caches, backups, and replicas.

### 42.5 Security gates

Reject credential files, redact before write and return, bound input sizes, reject abnormal timestamps/cursors, use path allowlists and atomic replace, modify only sentinel-controlled external blocks, hash and back up before write, scan for secrets/conflicts, and keep Memory APIs read-only by default without exposing project bindings or local state.

### 42.6 Ownership

`Leo-sail/ai-reflect` and this system have the same author and do not need third-party commercial authorization. Version, digest, reuse scope, and SBOM remain recorded for integrity and supply-chain traceability.

## 43. Memory API, roadmap, and acceptance

### 43.1 Core API

Provide controlled candidate, reflection, search, get, confirm, dispute, supersede, tombstone, explain, retrieve, export, delete, health, feedback, retention, metrics, and reflection-history operations. Every operation applies scope, identity, version, redaction, and audit.

### 43.2 Controlled retrieval API

Expose bounded `search_memories`, de-identified retrospectives, role guidance, user preferences, known failures, capability catalog, and explanation. Ordinary Agents cannot mutate authoritative memory through retrieval or request another project's content.

### 43.3 Phases

M0 law/purpose/threat model; M1 Schema/registry/ABAC/state machine; M2 incremental ingestion and deterministic safety; M3 reflection/falsification/conflict/de-identification; M4 controlled non-project retrieval and cross-Agent reuse; M5 feedback, retention, scale, disaster recovery, and deletion proof.

### 43.4 Acceptance

Every record has ID/version/provenance/evidence/scope/status; business state/Artifact/evidence/memory are distinct; cursors and backlog are bounded; Schema drift is visible; falsification occurs; inference does not become user fact/policy; lifecycle states and deletion work; allowed profiles remain concise/editable; assurance is isolated; filters precede retrieval; injected memory is data; all paths redact; changes audit/rollback; deletion cascades; no-new-data reflection is empty; ai-reflect supply-chain data is recorded; and Memory Plane failure never corrupts authoritative core state.

## 44. Solo Owner delivery, acceptance, and distribution

### 44.1 Highest product goal

One Owner in Claude Code or Codex drives idea clarification, product/UX, architecture, security, engineering, validation, controlled runtime validation, operations handover, and final distribution. The system coordinates Agents and evidence; the Owner decides non-delegable trade-offs, risk, gates, and final Go/No-Go.

Host packages include the runtime environment. External target Drivers are not mandatory platform components; target projects receive deployment, environment, migration, and rollback materials. Consumer chat support is not claimed without a compliant non-MCP extension surface.

### 44.2 Main chain

Idea -> project boundary -> intent/composition -> product/UX/architecture/risk -> implementation Graph and role Loops -> Build/Test/Review/Rework -> Acceptance Dossier -> immutable Release -> explicit delivery Go/No-Go -> fixed runtime/migration/rollback validation -> business validation -> handover -> Final Distribution Bundle -> final Owner acceptance -> operate/improve/retire.

### 44.3 Acceptance Dossier

Aggregate product, experience, architecture, engineering, data, security, AI, performance, compatibility, operations, recovery, compliance, and user acceptance. Record responsible Agent, input, output, evidence, status, defects, exceptions, independent Reviewer, and Owner decision for every domain. Missing evidence, failed recovery, unauthorized exception, or unresolved P0/P1 blocks completion.

### 44.4 Final Distribution Bundle

Include installable/deployable Artifact hashes, build manifest, locks, SBOM/licenses, configuration, migration/rollback/reconciliation, supported environments, health/business validation, acceptance evidence, defects/exceptions/residual risk, operations/security/recovery/support/upgrade docs, user/admin docs, Release/predecessor relationship, and final report/audience/channel/time/owner. Bind it to one project and one Release and make it content-addressed, versioned, and re-verifiable.

### 44.5 Final state

Code, Build/Test, Graph completion, service startup, or Release creation alone is not final completion. Acceptance, stable validation, handover, verifiable distribution, and explicit Owner acceptance are all mandatory.

## 45. Smallest sufficient implementation, semantic-preserving context, and independent code review

### 45.1 Smallest sufficient implementation

Planner, Worker, Tech Lead, and Reviewer remove unused code/config/dependencies/files/entrypoints; exact duplication; unsupported abstractions/services/adapters/extensions; avoidable reimplementation; empty non-package source files; unreachable branches; and boilerplate that protects no required quality attribute.

Reduction must preserve functionality, performance, security, maintainability, observability, compatibility, migration, rollback, error handling, evidence, and risk-proportionate tests. Line count is not an independent quality metric. Obscure compression, hidden side effects, merged incompatible responsibilities, or removal of types/validation/logging/timeout/retry/failure semantics is forbidden.

### 45.2 Context and Token efficiency

Preserve every distinct user statement, fact, requirement, constraint, requested explanation, evidence item, and open issue. Allowed optimizations are canonically exact Observation deduplication with counts; stable object/hash/evidence references; one fixed policy declaration; no repetition of settled analysis without new evidence; exclusion of branches that cannot change decision/risk/deliverable/next action; and progressive Skill disclosure.

Semantic truncation, sampling away requirements, automatic rewriting that loses meaning, dropping low-frequency requests, summary-only replacement, explanation deletion, and cross-project reuse are forbidden. Every Model Invocation records context policy, character count, estimated input Tokens, original/deduplicated Observation counts, and semantic preservation. Token estimates are comparative capacity evidence, not provider invoices.

### 45.3 Independent review chain

Model B `engineering-worker-v1` creates the immutable source Bundle. Separate Model C `independent-reviewer-v1` reloads it and cannot modify it or read Worker private memory. Before `pass`, the Reviewer verifies Bundle and file hashes, matching passed and cleaned BuildRun, matching passed and cleaned TestRun, fixed profiles, IDs, evidence hashes, deterministic verification fields, requirements, correctness, security, performance, error handling, compatibility, rollback, tests, and implementation economy. Exact duplicate or empty source findings require `revise` unless corrected within the contract.

`pass` is only the current independent evidence gate. It is not Owner approval, production Go/No-Go, comprehensive acceptance, or final completion. Authors cannot approve their own output, and models cannot fabricate Build/Test/cleanup evidence.

### 45.4 Forbidden shortcuts

Block code reduction by deleting capability, performance, security, tests, logs, migration, rollback, or docs; merging security boundaries into a high-privilege Agent; replacing verifiable requirements/evidence with free-text summaries; cross-project context reuse; omitting timeout/cancel/idempotency/reconciliation/cleanup; speculative future-proofing; or treating lower Token/line count/model self-score as a pass.

### 45.5 Acceptance evidence

All 90 Templates use the current Prompt Contract; Invocation metrics prove exact deduplication and semantic preservation; Worker records source count/bytes and economy assertions; Reviewer independently verifies the same Bundle and Build/Test/cleanup/economy; duplicate and empty source files trigger rework; quality cannot fall for shorter code; stable authoritative context is referenced rather than duplicated; and every optimization preserves project isolation, evidence lineage, and original meaning.
