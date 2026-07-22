# Built-in Extension Factories

I include three native host capabilities so a user does not need an external creator:

- `extension-skill-factory` creates and validates Claude Code/Codex Skills.
- `extension-plugin-factory` creates and validates local Claude Code/Codex plugins containing one or more Skills.
- `workflow-framework-advisor` selects and explains framework types, nesting, rules, and workflows for a software or AI application objective.

Both factories are driven by my original `scripts/extension_factory.py`. They do not import, call, or redistribute external `skill-creator` or `plugin-creator` implementations. They do not create a Marketplace package, MCP server, remote proxy, model-provider setting, or credential configuration.

## Creation guarantees

1. The output root must be explicitly selected by the user or active governed project.
2. Names are normalized to lowercase hyphen-case with a 64-character limit.
3. Existing targets fail closed and are never overwritten.
4. Generation and validation occur in a temporary directory on the same filesystem before an atomic move.
5. Symbolic links, path escape, keys/certificates, databases, remote-extension manifests, and unfinished placeholders are rejected.
6. A Skill requires exact frontmatter, a valid body, and host metadata.
7. A Plugin requires synchronized host manifests, semantic versioning, and at least one validated Skill.
8. Output includes per-file SHA-256 values and a canonical content digest for independent review and release evidence.

## Environment policy

`environment-probe` reports the active executable, version, self-contained status, and network requirement. The host installer verifies the installed package Manifest, ABI, every file hash, and self-check receipt. It reuses an exact valid environment. A missing, damaged, or mismatched environment is replaced from the bundled offline package in a new version directory. Older immutable versions remain available for audit and rollback.

## Completion boundary

Structural validation proves package integrity, not business correctness. A complex Skill or Plugin still requires realistic task evaluation, an independent Reviewer, security testing, host discovery testing, and any necessary rollback drill. A host must discover the extension in a new session before installation can be called successful.
