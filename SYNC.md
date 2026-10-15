# Updates and work across computers

The authoritative private repository is [mark-ai-0420/agy-codex-workflow](https://github.com/mark-ai-0420/agy-codex-workflow). Each computer has its own checkout, login, configuration, locks and installation record. Git syncs files; it does not sync agent conversation memory or active process state.

Before updates, inspect `git status` and preserve local edits. With a clean checkout, `git pull --ff-only` fetches an approved upstream update without an automatic merge commit. If it fails or local edits exist, inspect and resolve ownership; never reset or force-pull. Review the diff from the previously installed revision, then apply scoped updates to host links/copies and rerun affected validation. Back up and obtain approval before replacing important existing configuration/instructions. Record the installed revision locally. Do not automatically update running workers or install on app startup.

Before switching laptops, stop affected writers, update the project's existing handoff with branch, owned files, checks and remaining work, and transfer through the project's authorized Git workflow. Uncommitted code is not present on the other laptop unless deliberately transferred. Conversation memory is separate.

Use one writer per file. Separate branches/worktrees can isolate simultaneous work but require deliberate integration. The global allocation remains two implementation workers and one separate verifier across this rollout; machine-local locks do not coordinate laptops. Count direct app/CLI sessions manually. Stop all relevant writers before independent verification.

Do not synchronize credentials, auth files, full app configuration, caches, session databases or lock directories. Reinstall separately managed third-party plugins through their supported channels. Preserve included attribution/licenses. Repository updates, commits and uploads retain human approval gates.
