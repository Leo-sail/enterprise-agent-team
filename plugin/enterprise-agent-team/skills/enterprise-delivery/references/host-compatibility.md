# Host compatibility

## Supported without MCP

- **Codex app, Codex CLI and compatible Codex surfaces**: either install the Codex plugin manifest or run `./setup --host codex` from the repository. Native installation generates a Codex-format `enterprise-agent-team` Skill with `agents/openai.yaml`, stores an immutable package under `~/.enterprise-agent-team/host-packages/codex/` and atomically links it at `~/.codex/skills/enterprise-agent-team`.
- **Claude Code**: either load the plugin directory using `claude --plugin-dir <plugin-path>` or run `./setup --host claude` from the repository. Native installation stores the same verified package under `~/.enterprise-agent-team/host-packages/claude/` and atomically links it at `~/.claude/skills/enterprise-agent-team`.

Both native installers are generated from the same controlled Skill and runtime source. They do not download dependencies, edit a marketplace, create MCP configuration or replace an unmanaged Skill directory. Start a new host session after installation so the native Skill catalog is reloaded.

Both supported hosts require macOS arm64/x86_64 and `/usr/bin/sandbox-exec`. The runtime embeds its own fixed CPython 3.12 interpreter, standard library, control-plane dependencies and sandbox test runner. It does not require a user-installed Python, pip, uv or project environment, and it does not replace the operating-system sandbox.

## Not supported as a true local plugin

- **Consumer ChatGPT web and desktop chat**: current public extension surfaces do not permit an arbitrary third-party local daemon and executable bundle to be installed directly into ChatGPT. ChatGPT Apps SDK uses MCP, which this plugin intentionally excludes. Custom GPT Actions call HTTP APIs and are not local in-process plugins.
- **Consumer Claude web and desktop chat**: Claude Code plugin packages are not the same as plugins installed into the consumer chat application. Desktop Extensions are MCP-based and are intentionally excluded.

Do not relabel Codex support as consumer ChatGPT support. Do not relabel Claude Code support as consumer Claude chat support.
