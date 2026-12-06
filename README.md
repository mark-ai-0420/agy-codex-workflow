# AGY–Codex workflow toolkit

Portable source package of the architect/implementation/review workflow for cloud sessions, macOS, Linux and native Windows. The public source of truth is [mark-ai-0420/agy-codex-workflow](https://github.com/mark-ai-0420/agy-codex-workflow).

- [AGENTS.md](AGENTS.md) contains pilot-repository instructions, Codex PR review guidelines, and verification commands.
- [Option A remote workflow](cloud/remote-workflow/SKILL.md) and [Engineering Dot profile](cloud/remote-workflow/DOT-PROFILE.md) cover the 3-plane cloud workflow (AGY Remote builds + Codex GitHub PR / Engineering Dot reviews + Grok Bots Preview QA/ops). The `cloud/remote-workflow/` folder lives outside `codex-routing/skills/` and is excluded from local skill installation by `sync_host.py`.
- `shared/AGENTS.md`: shared policy source; preserve project-specific rules.
- `codex-routing/`: routing wrapper, per-checkout ownership controls, native Windows process containment, routes, packaged skills, licenses and historical source audit.
- `WINDOWS-SETUP.md`: installation and acceptance checklist.
- `WINDOWS-CODEX-PROMPT.md`: task to give Codex on the Windows laptop.
- `SYNC.md`: update and cross-computer ownership procedure.
- `MANIFEST.json`: SHA-256 inventory of portable LF source bytes (excluding this manifest). Windows checkouts with automatic CRLF conversion must normalize line endings before comparing hashes.

Use Python 3.11+ on macOS, Linux or native Windows. POSIX uses flock and inherited descriptors/process groups; Windows uses private exclusive file handles and an atomically assigned Job Object. WSL is not required. Windows launches native codex.exe, including the native executable inside an npm install, without evaluating a shell shim.

Implementation uses native Codex subagent counts and delegation depth, with no workflow-imposed count/depth caps. One implementation lead or fresh independent reviewer owns each canonical checkout; unrelated repositories and separate worktrees run concurrently. Busy launches fail immediately. Direct sessions follow ownership instructions but do not automatically acquire wrapper locks. Remove obsolete --workers arguments from launch commands.

No credentials, full app configuration, session history, caches, lock files or machine-local installation records are included. Run the routing and governance contract tests with `python3 -m unittest discover -s codex-routing/tests` (or native `python` on Windows). No software is installed by opening this package. Historical model availability in source-audit.md is not current entitlement evidence; validate each signed-in account's catalog without substitutions.

Read WINDOWS-SETUP.md before installation. Keep the repository at a stable path. The shared policy uses `<workflow-checkout>` as an installation placeholder; resolve it in the local installed copy. The copied routing skill also uses this placeholder in example commands.

The source audit describes the original Mac installation and its symlinks; those paths and discovery behavior are historical evidence, not Windows instructions. The workflow skills live under `codex-routing/skills/`. Unrelated UI skills and plugins are managed separately.

Clone the repository on each computer used for local work. [SYNC.md](SYNC.md) covers updates, the MacBook installation steps, and ownership transfer between cloud and local sessions. Windows regression and live CLI checks passed on the development host; each other computer still needs its own validation. POSIX descendant-cleanup behavior is unchanged and must not be treated as Windows-style full-tree drain.
