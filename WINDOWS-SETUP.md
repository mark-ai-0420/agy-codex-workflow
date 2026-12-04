# Windows installation and acceptance

## 1. Inspect before changing anything

Record Windows versions, installed AGY and Codex versions, Python and Git availability, CLI location and existing global instruction/skill locations. Inspect existing configuration without displaying secrets. Read applicable AGENTS.md, GEMINI.md, referenced rules and handoff. Use current official host documentation for instruction and skill discovery; do not assume Mac paths work on Windows.

Use native Windows Python 3.11+ and the native Windows Codex CLI. WSL is optional and is not required by this implementation. Keep Python, the wrapper and codex.exe on the same host. The standard npm Codex Windows package is supported; the wrapper locates its actual codex.exe instead of passing prompts through codex.cmd. Codex/AGY login stays local.

Windows admission uses private current-user-owned files with DACL validation (write access only for the current user, SYSTEM and Administrators), refuses directory/lock reparse points, and retains exclusive file handles in the worker tree. On Windows 10/Server 2016 or newer, the bootstrap is assigned to a kill-on-close Job Object atomically during process creation, before Python startup hooks can run. Target arguments travel through an inherited pipe rather than an expanded JSON command line. Normal completion and handled cancellation explicitly terminate the owned job and verify its active-process count reaches zero before releasing checkout admission. Crashing the wrapper retains kill-on-close containment. POSIX descendant cleanup remains a separate native-platform verification requirement. Job creation/assignment failures refuse the launch rather than weakening containment. These are cooperative controls, not a hostile same-user security boundary.

## 2. Obtain the toolkit

Clone the private repository into a stable user-owned directory: `git clone https://github.com/mark-ai-0420/agy-codex-workflow.git ~/code/agy-codex-workflow`. Sign in with the GitHub account that has access; never place tokens in the clone URL. The ZIP is an alternate copy of the same initial package. Install prerequisites through their official instructions when needed. Ensure a real Python interpreter and the signed-in native Codex executable are installed. Windows Store python aliases alone are not an interpreter. Record their absolute paths.

## 3. Integrate without overwriting configuration

Read `shared/AGENTS.md` and the packaged `codex-routing/skills/*/SKILL.md` files. Check current host discovery and plugin requirements. Prepare a diff against each existing destination instruction/configuration file. Ask before overwriting important instruction/configuration files and create recoverable backups after approval. Preserve generated blocks, unrelated settings, sandbox permissions and credentials.

For a local installed policy copy, resolve `<workflow-checkout>` to the actual absolute native checkout or versioned installation path. Configure host-supported skill links/copies; keep the canonical repository layout intact for relative skill references. Do not blindly copy all of ~/.codex or ~/.gemini. If AGY requires a separate plugin copy, copy the complete codex-routing tree and record the source version. Prevent stale plugin copies on updates.

Keep routes.json unchanged unless the user explicitly selects supported replacements. Refresh the actual signed-in CLI model catalog through the host's supported model/list flow; never fabricate or edit a cache to pass validation. A stale or unsupported catalog is a blocker, not permission to silently change models.

## 4. Validate before accepting

Record one active setup worker and no children. Update the existing handoff; record any concurrent Mac work manually. First run syntax/import checks, contract tests and wrapper help using the native interpreter:

```sh
python -c "import ast, pathlib; [ast.parse(p.read_text()) for p in (pathlib.Path('codex-routing/agy-codex'), pathlib.Path('codex-routing/governance.py'))]"
python codex-routing/agy-codex --help
python -m unittest discover -s codex-routing/tests -v
```

Against a disposable Git repository, validate the standard route with --dry-run. Then perform a bounded read-only CLI task through --read-only. Confirm AGY launches that exact native Python/wrapper successfully. Test cooperative capacity with disposable processes: different checkouts/worktrees run concurrently, aliases/subdirectories share identity, same-checkout builders/reviewers exclude each other, and busy launches identify the checkout immediately. Verify native delegation without custom count/depth overrides, and child-free review. Test cleanup after normal exit and interruption. Never terminate unrelated processes.

Verify a small disposable implementation, applicable checks, stopped writers, then ONE fresh --review session without builder history. Read-only smoke testing is not independent implementation review. Preserve release gates; the test does not authorize commits/pushes.

Substantive changes require the existing pipeline and independent review; changes to locking/process control are high risk and require the complex route and deep review. Do not mark Windows acceptance complete until actual delegation, capacity and review behavior have been observed.

## 5. Report

Record exact versions, checkout identity, installed destinations and backups, raw check results, model validation, AGY→native-wrapper invocation, capacity checks, review evidence and blockers. Never include tokens or account identifiers in the report. Windows setup is pending until this evidence exists.

For executable selection, use explicit absolute PATH directories; desktop fallback requires absolute LOCALAPPDATA and a deterministic candidate order. Checkout discovery ignores inherited GIT_* overrides in its Git subprocess. Record current installed skill junction targets separately from historical original_links.

If Windows job termination or drain verification fails, report the error and retain the job/admission handles until the wrapper process exits. A caller catching that error must not reopen the checkout while cleanup is unconfirmed. This failure path does not count as successful cleanup. Keep optional holder metadata out of the private locked file; it must not require weakening exclusive handle sharing.
