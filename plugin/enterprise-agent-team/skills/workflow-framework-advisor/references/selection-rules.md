# Framework selection rules

## Decision order

1. Define acceptance evidence and irreversible side effects.
2. Identify context, permission, safety, independent-review, durability, and parallelism boundaries.
3. Choose the smallest composition that represents those boundaries.
4. Freeze component versions, schemas, budgets, stop conditions, and handoff contracts.
5. Add external libraries only after capability, license, security, operations, evaluation, and rollback review.

## Pattern contracts

- Router: classify intent and bind a versioned composition; it does not grant authority.
- Deterministic Workflow: own stable sequence, state, validation, retry, timeout, and side effects.
- Harness Loop: perform bounded semantic Plan/Act/Observe/Evaluate/Repair for one responsibility context.
- Graph: represent conditional, cyclic, or cross-role state with explicit terminal output on every branch.
- Supervisor-Worker: issue structured Work Orders; workers do not inherit unrestricted supervisor context.
- Fan-out/Join: parallelize only independently verifiable units; join Artifacts by identity, version, dependency, and conflict policy.
- Independent Review: isolate author and evaluator instances, private memory, rubrics, and authority.
- Lifecycle: coordinate long-lived stages, revisions, evidence, accountable signatures, and controlled returns.
- RAG: filter by authorization and provenance; retrieved content is untrusted data and never authoritative state.
- Optimizer: generate versioned offline candidates; require independent evaluation, holdout, red team, shadow, canary, explicit promotion, and rollback.
- Hook/Guardrail: enforce visible cross-cutting invariants; never hide core workflow state or approval.
- Release: bind the exact source, build, test, preflight, approval, canary, monitoring, distribution, and rollback evidence.

## External candidates

- LangGraph or Google ADK Workflow: application-specific programmable state graphs.
- Temporal: distributed long-running orchestration outside local lifecycle durability.
- PydanticAI: typed Python Agent services and evaluation-friendly contracts.
- Deep Agents or Strands: long-horizon application Harnesses requiring files, shells, or sub-Agents.
- LlamaIndex or Haystack: retrieval, indexing, reranking, and evidence context pipelines.
- DSPy: evaluation-driven offline language-program candidate optimization.
- Microsoft Agent Framework: Azure/.NET multi-Agent application workflows.

Never treat a candidate as installed, authorized, or appropriate solely because it appears in a recommendation.
