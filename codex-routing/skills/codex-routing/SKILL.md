---
name: codex-routing
description: Route AGY delegation to verified Codex CLI implementation or independent review profiles, with explicit evidence-based escalation. Default implementation uses GPT-6 Luna at xhigh reasoning.
---

# Verified model routing

Use `python3 <workflow-checkout>/codex-routing/agy-codex` on POSIX or `python <workflow-checkout>/codex-routing/agy-codex` with native Windows Python 3.11+. Replace `<workflow-checkout>` with the installed absolute path. Keep the wrapper, both governance modules, `routes.json`, and skills together. Windows requires native codex.exe (the npm package layout is supported); shell shims are never used to pass task text. Read the sibling `routes.json`: schema version 2 separates implementation scope from review risk. These are delegated CLI settings, not changes to AGY's model or unrelated app defaults.

| Operation/profile | Level 0 | Level 1 | Level 2 |
| --- | --- | --- | --- |
| Implementation: small or standard | gpt-6-luna / xhigh | gpt-6.1-sol / medium | gpt-6.1-sol / high |
| Implementation: complex (including high risk) | gpt-6.1-sol / medium | gpt-6.1-sol / high | unavailable |
| Independent review / spec_review: standard | gpt-6.1-sol / low | gpt-6.1-sol / medium | gpt-6.1-sol / high |
| Independent review / spec_review: high_risk or deep | gpt-6.1-sol / medium | gpt-6.1-sol / high | unavailable |

`small` remains bounded, no architecture/security/migrations/broad refactor. `standard` covers ordinary scoped features and debugging. Known architectural, security, migration, concurrency and sensitive-contract work starts `complex`; high-risk work also needs recorded AGY scope approval. Choose actual risk, not file count or prompt keywords.

## Invocation and compatibility

Inspect Git status/diffs and read applicable AGENTS.md, GEMINI.md, referenced rules and the existing handoff. Record repository/branch, goal, owned files, lead, criteria and checks. Reuse project conventions; assign one writer per file.

Validate first, then repeat without `--dry-run`:

```sh
agy-codex --route standard --cd /absolute/repository --dry-run 'Task, scope, acceptance criteria and checks'
agy-codex --route complex --spec-review --cd /absolute/repository --dry-run 'Cold-review .agent-handoff.md spec and target callers'
agy-codex --route complex --risk high --deep-review --spec-review --cd /absolute/repository --dry-run 'High-risk pre-code spec review'
agy-codex --route standard --review --cd /absolute/repository --dry-run 'Neutral requirements, exact diff scope, connected callers and raw checks'
agy-codex --route complex --risk high --agy-approved --cd /absolute/repository --dry-run 'Approved high-risk scope and checks'
agy-codex --route complex --risk high --deep-review --cd /absolute/repository --dry-run 'High-risk review scope and raw evidence'
```

Use the installed absolute wrapper path above if `agy-codex` is not on PATH. A single `-` prompt reads stdin. Task text and escalation reason remain literal arguments; do not interpolate them into shell commands. `--allow-non-git` explicitly permits configuration work outside Git without changing the sandbox. `--read-only` alone is analysis using the implementation profile, not independent review. Standard review starts Sol low even when `--route complex` built the implementation; `--deep-review` requires complex and selects the high-risk review profile at Sol medium. High-risk review requires `--deep-review`.

During Elephant brainstorm/draft, AGY probes assumptions and writes a self-contained handoff/linked specification without substantive application code. Before implementation, `--spec-review` is mandatory for complex/high-risk/cross-module specifications, optional for bounded standard work and skipped for trivial edits. It is mutually exclusive with `--review` and `--read-only`; it may combine with `--deep-review` (required for high risk, still complex-only). Operation `spec_review` uses the `review.standard` escalation chain, or `review.high_risk` for deep/high risk, independent of implementation route. It enforces `--ephemeral`, read-only sandbox, `agents.enabled=false` and `features.multi_agent_v2=false`.

Pass only neutral requirements, handoff/linked specs and repository access, never brainstorming history. The injected four-part EGM Goldfish Spec Protocol requires Comprehension Paraphrase, Architectural & Boundary Fit / Zoom-Out, Adversarial Critic, and a READY/NOT_READY Implementation Readiness Verdict with blockers, minimal remedies and exact-byte SHA-256 per reviewed spec. Record the passed spec identity under Verification Results; keep verdict records outside the hashed spec bytes and retain linked spec hashes. At most two autonomous spec-refinement cycles are allowed before surfacing unresolved trade-offs to the user. Material spec changes invalidate the prior spec verdict. Escalate spec review only for a material unresolved contract/boundary question using the review chain; actionable findings return to AGY for refinement. See `../hybrid-pipeline/SKILL.md` for the gate and confirmed-quota recovery. Post-code independent review and all release gates still apply. Conceptual EGM provenance: `../../source-audit.md`.

The wrapper checks an unmodified signed-in CODEX_HOME catalog: exact visible model ID, effort and freshness (24 hours). Refresh through Codex app-server `model/list` when needed; do not edit the cache. Catalog visibility is not entitlement proof; a completed live invocation verifies access for that request. Unsupported/stale settings fail closed with no substitution. A capacity, auth, network or catalog refusal does not authorize model escalation or quota takeover.

## Evidence-based escalation

AGY may select and record a supported step-up within already approved scope and briefly notify the user. Stop the current writer first, reassess scope/risk, preserve completed work and transfer ownership before the next invocation. Scope/risk changes retain their approval gates. The wrapper does not switch models or retry automatically.

- Implementation: a concrete problem exceeds the handoff assumptions, a consequential unresolved technical ambiguity blocks correctness, or two autonomous repairs leave the same blocker unresolved.
- Review: a material question remains unresolved because the reviewer cannot establish the failure scenario, trace the affected contract or determine necessary coverage. A clear actionable finding goes to the builder, not automatically to a stronger reviewer. If review uncovers actual high risk, reclassify it and use complex/high-risk review with the same neutral inputs and relevant lens.
- Security findings and architectural conflicts freeze affected work for AGY reassessment immediately. Resolve missing requirements, credentials, dependencies or executable checks as their actual blockers; model strength cannot supply missing evidence.
- Under existing handoff headings record prior profile/level/model, the blocker or question, raw evidence, repair/review counts, selected next profile/level/model, current owner and remaining criteria. Keep personal data and credentials out.
- Changing models does not reset repair counters for the same blocker. After two autonomous repairs, a step-up may diagnose; further edits require AGY to record a materially revised approach. If that revised approach fails or Sol high cannot resolve the question, report the blocker to the user. Keep the maximum of three review cycles; do not evade it with new sessions, children or renamed blockers.

For a higher level, add `--escalation-level N --escalation-reason 'Observed evidence and unresolved question; recorded in handoff'`. Levels are relative to the selected profile and are only 0, 1 or 2 where configured; do not skip a lower supported step without recording why it is unsuitable. A nonzero level requires a nonempty reason, a reason at level zero is rejected, and a level beyond that profile's chain is rejected. These fields record assertions; they do not authenticate evidence or grant approval. Dry-run exposes operation, profile, level, reason, exact model/effort and argv.

## Review, capacity and recovery

Read `../hybrid-pipeline/SKILL.md`. After relevant mechanical checks pass, stop all writers and capture the integrated diff, including relevant untracked files. Start ONE fresh ephemeral read-only review with neutral requirements, scoped diff/callers and raw check results; no builder history/verdict. Keep unchanged verdicts, review only modified deltas/affected contracts, and never stack generic/Ponytail/thermo reviews. High-risk/deep review includes the thermo-nuclear lens plus relevant security/data checks in that same review. A review cannot establish a blocked essential check.

Implementation enables native agents with no custom concurrent-thread count, delegation-depth limit or global worker budget. One implementation lead owns each checkout and coordinates one writer per file; additional leads use separate worktrees. Use subagents when task complexity warrants them, assigning disjoint file ownership. The lead coordinates whole-worktree mutations and dependency/lockfile installs; descendants must not run those operations independently. Read-only analysis subagents remain read-only researchers. --workers is obsolete and rejected with migration guidance. Wrapped analysis, builders and reviewers share one exclusive lock per canonical checkout; busy launches fail immediately and identify that checkout. Stop all lead/descendant/direct writers in the reviewed checkout; unrelated projects/worktrees continue. Reviews remain fresh, ephemeral, read-only and child-free. Direct app/CLI/Work sessions follow the same policy wherever instructions load but do not automatically acquire locks; manually check ownership before launch/review. Non-Git overlapping directories and cross-machine activity require manual coordination. Preserve sandbox and process containment. High-risk implementation uses --risk high --agy-approved; approval is an assertion, not release authority.

Explicit confirmed Codex usage exhaustion follows the existing AGY takeover procedure in `../hybrid-pipeline/SKILL.md`. Preserve partial work, confirm writers stopped, transfer ownership, retain independent review and recheck availability before retrying. Generic errors are not exhaustion. This wrapper does not start AGY or install a retry scheduler.

Apply Ponytail during implementation and Caveman to ordinary updates without losing exact evidence. No route, escalation, skill instruction or clean review authorizes commit, push, merge, deployment, production migration or publication; preserve human/project gates.
