---
name: extension-plugin-factory
description: Create or validate a governed Claude Code and Codex plugin with the Enterprise Agent Team's original offline factory. Use when a user needs a portable plugin scaffold, synchronized host manifests, one or more embedded Skills, deterministic package validation, or evidence that a plugin is structurally complete without relying on any external plugin-creator.
---

# Extension Plugin Factory

Use `scripts/extension_factory` as the only generator and validator. The implementation is owned by this product and does not import an external plugin creator, marketplace writer, remote installer, or model service.

1. Establish plugin purpose, supported host surfaces, included Skills, executable authority, installation boundary, version, author, acceptance evidence, and explicit exclusions.
2. Use `both` only when the same local capabilities are valid for Claude Code and Codex. Do not equate Claude Code with consumer Claude chat or Codex with ordinary ChatGPT chat.
3. Write only beneath a user-approved output root. Creation must be atomic and must fail when the final target already exists.
4. Run `scripts/extension_factory create-plugin`. It creates synchronized controlled manifests and at least one valid embedded Skill.
5. Replace the generated Skill workflow with the real domain contract. Add only resources used at runtime; keep credentials, project state, databases, remote extension manifests, and unresolved templates out of the plugin.
6. Prefer the smallest complete plugin: reuse one authoritative resource, avoid duplicate host logic, and omit files or dependencies that do not protect a supported capability. Never reduce behavior or host compatibility merely to shrink the package.
7. Run the bundled plugin validator after every change. Validate every embedded Skill, both host manifests, semantic versioning, path safety, symlink absence, file hashes, and forbidden artifacts.
8. Perform host-specific discovery and fresh-session checks before claiming installation. Package validation alone is not host activation evidence.
9. Return the absolute plugin path, supported host surfaces, manifest version, content hash, embedded Skill validation, installation prerequisites, limitations, and rollback/removal instructions.

Create:

```text
scripts/extension_factory create-plugin --output-root <approved-directory> --name <name> --version 0.1.0 --description <description> --author <author> --host both --resource scripts --resource references
```

Validate:

```text
scripts/extension_factory validate-plugin <plugin-directory>
```

Do not create MCP configuration, remote execution proxies, provider credentials, marketplace entries, hidden auto-update behavior, or API configuration. The factory never overwrites an existing plugin.
