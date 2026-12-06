---
name: pr-review
description: >-
  Use this skill whenever the user says "pr-review", "review PR", "review the pending PR",
  or asks to audit an open GitHub pull request before merging. Fetches the full PR diff,
  commits, and CI status via gh, classifies risk across the entire PR, runs ONE fresh
  independent read-only review via Codex CLI or Codex Cloud, posts an authorized
  review receipt, and returns the verdict and merge readiness.
---

# PR Review (Independent Full-PR Audit & Executive Verdict)

Run one fresh read-only audit of the open PR. Keep the worktree read-only. Merge authorization must identify the PR and its verified `baseRefName`, `baseRefOid` and `headRefOid`. The human executes Cloud Option A release merges in GitHub Mobile/Web, including after local takeover. Any explicitly delegated purely local merge follows the `ship-it` gates as a separate action.

## Phase 0: Locate Target PR & Gather Ground Truth

1. Verify GitHub CLI authentication (`gh auth status`) and resolve the target PR:
   - If the user named a PR number (`#13`), inspect that PR directly.
   - Otherwise, auto-detect the open PR for the current branch (`gh pr view --json number,url,title,headRefName,baseRefName`), falling back to the latest open PR in the repo (`gh pr list --state open --limit 5 --json number,url,title,headRefName,baseRefName`). If multiple open PRs exist and none matches the current branch, ask the user which PR to review.
2. Fetch full PR metadata, commits, files, and CI check status:
   ```sh
   gh pr view <number> --json number,url,title,body,author,headRefName,baseRefName,headRefOid,baseRefOid,isDraft,mergeable,mergeStateStatus,additions,deletions,changedFiles,commits,files
   gh pr checks <number>
   ```
3. Compute the exact PR patch with `git diff <baseRefOid>...<headRefOid>` from the merge base to the head.
   - Confirm both commits are available to the reviewer and the review checkout matches `headRefOid`. For local review, fetch the base/head refs if needed, stop writers and check `git status --short`. For Cloud Option A, use the recorded Issue and exact PR head ref to confirm continuity and workflow origin.
   - Reconcile `git diff --name-status --find-renames <baseRefOid>...<headRefOid>` with GitHub's complete PR file list. Check its count against `changedFiles` and retrieve missing pages if needed. Compare rename destinations to GitHub's current paths and inspect both paths for risk. Hold classification and readiness if the complete lists cannot be reconciled.
   - Capture `baseRefName`, both tip SHAs, the reconciled changed-file list and the patch's additions and deletions.

## Phase 1: Full-PR Risk Classification & Route Selection

Inspect all changed files across the reconciled three-dot PR patch against these high-risk triggers:
1. Auth, authorization, permissions, session, or access-control logic.
2. Secrets, cryptography, backup/restore, service workers, CSP/security headers, or privacy/wipe lifecycles.
3. Payments, billing, financial calculations, or statutory/legal/regulatory compliance claims.
4. Database migrations, persistent storage schema changes, or destructive data-deletion flows.
5. Public API contracts, cross-module concurrency/locking, or CI/CD / deployment / build configs.
6. Large blast radius (`> 500` changed lines or `> 15` files changed).

Treat the PR as `Risk: high` if the PR declares high risk or the live full-diff classifier finds any high-risk trigger. The live classifier overrides lower labels. Require exactly one valid standalone `User-Facing: Yes` or `User-Facing: No` field for readiness. Missing, invalid, duplicate or conflicting fields hold on Path B. Agency Handoff and Release Content Tier are independent of that classification.

Select the verified local review route:
- **High Risk**. Use `agy-codex --route complex --risk high --deep-review` to combine correctness, security, data, privacy, regressions and thermo-nuclear maintainability in one review.
- **Standard Risk**. Use `agy-codex --route standard --review` when high risk neither applies nor is declared.

## Phase 2: Fresh Independent Read-Only Review

1. **Primary Reviewer (Codex CLI)**:
   - Validate first with `--dry-run`, then execute ONE fresh ephemeral read-only Codex CLI review (`--cd <absolute-repo-path>`):
     - Supply only neutral inputs including PR title and intent, `baseRefName`, both tip SHAs, the exact three-dot patch scope and reconciled file list, connected callers, applicable repo rules (`AGENTS.md`, `PRD.md`, `ARCHITECTURE.md`), and raw CI/local check results. Require the reviewer to return the verified `baseRefName`, `baseRefOid` and `headRefOid` with the verdict.
     - Exclude builder transcripts and prior conclusions.
     - Instruct the reviewer to return:
       1. Verdict: **`APPROVE`** (zero blocking findings) or **`REQUEST CHANGES`** (with concrete blockers).
       2. Plain-English executive summary of what the PR actually changes (3 to 5 bullets).
       3. Risk-area verification results (security, privacy/wipe, statutory/business logic, regressions, maintainability).
       4. Any concrete findings with exact `file:line`, severity (`Critical`/`High`/`Medium`/`Low`), failure scenario, and minimal fix.
       5. Coverage limits (e.g., checks not re-run in read-only sandbox or live browser flows).
2. **Codex GitHub PR Review / Engineering Dot / Codex Cloud (Cloud Option A)**:
   - Follow `<workflow-checkout>/cloud/remote-workflow/SKILL.md` and `DOT-PROFILE.md`. For standard Cloud Option A PRs, accept verified **Codex GitHub PR Review** (`@codex review` / Automatic review guided by `AGENTS.md` `## Review guidelines`) over the reconciled three-dot patch (`baseRefName`, `baseRefOid`, `headRefOid`). For **high-risk** Cloud PRs, require **`@codex security review` or Engineering Dot / fresh Codex Cloud deep-review parity** (combining security/data, regressions, and thermo-nuclear maintainability—standard P0/P1 auto-review alone is insufficient for high risk). Require read-only review and zero publication.
3. **Confirmed Usage-Limit Fallback (AGY Recovery)**:
   - ONLY if Codex returns an explicit signed-in usage/credit-limit error (not transient errors, auth failures, or network issues), record the limit/reset message and immediately delegate the exact same neutral prompt to ONE fresh zero-context read-only AGY `research` subagent (`invoke_subagent` with `TypeName: "research"`). Never substitute your own self-review in the current conversation context.

## Phase 3: Post Structured Review Comment on GitHub PR

When authorized to post, confirm the verdict and scope, and match the reviewed `baseRefName`, `baseRefOid` and `headRefOid` to current PR metadata before using `gh pr comment <number> --body-file <file>` for the sanitized receipt. AGY posts the receipt for verified Codex Cloud reviews. On public repositories, keep all GitHub Issues, Issue updates, PR descriptions and review/QA comments to sanitized summaries and verifiable acceptance criteria that reveal no sensitive details. Keep exploit repros, exposed endpoints and PII in private chat. Exclude secrets, personal data and account identifiers from all receipts.

- Header: `### Independent PR Review — <APPROVE | REQUEST CHANGES>`
- Metadata includes the reviewed target branch `baseRefName`, base tip `baseRefOid`, head tip `headRefOid`, patch size (`+<additions> / -<deletions>`, `<N>` files), and reviewer route (Codex CLI deep or standard review, Codex GitHub PR / Engineering Dot review, Codex Cloud, or AGY zero-context research fallback).
- Plain-English summary, risk areas checked, check status, coverage limits, and either `No blocking findings` or sanitized actionable blockers.

## Phase 4: Executive Verdict in Chat (10-Second Decision View)

Fetch current PR metadata and check status before declaring readiness. Apply Phase 1 to the current three-dot patch and PR body. A change to `baseRefName`, `baseRefOid` or `headRefOid` invalidates the review receipt and any merge authorization, including a retarget at the same base SHA. Update the branch as needed and re-review the current PR. Codex review is pending if the AGY fallback ran or any reviewed field cannot be confirmed. Hold for invalid classification, uncertain workflow origin, Draft status, merge conflicts, unresolved findings or incomplete required checks. Confirm the PR is purely local before requesting delegated CLI merge.

- **`User-Facing: Yes` OR `Risk: high`** requires a current Codex `APPROVE` receipt and Akiko `SHIP READY` (`### Akiko Preview QA (Grok Bot)`). Before asking for human authorization, query trusted provider or GitHub Deployments/CI metadata for the **current active preview serving the exact PR head**. Match the immutable deployment ID or immutable deployment URL to the receipt. Akiko's receipt must record both the exact head SHA and the immutable identifier from browser checks performed directly against that deployment's immutable URL. Hold if changed or unverifiable, including after redeployment at the same alias. For a `User-Facing: No` high-risk internal repo whose lack of a preview deployment is verified, record explicit `Preview QA: N/A (no preview deployment)` as a coverage limit in both `pr-review` and `ship-it` before asking for human authorization. The current Codex receipt and human authorization still apply.
- **`User-Facing: No` AND non-high-risk** internal chores skip Akiko Preview QA and Sigma release packs, even with an Agency Handoff block and `Internal / No Social`. The social tier governs distribution only.

Reply concisely to the user with:
1. **Verdict Banner**. Use **`Codex Review Pending`** when pending, **`REQUEST CHANGES — Blockers Found`** for a current review with blockers, **`APPROVE — Preview QA Required`** when `User-Facing: Yes` or `Risk: high` still needs a valid Akiko receipt, or **`APPROVE — Merge on Hold`** if any other gate is pending. Use **`APPROVE — Ready for Human Merge Authorization`** only after the applicable gates pass. Include PR number, URL, target branch and both tip SHAs.
2. **What the PR changes** (3 to 5 plain-English bullets).
3. **Risk & Checks Audit**:
   - Risk level & each triggered risk area checked (pass/fail).
   - GitHub CI status + local verification status + mergeability (`MERGEABLE` / conflicts).
4. **Blockers or Notes**:
   - If `REQUEST CHANGES`, give each blocker's file and line, severity, failure scenario and minimal fix.
   - If `APPROVE`: explicitly confirm zero blocking findings and note any non-blocking observations or coverage limits.
5. **Clear Next Step**:
   - While held, name the missing classification, review, preview receipt, or check. Withhold the merge authorization prompt.
   - After the gates pass, request explicit human authorization for the PR's `baseRefName`, `baseRefOid` and `headRefOid`. For Cloud Option A, AGY fetches and matches all three fields again immediately before handing them off with applicable preview evidence. The human personally merges in GitHub Mobile/Web after confirming the displayed target branch and head SHA, green up-to-date checks backed by GitHub Ruleset **Require branches to be up to date**, and the active preview where applicable. The UI has no atomic `--match-head-commit` guard. Hold on any mismatch.
   - For purely local PRs, request explicit delegation as `merge PR #<number> (target <baseRefName>, base <baseRefOid>, head <headRefOid>)`. The separate `ship-it` follow-up rechecks all gates, including trusted active preview metadata where required, and matches all three PR fields again immediately before `gh pr merge <number> --match-head-commit <verified-head-sha>`. Preserve `staging`. Hold on any mismatch and re-evaluate review, QA and authorization.
   - On Codex `REQUEST CHANGES` for the current head, identify the next fix. Use the issue's scoped authorizations for any commit, push or PR update.
