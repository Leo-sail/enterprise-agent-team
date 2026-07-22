# Solo-Owner End-to-End Product Goal and Final Acceptance Contract

## 1. Highest product goal

One user, acting as the only real Owner in a supported AI coding host, must be able to submit an idea and have the system organize the required Agents, Skills, tools, and nested workflows to produce a mature application, comprehensive acceptance, controlled runtime validation, operational handover, and final distribution.

The user does not assemble or manually coordinate product, design, architecture, engineering, test, security, compliance, release, and operations roles. The system prepares plans, executes work, stores evidence, detects defects, performs rework and retest, creates releases, and monitors outcomes. The user decides non-delegable product trade-offs, risk acceptance, stage gates, production Go/No-Go, and final acceptance.

This is a product-completion contract. Generated code or a process that starts is not equivalent to completion.

## 2. Host boundary

The current executable no-MCP hosts are Claude Code and OpenAI Codex app/CLI or compatible Codex Skill development surfaces. Consumer `claude.ai`, consumer Claude desktop chat, `chatgpt.com`, and ordinary ChatGPT desktop chat do not provide the required official non-MCP extension surface for an arbitrary local Runtime and executable Skill.

Do not relabel Claude Code support as consumer Claude support, Codex support as ordinary ChatGPT support, or weaken the no-MCP requirement for marketing. A future compliant host adds a Host Adapter without copying or weakening Runtime governance.

Supported host packages include the interpreter, standard library, Python dependencies, fixed launcher, and integrity Manifest. Installation and execution do not require user-installed Python, virtual environments, package managers, or project dependencies and do not access a package index.

## 3. Solo-owner experience

```text
Idea
  -> clarify outcome, users, constraints, success
  -> create isolated project and rules
  -> recommend and freeze workflow composition
  -> product/design/architecture/security/delivery planning
  -> real source and infrastructure definition
  -> Build/Test/Review/Repair/Retest
  -> comprehensive acceptance and risk treatment
  -> immutable Release and Final Distribution Bundle
  -> explicit Owner delivery Go/No-Go
  -> fixed local validation, migration, health, rollback
  -> runtime acceptance and operational handover
  -> final acceptance report and distribution record
  -> monitoring, controlled optimization, or retirement
```

The interface may hide coordination complexity, but never risk, evidence, failure, approval waits, or unfinished work.

## 4. Multi-project boundary

Every simultaneous project has an immutable `project_id` and independent workspace, state, Task, Agent Instance, Graph, Harness, queue, Artifact, sandbox, model invocation, Release, deployment, evidence, and rules. Projects cannot directly read, write, hand off, reuse Artifacts, concatenate context, or inject memory across the boundary.

Long-term memory is limited to non-project user information, preferences, capabilities, system rules, and de-identified retrospectives. A completed project's reflection removes identifiers and implementation content before entering independent memory review.

## 5. Comprehensive mature-application acceptance

Every applicable domain requires a verifiable conclusion:

- product: outcome, users, scope, exception paths, acceptance criteria;
- experience: UI, interaction, responsiveness, accessibility, content, critical-task usability;
- architecture: decisions, capacity, dependencies, interfaces, data, failure modes, exit plan;
- engineering: source, Build, unit/integration/end-to-end tests, static checks, dependency locks;
- data: Schema, migration, reconciliation, backup, recovery, retention, deletion;
- security: threat model, least privilege, secrets, dependencies, code, configuration, penetration checks;
- AI: model and Prompt versions, evaluation set, hallucination, overreach, injection, cost, fallback;
- performance: capacity, concurrency, latency, stability, resource budgets;
- compatibility: target systems, browsers, devices, deployment environments, upgrade paths;
- operations: SLO, logs, metrics, traces, alerts, on-call, incident and problem processes;
- recovery: tested restore, rollback, disaster recovery, business continuity;
- compliance: obligations, privacy, licenses, records, audit evidence;
- user acceptance: the real Owner explicitly accepts, rejects, or requests rework.

An inapplicable item records its reason and approver; it is not deleted to manufacture a pass.

## 6. Final Distribution Bundle

Each final distribution creates a versioned, content-addressed package with integrity evidence. It includes verified source or installable artifacts, build manifest, dependency lock, SBOM, licenses, configuration Schema without plaintext secrets, migration/rollback/reconciliation, supported environments, health and resource requirements, Release Manifest and hashes, acceptance evidence, limitations and residual risk, operations/recovery manuals, user/admin/support/upgrade documents, predecessor and rollback relationship, final acceptance report, runtime-validation result, audience, channel, time, and accountable owner.

Source Bundle proves what was built. Release proves what was approved and deployed. Final Distribution Bundle proves what was delivered, to whom, in what form, and with which acceptance and operations materials.

## 7. Delivery and runtime acceptance

The mandatory system boundary is mature application generation, comprehensive acceptance, fixed local runtime validation, operational handover, and final distribution. External Web, container, server, desktop, mobile, or app-store Drivers are target-specific governed extensions. When needed, the distribution package supplies deployment instructions, environment Schema, migration, and rollback materials for the selected platform.

Controlled runtime validation requires explicit Owner delivery Go/No-Go, self-contained environment preflight, forward-compatible migration, executable rollback, technical health checks, business transaction verification, stop conditions, controlled rollback, and immutable binding to the Release and distribution package. `operational` means continuous operation has begun, not that future defects are impossible.

## 8. Final completion decision

A project is finally complete only when lifecycle and rework are complete; all mandatory domains pass or authorized exceptions are accepted; P0/P1 defects are zero; Bundle/Build/Test/Release/runtime evidence agree; the target is healthy and rollback works; the Final Distribution Bundle is verifiable and installable/deployable; operations, support, security, data, and recovery responsibility are handed over; the Owner accepts the final report; no project content entered another project or long-term memory; and post-delivery reflection remains de-identified and candidate-only.

Otherwise the truthful state is in progress, waiting approval, blocked, rework required, deployed pending acceptance, or operational, not finally complete.

## 9. Current implementation boundary

The Runtime implements project isolation, governed Graph/Harness/Lifecycle, role Agents, real source Bundles, fixed sandbox Build/Test, independent review, Release Manifest, loopback Canary, automatic rollback, memory governance, Operational Handover, Final Acceptance Dossier, Final Distribution Bundle, self-contained CPython, and native Claude Code/Codex Skills.

Release acceptance requires rebuilding the Runtime and both host packages from current source; fresh-home installation and idempotent reuse; installed Runtime self-check, ASGI, 86-role/86-Skill/15-stage coverage, OpenAPI, workflow recommendation, real Graph/Build/Test/Review; host and Runtime tamper rejection; and confirmation of no network installation, MCP, provider configuration, credential setting, remote endpoint, or arbitrary startup command.

Claude Code structural package validation is deterministic, but a real logged-in Claude Code session must still validate host discovery in the target release environment when that CLI/login is unavailable on the build machine. Consumer Claude/ChatGPT remains outside the supported boundary.

GitHub push, GitHub Release publication, a concrete application's final acceptance, and external distribution remain explicit Owner actions.

## 10. Mandatory release sequence

1. Rebuild Runtime, interpreter, dependencies, Manifest, and host packages from current source.
2. Verify Runtime self-check, sandbox test runner, offline install reuse, and tamper rejection.
3. Verify Skill/Plugin factories, duplicate-target rejection, path-escape rejection, and content integrity.
4. Run an end-to-end journey in at least one actual installed host through Graph, Build/Test, independent review, and explicit approval wait.
5. Validate discovery, execution, rollback, and distribution for every newly claimed Host or target profile.
6. Have the real Owner review the release dossier and explicitly accept or require rework.

Deterministic contracts and evidence precede additional autonomy at every step.
