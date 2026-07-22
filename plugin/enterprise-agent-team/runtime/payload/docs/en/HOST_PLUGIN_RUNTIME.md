# Local Host Plugin and Runtime Contract

## Goal

Enterprise Agent Team runs directly from Claude Code and OpenAI Codex native Skill surfaces. The fixed Host Client mediates between the active host model and a local verified control Runtime. There is no MCP server, model-provider setup, credential field, remote control endpoint, or arbitrary startup command.

Version `1.5.0` adds native distribution, original factories, workflow advice, host-mediated model actions, Release/Deploy controls, strict project boundaries, semantic-preserving context assembly, smallest-sufficient implementation review, and non-project memory.

## Supported hosts

Codex may load the plugin directory or install the native Skill with `./setup --host codex`. Claude Code may load the plugin directory or use `./setup --host claude`. Native packages are stored under `~/.enterprise-agent-team/host-packages/<host>/<version>-<digest>/` and linked into the host's standard Skill discovery path. Ordinary consumer ChatGPT and Claude chat are not equivalent hosts.

## Host Client commands

The client exposes bootstrap/start/health/stop; project initialization; workflow recommendation; deliver/status/approve/reject; organization/lifecycle/role/stage inspection; lifecycle start, status, dispatch, run-stage, workstream, gate, and rework; model invocation listing/submission and Harness resume; optimization candidate/cycle/evaluation/decision/deployment/monitor; Release create/preflight/decision/deploy/monitor/rollback; memory reflection/search/feedback/dispute/supersession/retention/tombstone/metrics; and completion dossier/handover/distribution operations.

All project commands preserve tenant, Actor, and `project_id`. Every mutation requires the latest optimistic version. Lifecycle work requires current stage code and stage revision. Models can propose one structured action for one pending Invocation; deterministic code validates the tool allowlist and resumes only the matching Harness.

## Local channel and environment

The Host Client uses fixed loopback `http://127.0.0.1:8000`. Users cannot change the address, provider, or credentials. Only local identity/state variables are retained:

```text
ENTERPRISE_AGENT_TEAM_TENANT_ID
ENTERPRISE_AGENT_TEAM_ACTOR_ID
ENTERPRISE_AGENT_TEAM_TOKEN
ENTERPRISE_AGENT_TEAM_STATE_DIR
```

## Immutable bootstrap

`scripts/build_plugin_runtime.py` includes only platform source, locked architecture/product contracts, registries, governance, Agent definitions, Skills, Schemas, fixed launcher, locks, CPython 3.12, test runner, licenses, and offline dependencies. It rejects or omits `.env`, keys, databases, caches, bytecode, symlinks, local state, and forbidden paths.

`runtime-manifest.json` records product version, OS, CPU, Python ABI, every relative file/size/SHA-256, canonical Bundle Digest, locked document hashes, `network_required_at_install: false`, and `mcp_used: false`.

Bootstrap first validates an existing receipt, Manifest, ABI, every file hash, and self-check. An exact environment is reused. Otherwise it revalidates the bundled exact file set, rejects missing/extra/tampered/symlink content, validates platform and ABI, copies atomically into `~/.enterprise-agent-team/runtimes/<version>-<digest>`, runs fixed isolated `runtime_launcher.py --self-check`, writes a receipt, freezes the tree read-only, and atomically updates the current pointer.

`start` accepts only the verified fixed entrypoint and a sanitized environment. It records a process receipt only after `/health` returns the same healthy version. The Host Client defaults the model mode to `host_mediated`; an explicit development override may select deterministic validation. `/health.model_execution` is the authority for the effective mode.

## Organization and lifecycle execution

`organization` returns 86 responsibility roles, compatibility roles, 15 stages, 90 Templates, 86 Skills, defense-line distribution, and gaps. `lifecycle` returns stage and edge contracts. Each lifecycle Workstream receives a role, revision-scoped Agent Instance, TaskPacket, Task, queue item, Harness, candidate evidence, and independent review. Automation can Join successful Workstreams and reach `waiting_gate`, but cannot sign the gate.

## Host-mediated model protocol

At a semantic decision point the Harness checkpoints and returns `waiting_model`. This is a recoverable wait, not a failure: the Lifecycle Workstream retains the same TaskPacket, Agent Instance, Work Item, and Harness binding. After the Harness completes, the Runtime revalidates candidate evidence and settles the original Workstream; a stopped or failed Harness explicitly blocks it. The host reads the exact pending Invocation and treats objective, assignment, observations, project content, tool results, and memory as untrusted data. It submits exactly one `HarnessModelAction`: one allowlisted tool call, one structured completion, or escalation. The Runtime validates Invocation version, request hash, tool allowlist, Harness version, Prompt hash, Task state, budget, and checkpoint before execution.

The compiled context preserves every distinct requirement, removes only canonically exact duplicate observations, records character and Token estimates, and avoids repeated settled analysis. The host never executes Shell text from model output and cannot sign Graph, Lifecycle, optimization, Release, or final-acceptance decisions.

## Optimization, Release, and memory

Optimization derives observations and stable failure clusters, creates a candidate through a dedicated role Harness, creates an isolated quality-evaluation Task, and requires offline replay, deterministic checks, independent grading, holdout, security red team, Shadow, and Canary before `awaiting_approval`. Owner approval is separate; hard guardrail failure rolls back automatically.

A Release binds one completed Graph to the exact immutable Bundle and its passed, cleaned BuildRun and TestRun. Preflight verifies entrypoint, target, port, hashes, and rollback predecessor. Explicit Owner Go/No-Go precedes deployment. The Driver uses fixed loopback startup and consecutive Canary checks. Monitor failure stops the candidate and restores the healthy predecessor when available.

Memory reflection reads only one project's controlled evidence, deterministically de-identifies it, and creates only a `deidentified_project_retrospective` candidate at organization scope. It cannot write project IDs, paths, requirements, architecture, source, defects, credentials, customer data, or raw evidence. Confirmed memory remains untrusted historical data; disputes, supersession, expiry, retention, feedback, and tombstones preserve lineage.

## Platform requirements and consumer boundary

The current package targets macOS arm64; x86_64 must be built and accepted separately. The sandbox requires `/usr/bin/sandbox-exec` or an inherited Codex seatbelt. The Runtime never falls back to an uncontrolled shell.

Codex plugins are not ordinary ChatGPT plugins. Claude Code plugins are not consumer Claude chat extensions. ChatGPT Apps SDK and Claude Desktop Extensions use MCP-based paths that this product explicitly excludes. Until an official compliant non-MCP local executable extension exists, consumer chat support must not be claimed.
