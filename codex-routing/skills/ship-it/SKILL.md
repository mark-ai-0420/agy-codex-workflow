---
name: ship-it
description: >-
  Use this skill whenever the user explicitly says "ship it", "ship this", or asks
  to ship the current changes. Commits and pushes to the staging or feature branch,
  audits local and PR diffs, runs tests/checks if needed, opens or updates a GitHub
  PR via gh, performs risk-gated auto-merge when safe, or stops and pings the user
  with a targeted "What to Review" checklist whenever human review is required.
---

# Ship It (Commit, Push, Diff Audit, PR & Risk-Gated Merge)

Execute this runbook when the user explicitly invokes it. A bare `"ship it"` authorizes only Phase 0–1 inspection, audit and checks. A local merge follow-up invokes Phase 4 again. Merge authorization must identify the PR and its verified `baseRefName`, `baseRefOid` and `headRefOid`. Release actions require explicit human authorization under the Remote Push Gate. Never force-push or push directly to `main` or `master`.

## Phase 0: Target & Environment Verification

1. Inspect repository state and GitHub CLI auth:
   ```sh
   git status --short --branch
   git remote -v
   gh auth status
   ```
   If `gh` is missing or unauthenticated, stop and report the exact blocker.
2. Detect `<default-branch>` with `gh repo view --json defaultBranchRef --jq .defaultBranchRef.name`.
3. Determine the **branch and PR flow** before any release action. Resolve unclear workflow origin first.
   - **Cloud Option A (including local takeover)**. Verify the exact authorized feature ref and any existing PR against the canonical GitHub Issue. Checkpoint pushes to `staging` and `main` are prohibited. Follow `<workflow-checkout>/cloud/remote-workflow/SKILL.md` for first-branch selection and PR continuity.
   - **Purely local staging**. Push to `origin staging` and target PR `staging -> <default-branch>`. Preserve `staging` on merge.
   - **Purely local feature branch**. Push to `origin <current-branch>` and target PR `<current-branch> -> staging` if `origin/staging` exists. Otherwise target the default branch.
   - **Default branch, `main` or `master`**. Stop before committing or pushing. Ask the user which eligible branch to use.

## Phase 1: Pre-Commit Diff Audit & Verification Gate

1. Inspect all pending changes before staging:
   ```sh
   git diff --stat
   git diff --check
   git status --short
   ```
2. **Secret & Hygiene Screen**:
   - Check changed and untracked files for secrets (`.env*`, private keys, tokens, credentials, personal data) and stray build/temp artifacts.
   - If secrets, personal data, or unexplained unrelated edits exist, **STOP** and ping the user before staging or committing anything.
3. **Tests & Checks (Run If Needed)**:
   - Check whether required project checks (`lint`, `typecheck`, `test:unit`, `build`, and applicable E2E/browser checks) already passed on the **exact current working tree** with zero subsequent edits (e.g., verified earlier in the session or recorded in `.agent-handoff.md`).
   - If any governed file changed since the last passing check, or if checks have not been run yet, run the repository's applicable verification scripts (`package.json` scripts, `AGENTS.md` commands, etc.).
   - If any check fails, **STOP** — do not commit or push broken code; report raw failure output to the user.

## Phase 2: Commit & Push

Before proceeding, confirm explicit human authorization covering the exact repository, target branch or branches, intended changes, and applicable release actions (commit, push, open/update a PR, or Path A auto-merge). Use any authorization already explicit in the prompt. If any required authorization is missing, stop before the action and ask for it.

For Cloud Option A checkpoints, confirm authorization covers the repository, Issue, exact feature branch ref, intended scope, and named writer or authorized successor. Checkpoint authorization covers only the approved commit, fast-forward push, Issue update and Draft PR actions. The human retains release merges.

1. If there are uncommitted intended changes:
   - Stage only the intended files (avoid blind `git add -A` when unrelated untracked files exist).
   - Commit with a clear Conventional Commit message (`feat(...)`, `fix(...)`, `chore(...)`, etc.) summarizing what changed and why.
2. Push cleanly to `origin` without `--force`:
   ```sh
   git push -u origin <current-branch>
   ```
   If the branch is already clean and has unpushed commits, push them directly. If there are zero commits ahead of `<base>` and no uncommitted changes, report that nothing needs shipping and stop.

## Phase 3: Create / Update PR & Post-PR Diff Audit

1. Check for an existing open PR for `<current-branch> -> <base>`:
   ```sh
   gh pr list --head <current-branch> --base <base> --state open --json number,url,title
   ```
   For a Cloud Issue, open the first checkpoint with `gh pr create --draft`. Update that PR on its existing head ref, including after local takeover or patch export. Replacing the head ref requires explicit human approval to supersede the prior PR, an Issue record of the new ref and PR, and invalidation of earlier review and preview receipts.
2. Create (`gh pr create`) or update (`gh pr edit`) the PR with a structured body containing:
   - For Issue-linked work, use `Closes #<issue>` on default-branch PRs and reference `#<issue>` without a closing keyword on staging PRs.
   - Put `## Agency Handoff (Grok Bots)` immediately below the Issue link for Cloud Option A or user-facing product PRs. Purely local internal chores may omit the block. Use the six fields below when included:
     - **User-Facing Value (for Sigma)**: 2–3 plain-English bullets on what improved for users (no dev jargon).
     - **Verified URL & Routes**: canonical production URL verified from source config (`metadataBase`, `package.json`, or `README.md`) and affected routes. When deployed, identify the preview separately by immutable URL or provider deployment ID.
     - **Preview QA Focus (for Akiko)**: exact desktop/mobile/offline flows or privacy invariants to test at the immutable Vercel/Cloudflare preview URL.
     - **Screen-Recording Cues (for Tanizaki)**: 2–3 visual demo moments worth capturing (or `None — internal/chore`).
     - **Post-Deploy Watch (for Katai)**: new env vars, API routes, Edge/Worker handlers, or Supabase tables to monitor (or `Standard`).
     - **Release Content Tier**: `Launch Pack` | `Threads Build-in-Public` | `Internal / No Social`.
   - Declare exactly one standalone `User-Facing: Yes` or `User-Facing: No` field, independent of the Agency Handoff block and social tier.
   - **Summary**: concise bullet list of user-facing and technical changes.
   - **Risk Classification**: `Risk: trivial`, `Risk: standard`, or `Risk: high` (with explicit trigger if high).
   - **Verification Evidence**: exact local commands run and pass results (plus any checks skipped/blocked).
   - **Review Focus**: specific files/contracts to inspect if human review is required.

   On public repos, keep Issues, Issue updates, PR descriptions and review/QA comments to sanitized summaries and verifiable acceptance criteria that reveal no sensitive details. Keep exploit repros, exposed endpoints and PII in private chat.
3. **Post-PR Diff & CI Audit**:
   - Fetch both tip commits if needed and inspect the **entire PR patch** from the merge base to the head:
     ```sh
     gh pr view <number> --json number,url,baseRefName,baseRefOid,headRefOid,mergeable,mergeStateStatus,additions,deletions,changedFiles,files
     git diff <baseRefOid>...<headRefOid>
     ```
   - Reconcile `git diff --name-status --find-renames <baseRefOid>...<headRefOid>` with GitHub's complete PR file list. Check its count against `changedFiles` and retrieve missing pages if needed. Compare rename destinations to GitHub's current paths and inspect both paths for risk. Hold classification and readiness if the complete lists cannot be reconciled.
   - Verify zero stray files, zero unintended reverts, and `mergeable === "MERGEABLE"`.
   - Check GitHub status checks if configured:
     ```sh
     gh pr checks <number>
     ```
     If checks are still pending, wait briefly with `gh pr checks <number> --watch` (or report pending status if long-running). If any CI check fails, **STOP** and ping the user with the failing check name and URL.

## Phase 4: Risk-Gated Auto-Merge vs Human Review Ping

For every readiness check and follow-up merge decision, fetch current `baseRefName`, `baseRefOid`, `headRefOid`, PR body, Draft status, mergeability and checks. Evaluate the **entire PR patch** with `git diff <baseRefOid>...<headRefOid>` and reconcile the changed-file list with GitHub as in Phase 3. Hold if any of the three PR fields is missing or differs from the applicable review receipt or merge authorization, including when the target branch changes at the same base SHA. Obtain a fresh review where required and fresh authorization for the verified values before merging. The CLI flag pins the head at merge time. The target branch and base tip checks use the immediate pre-merge metadata read.

- **Classification**. Missing, invalid, duplicate or conflicting `User-Facing: Yes | No` fields hold on Path B. Treat the PR as high risk when declared high or when the live full-diff classifier finds a high-risk trigger. A lower PR label cannot override the live classifier.
- **High-Risk Triggers**:
  1. Auth, authorization, permissions, session, or access-control logic.
  2. Secrets, cryptography, backup/restore, service workers, CSP/security headers, or privacy/wipe lifecycles.
  3. Payments, billing, financial calculations, or statutory/legal/regulatory claims.
  4. Database migrations, persistent storage schema changes, or destructive data-deletion flows.
  5. Public API contracts, cross-module concurrency/locking, or CI/CD / deployment / build config changes (`.github/workflows/**`, `next.config.*`, `vercel.json`, `Dockerfile`).
  6. Large blast radius (`> 500` changed lines or `> 15` files changed across the PR).
- **Readiness blockers**. Draft state, unresolved review findings, merge conflicts, skipped required checks, or missing, pending or failing required CI hold the PR open.

### Path A: Auto-Merge Eligible

Only when **ALL** of the following hold:
- The PR is purely local (non-cloud), explicitly `User-Facing: No`, and non-high-risk across the full diff and PR body.
- The human explicitly authorized Path A for this repository, branch and change scope, and this PR's verified `baseRefName`, `baseRefOid` and `headRefOid`.
- All required local checks and GitHub CI checks passed.
- PR is ready, `MERGEABLE`, and has a clean post-PR diff audit.

Action:
- Immediately before the CLI merge, fetch `baseRefName`, `baseRefOid` and `headRefOid` again and match all three to the authorization and any applicable review receipt. Hold on any mismatch.
- Merge the PR via `gh pr merge <number> --merge --match-head-commit <verified-head-sha>`. Use `--squash` if required. Preserve `staging`.
- Report the merged PR URL, commit SHA, branch flow, and checks verified.

### Path B: Human Review Required

Keep the PR open during shipping. Every Cloud Option A PR stays on Path B, including after local takeover.

**Before requesting authorization and immediately before any delegated local CLI merge:**

1. Reapply the full-diff classification and readiness gates. Match `baseRefName`, `baseRefOid` and `headRefOid` to the applicable review receipt. Any mismatch invalidates the receipt. Update the branch as needed and re-review the current PR. Resolve all readiness blockers.
2. **`User-Facing: Yes` OR `Risk: high`** requires a current Codex `APPROVE` receipt (`### Independent PR Review` from Codex CLI, Engineering Dot / Codex Cloud, or verified Codex GitHub PR Review—with `@codex security review` / Dot deep-review parity required whenever `Risk: high`, never P0/P1 auto-review alone) and Akiko `SHIP READY` (`### Akiko Preview QA (Grok Bot)`). Query trusted provider or GitHub Deployments/CI metadata for the **current active preview serving that exact head**. Match its immutable deployment ID or immutable deployment URL to Akiko's receipt, which must record the head SHA and one of those immutable identifiers from browser checks performed directly at the deployment's immutable URL. Hold if changed or unverifiable. Redeployment at the same alias invalidates the earlier receipt. For a `User-Facing: No` high-risk internal repo whose lack of a preview deployment is verified, record explicit `Preview QA: N/A (no preview deployment)` as a coverage limit in both `ship-it` and `pr-review` before requesting merge authorization. The current Codex receipt and human authorization still apply.
3. **`User-Facing: No` AND non-high-risk** internal chores skip Akiko Preview QA and Sigma release packs, even with an Agency Handoff block and `Internal / No Social`. The social tier governs distribution only.
4. Bind explicit human authorization to the PR's verified `baseRefName`, `baseRefOid` and `headRefOid`. For Cloud Option A, AGY confirms the applicable active preview and fetches and matches all three PR fields again immediately before handoff. The human personally merges in GitHub Mobile/Web after confirming the displayed target branch and head SHA, green up-to-date checks backed by GitHub Ruleset **Require branches to be up to date**, and the active preview where required. The UI has no atomic `--match-head-commit` guard. Hold on any mismatch.
5. For purely local Path B, run `gh pr merge <number> --match-head-commit <verified-head-sha>` only on express delegation for all three verified PR fields. Fetch and match them against the authorization and applicable review receipt again immediately before the CLI merge. Preserve `staging`. On any mismatch, stop and re-evaluate review, preview QA and authorization.

Include these details in the handoff:

- **PR**. Give the number, URL, target branch, both tip SHAs and patch size.
- **Human review triggers**. List the exact triggers from the full diff and PR metadata.
- **What to review**. Give 3 to 7 concrete file/line checkpoints covering behavior, edge cases and relevant invariants.
- **Checks and diff status**. Give local and GitHub CI results and current mergeability.
- **Next step**. While held, name the missing review, preview receipt, classification or check. Withhold the merge authorization prompt. Once the gates pass, give the verified target branch, both tip SHAs and applicable preview evidence. Hand off Cloud Option A for human merge in GitHub Mobile/Web. For purely local Path B, ask for explicit delegation as `merge PR #<number> (target <baseRefName>, base <baseRefOid>, head <headRefOid>)`.
