# AGY–Codex workflow toolkit

Follow [shared/AGENTS.md](shared/AGENTS.md). This repository pilots Option A. Use the [remote workflow runbook](cloud/remote-workflow/SKILL.md) for cloud sessions and the existing `.agent-handoff.md` for delegated local work.

Keep one canonical GitHub Issue, one active writer on its authorized feature branch, and one Draft or Ready PR per cloud issue. Record scoped human authorization before any checkpoint publication. The human merges Option A PRs into `main` or `staging` in GitHub Mobile/Web after the head-pinned release checks. Redact sensitive evidence from public Issues and PRs. Never commit credentials or machine-local paths.

```sh
python3 -m unittest discover -s codex-routing/tests -v
python3 codex-routing/sync_host.py verify
git diff --check
```
