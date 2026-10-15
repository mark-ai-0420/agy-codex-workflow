# AGY–Codex workflow toolkit

Portable source package of the existing architect/implementation/review workflow. The private source of truth is [mark-ai-0420/agy-codex-workflow](https://github.com/mark-ai-0420/agy-codex-workflow). Runtime files are copied unchanged; Windows acceptance remains pending.

- `shared/AGENTS.md`: shared policy source; preserve project-specific rules.
- `codex-routing/`: original wrapper, POSIX capacity controls, routes, five skills, licenses and historical source audit.
- `WINDOWS-SETUP.md`: installation and acceptance checklist.
- `WINDOWS-CODEX-PROMPT.md`: task to give Codex on the Windows laptop.
- `SYNC.md`: update and cross-computer ownership procedure.
- `MANIFEST.json`: SHA-256 inventory of package files (excluding this manifest).

Use macOS or WSL2 Python for the existing wrapper. Native Windows Python is unsupported: governance uses fcntl, POSIX permissions, inherited descriptors and process groups. WSL interoperability with AGY still requires live acceptance.

No credentials, full app configuration, session history, caches or lock files are included. Run the routing and governance contract tests with `python3 -m unittest discover -s codex-routing/tests` in macOS or WSL2. No software is installed by opening this package. Historical model availability in source-audit.md is not current Windows evidence; validate each signed-in account's catalog without substitutions.

Read WINDOWS-SETUP.md before installation. Keep the repository at a stable path. The shared policy uses `<workflow-checkout>` as an installation placeholder; resolve it in the local installed copy. The copied routing skill also uses this placeholder in example commands.

The source audit describes the original Mac installation and its symlinks; those paths and discovery behavior are historical evidence, not Windows instructions. Only shared policy and the five pipeline skills are included; unrelated UI skills/plugins remain separately managed.

Clone the private repository on each computer and use SYNC.md for updates. Windows setup and WSL handoff remain to be tested on the gaming laptop.
