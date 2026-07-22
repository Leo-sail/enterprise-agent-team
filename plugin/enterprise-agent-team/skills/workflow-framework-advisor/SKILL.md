---
name: workflow-framework-advisor
description: Analyze a software or AI application goal and recommend the governed combination of Router, deterministic Workflow, Harness Loop, Graph, Supervisor-Worker, Fan-out/Join, independent review, lifecycle, RAG, optimization, approval, and release patterns. Use when deciding which framework types belong at each project stage, how frameworks should nest, which external framework is only a candidate, what workflow and evidence rules apply, or why a simpler composition is safer.
---

# Workflow Framework Advisor

Use `scripts/framework_advisor` to obtain the versioned deterministic recommendation before writing a custom design. Then read `references/selection-rules.md` and translate the structured result into an implementable workflow.

1. Capture the objective, product type, lifecycle duration, state durability, side effects, data sensitivity, regulatory exposure, parallel work, independent acceptance, deployment target, recovery need, and owner approval points.
2. Run the advisor. Preserve the returned composition ID, version, catalog hash, intent confidence, matched signals, nested components, evidence requirements, selection reasons, and alternatives.
3. Start with one bounded Agent Harness. Add a Graph only for conditional cross-role state; add Fan-out/Join only for independently acceptable work; add separate Agents only for context, permission, safety, parallelism, or independent acceptance boundaries.
4. Choose the smallest sufficient framework composition. Do not add a framework, Agent, Loop, memory layer or handoff unless it changes a required control, evidence boundary or measurable outcome.
5. Place Loops inside Harnesses. Keep permissions, schemas, budgets, retry, timeout, checkpoints, termination, approvals, and rollback in deterministic code.
6. Treat named libraries as candidates for the application being delivered. Do not claim they are installed. Evaluate maintenance, license, dependency lock, threat model, operational burden, evaluation plan, rollout, and rollback before adoption.
7. Produce the stage workflow, nesting tree, data and Artifact handoffs, Agent boundaries, framework rules, exception routes, stop conditions, evidence gates, framework candidates, rejected alternatives, and adoption prerequisites.
8. Escalate rather than recommend an unbounded autonomous Loop, self-review, author self-approval, shared cross-project memory, hidden stateful hooks, or a framework that replaces policy and evidence controls.

```text
scripts/framework_advisor --objective <software-or-AI-project-goal>
```

The recommendation is advice, not execution permission, dependency installation, production approval, or proof of end-to-end completion.
