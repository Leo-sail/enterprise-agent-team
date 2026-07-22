# Native Claude Code and Codex Skill Distribution

## Goal and boundary

I distribute Enterprise Agent Team as native local Skills for Claude Code and OpenAI Codex without MCP, remote execution proxies, model-provider configuration, or user-supplied credentials. Consumer Claude and ChatGPT chat are not supported execution surfaces.

## Single source of truth

`plugin/enterprise-agent-team/skills/enterprise-delivery/` is the canonical Skill. `packaging/host-adapters.json` is the only host-difference registry. `scripts/host_distribution.py` renders host-specific packages and `scripts/manage_host_skills.py` builds, installs, verifies, and removes them.

Every package includes the canonical delivery Skill, fixed Host Client, Runtime, and the `extension-skill-factory`, `extension-plugin-factory`, and `workflow-framework-advisor` companion Skills. Codex packages include `agents/openai.yaml`; Claude Code packages deliberately omit OpenAI-specific metadata.

## Host adapter

An adapter records display name, approved CLI detection commands, global discovery path, metadata policy, native invocation hint, supported surface, and explicitly unsupported consumer surface. It contains no executable command templates, network endpoints, provider settings, or secret fields. Schema validation rejects unknown fields and unsafe paths.

## Build

```bash
.venv/bin/python -B scripts/manage_host_skills.py build \
  --host all --output <output-dir>
```

The builder verifies the Runtime tree first, renders the Skill, copies controlled scripts/references and companion Skills, creates the fixed wrapper, copies the immutable Runtime, hashes every file, writes `host-package.json`, and immediately verifies the result. It rejects symbolic links, unexpected files, MCP/App manifests, version mismatch, missing host metadata, and Runtime digest mismatch.

## Installation and upgrade

```bash
./setup --host codex
./setup --host claude
./setup
```

The installer builds in a temporary directory, verifies the package, addresses the immutable destination by version and package digest, copies it atomically, marks it read-only, and atomically updates host discovery links. It installs companion Skills alongside the primary Skill. An exact valid destination is reused; a damaged destination fails validation and is not silently trusted. Older versions remain immutable for rollback and audit.

No network access, package index, Python installation, pip, uv, MCP server, or provider configuration is required for end-user installation.

## Verification

Verification checks the package Manifest, exact file set, per-file size/hash, canonical package digest, Runtime Manifest and digest, fixed Python executable, host identity, primary Skill name, companion registry, and host-specific metadata policy. Installed verification also checks that discovery links resolve inside the approved immutable package root.

Fresh-home and idempotent-reuse validation must use isolated temporary HOME/state paths so it never mutates a maintainer's real host installation.

## Safe removal

Uninstall defaults to preview. Applying removal deletes only discovery links controlled by this installer and only when they resolve inside the managed state root. Immutable package history is retained unless the Owner separately authorizes its removal. Unrelated user Skills and shared runtimes are never removed.
