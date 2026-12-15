# SIFO Code Studio — Architecture Decision Record and Parity Baseline

- Status: **Proposed; prototype and acceptance gates pending**
- Date: 2026-12-15
- Scope: Code Studio only; integration branch `coding0studio-fix`
- Baseline product: Django-hosted SIFO Code Studio with Monaco and existing SIFO coding APIs
- Decision owner: SIFO maintainers

## 1. Executive decision

**Prototype OpenVSCode Server first as an isolated, separately deployable workbench, with a SIFO-owned VS Code extension providing the AI Coding Chat.** Keep the current Code Studio untouched as the fallback until the prototype passes the gates in §8.

This is a prototype decision, not a production deployment decision and not a claim of VSCodium compatibility. OpenVSCode Server is the best first experiment because it is a browser-oriented distribution based directly on VS Code, reducing the amount of workbench and extension-host behavior SIFO would otherwise have to recreate. Before committing to it, verify its current release cadence, supported extension-host behavior, product/license obligations, resource profile, and suitability for isolated multi-user workspaces.

If OpenVSCode Server proves operationally unsuitable, evaluate code-server as the second server-hosted candidate. Keep a VSCodium/Code-OSS fork as the long-term option only if native desktop distribution, deeper product branding/control, or upstream release engineering becomes a requirement that the server-hosted candidate cannot meet. Theia is not selected because the immediate requirement is maximum VS Code API/workbench compatibility rather than a bespoke IDE framework.

## 2. Verified baseline (2026-12-15)

The current implementation is a useful, safety-conscious browser coding workspace, but it is not a full VS Code workbench:

- Django/SIFO web application with hierarchical source explorer, file filtering/search, tabs, editor surface, Git status/diff, Problems/Output panels, and a separate right-side AI team panel.
- Monaco Editor 0.52.2 is loaded from a pinned CDN build; a native editor fallback is retained.
- Existing SIFO coding-session APIs connect to the three-store Git/SQLite orchestration and AI Collaborator engine.
- Existing LSP bridge reports installed language-server availability and diagnostics; it does not constitute a full extension-contributed language platform.
- Task runner uses fixed, shell-free allowlisted commands, timeouts, bounded output and active-session checks.
- Patch application is explicitly reviewed, constrained to a single text file, validated before apply, snapshot-backed, and autonomous mode is opt-in/off by default.
- Current documented limitations: no VS Code extension marketplace, no full VS Code extension-host compatibility, and System Terminal remains a separate module.

Evidence: `docs/CODE-STUDIO.md`, `brain_app/static/brain_app/code_studio.js`, `brain_app/templates/brain_app/code_studio.html`, `tests/test_code_studio_ui.py` on `coding0studio-fix`.

## 3. Architecture options

| Option | Genuine workbench / extension host | Deployment and SIFO integration | Gallery / licensing | Main risks | Decision |
|---|---|---|---|---|---|
| VSCodium / Code-OSS fork or productized build | Highest alignment with upstream VS Code workbench and desktop extension-host ecosystem; exact web/Node host matrix depends on selected build target | Highest ongoing build, signing, packaging and update/rebase burden; browser product requires a separate web build/server story | VSCodium removes Microsoft branding/telemetry and uses Open VSX; proprietary extensions may be unavailable or restricted | Large maintenance surface, build infrastructure, release engineering, trademark/marketplace compliance | Retain as strategic alternative; not first prototype |
| **OpenVSCode Server** | Direct VS Code-derived browser server; verify Node remote extension host, web extension host, API version and unsupported extensions against the pinned release | Browser-first; place behind SIFO authentication/reverse proxy; isolate one process/container/workspace per user; SIFO extension communicates with existing backend through authenticated APIs | Must use a lawful gallery configuration such as Open VSX; audit upstream product and extension terms | Resource overhead, server patch/release cadence, extension compatibility differences, workspace isolation and proxy hardening | **First isolated prototype** |
| code-server | VS Code-derived browser experience with server-hosted extensions and self-hosting features; compatibility must be tested per extension | Mature self-hosting and auth/proxy features; integrates naturally as a separate service | Open VSX by default; Microsoft Marketplace offerings are not licensed for non-Microsoft products | Patch/submodule maintenance, product-specific differences, unavailable proprietary extensions | Second candidate / fallback |
| Eclipse Theia | Extensible IDE framework with VS Code extension compatibility, but not a VS Code fork; coverage has limits/stubs | Strong custom-product architecture and browser/desktop options; more assembly and application development | Open VSX by default; Eclipse ecosystem governance | API coverage gaps and larger custom workbench build relative to reusing upstream VS Code | Not selected unless a measured requirement favors it |
| Current Monaco-only app | Editor component only; no compatible full VS Code extension host or complete workbench services | Lowest deployment cost; already integrated with SIFO | No full extension gallery | Cannot reach stated product goal by incremental UI imitation alone | Transitional fallback only |

## 3.1 Extension-host runtime compatibility (upstream contract)

VS Code's extension model is not one universal runtime. The target must explicitly support and test these separate execution locations:

| Runtime | Execution environment | Manifest entry | Capabilities and constraints | SIFO acceptance test |
|---|---|---|---|---|
| Local Node host | Node.js process on the desktop client | `main` | Node APIs and native modules may be available subject to the host's supported API/version | Activate a minimal Node extension; verify process isolation and workspace trust |
| Remote Node host | Node.js process on the workspace server/container | `main` plus workspace-compatible `extensionKind` | Runs beside remote workspace files; exact API/server version compatibility is required | Activate a workspace extension in the isolated user runtime; prove it cannot escape its mounted workspace |
| Web host | Browser WebWorker | `browser` | Browser sandbox; no Node.js APIs or normal Node module loading; web-compatible extensions must bundle their dependencies | Activate a browser-only extension and test its web API surface separately |
| Declarative-only extension | Workbench contribution without executable entry point | Contributions only | Themes, grammars, snippets and declarative contributions can work without Node or browser code | Install a pinned Open VSX theme/grammar and verify enable/disable/update |

A Node-only extension is not automatically a web extension. Extensions with both `main` and `browser` entry points need separate runtime tests. LSP browser implementations can use WebWorker message transports; native language servers generally require an appropriate Node/remote process. DAP adapters and terminal/task contributions also require explicit platform support and must not be inferred from a successful web-extension activation.

**Release gate:** record the exact upstream product version, VS Code API compatibility version, server/extension-host runtime versions, supported contribution points, and a representative extension test report. A running workbench alone is not evidence of extension compatibility.

## 4. Feature parity matrix

Legend: **Present** = evidence in current code/docs; **Partial** = constrained or project-specific implementation; **Missing** = no evidence of a complete implementation; **Prototype** = must be proven in the isolated server candidate.

| Capability | Current SIFO baseline | Target / acceptance evidence |
|---|---|---|
| Activity Bar and Explorer | Partial — Explorer and a small activity strip | Prototype real workbench contribution and keyboard navigation |
| Search / replace | Partial — bounded source search and editor find/replace | Workbench search service, excludes, replace preview and tests |
| Source Control | Partial — Git status and active-file diff | Stage/unstage/commit/history/blame/conflict UI and explicit push confirmation |
| Run / Debug | Missing as full workbench service | Real debug UI and DAP adapter integration, breakpoints/variables/stack |
| Extensions view/gallery | Missing | Install/disable/update/uninstall VSIX from configured lawful Open VSX gallery |
| Editor groups / split / tabs | Partial — tabs, no proven multi-group layout | Real groups, split, preview/pinned tabs and restore |
| Command Palette / menus | Missing as complete command registry | Workbench command registry, keybindings and context menus |
| Terminal / tasks | Partial — fixed safe task runner; terminal is separate | Integrated terminal/task provider, cancellation and isolation |
| Problems / Output | Partial — bounded app panels and LSP diagnostics | Workbench diagnostics collections, output channels and debug console |
| Settings / profiles / themes | Missing as full workbench | Settings UI/JSON, keybindings, profiles, themes and persistence |
| Accessibility | Unverified | Keyboard-only and screen-reader audit against prototype |
| LSP | Partial — existing bridge and diagnostics | Language extension lifecycle, completion/hover/symbols/rename/actions and server lifecycle |
| DAP | Missing | Representative adapter and end-to-end debug tests |
| Test Explorer | Missing | Test discovery/run/debug API and UI |
| Node extension host | Missing in current app | Execute representative Node extension in isolated prototype |
| Web extension host | Missing in current app | Execute representative web extension in browser-compatible host |
| VS Code extension API compatibility | Missing in current app | Record API version and run representative extension compatibility suite |
| Open VSX | Missing | Configure registry; install/update/signature/integrity tests |
| SIFO AI chat | Partial — AI team panel using existing SIFO collaborator | Native workbench view/commands, streaming, cancel, history, context and provider status |
| Ask / Plan / Edit / Agent / Review / Debug / Test | Partial — mission/chat/patch workflow | Explicit modes and mode-specific tests |
| Multi-file reviewed patch | Missing / current flow is single-file constrained | Unified multi-file diff, per-file review, apply/reject, atomic rollback |
| Checkpoints / audit / rollback | Partial — snapshots and verification events | Workbench-integrated checkpoints, durable audit and tested recovery |
| Multi-AI roles | Partial — sequential 2–8 configured models | Role ownership, shared bounded context, conflict avoidance and traceable output |
| Workspace trust / isolation | Partial — server-side path policy and exclusions | Per-user process/workspace boundary, auth tests, symlink/secret traversal tests |
| Debian / Podman | Not validated as a Code Studio host deployment | Reproducible image/build, non-root runtime, health checks and resource limits |
| Offline operation | Partial — local source/editor and configured local AI can remain available | Offline startup and local extension cache tests; graceful remote degradation |
| Performance / low-resource | Unmeasured | Startup, idle/peak RAM, CPU, indexing and large-workspace budgets measured on target hardware |
| Migration / rollback | Current app remains available | Feature flag, isolated data paths, backup and instant fallback test |

## 5. SIFO AI extension boundary

The SIFO extension should be a thin, versioned client of existing SIFO services, not a second provider stack.

- Reuse the existing provider registry, model selection, Ollama/LiteLLM configuration, AI Collaborator and coding-session services.
- Use an authenticated, CSRF/session-aware API boundary; never embed provider credentials in the extension, browser bundle, workspace settings or container environment visible to extensions.
- Contribute a SIFO Chat view, commands, editor/context-menu actions, inline actions and status items through the VS Code extension API.
- Context is opt-in and explicit: selection, active file, symbol, diagnostics, Git diff, terminal output and search results. Display exactly which context was attached.
- Ask/Plan are read-oriented; Edit/Agent propose changes as reviewable patches. No implicit write on model response.
- Preserve streaming, cancellation, history, provider/model status, role attribution, per-file diff review, apply/reject, checkpoint and rollback.
- Autonomous mode remains opt-in and disabled by default. Tool approval, workspace trust, command allowlists, path containment, quotas and audit remain server-enforced.

## 6. Security, operations and legal constraints

1. **Isolation:** do not share one unrestricted editor process across mutually untrusted users. Prototype one isolated process/container and workspace boundary per user, least-privilege UID, read-only base image, bounded writable volumes, CPU/RAM/PID/disk quotas, network egress policy and lifecycle cleanup.
2. **Authentication:** terminate only behind the SIFO-authenticated reverse proxy; validate origin/host headers, websocket forwarding, CSRF/session binding and authorization on every SIFO API request. Do not expose the IDE port publicly.
3. **Filesystem:** mount only the authorized workspace; deny symlink escapes and access to secrets, databases, vaults, model weights and runtime data. Avoid privileged containers and host sockets.
4. **Terminal/extensions:** extension code is executable code. Treat extensions and workspace tasks as untrusted; require explicit install/enable consent, extension allowlists/policies where appropriate, resource limits and audit. Do not silently install language servers or tools.
5. **Supply chain:** pin upstream release, image digest, extension IDs/versions and checksums; scan dependencies and VSIX artifacts; maintain SBOM and rollback artifacts.
6. **Licensing/marketplace:** VS Code source licensing does not grant unrestricted use of Microsoft's Visual Studio Marketplace. Use Open VSX or a properly licensed gallery; audit each extension's own license. Preserve upstream notices and comply with VSCodium/Code-OSS branding, telemetry, redistribution and trademark requirements. Do not promise Microsoft-proprietary extension compatibility.
7. **Operations:** no production deployment, systemd/Podman changes, firewall changes or package installation in this workstream until a separately reviewed rollout plan and user approval exist.

### 6.2 OpenVSCode Server licensing and gallery boundary (verified 2026-12-15)

OpenVSCode Server is a separate Gitpod-maintained fork of the MIT-licensed VS Code source, not the Microsoft-branded Visual Studio Code product and not Microsoft's separately licensed VS Code Server offering. Its upstream `product.json` identifies `licenseName: MIT`, points to the repository MIT license, and routes marketplace issue reporting to Eclipse Open VSX. Preserve the upstream MIT copyright/license notices and audit the complete dependency/bundled-extension notices for every pinned release.

This distinction matters:
- The MIT license on the OpenVSCode Server source does not grant Microsoft's Visual Studio Marketplace catalog or proprietary Microsoft extensions.
- The Microsoft VS Code product license and Remote Development/VS Code Server terms are separate from the MIT source license. Do not reuse those Microsoft product/server components or marketplace endpoints as part of a third-party SIFO service without a separate legal review.
- Configure a compatible gallery such as Open VSX only after validating the exact product build's gallery settings, extension compatibility, namespace/publisher identity, and each extension's own license.
- Keep the SIFO executable-source licensing decision in §6.1 separate from the upstream workbench license.

Evidence: OpenVSCode Server upstream README, LICENSE.txt and product.json; Microsoft VS Code product license and Remote Development FAQ; Eclipse Open VSX project. Re-check these files against the exact pinned release before packaging.

## 6.1 Project software-license release blocker

The repository's `LICENSE.md` currently states that executable application source code has **no declared software license**; its CC BY-SA 4.0 grant is limited to documentation, original written material, comments and UI strings. This is a separate issue from the licenses of any upstream IDE distribution.

Consequences before publishing or redistributing a SIFO Code Studio product:

- Do not describe the whole SIFO application or a bundled SIFO extension as permissively licensed based on the documentation license.
- Obtain a maintainer decision and add an explicit, OSI-compatible software license for the executable SIFO code before treating the product as a redistributable software bundle.
- Audit the SIFO extension, build scripts, generated assets and bundled dependencies individually; preserve notices and attribution.
- Keep the upstream workbench distribution, its trademarks, telemetry defaults and extension gallery policy separate from SIFO's own licensing decision.
- Use Open VSX or another gallery whose terms permit the intended distribution. Do not assume Microsoft's Visual Studio Marketplace or proprietary Microsoft extensions are licensed for a third-party product.
- Until this is resolved, prototype evaluation may proceed in an isolated development environment, but a public binary/distribution release gate remains blocked.

## 7. Resource and deployment hypotheses (not yet measured)

A real extension host and language/debug services will consume materially more memory, CPU and disk than the current single-page editor. Do not assume a full IDE server is suitable for a low-memory host. Measure a single-user baseline first, then two concurrent isolated users, cold/warm startup, idle RSS, extension activation, LSP indexing, terminal process count and large repository search. Define hard quotas and a documented minimum server profile from measurements rather than guessing. Support Debian and Podman only after a clean reproducible test environment proves it.

## 8. Prototype acceptance gates (all required before changing the default)

- A pinned OpenVSCode Server release starts separately from the existing Django app and can be reached only through a test authentication proxy.
- A Node extension and a web extension both activate; report exact API version and any unsupported contribution points.
- A SIFO sample extension registers a Chat view/command and connects to a mocked SIFO streaming endpoint; stop/cancel works.
- Workspace isolation tests prove a user cannot read another user's workspace, host paths, symlink targets or synthetic secret/database fixtures.
- Terminal/task execution is isolated, cancellable and resource-bounded; no host socket or privileged access.
- Open VSX install/update from a pinned extension works; extension license and integrity checks are recorded.
- LSP diagnostics and at least one representative language extension work; a DAP adapter can launch a synthetic debug target.
- Keyboard navigation/accessibility, browser compatibility and reverse-proxy/websocket behavior pass.
- Measure CPU/RAM/disk/startup on Debian; demonstrate quota enforcement and clean shutdown.
- Feature-flagged rollout and rollback to current Monaco Code Studio are tested.
- No existing SIFO provider settings, databases, model files, chat history or runtime data are modified.

Failure of any gate means keep Monaco as the default and document the gap.

## 9. Next implementation sequence

1. Complete the read-only inventory of backend routes, permissions, LSP bridge, AI Collaborator contracts, task runner and test coverage; map every capability to the matrix above.
2. Build a disposable OpenVSCode Server + sample SIFO extension prototype in a separate test-only environment; do not add a production service or change live deployment.
3. Run security, extension-host, browser, Debian/resource and rollback gates; compare with code-server before making a final ADR decision.

## 10. Evidence and references

- VSCodium documentation and marketplace/build notes: https://github.com/VSCodium/vscodium and https://github.com/VSCodium/vscodium/blob/master/docs/index.md
- code-server FAQ (marketplace restrictions, Open VSX, differences from OpenVSCode Server): https://coder.com/docs/code-server/FAQ
- code-server workspace access and feature notes: https://coder.com/docs/workspaces/workspace-access/code-server
- Eclipse Theia project architecture: https://projects.eclipse.org/projects/ecd.theia
- Theia VS Code extension support and limitations: https://theia-ide.org/docs/extensions/ and https://theia-ide.org/docs/user_install_vscode_extensions/
- VS Code extension-host architecture and Node/local/remote/web runtime matrix: https://code.visualstudio.com/api/advanced-topics/extension-host
- VS Code web-extension runtime constraints and browser worker entry point: https://code.visualstudio.com/api/extension-guides/web-extensions
- VS Code extension runtime security and extension trust: https://code.visualstudio.com/docs/configure/extensions/extension-runtime-security
- VS Code Server architecture reference (Microsoft product; not a license substitute for third-party forks): https://code.visualstudio.com/docs/remote/vscode-server
- Microsoft Remote Development FAQ and restrictions on repackaging VS Code Server as a public product: https://code.visualstudio.com/docs/remote/faq

Re-check all upstream links and pinned release details when the prototype branch is created; upstream APIs, extension coverage and licensing terms change over time.
