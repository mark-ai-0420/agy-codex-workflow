---
name: codex-routing
description: Route AGY delegation to verified Codex CLI implementation or independent review profiles, with explicit evidence-based escalation. Default implementation uses GPT-6 Luna at xhigh reasoning.
---

# Verified model routing

Use `python3 <workflow-checkout>/codex-routing/agy-codex` in macOS or WSL2. Replace `<workflow-checkout>` with the absolute path to this repository. Native Windows Python is unsupported by the current POSIX governance module. Keep the wrapper, `governance.py`, `routes.json`, and skills together. Read the sibling `routes.json`: schema version 2 separates implementation scope from review risk. These are delegated CLI settings, not changes to AGY's model or unrelated app defaults.

| Operation/profile | Level 0 | Level 1 | Level 2 |
| --- | --- | --- | --- |
| Implementation: small or standard | gpt-6-luna / xhigh | gpt-6.1-sol / medium | gpt-6.1-sol / high |
| Implementation: complex (including high risk) | gpt-6.1-sol / medium | gpt-6.1-sol / high | unavailable |
| Independent review: standard | gpt-6.1-sol / low | gpt-6.1-sol / medium | gpt-6.1-sol / high |
| Independent review: high_risk or deep | gpt-6.1-sol / medium | gpt-6.1-sol / high | unavailable |

`small` remains bounded, one worker, no architecture/security/migrations/broad refactor. `standard` covers ordinary scoped features and debugging. Known architectural, security, migration, concurrency and sensitive-contract work starts `complex`; high-risk work also needs recorded AGY scope approval. Choose actual risk, not file count or prompt keywords.

## Invocation and compatibility

Inspect Git status/diffs and read applicable AGENTS.md, GEMINI.md, referenced rules and the existing handoff. Record repository/branch, goal, owned files, allocation, criteria and checks. Reuse project conventions; assign one writer per file.

Validate first, then repeat without `--dry-run`:

```sh
agy-codex --route standard --workers 1 --cd /absolute/repository --dry-run 'Task, scope, acceptance criteria and checks'
agy-codex --route standard --review --cd /absolute/repository --dry-run 'Neutral requirements, exact diff scope, connected callers and raw checks'
agy-codex --route complex --risk high --agy-approved --cd /absolute/repository --dry-run 'Approved high-risk scope and checks'
agy-codex --route complex --risk high --deep-review --cd /absolute/repository --dry-run 'High-risk review scope and raw evidence'
```

Use the installed absolute wrapper path above if `agy-codex` is not on PATH. A single `-` prompt reads stdin. Task text and escalation reason remain literal arguments; do not interpolate them into shell commands. `--allow-non-git` explicitly permits configuration work outside Git without changing the sandbox. `--read-only` alone is analysis using the implementation profile, not independent review. Standard review starts Sol low even when `--route complex` built the implementation; `--deep-review` requires complex and selects the high-risk review profile at Sol medium. High-risk review requires `--deep-review`.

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

Use `--workers 1` by default; `--workers 2` permits a lead plus at most one direct child, with no child delegation. Cooperative machine-wide locks preserve two implementation slots and one reserved verification slot; manually account for direct CLI/app/Work launches outside those locks. Review freezes cooperating builders, has no children and cannot use `--workers 2`. Preserve sandbox and native child caps. High-risk implementation uses `--risk high --agy-approved`; approval is a recorded assertion, not authenticated release authority.

Explicit confirmed Codex usage exhaustion follows the existing AGY takeover procedure in `../hybrid-pipeline/SKILL.md`. Preserve partial work, confirm writers stopped, transfer ownership, retain independent review and recheck availability before retrying. Generic errors are not exhaustion. This wrapper does not start AGY or install a retry scheduler.

Apply Ponytail during implementation and Caveman to ordinary updates without losing exact evidence. No route, escalation, skill instruction or clean review authorizes commit, push, merge, deployment, production migration or publication; preserve human/project gates.
