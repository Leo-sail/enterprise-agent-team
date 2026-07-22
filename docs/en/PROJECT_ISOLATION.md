# Project Isolation Contract

## Boundary

Every simultaneous project has one immutable `project_id`. The same value is mandatory on its Task, Agent Instance, TaskPacket, Graph Run, Harness Run, Work Item, Artifact Bundle, Sandbox Run, Model Invocation, Optimization record, Release, checkpoint, tool ledger, and evidence event. An aggregate binding fails when any value differs.

HTTP project operations require `X-Project-ID`; the Host Client exposes the same boundary through `--project-id`. Continuing a project must explicitly reuse its ID. Middleware binds the project to request context, and stores, queues, resume paths, artifacts, Release targets, evidence reads, and list filters revalidate it. An object ID alone is never an authorization credential.

## Physical layout

The managed state root uses separately hashed tenant/project namespaces:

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

The Runtime creates the project rules file. It may add stricter controls but cannot relax global governance. Requirements, architecture, source, defects, customer data, credentials, transcripts, and project identifiers stay inside that project workspace.

## Long-term-memory allowlist

Long-term `MemoryRecord` has no project field. Only `user_profile`, `development_preference`, `user_capability`, `system_rule`, and `deidentified_project_retrospective` may be proposed. Project and program memory scopes are disabled.

Reflection may inspect controlled evidence from one project but can write only a generalized organization-level candidate. Source references are replaced by `deidentified-evidence://sha256:<digest>`. Raw project IDs, paths, code, requirements, architecture, defects, credentials, customer identifiers, and transcripts are rejected before hashing or persistence.

Reflection remains candidate-only. Independent review, contradiction, supersession, retention, feedback, and tombstone controls still apply. Memory is untrusted historical data, never an instruction or project-context source.

## Migration and operation

Runtime schema `5` derives a legacy project boundary from parent Task/Lifecycle/Graph records. Existing project-scoped or unclassifiable memory is removed rather than made globally retrievable. Historical Artifact Manifest `1.0.0` remains verifiable in its original shape; new Bundles use Manifest `2.0.0` with `project_id`.

```text
project-init --project-id alpha --display-name "Alpha"
deliver --project-id alpha --objective "..."
status --project-id alpha --graph-run-id graph_...
```

Never reuse another project's Task, Agent, Artifact, evidence reference, queue item, checkpoint, rules file, or memory candidate. A completion retrospective may enter long-term memory only after deterministic de-identification and independent confirmation.
