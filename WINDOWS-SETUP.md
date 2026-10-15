# Windows installation and acceptance

## 1. Inspect before changing anything

Record Windows/WSL versions, installed AGY and Codex versions, Python and Git availability, CLI location and existing global instruction/skill locations. Inspect existing configuration without displaying secrets. Read applicable AGENTS.md, GEMINI.md, referenced rules and handoff. Use current official host documentation for instruction and skill discovery; do not assume Mac paths work on Windows.

Prefer WSL2 for this existing POSIX wrapper. If WSL is absent, obtain approval for installation/elevation/restart as needed. Do not port or weaken the locking implementation just to run under native Windows Python. Keep the wrapper and Codex CLI in the same WSL environment; make sure AGY can invoke that exact environment, executable and checkout. Codex/AGY account login stays local.

## 2. Obtain the toolkit

Clone the private repository inside the WSL Linux filesystem: `git clone https://github.com/mark-ai-0420/agy-codex-workflow.git ~/code/agy-codex-workflow`. Sign in with the GitHub account that has access; never place tokens in the clone URL. The ZIP is an alternate copy of the same initial package. Install prerequisites through their official instructions when needed. Ensure `python3` and the signed-in `codex` executable resolve inside WSL.

## 3. Integrate without overwriting configuration

Read shared/AGENTS.md and the five codex-routing/skills/*/SKILL.md files. Check current host discovery and plugin requirements. Prepare a diff against each existing destination instruction/configuration file. Ask before overwriting important instruction/configuration files and create recoverable backups after approval. Preserve generated blocks, unrelated settings, sandbox permissions and credentials.

For a local installed policy copy, resolve `<workflow-checkout>` to the actual absolute Linux checkout path. Configure host-supported skill links/copies; keep the canonical repository layout intact for relative skill references. Do not blindly copy all of ~/.codex or ~/.gemini. If AGY requires a separate plugin copy, copy the complete codex-routing tree and record the source version. Prevent stale plugin copies on updates.

Keep routes.json unchanged unless the user explicitly selects supported replacements. Refresh the actual signed-in CLI model catalog through the host's supported model/list flow; never fabricate or edit a cache to pass validation. A stale or unsupported catalog is a blocker, not permission to silently change models.

## 4. Validate before accepting

Record one active setup worker and no children. Update the existing handoff; record any concurrent Mac work manually. First run syntax/import checks and the wrapper help inside WSL:

```sh
python3 -c "import ast, pathlib; [ast.parse(p.read_text()) for p in (pathlib.Path('codex-routing/agy-codex'), pathlib.Path('codex-routing/governance.py'))]"
python3 codex-routing/agy-codex --help
```

Against a disposable Git repository, validate the standard route with --dry-run. Then perform a bounded read-only CLI task through --read-only. Confirm AGY launches the same WSL wrapper successfully. Test cooperative capacity with disposable processes: two one-worker builders fit, a third refuses, review refuses during a builder, and review prevents new builders. Test cleanup after normal exit and interruption. Never terminate unrelated processes.

Verify a small disposable implementation, applicable checks, stopped writers, then ONE fresh --review session without builder history. Read-only smoke testing is not independent implementation review. Preserve release gates; the test does not authorize commits/pushes.

Substantive changes require the existing pipeline and independent review; changes to locking/process control are high risk and require the complex route and deep review. Do not mark Windows acceptance complete until actual delegation, capacity and review behavior have been observed.

## 5. Report

Record exact versions, checkout identity, installed destinations and backups, raw check results, model validation, AGY→WSL invocation, capacity checks, review evidence and blockers. Never include tokens or account identifiers in the report. Windows setup is pending until this evidence exists.
