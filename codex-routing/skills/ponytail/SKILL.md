---
name: ponytail
description: Use the smallest complete implementation for coding, debugging, refactoring, and dependency decisions; avoid speculative abstractions.
---

# Ponytail — local pipeline adaptation

Before editing, identify the required callers, tests, fixtures, configuration, exports, and user-facing behavior. Complete that scope with the least complexity.

Prefer, in order: eliminate an unnecessary addition; reuse the project's existing pattern; use the standard library/platform; use an installed dependency; write direct readable code. Add an abstraction or dependency only when the task justifies it. Preserve the project's architecture, validation, error handling, security, and accessibility. A dense one-liner is not a simplification.

For a bug fix, inspect connected callers and fix the shared cause. Run meaningful checks for behavior changes and new scripts; trivial edits need only a proportionate check. Do not shrink away acceptance criteria or add future features. Report material unchecked behavior or limits once, without a mandatory footer on every reply.

Apply this during implementation. Include parsimony in the pipeline's one combined independent review; do not start a second Ponytail review automatically.

Modified from DietrichGebert/ponytail. Pinned provenance and changes in `../../source-audit.md`; original MIT license retained in `LICENSE`.
