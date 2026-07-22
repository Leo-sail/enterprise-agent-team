# 86-Role and 15-Stage Regulated Catalog

## Authoritative source

`scripts/sync_regulated_catalog.py` parses the reviewed operating-model HTML with a restricted JavaScript literal parser and never executes page scripts. The reviewed source SHA-256 is:

```text
8107e01d1e5f25c2703f398fa5e0688eebd3881b07bc8ea666ce8496d16d3b71
```

It generates `registries/core-roles.yaml`, `registries/regulated-lifecycle.yaml`, 86 `agent-definitions/regulated-*` Prompt Templates, and 86 `agent-skills/regulated-*` role Skills created through the original Extension Skill Factory.

## Organization coverage

| Group | Line | Roles |
|---|---|---:|
| Highest governance and accountability | Governance | 12 |
| First line, build | First | 31 |
| First line, operate | First | 16 |
| Oversight and challenge | Second | 12 |
| Independent assurance | Third | 15 |
| Total | | 86 |

Startup requires every responsibility role to have an Agent Template and Skill. It validates the Reviewer, stage references, lifecycle edges, and stage contracts. Compatibility system roles are not counted in the 86-role coverage.

## Lifecycle

Stage codes `00` through `14` cover regulatory applicability; business case and risk appetite; user/process/human-factors discovery; data/privacy/third parties; requirements and controls; UX/UI/accessibility; architecture/threat/continuity; quality and tooling; controlled engineering; independent system/control validation; UAT/training/readiness; migration/reconciliation/recovery; CAB/regulatory Go/No-Go; phased release/Hypercare; and continuous control/revalidation/audit/retirement.

Each stage Workstream receives a revision-scoped Agent Instance, TaskPacket, Task, idempotent queue item, role Harness, candidate deliverable, evidence, and independent Reviewer. Automation may reach only `waiting_gate`; it cannot fabricate an Accountable-role signature or replace the software Bundle Graph's Build/Test/Reviewer/Owner chain.

## Agent and Skill boundary

Every Prompt defines mission, controlled input, authority, process, quality, output, stop/escalation, evidence, and memory policy. Every Skill links to a separate role profile. Roles share deterministic Harness controls and least privilege, while their responsibilities, capabilities, deliverables, interfaces, decision rights, segregation, stages, and Reviewer bindings remain distinct.

`record-role-deliverable` records only a candidate. It requires the current Template role, an authorized lifecycle stage, a secret-safe summary, at least one evidence reference, and the fixed state `candidate_pending_independent_review`.
