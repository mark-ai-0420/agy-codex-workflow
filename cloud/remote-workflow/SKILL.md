---
name: remote-workflow
description: Run Option A with AGY Remote building and Codex GitHub PR / Engineering Dot reviewing via GitHub Issue handoffs, offline spec checks, and human-controlled releases.
---

# Option A cloud workflow

## Ownership and disclosure

- **Plane 1 — Build & Architect (`AGY Remote` / `AGY Local`).** In Cloud Option A (laptop off), **AGY Remote is the default builder**: it owns requirements, the canonical GitHub Issue, Goldfish gate verification, substantive implementation (including `/swarm` when warranted), tests, build-time localhost UI checks, Draft/Ready PR creation, and **fixing Codex PR review findings by default** (preserving single-writer ownership and Gemini-builds / GPT-reviews cross-model independence). Local Mac/Windows sessions remain optional and seamlessly interoperable (using `agy-codex` for local Codex CLI delegation on the same Issue, feature branch, and PR). The human merges releases into `main` and `staging`.
- **Plane 2 — Static Code Quality & Codex Automation (`Codex GitHub PR` + `1 Engineering Dot`).** Standard PRs receive automatic cross-model review via **Codex GitHub PR Review** (`@codex review` guided by the repo's `AGENTS.md` `## Review guidelines`). For complex/high-risk work, one dedicated **Engineering Dot** ([DOT-PROFILE.md](DOT-PROFILE.md)) watches labeled Issues/PRs (`goldfish`, `deep-review`) and automatically dispatches fresh, isolated **Codex Cloud** tasks for Goldfish 4-part JSON verdicts and high-risk deep reviews (`@codex security review` + thermo-nuclear maintainability), posting sanitized `### Independent PR Review` receipts bound to `baseRefName`, `baseRefOid`, and `headRefOid`. `@codex` or the Dot pushes code fixes **only** on explicit writer handoff after AGY stops pushing (followed by fresh review and preview QA on the new head). Strict code/spec/PR/CI scope only—never overlaps Plane 3 Grok Bots.
- **Plane 3 — Deployed Preview QA, Live Ops & Agency (`Grok Bots`).** Product repositories are read-only. The sole product GitHub write exception is Akiko Yosano's single `### Akiko Preview QA (Grok Bot)` PR comment. Draft it in chat and post or update it only after explicit human `Approve`. The human posts it if the connector cannot restrict Akiko to comments. Akiko reads the current-head Codex/Dot review receipt (`### Independent PR Review` or Codex GitHub PR review) first, skips static checks already covered, and owns live Vercel/Cloudflare preview QA. She runs browser checks directly against the identified deployment's immutable URL and issues `HOLD — FIX REQUIRED` if she cannot verify which deployment served the checks.
- Katai owns live post-deploy infrastructure monitoring. Sigma and Tanizaki own post-merge social and media release packs. Atsushi prototypes with dummy data in `~/poc-workspace/<slug>/` and hands approved repository or deployment graduations to Plane 1. Only in the separate private `mark-ai-0420/grok-bots` repository may Kunikida and specialists open `grokbot/YYYY-MM-DD-<topic>` PRs. AGY Remote audits them and the human merges. Grok Bots use `grok-bots/BRIDGE.md` as their contract and need no duplicate copy of this skill.
- **Public repo disclosure.** Across Issues, Issue updates, PR descriptions and review/QA comments, publish only a sanitized summary, a verifiable acceptance criterion that reveals no sensitive details, and sanitized workflow metadata. Keep sensitive security evidence, exposed endpoints and PII in private chat. Keep credentials and restricted preview details out of public handoffs.

## Canonical GitHub Issue and checkpoint authority

Use these seven Issue headings in this order. Preserve the reviewed Goal and Acceptance Criteria while appending revision, ownership, checkpoint, verification and decision history in Issue comments. Record the current state under the corresponding headings. Sanitize every public update.

```markdown
## Goal
## Repository and Branch
## Owned Files
## Acceptance Criteria
## Changed Files
## Verification Results
## Remaining Work
```

Map `AGY Fix / Feature Intake` into the Issue. Put `Observed Behavior & Evidence` and `Suggested Minimal Scope` under Goal, `Expected Behavior / Acceptance Criterion` under Acceptance Criteria, and `Repo & Target` under Repository and Branch. Record the base SHA, exact feature ref and PR under Repository and Branch as they become known. Record the current writer and succession under Owned Files.

Human checkpoint authorization explicitly covers commits, fast-forward pushes, Issue updates and Draft PR updates for one `{repo, issue, exact branch ref, intended scope, named writer/succession}`. Stop before any action outside the approved scope. Keep one active writer and one PR per Issue.

1. When AGY opens the first branch, use `agent/<issue>-<slug>`. When Codex Cloud is first writer, use its native `codex/...` ref if it can be selected or revealed before pushing. Record and authorize the exact ref before publication. If the UI hides it before push and no PR exists, export the patch for the authorized writer to apply and publish on `agent/<issue>-<slug>`.
2. Once a Draft PR exists, apply follow-ups and patch fallbacks to that same recorded head ref and update the existing PR. If replacing the ref is unavoidable, obtain explicit human approval to replace the PR, close or supersede the prior PR, record the new ref and PR in the Issue, and invalidate prior review and QA receipts.
3. To transfer between cloud and local sessions, stop the outgoing writer and record the current feature ref, exact head SHA, PR, pending work and named successor. Preserve unpublished work through an authorized checkpoint or a deliberate patch transfer. The successor verifies the starting revision and continues on the same feature ref. Release branches receive changes only through the human merge flow.

## Freeze the spec and verify Goldfish

1. Before review, AGY captures the exact frozen Issue Markdown and pins the target checkout base SHA. List every required linked-spec relative path inside `## Goal` or `## Acceptance Criteria` so it is part of the canonical hash. Save that independent inventory for both checks. Every linked spec must be a regular file below the target repo root, with no symlink component in its relative path.
2. Compute the canonical digest and supply the inputs below to one fresh read-only, child-free Goldfish reviewer on the pinned revision. Save its single fenced JSON block as `verdict.json`, omitting the fences. Verify the verdict offline. In a copy of the frozen Issue, replace any previous spec verdict and linked-spec records under `## Verification Results` with the exact lines the helper prints. This is the launch handoff. Keep the Goal and Acceptance Criteria blocks byte-for-byte as supplied for review. Preserve earlier review history in Issue comments.
3. Verify the launch handoff offline before launch. Supply one `--expected-linked-spec` argument per frozen path in **both** `--verify-verdict` and `--check-handoff` whenever the inventory is nonempty. Use the frozen inventory from the hashed Issue sections. The reviewer verdict and mutable verification lines cannot supply it. A refusal or material spec/base drift requires re-review.
4. For Codex Cloud or the local wrapper, give the builder the exact reviewed blocks, verified canonical SHA-256, frozen relative paths and raw-byte SHA-256 digests, and reviewed base SHA. Materialize that revision before a local wrapper launch, using the launch handoff at the checkout root as `.agent-handoff.md`. Before edits the builder checks starting `HEAD`, canonical hash, and exact frozen inventory and byte digests in that starting checkout. Refuse and request re-review on revision, spec, path, symlink or byte drift.

### Offline CLI

The bundled `scripts/spec_gate.py` requires Python 3.11+ and the standard library. Set `gate` to the actual helper path and `target_repo` to the target checkout. `--handoff-file -` reads Markdown from stdin. A refusal exits 2 with a diagnostic on stderr. The verdict and handoff checks require a repository path, verify raw-byte linked digests, reject symlinks and duplicate file identities, and require an exact inventory match by file identity when given expected paths.

```sh
python3 "$gate" --spec-hash --handoff-file frozen-issue.md
python3 "$gate" --verify-verdict verdict.json --handoff-file frozen-issue.md \
  --repo "$target_repo" --expected-linked-spec docs/spec.md --expected-linked-spec docs/criteria.md
python3 "$gate" --check-handoff --handoff-file launch-handoff.md \
  --repo "$target_repo" --expected-linked-spec docs/spec.md --expected-linked-spec docs/criteria.md
```

The example inventory contains two paths. Substitute the frozen paths, or omit the repeated arguments when it is empty. `--spec-hash` prints the digest. `--verify-verdict` prints the receipt and linked-spec lines. `--check-handoff` prints `OK (Spec SHA-256: <digest>)`.

## Review routing & Codex Cloud fallback prompts

In default Cloud Option A mode:
- **Standard PR review:** Let **Codex GitHub Automatic Review** (or comment `@codex review`) audit AGY Remote's PR directly inside GitHub using the repo's `AGENTS.md` `## Review guidelines`. AGY fixes findings on the same branch; Codex re-reviews the delta.
- **Goldfish & high-risk deep review:** Label the Issue `goldfish` or the PR `deep-review` (or comment `@codex security review`) so the **Engineering Dot** ([DOT-PROFILE.md](DOT-PROFILE.md)) dispatches a fresh Codex Cloud task without manual copy/paste.
- **Manual Codex Cloud fallback:** Use the self-contained offline prompts below whenever the Engineering Dot is unavailable or you explicitly assign a heavy cloud build directly to Codex Cloud.

Replace each bracketed placeholder with exact input before launching manual Codex Cloud tasks. Materialize the pinned checkout, helper and needed inputs under authorized setup before the agent phase. Include Issue Markdown, schema content, linked-file inputs when needed, raw checks, and any required base/head Git objects locally. These prompts work with agent-phase outbound internet disabled. If any required input is unavailable, report the missing evidence in the task result.

### Goldfish pre-code review

```text
In this fresh read-only task, review the frozen Issue Markdown [exact Markdown] at [reviewed base SHA]. Confirm starting HEAD and canonical spec SHA-256 [digest] with the supplied offline helper. Required linked-spec paths from the hashed sections: [exact paths or empty]. Inspect those files in the pinned checkout, requiring regular files with no symlink components, and compute each raw-byte SHA-256.

Return exactly one fenced json block conforming to [contents of spec-review-schema.json]. Use comprehension_paraphrase, architectural_fit, and adversarial_critic for the three review lenses. Return verdict READY only with no blockers, otherwise NOT_READY with concrete locations, failure scenarios and minimal remedies. Echo canonical_spec_sha256, include the linked_specs path/digest entries from the frozen inventory and disclose coverage_limits. Make no edits and start no child agents. Return the verdict in this task only. Do not publish or use outbound internet.
```

### Implementation

```text
Implement only the reviewed Goal and Acceptance Criteria [exact blocks] using [launch handoff with verified receipt]. Starting base SHA: [SHA]. Verified canonical digest: [SHA-256]. Frozen linked-spec inventory: [relative path and raw-byte SHA-256 for each, or empty]. Before any edit, confirm git rev-parse HEAD equals the base SHA, hash the supplied exact blocks with the offline helper, and compare to the verified digest. Run --check-handoff against the starting checkout with the frozen expected paths. Compare the recorded path/digest inventory to the supplied reviewed inventory and verify every path is a regular file inside the checkout with no relative symlink component and the reviewed raw bytes. Stop and request re-review on any drift.

Respect [owned files and applicable repo rules]. Run [checks] and return changed paths, raw check results and the patch or local checkpoint identity. Use only prepared local inputs and keep outbound internet off. AGY or the authorized writer handles publication separately through the approved checkpoint flow [scope, writer and exact ref], using the patch fallback when needed. Never merge a release.
```

### Post-code independent review

```text
In one fresh read-only task with no builder history, independently audit [intent and criteria] for target [baseRefName]. Confirm both tip SHAs and inspect the full patch with git diff [baseRefOid]...[headRefOid] using those exact local Git objects. Reconcile its changed-file list with the supplied complete GitHub PR file list [paths]. Review correctness, criteria, regressions and maintainability using [connected callers and repo rules] and [raw check evidence]. For high risk combine that review with security/data and deep maintainability checks. Return APPROVE only with zero blocking findings and a reconciled file list, otherwise REQUEST CHANGES with severity, file:line where applicable, failure scenario and minimal remedy. Include the target branch, both tip SHAs, check evidence and coverage limits. Make no edits, launch no children, and do not publish or use outbound internet.
```

Stop writers before post-code review. For standard PRs, verify Codex GitHub PR Review covered the current `baseRefName`, `baseRefOid`, and `headRefOid`; for high-risk PRs, require `@codex security review` or Engineering Dot / Codex Cloud deep-review parity (standard P0/P1 auto-review alone is insufficient for high risk). AGY or the Engineering Dot verifies `baseRefName`, `baseRefOid`, and `headRefOid` against the current PR, then posts the sanitized `### Independent PR Review — <APPROVE | REQUEST CHANGES>` comment with all three fields, checks, findings, and coverage limits. Keep sensitive repro details in private chat. A change to any of the three fields invalidates the receipt and merge authorization, including a retarget at the same base SHA. AGY fixes findings by default (single writer); update the branch and obtain a fresh review. AGY owns localhost verification and acceptance; Codex/Dot owns code review; Akiko owns deployed preview QA.

## PR body and merge gate

Open or update the single PR as a Draft checkpoint until it is ready for review. For a default-branch PR use `Closes #<issue>`. For a PR into `staging`, reference `#<issue>` without a closing keyword. Put the six-field Agency block immediately below the Issue link, followed by the independent `User-Facing` and risk fields. Choose exactly one real value for each placeholder before publishing.

```markdown
Closes #<issue>

## Agency Handoff (Grok Bots)
- User-Facing Value (for Sigma): <plain-English changes or internal scope>
- Verified URL & Routes: <production URL with source and routes, or N/A>; <preview immutable URL or provider deployment ID, or N/A>
- Preview QA Focus (for Akiko): <specific live checks or N/A>
- Screen-Recording Cues (for Tanizaki): <demo moments or None>
- Post-Deploy Watch (for Katai): <watch points or Standard>
- Release Content Tier: <Launch Pack | Threads Build-in-Public | Internal / No Social>

User-Facing: <Yes | No>
Risk: <trivial | standard | high>
```

Verify the production URL from source (`metadataBase`, `package.json` homepage or `README.md`). Record the preview identity from trusted provider, GitHub Deployments or CI metadata and keep it distinct from the production URL. Use the approved private channel for sensitive details. The social tier controls distribution only. The presence of the Agency block does not classify the change.

1. **Classify the live PR.** Require exactly one valid `User-Facing: Yes` or `User-Facing: No` declaration. Missing, malformed or duplicate declarations hold on Path B. Inspect the full current patch with `git diff <baseRefOid>...<headRefOid>` and reconcile its changed-file list with the complete GitHub PR file list. Hold if the lists cannot be reconciled. The high-risk classifier overrides a lower PR risk label. `User-Facing: Yes` **or** `Risk: high` requires a current Codex `APPROVE`, Akiko's `SHIP READY` for the immutable preview and explicit human authorization for the PR's verified `baseRefName`, `baseRefOid` and `headRefOid`. Only `User-Facing: No` and non-high-risk internal chores can skip Akiko and Sigma, including those with an Agency block and `Internal / No Social` tier.
2. **Verify the active preview.** Before requesting authorization, AGY uses trusted provider or GitHub Deployments/CI metadata to identify the deployment currently serving the exact PR head. Match its immutable ID or immutable URL to Akiko's `SHIP READY`, which records that identity and the exact PR head SHA after browser checks on the immutable URL. Hold if the deployment changed or cannot be verified. A branch alias alone proves neither identity nor freshness. For `User-Facing: No` high-risk internal work with confirmed absence of a preview environment, record `Preview QA: N/A (no preview deployment)` as a coverage limit in `ship-it` and `pr-review` before asking for a human merge. Unavailable metadata does not establish absence.
3. **Bind the human decision.** Bind explicit human authorization to the PR's verified `baseRefName`, `baseRefOid` and `headRefOid`. Confirm required checks, mergeability and applicable active preview, then fetch and match all three fields again immediately before handing off. The human personally merges Option A releases in GitHub Mobile/Web, including after local takeover. GitHub Mobile/Web has no atomic `--match-head-commit` flag. Before tapping Merge, the human confirms the displayed target branch and head SHA, green up-to-date checks backed by the server-side ruleset, and the active preview when applicable. On any mismatch, hold and re-evaluate review, QA and authorization.
4. **Purely local PRs.** Path A is eligible only for non-cloud, `User-Facing: No`, non-high-risk work with prior explicit authorization and all existing checks. For either local path, require explicit authorization for the PR's verified `baseRefName`, `baseRefOid` and `headRefOid`. Repeat the live classification, required checks and applicable active preview lookup in steps 1–2. Immediately before `gh pr merge <number> --match-head-commit <verified-head-sha>`, fetch and match all three fields against the authorization and applicable review receipt. Hold on drift or refusal. An Option A PR cannot enter either local merge path.

**Same alias, new deployment.** Akiko checked deployment `dpl_1` for head `H` at its immutable URL. The branch alias now serves `dpl_2` for `H`. Hold the merge and obtain fresh Akiko QA on `dpl_2` before requesting authorization.

**High-risk internal change.** A PR marked `User-Facing: No`, `Risk: high` and `Internal / No Social` still requires current review and applicable immutable-preview QA. If the internal repo has no preview deployment, record the explicit QA N/A and coverage limit in both workflows and require the same authorization for the target branch and both tip SHAs. The social tier prevents distribution.

## One-time setup

1. **GitHub.** Enable an active branch ruleset on solo `main` (and the equivalent on `staging` when used). Require a PR with 0 approvals for solo work, restrict deletions, block force pushes, leave `Restrict updates` off, require CI status checks with **Require branches to be up to date before merging**, and turn repository auto-merge off. Configure at least one required status check so the up-to-date rule takes effect. Use GitHub Free for public repos or GitHub Pro for private personal repos. For organization repos, use the plan's ruleset support (Free for public repos, Team or Enterprise Cloud for private repos) and configure the team's required approvals and code-owner rules while preserving the same gates. Keep release actors subject to the ruleset. [GitHub ruleset availability](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets) · [Configure branch rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository)
2. **AGY Remote.** Connect the target repo in a Remote project. Under Settings → General → Permissions → Remote, explicitly select the `Default` permission preset. In Customizations → Skills, add the whole `remote-workflow/` folder as a Personal Skill so the bundled script and schema are available. In the remote environment's persistent `~/.gemini/GEMINI.md`, add a pointer such as `Use the remote-workflow Personal Skill for Option A product engineering.` Use the repository's environment file for dependencies and localhost servers. [Antigravity Remote Agents](https://antigravity.google/docs/remote-agents/)
3. **Codex GitHub PR Review & Engineering Dot.** Enable **Automatic review** in Codex GitHub settings for active product repos so `@codex review` runs on AGY Remote PRs using each repo's `AGENTS.md` `## Review guidelines`. Create one **Engineering Dot** from [DOT-PROFILE.md](DOT-PROFILE.md) connected to **GitHub only** (zero overlap with Grok Bots) to dispatch fresh Codex Cloud Goldfish and high-risk deep reviews automatically. Keep reusable Codex Cloud Environments configured with agent-phase internet off. [Codex Cloud environments](https://learn.chatgpt.com/docs/environments/cloud-environment)

Add this pointer and `## Review guidelines` block to each target repo's `AGENTS.md` (Codex GitHub PR Review reads `## Review guidelines` automatically):

```markdown
For Option A cloud work, follow the remote-workflow runbook supplied by AGY.
Use the canonical GitHub Issue, one active writer on the authorized feature ref and PR,
and keep sensitive evidence private. AGY Remote builds and fixes review comments by default;
only the human merges releases into main or staging in GitHub Mobile/Web.

## Review guidelines
- Verify acceptance criteria, callers, and regressions across the full three-dot PR diff.
- Flag auth, RLS, secrets, PII leakage, destructive storage/migration risks, and unredacted public disclosures as blockers.
- Flag missing tests, broken builds/types, or unnecessary complexity outside the requested scope.
```

Example `.agents/environment.json` for a project with a Node lockfile and `dev` script. Substitute the target repo's install and local server commands, or omit `terminals` when no server is needed. Keep secrets in the platform's credential controls.

```json
{
  "install": "npm ci",
  "terminals": [
    { "name": "Preview", "command": "npm run dev" }
  ]
}
```
