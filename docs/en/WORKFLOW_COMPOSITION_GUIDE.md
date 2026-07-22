# Governed Workflow Composition Guide

## Purpose

The platform does not use one global framework for every objective. Before execution, a deterministic Composition Planner selects a versioned composition from objective, intent, risk signals, autonomy, and independent-verification needs. It freezes the composition ID, version, components, rationale, and catalog hash on the Task, Harness context, and audit event.

Router, deterministic Workflow, Harness Loop, Delivery Graph, Supervisor/Worker, Fan-out/Join, independent Review, Lifecycle orchestration, RAG, Optimizer, Hooks, and Guardrails are separate layers. Models emit bounded semantic actions; deterministic Runtime code retains authority over permissions, state, budgets, queues, evidence, approval, retry, termination, and rollback.

## Use

```text
enterprise-agent-team workflow-recommend --objective "Build and release a large regulated enterprise AI application"
```

The result includes the selected composition, nesting order, active versus candidate Runtime capabilities, execution outline, decision rules, stage plan, evidence requirements, rejected alternatives, adoption prerequisites, external-framework advice, and the catalog SHA-256. `extension-candidate` is advice, not installation or authorization.

`$workflow-framework-advisor` and the fixed Host Client expose the same controlled decision. `auto` selects from the registry; an explicit registered ID is allowed; unknown IDs fail closed.

## Composition catalog

| Objective | Composition | Active nesting |
|---|---|---|
| Conversation and clarification | `conversational-assist-v1` | Router -> Workflow -> Harness Loop -> Guardrails |
| Architecture and ADRs | `architecture-design-v1` | Router -> Delivery Graph -> role Loops -> independent Review -> Owner Gate |
| Code/change/test/review | `engineering-change-v1` | Router -> Supervisor/Worker -> Loops -> Artifact Join -> Sandbox -> Review |
| Large regulated program | `regulated-program-delivery-v1` | Router -> 15-stage Lifecycle -> stage workers -> role Loops -> Join/Assurance -> Release/Canary |
| Security assessment | `security-assessment-v1` | Router -> Threat workflow -> isolated Loop -> security Review -> Risk Owner Gate |
| Evidence and RAG | `evidence-rag-v1` | Router -> RAG pipeline -> Loop -> citation evaluator |
| Production incident | `incident-diagnosis-v1` | Router -> evidence workflow -> diagnosis Loop -> incident Gate -> reflection |
| Controlled optimization | `controlled-optimization-v1` | failure workflow -> candidate Harness -> independent evaluation -> Shadow/Canary/approval/rollback |

## Framework selection

Active Runtime capabilities are local Pydantic contracts, PyYAML registries, SQLite WAL state/queue, content-addressed evidence, macOS sandboxing, and internal Router/Harness/Loop/Graph/Lifecycle/Review/Release/Memory/Optimizer components, including author-owned ai-reflect controls.

External candidates are considered only for the delivered application: LangGraph or Google ADK for application-owned complex state graphs; Temporal for distributed long-lived workflows; PydanticAI for typed Python Agents; Deep Agents or Strands for long-horizon application Harnesses; LlamaIndex or Haystack for retrieval-centered applications; DSPy for offline optimization against fixed evaluations; Microsoft Agent Framework for appropriate Azure/.NET applications.

Before adoption, lock dependencies and licenses, threat-model the integration, preserve sandbox and project boundaries, create evaluations, plan Shadow/Canary, and define rollback. No recommendation grants network, tool, data, or production authority.

## Design rules

1. Define success, evidence, risk, and stopping conditions before frameworks.
2. Use the fewest components and Agents that preserve context isolation, least privilege, independent acceptance, useful parallelism, or segregation of duties.
3. Place cross-role and conditional paths in Graphs; keep bounded iteration inside a Harness Loop.
4. Fan out only independently acceptable work; Join verified Artifacts and versions, not prose.
5. Separate author, Reviewer, Grader, risk acceptor, and release approver instances and private memory.
6. Keep side effects, approval, budget, time, state, and retry under deterministic Workflow control.
7. Treat RAG, reflection, and optimizer output as untrusted data and candidate quality subgraphs.
8. Freeze every composition version and hash across Task, Harness, Artifact, Review, Gate, and Release.
9. Preserve every distinct requirement; exact deduplication is allowed, semantic truncation is not.
10. Prefer the smallest sufficient implementation and reject speculative framework layers.

## Anti-patterns

Do not force every task through one Planner/Worker/Reviewer graph, multiply Agents by job title without a boundary, use Temporal or LangGraph to replace approval/evidence, use unbounded ReAct for production side effects, merge project state for Token savings, let a Reviewer repair its own artifact, optimize against live users without fixed evaluation and rollback, or report a candidate framework as installed.

## Audit and change

`registries/workflow-compositions.yaml` is the authority. Changes require a new version, schema validation, compatibility review, deterministic tests, security and license review, updated user documentation, and an explicit promotion decision. Existing Tasks retain their frozen composition.
