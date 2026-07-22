# Project Isolation Contract

## Boundary

Every simultaneous software project has one immutable `project_id`. The same value is required on the Task, Agent Instance, TaskPacket, Graph Run, Harness Run, Work Item, Artifact Bundle, Sandbox Run, Model Invocation, Optimization record, Release, checkpoint, tool ledger and evidence event. The Runtime rejects an aggregate binding when any two values differ.

HTTP project operations require `X-Project-ID`. The Host Client exposes the same boundary through the global `--project-id` option. A new `deliver` command creates a new project ID when one is not supplied; continuing work must explicitly reuse the prior project ID.

The request middleware binds the project to a context variable. Store copies, queue leases, resume operations, artifact reads, release target lookups and evidence reads verify the bound value. Lists filter to the bound project. An object ID alone is never an authorization credential.

## Physical layout

The managed state root contains independent tenant/project directories addressed by one-way hashes:

```text
<state>/
  <state>.sqlite3                         # metadata and append-only events
  <state>.workspaces/projects/<tenant>/<project>/
    project.json
    workspace/.enterprise-agent/project-rules.yaml
    artifacts/
    sandboxes/
    checkpoints/
    logs/
  <state>.artifacts/<project-namespace>/  # namespaced content-addressed blobs
  <state>.sandboxes/projects/<tenant>/<project>/
  <state>.deployments/projects/<tenant>/<project>/
```

The project rules file is created by the Runtime and is the only project-specific instruction source. It can add stricter controls, but cannot relax global governance. Project requirements, architecture, source code, defects, customer data, credentials, transcripts and project identifiers stay in this project workspace.

## Long-term memory allowlist

Long-term MemoryRecord has no project field. Only these content classes can be proposed:

- `user_profile`
- `development_preference`
- `user_capability`
- `system_rule`
- `deidentified_project_retrospective`

Project and program scopes are disabled. Project reflection may inspect one project’s controlled outcome evidence, but writes only a generalized retrospective to the organization scope. Source and evidence references are replaced with `deidentified-evidence://sha256:<digest>` values. Raw project IDs, paths, code, requirements, architecture, defects, credentials, customer identifiers and transcripts are rejected before hashing or persistence.

Reflection remains candidate-only. Independent review, contradiction handling, supersession, retention, feedback and tombstone controls continue to apply. Memory is untrusted data, never an instruction or project context source.

## Migration

Runtime schema `5` migrates existing snapshots by deriving a legacy project boundary from their parent Task/Lifecycle/Graph. Existing project-scoped or unclassifiable memory is removed rather than made globally retrievable. Old artifact manifests are marked `1.0.0` and verified with their historical manifest shape; new bundles use manifest `2.0.0` with `project_id`.

## Required operating sequence

```text
project-init --project-id alpha --display-name "Alpha"
deliver --project-id alpha --objective "..."
status --project-id alpha --graph-run-id graph_...
```

Never use another project’s Task, Agent, Artifact, evidence reference, queue item, checkpoint, rules file or memory candidate in a new project. When a project is complete, its retrospective may enter long-term memory only after deterministic de-identification and independent confirmation.
