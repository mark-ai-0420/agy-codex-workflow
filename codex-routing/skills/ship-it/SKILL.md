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

Execute this runbook ONLY when the user explicitly invokes it (e.g., `"ship it"`). A bare `"ship it"` authorizes only Phase 0–1 inspection, audit, and checks. Release actions require explicit human authorization under the Remote Push Gate. Never run this workflow unprompted, never force-push, and never push directly to `main` or `master`.

## Phase 0: Target & Environment Verification

1. Inspect repository state and GitHub CLI auth:
   ```sh
   git status --short --branch
   git remote -v
   gh auth status
   ```
   If `gh` is missing or unauthenticated, stop and report the exact blocker.
2. Determine the **branch and PR flow** automatically:
   - **On `staging`**: push to `origin staging` and target PR `staging -> <default-branch>` (typically `main`). Never delete `staging` on merge.
   - **On a feature branch** (not `main`, `master`, or `staging`): push to `origin <current-branch>` and target PR `<current-branch> -> staging` if `origin/staging` exists, otherwise `<current-branch> -> <default-branch>`.
   - **Directly on `main` or `master`**: **STOP** immediately. Do not commit or push directly to the default branch; ask the user whether to branch to `staging` or a feature branch first.
3. Detect `<default-branch>` cleanly via `gh repo view --json defaultBranchRef --jq .defaultBranchRef.name`.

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
2. Create (`gh pr create`) or update (`gh pr edit`) the PR with a structured body containing:
   - **Summary**: concise bullet list of user-facing and technical changes.
   - **Risk Classification**: `trivial`, `standard`, or `high` (with explicit trigger if `high`).
   - **Verification Evidence**: exact local commands run and pass results (plus any checks skipped/blocked).
   - **Review Focus**: specific files/contracts to inspect if human review is required.
   - **Agency Handoff (Grok Bots)** *(include for user-facing/product repos; omit on internal chores)*:
     - **User-Facing Value (for Sigma)**: 2–3 plain-English bullets on what improved for users (no dev jargon).
     - **Verified URL & Routes**: canonical production URL verified from source config (`metadataBase`, `package.json`, or `README.md`) plus affected routes.
     - **Preview QA Focus (for Akiko)**: exact desktop/mobile/offline flows or privacy invariants to test on the Vercel/Cloudflare Preview URL.
     - **Screen-Recording Cues (for Tanizaki)**: 2–3 visual demo moments worth capturing (or `None — internal/chore`).
     - **Post-Deploy Watch (for Katai)**: new env vars, API routes, Edge/Worker handlers, or Supabase tables to monitor (or `Standard`).
     - **Release Content Tier**: `Launch Pack` | `Threads Build-in-Public` | `Internal / No Social`.
3. **Post-PR Diff & CI Audit**:
   - Inspect the **entire PR diff** (`<base>..<head>`, including earlier commits in the PR, not just the latest commit):
     ```sh
     gh pr view <number> --json number,url,mergeable,mergeStateStatus,additions,deletions,changedFiles,files
     gh pr diff <number> --name-only
     ```
   - Verify zero stray files, zero unintended reverts, and `mergeable === "MERGEABLE"`.
   - Check GitHub status checks if configured:
     ```sh
     gh pr checks <number>
     ```
     If checks are still pending, wait briefly with `gh pr checks <number> --watch` (or report pending status if long-running). If any CI check fails, **STOP** and ping the user with the failing check name and URL.

## Phase 4: Risk-Gated Auto-Merge vs Human Review Ping

Evaluate the **entire PR diff** (`<base>..<head>`) and PR body against these **Human Review Triggers**:

- **User-Facing Product Trigger**: If `Agency Handoff (Grok Bots)` applies or the declared `Release Content Tier` is anything other than `Internal / No Social`, block auto-merge and follow Path B.
- **High-Risk Triggers (ANY match blocks auto-merge and requires Human Review)**:
  1. Auth, authorization, permissions, session, or access-control logic.
  2. Secrets, cryptography, backup/restore, service workers, CSP/security headers, or privacy/wipe lifecycles.
  3. Payments, billing, financial calculations, or statutory/legal/regulatory claims.
  4. Database migrations, persistent storage schema changes, or destructive data-deletion flows.
  5. Public API contracts, cross-module concurrency/locking, or CI/CD / deployment / build config changes (`.github/workflows/**`, `next.config.*`, `vercel.json`, `Dockerfile`).
  6. Large blast radius (`> 500` changed lines or `> 15` files changed across the PR) or any unresolved independent review finding, merge conflict, skipped required check, or failing CI check.

### Path A: Auto-Merge Eligible
Only when **ALL** of the following hold:
- Zero Human Review Triggers matched across the full PR diff and PR body.
- All required local checks and GitHub CI checks passed.
- PR is `MERGEABLE` with clean post-PR diff audit.

Action:
- Merge the PR cleanly via `gh pr merge <number> --merge` (use `--squash` only if the repository enforces squash-only; **never** pass `--delete-branch` when `<current-branch>` is `staging`).
- Report the merged PR URL, commit SHA, branch flow, and checks verified.

### Path B: Human Review Required (Do NOT Merge)
When **ANY** Human Review Trigger matched, or CI is failing/pending/missing where required, or a conflict exists:

Action:
- Leave the PR **open** (do not merge).
- When the User-Facing Product Trigger matches, a follow-up `merge PR #<number>` requires verification before merging. Confirm Codex `pr-review` returned `APPROVE` for the current PR head, Akiko Preview QA returned `SHIP READY` on the deployed preview of that same head, and the user explicitly authorized the merge. Passing review and QA still leaves the PR on Path B.
- **Ping the user clearly** using this exact structure:
  - **PR Ready for Human Review**: `#<number>` (<PR URL>) — `<head> -> <base>` (`+<additions> / -<deletions>`, `<N>` files)
  - **Why Human Review Is Needed**: list the exact trigger(s) matched (e.g., high-risk privacy/wipe lifecycle, statutory wording, `>500` lines / `>15` files).
  - **What to Review** (3 to 7 concrete, clickable file/line checkpoints — never a generic "please review"):
    - Exact files, key behavioral changes, edge cases, and privacy/security invariants to verify.
  - **Checks & Diff Status**: local checks passed, GitHub CI status, mergeable status.
  - **Next Step**:
    - User-facing product PR: *"Reply `pr-review` to run an independent audit of PR `#<number>`. After `APPROVE`, obtain Akiko Preview QA `SHIP READY` on the deployed preview, then reply `merge PR #<number>` to authorize the merge."*
    - Other PR: *"Reply `pr-review` to run an independent audit of PR `#<number>`, or `merge PR #<number>` once reviewed."*
