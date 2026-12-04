---
name: pr-review
description: >-
  Use this skill whenever the user says "pr-review", "review PR", "review the pending PR",
  or asks to audit an open GitHub pull request before merging. Fetches the full PR diff,
  commits, and CI status via gh, classifies risk across the entire PR, runs ONE fresh
  independent read-only review via Codex CLI (auto-selecting high-risk --deep-review when
  needed, with fresh zero-context AGY research subagent fallback on confirmed usage limits),
  posts a structured review comment to the GitHub PR, and returns a 10-second executive
  APPROVE or REQUEST CHANGES verdict without merging until the user explicitly authorizes it.
---

# PR Review (Independent Full-PR Audit & Executive Verdict)

Run a fresh, zero-context, read-only audit of an open GitHub Pull Request so the user can decide whether to merge in 10 seconds without manually reading diffs. Never edit repository files and never merge the PR during `pr-review` — merging always requires the user's explicit follow-up (e.g., `"merge PR #<number>"`).

## Phase 0: Locate Target PR & Gather Ground Truth

1. Verify GitHub CLI authentication (`gh auth status`) and resolve the target PR:
   - If the user named a PR number (`#13`), inspect that PR directly.
   - Otherwise, auto-detect the open PR for the current branch (`gh pr view --json number,url,title,headRefName,baseRefName`), falling back to the latest open PR in the repo (`gh pr list --state open --limit 5 --json number,url,title,headRefName,baseRefName`). If multiple open PRs exist and none matches the current branch, ask the user which PR to review.
2. Fetch full PR metadata, commits, files, and CI check status:
   ```sh
   gh pr view <number> --json number,url,title,body,author,headRefName,baseRefName,headRefOid,baseRefOid,mergeable,mergeStateStatus,additions,deletions,changedFiles,commits,files
   gh pr checks <number>
   ```
3. Compute the exact PR diff scope (`<baseRefName>..<headRefName>`):
   - Confirm local checkout matches `headRefOid` (or fetch `origin <baseRefName>` / `origin <headRefName>` read-only if needed) and verify `git status --short` has no active uncommitted writers before launching the independent reviewer.
   - Capture the full PR diff identity (base SHA, head SHA, changed file list, additions/deletions).

## Phase 1: Full-PR Risk Classification & Route Selection

Inspect ALL changed files across the entire PR (`<base>..<head>`, not just the latest commit) against high-risk triggers:
1. Auth, authorization, permissions, session, or access-control logic.
2. Secrets, cryptography, backup/restore, service workers, CSP/security headers, or privacy/wipe lifecycles.
3. Payments, billing, financial calculations, or statutory/legal/regulatory compliance claims.
4. Database migrations, persistent storage schema changes, or destructive data-deletion flows.
5. Public API contracts, cross-module concurrency/locking, or CI/CD / deployment / build configs.
6. Large blast radius (`> 500` changed lines or `> 15` files changed).

Select the verified review route:
- **High Risk** (any trigger matched): `agy-codex --route complex --risk high --deep-review` (combines correctness, security/data/privacy, regressions, and thermo-nuclear maintainability in ONE review).
- **Standard Risk** (no high-risk triggers): `agy-codex --route standard --review`.

## Phase 2: Fresh Independent Read-Only Review

1. **Primary Reviewer (Codex CLI)**:
   - Validate first with `--dry-run`, then execute ONE fresh ephemeral read-only Codex CLI review (`--cd <absolute-repo-path>`):
     - Supply ONLY neutral inputs: PR title/intent, `<baseRefOid>..<headRefOid>` exact diff scope and file list, connected callers, applicable repo rules (`AGENTS.md`, `PRD.md`, `ARCHITECTURE.md`), and raw CI/local check results.
     - Exclude builder transcripts and prior conclusions.
     - Instruct the reviewer to return:
       1. Verdict: **`APPROVE`** (zero blocking findings) or **`REQUEST CHANGES`** (with concrete blockers).
       2. Plain-English executive summary of what the PR actually changes (3 to 5 bullets).
       3. Risk-area verification results (security, privacy/wipe, statutory/business logic, regressions, maintainability).
       4. Any concrete findings with exact `file:line`, severity (`Critical`/`High`/`Medium`/`Low`), failure scenario, and minimal fix.
       5. Coverage limits (e.g., checks not re-run in read-only sandbox or live browser flows).
2. **Confirmed Usage-Limit Fallback (AGY Recovery)**:
   - ONLY if Codex returns an explicit signed-in usage/credit-limit error (not transient errors, auth failures, or network issues), record the limit/reset message and immediately delegate the exact same neutral prompt to ONE fresh zero-context read-only AGY `research` subagent (`invoke_subagent` with `TypeName: "research"`). Never substitute your own self-review in the current conversation context.

## Phase 3: Post Structured Review Comment on GitHub PR

Post a concise, sanitized (zero secrets, zero personal data, zero account identifiers) review comment on the PR using `gh pr comment <number> --body ...` (using `gh pr comment` works reliably even on self-authored PRs where GitHub rejects `gh pr review --approve`):

- Header: `### Independent PR Review — <APPROVE | REQUEST CHANGES>`
- Metadata: Reviewed commit `<headRefOid>` against `<baseRefName>` (`+<additions> / -<deletions>`, `<N>` files), reviewer route (`Codex CLI high-risk deep review` or `standard review` or `AGY zero-context research fallback`).
- Plain-English summary of changes, risk-area verification checkmarks, CI/check status, and either `"No blocking findings"` or the numbered list of blockers (`severity`, `file:line`, failure scenario, minimal fix), plus coverage limits.

## Phase 4: Executive Verdict in Chat (10-Second Decision View)

Before replying, re-fetch `headRefOid` with `gh pr view <number> --json headRefOid` and compare it with the reviewed SHA. Codex review is pending if the AGY fallback ran or the reviewed SHA cannot be confirmed as the current PR head.

Reply concisely to the user with:
1. **Verdict Banner**: **`Codex Review Pending`** when pending (include any `REQUEST CHANGES` findings below), **`REQUEST CHANGES — Blockers Found`** for a current Codex review with blockers, **`APPROVE — Preview QA Required`** for a user-facing product PR with Codex `APPROVE` on the current head, or **`APPROVE — Ready to Merge`** for an internal/chore PR with Codex `APPROVE` on the current head. Include PR `#<number>` (<PR URL>, `<head> -> <base>`).
2. **What Actually Shipped** (3 to 5 plain-English bullets — zero diff reading required).
3. **Risk & Checks Audit**:
   - Risk level & each triggered risk area checked (pass/fail).
   - GitHub CI status + local verification status + mergeability (`MERGEABLE` / conflicts).
4. **Blockers or Notes**:
   - If `REQUEST CHANGES`: numbered list of blockers with clickable `file://` links, severity, why it matters, and minimal fix.
   - If `APPROVE`: explicitly confirm zero blocking findings and note any non-blocking observations or coverage limits.
5. **Clear Next Step**:
   - If Codex review is pending, explain why and ask for Codex review of the current PR head when available. Withhold the merge authorization prompt.
   - On Codex `APPROVE` for the current head of a user-facing product PR (the PR body includes `Agency Handoff (Grok Bots)` or declares a `Release Content Tier` other than `Internal / No Social`), say *"Obtain Akiko Preview QA `SHIP READY` on the deployed preview of the current PR head before replying `merge PR #<number>` to authorize the merge."*
   - On Codex `APPROVE` for the current head of an internal/chore PR, say *"Reply `merge PR #<number>` to merge into `<base>` (preserving `staging`)."*
   - On Codex `REQUEST CHANGES` for the current head: *"Reply `fix PR #<number>` and I'll resolve the blockers, re-verify, and update the PR."*
