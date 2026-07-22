---
name: extension-skill-factory
description: Create or validate a governed Claude Code and Codex Skill with the Enterprise Agent Team's original offline factory. Use when a user needs a new project or organization Skill, a Skill structure upgrade, deterministic Skill validation, host metadata, reusable scripts/references/assets, or evidence that a Skill is complete without relying on any external skill-creator.
---

# Extension Skill Factory

Use `scripts/extension_factory` as the only generator and validator. The implementation is part of this product, runs in the verified bundled runtime, and does not call or copy an external creator.

1. Establish the Skill's concrete trigger examples, non-triggers, output contract, tool authority, evidence, failure paths, and target host.
2. Choose a concise normalized name. Keep reusable deterministic operations in `scripts/`, detailed domain material in `references/`, and output resources in `assets/`.
3. Ask for or infer only a user-approved output root. Never write directly into another project's directory, a host cache, or an existing Skill.
4. Run `scripts/extension_factory create-skill` with the name, trigger-rich description, target host, interface text, and only the required resource directories.
5. Replace the generated generic workflow with domain-specific imperative instructions. Preserve the exact `name` and `description` frontmatter boundary.
6. Keep `SKILL.md` concise and move detailed material to directly linked references for progressive disclosure. Remove duplication, but preserve every trigger, constraint, failure path and output requirement.
7. Run the bundled validator after every material edit. It rejects path traversal, symlinks, credentials, state files, unresolved placeholders, name mismatches, missing metadata, and incomplete structure.
8. Exercise deterministic scripts with representative inputs. For complex semantic behavior, use an independent governed review or evaluation workstream; do not let the author self-certify production readiness.
9. Return the absolute Skill path, content hash, validation evidence, supported hosts, limitations, and activation guidance. Do not claim the host has reloaded the Skill until a new session confirms discovery.

Create:

```text
scripts/extension_factory create-skill --output-root <approved-directory> --name <name> --description <trigger-rich-description> --host both --resource scripts --resource references
```

Validate:

```text
scripts/extension_factory validate-skill <skill-directory>
```

Do not add remote model settings, provider credentials, MCP configuration, hidden hooks, arbitrary installers, or marketplace mutations. Creation is fail-closed and never overwrites an existing target.
