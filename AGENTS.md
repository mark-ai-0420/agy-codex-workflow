# AGY–Codex workflow toolkit

Follow [shared/AGENTS.md](shared/AGENTS.md). This repository pilots Option A. Use the [remote workflow runbook](cloud/remote-workflow/SKILL.md) and [Engineering Dot profile](cloud/remote-workflow/DOT-PROFILE.md) for cloud sessions, and `.agent-handoff.md` for delegated local work.

Keep one canonical GitHub Issue, one active writer on its authorized feature branch, and one Draft or Ready PR per cloud issue. In Cloud Option A, AGY Remote builds and fixes PR review comments by default while Codex GitHub PR Review / the Engineering Dot supplies independent cross-model review. Record scoped human authorization before any checkpoint publication. The human merges Option A PRs into `main` or `staging` in GitHub Mobile/Web after the head-pinned release checks. Redact sensitive evidence from public Issues and PRs. Never commit credentials or machine-local paths.

## Review guidelines
- Verify `MANIFEST.json` stays sorted and matches portable LF SHA-256 hashes for every tracked portable file.
- Verify `cloud/remote-workflow/` remains outside `codex-routing/skills/` so `sync_host.py` does not install cloud-only files as local skills.
- Protect `codex-routing/agy-codex`, `governance.py`, `governance_windows.py`, `sync_host.py`, and `routes.json` from unintended behavioral regressions or weakened admission/lock gates.
- Flag hardcoded credentials, raw machine-local user paths, or weakened release/push/merge authorization gates as blockers.

```sh
python3 -m unittest discover -s codex-routing/tests -v
python3 codex-routing/sync_host.py verify
git diff --check
```
