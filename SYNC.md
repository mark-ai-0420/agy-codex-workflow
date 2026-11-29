# Updates and work across computers

The authoritative private repository is [mark-ai-0420/agy-codex-workflow](https://github.com/mark-ai-0420/agy-codex-workflow). Each computer has its own checkout, login, configuration, locks and installation record. Git syncs files; it does not sync agent conversation memory or active process state.

Before updates, inspect `git status` and preserve local edits. With a clean checkout, `git pull --ff-only` fetches an approved upstream update without an automatic merge commit. If it fails or local edits exist, inspect and resolve ownership; never reset or force-pull. Review the diff from the previously installed revision, then apply scoped updates to host links/copies and rerun affected validation. Back up and obtain approval before replacing important existing configuration/instructions. Record the installed revision locally. Do not automatically update running workers or install on app startup.

Before switching laptops, stop affected writers, update the project's existing handoff with branch, owned files, checks and remaining work, and transfer through the project's authorized Git workflow. Uncommitted code is not present on the other laptop unless deliberately transferred. Conversation memory is separate.

Use one writer per file. Separate branches/worktrees can isolate simultaneous work but require deliberate integration. There is no custom global worker-count budget. One lead owns each checkout, using native subagent count and delegation depth. Checkout locks do not coordinate laptops or automatically cover direct app/CLI sessions. Stop all writers in the affected checkout before independent verification; unrelated projects/worktrees continue.

Do not synchronize credentials, auth files, full app configuration, caches, session databases or lock directories. Reinstall separately managed third-party plugins through their supported channels. Preserve included attribution/licenses. Repository updates, commits and uploads retain human approval gates.

## Pick up this update on the MacBook

1. Stop writers in the workflow checkout and inspect `git status --short`. With a clean checkout on `main`, run `git pull --ff-only`. Preserve and reconcile local edits before updating; never reset or force-pull.
2. Back up installed instruction/configuration files before approved replacement. Merge the updated `shared/AGENTS.md` into the host's existing shared rules, resolving `<workflow-checkout>` to the Mac checkout. Preserve unrelated rules, generated blocks and local settings. In particular, replace the old global two-worker allocation policy with the native delegation/checkout-ownership policy.
3. Verify the host-supported skill links/copies for Codex and AGY load all packaged skills under this checkout's `codex-routing/skills/`. Refresh copies if necessary; a Git pull cannot update unrelated copied installations. Do not copy Windows `AGENTS.local.md`, `INSTALLATION.json`, logs, backups or an entire `.codex` directory to the Mac.
4. Inspect existing Codex agent settings using the installed CLI's supported configuration. Enable native agents for direct sessions (`[agents]` with `enabled = true`) if needed. Remove obsolete workflow-injected concurrent-thread/depth restrictions and `--workers` launch arguments. Do not replace the full config, change sandbox/approvals, or introduce a new worker/depth limit. Restart affected sessions to load updated rules/settings.
5. Run `python3 -m unittest discover -s codex-routing/tests -v`. Windows-specific cases should skip on macOS; POSIX cases must run. Validate model routing with the signed-in Mac catalog, then run a bounded disposable task and one fresh independent review. Verify same-checkout exclusion and separate-worktree concurrency locally before accepting that host's installation.

Only portable source is synchronized. Each host keeps its own installation evidence, current skill-link targets, account login and locks. Mac execution is not established by the Windows test results. On POSIX, surviving descendants may retain inherited admission; do not delete locks or kill unrelated processes to work around a busy checkout.
