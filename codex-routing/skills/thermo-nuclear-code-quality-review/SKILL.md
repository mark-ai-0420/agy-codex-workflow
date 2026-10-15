---
name: thermo-nuclear-code-quality-review
description: Add a deep maintainability lens to the combined review for high-risk changes or an explicitly requested thermo-nuclear code review.
---

# Thermo-Nuclear Code Quality Review — local pipeline adaptation

Run in the fresh read-only Codex reviewer alongside correctness, acceptance criteria, and relevant security/data checks. This lens examines maintainability; it is not a security audit by itself. Do not spawn a duplicate review or edit code while reviewing.

Inspect the scoped diff and connected code for structural regression, scattered special cases, unclear ownership, boundary/type contracts, unnecessary wrappers, casts or optionality, duplicated canonical helpers, non-atomic state changes, and avoidable orchestration complexity. Look for a reframing that removes complexity while preserving required behavior.

A file crossing 1,000 lines is a signal to inspect cohesion, not an automatic blocker or an excuse to extract unnecessary layers. Prefer deletion and reuse before abstraction. Broad redesign is a proposal for AGY to assess within the user's scope; do not implement it during review. Parallel work is useful only when dependencies and ownership permit it.

Prioritize real correctness/security/data-loss findings first, then evidenced structural risks and substantial simplifications. Every blocker needs a concrete failure or maintenance scenario, location, and smallest justified remedy. Distinguish blocking defects from optional redesign ideas. Do not invent findings or treat taste as a release gate.

Report verdict, findings, evidence, and coverage limits in the pipeline's combined report. Use supporting detail files only when needed. Follow the shared limit of three fix/review cycles and delta-only re-review.

Modified from michael-denyer/pstack-claude's `thermo-nuclear-code-quality-review`, derived from Lauren Tan's Cursor PStack. The requested shorter name `thermo-nuclear-code-review` refers here to this verified source name. Pinned provenance and modifications: `../../source-audit.md`; original MIT license retained in `LICENSE`.
