# 第三方声明 / Third-Party Notices

## 中文

Enterprise Agent Team 是专有软件。下表组件作为自包含 Runtime 或开发工具链的一部分单独授权；其许可证允许在遵守各自条款的前提下商业使用，不需要另行购买商业授权。

| 组件 | 版本 | 许可证 | 分发用途 |
|---|---:|---|---|
| CPython | 3.12.12 | Python Software Foundation License | 内建解释器 |
| annotated-doc | 0.0.4 | MIT | Runtime 依赖 |
| annotated-types | 0.7.0 | MIT | Runtime 依赖 |
| anyio | 4.14.2 | MIT | Runtime 依赖 |
| certifi | 2026.6.17 | MPL-2.0 | Runtime 依赖 |
| click | 8.4.2 | BSD-3-Clause | Runtime 依赖 |
| FastAPI | 0.139.2 | MIT | 本地控制 Runtime |
| h11 | 0.16.0 | MIT | 本地传输依赖 |
| httpcore | 1.0.9 | BSD-3-Clause | 测试/Runtime 依赖 |
| httpx | 0.28.1 | BSD-3-Clause | 测试/Runtime 依赖 |
| idna | 3.18 | BSD-3-Clause | Runtime 依赖 |
| iniconfig | 2.3.0 | MIT | 测试依赖 |
| packaging | 26.2 | Apache-2.0 OR BSD-2-Clause | Runtime 依赖 |
| pluggy | 1.6.0 | MIT | 测试依赖 |
| Pydantic | 2.13.4 | MIT | Runtime 合同 |
| pydantic-core | 2.46.4 | MIT | Runtime 合同 |
| pydantic-settings | 2.14.2 | MIT | 本地 Runtime 设置 |
| Pygments | 2.20.0 | BSD-2-Clause | 测试依赖 |
| pytest | 8.4.2 | MIT | 内建沙箱测试运行器 |
| python-dotenv | 1.2.2 | BSD-3-Clause | 传递 Runtime 依赖 |
| PyYAML | 6.0.3 | MIT | 受控注册表 |
| Starlette | 1.3.1 | BSD-3-Clause | 本地控制 Runtime |
| typing-extensions | 4.16.0 | PSF-2.0 | Runtime 依赖 |
| typing-inspection | 0.4.2 | MIT | Runtime 依赖 |
| Uvicorn | 0.51.0 | BSD-3-Clause | 固定本地进程传输 |

准确版本和完整性哈希锁定在 `uv.lock`、`requirements.lock`、Runtime Manifest 和宿主包 Manifest 中。Python 包分发的完整许可证保留在对应 `.dist-info/licenses/` 目录。

内建 CPython 3.12.12 来自固定的 `astral-sh/python-build-standalone` `20260203` 标签。其 OpenSSL、SQLite、bzip2、Expat、libffi、liblzma、mpdecimal 和 libuuid 许可证保留在 `THIRD_PARTY_LICENSES/python-runtime/`，并纳入不可变 Runtime Manifest。macOS arm64 版本动态使用操作系统 `libz`、`libedit`、`libncurses`、CoreFoundation、SystemConfiguration 和 `libSystem`，这些系统库没有复制到本项目。

构建前会删除未使用的 pip、Tcl/Tk、Itcl、Thread、`_tkinter` 和 CPython 测试扩展内容。删除的是分发 Runtime 中不需要的解释器组件，不是被交付应用的测试能力；`pytest` 仍作为固定沙箱测试运行器保留。

`Leo-sail/ai-reflect` 与 Enterprise Agent Team 由我同一作者开发。两者共享的记忆脱敏、反思、证伪、冲突、替代、保留、删除证明和效用模式属于作者自有代码，不需要第三方授权，但仍作为供应链输入接受版本和摘要审计。

LangGraph、Google ADK、Temporal、PydanticAI、Deep Agents、Strands、LlamaIndex、Haystack、DSPy、Microsoft Agent Framework、Anthropic 示例和 gstack 只可能出现在架构研究或候选建议中，当前 Runtime 没有安装或分发它们。具体项目若采用，必须重新执行版本、许可证、安全、依赖、评测、发布和回滚审查。

macOS `sandbox-exec`、Claude Code 和 Codex 属于宿主或操作系统能力，不作为本项目代码再分发。

## English

Enterprise Agent Team is proprietary software. The following separately licensed components are included in the self-contained runtime or development toolchain. Their licenses permit commercial use subject to their terms; no separate commercial authorization is required.

| Component | Version | License | Distribution role |
|---|---:|---|---|
| CPython | 3.12.12 | Python Software Foundation License | Bundled interpreter |
| annotated-doc | 0.0.4 | MIT | Runtime dependency |
| annotated-types | 0.7.0 | MIT | Runtime dependency |
| anyio | 4.14.2 | MIT | Runtime dependency |
| certifi | 2026.6.17 | MPL-2.0 | Runtime dependency |
| click | 8.4.2 | BSD-3-Clause | Runtime dependency |
| FastAPI | 0.139.2 | MIT | Local control runtime |
| h11 | 0.16.0 | MIT | Local transport dependency |
| httpcore | 1.0.9 | BSD-3-Clause | Test/runtime dependency |
| httpx | 0.28.1 | BSD-3-Clause | Test/runtime dependency |
| idna | 3.18 | BSD-3-Clause | Runtime dependency |
| iniconfig | 2.3.0 | MIT | Test dependency |
| packaging | 26.2 | Apache-2.0 OR BSD-2-Clause | Runtime dependency |
| pluggy | 1.6.0 | MIT | Test dependency |
| Pydantic | 2.13.4 | MIT | Runtime contracts |
| pydantic-core | 2.46.4 | MIT | Runtime contracts |
| pydantic-settings | 2.14.2 | MIT | Local runtime settings |
| Pygments | 2.20.0 | BSD-2-Clause | Test dependency |
| pytest | 8.4.2 | MIT | Bundled sandbox test runner |
| python-dotenv | 1.2.2 | BSD-3-Clause | Transitive runtime dependency |
| PyYAML | 6.0.3 | MIT | Controlled registries |
| Starlette | 1.3.1 | BSD-3-Clause | Local control runtime |
| typing-extensions | 4.16.0 | PSF-2.0 | Runtime dependency |
| typing-inspection | 0.4.2 | MIT | Runtime dependency |
| Uvicorn | 0.51.0 | BSD-3-Clause | Fixed local process transport |

The exact versions and integrity hashes are locked in `uv.lock`, `requirements.lock`, the runtime manifest, and the host package manifest. Complete license texts distributed by each Python package are retained in its `.dist-info/licenses/` directory.

## Bundled interpreter supply chain

The bundled CPython 3.12.12 interpreter is derived from the fixed
`astral-sh/python-build-standalone` release tag `20260203`. The interpreter
contains the following native components in its distributed binary. Their
license texts are retained under `THIRD_PARTY_LICENSES/python-runtime/` and are
also included in the immutable Runtime Manifest.

| Component | Version | License | Distribution role |
|---|---:|---|---|
| python-build-standalone build material | 20260203 | MPL-2.0 | Reproducible CPython distribution source |
| OpenSSL | 3.5.5 | Apache-2.0 | Statically linked TLS and cryptography |
| SQLite | 3.50.4 | Public Domain | Statically linked local durable storage |
| bzip2 | 1.0.8 | bzip2-1.0.6 | Statically linked compression support |
| Expat | 2.6.3 | MIT | Statically linked XML parser |
| libffi | 3.4.6 | MIT | Statically linked foreign-function support |
| liblzma | 5.8.1 | 0BSD | Statically linked XZ/LZMA support |
| mpdecimal | 4.0.0 | BSD-2-Clause | Statically linked decimal arithmetic |
| libuuid | 1.0.3 | BSD-3-Clause | Statically linked UUID support |

The macOS arm64 build dynamically uses operating-system `libz`, `libedit`,
`libncurses`, CoreFoundation, SystemConfiguration, and `libSystem`; those
system libraries are not copied into or redistributed by this project. Unused
pip, Tcl/Tk, Itcl, Thread, `_tkinter`, and CPython test-extension content is
removed before the Runtime Manifest is generated.

## Author-owned component

`Leo-sail/ai-reflect` and Enterprise Agent Team have the same author. Memory redaction, reflection, falsification, contradiction, supersession, retention, deletion-proof, and utility patterns shared between them are author-owned code and do not require third-party authorization. They remain versioned and auditable as supply-chain inputs.

## Referenced but not bundled

LangGraph, Google ADK, Temporal, PydanticAI, Deep Agents, Strands, LlamaIndex, Haystack, DSPy, Microsoft Agent Framework, Anthropic examples, and gstack may appear in architecture research or as evaluation candidates. They are not installed or distributed by the current runtime. Selecting one for a delivered application requires a new version, license, security, dependency, evaluation, rollout, and rollback review.

macOS `sandbox-exec`, Claude Code, and Codex are host or operating-system capabilities and are not redistributed as project code.
