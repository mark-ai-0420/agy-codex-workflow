---
name: codex-routing
description: Use when Antigravity delegates code changes, debugging, or reviews to Codex CLI, or the user requests Codex model routing. Small changes use GPT-6 Luna at high reasoning.
---

Use `python3 <workflow-checkout>/codex-routing/agy-codex` in macOS or WSL2. Replace `<workflow-checkout>` with the absolute path of this repository. Native Windows Python is unsupported by the current POSIX governance module. Keep wrapper, governance.py, routes.json, and skills together.
Read its sibling `routes.json` for the exact mapping. Model routing belongs here, outside shared AGENTS.md.

Select a route before calling Codex:
- `small`: clear, bounded change in 1–3 files. No architecture, security/auth, migrations, or broad refactors. GPT-6 Luna, high reasoning.
- `standard`: ordinary implementation, debugging, and combined independent review. GPT-6.1 Sol, medium reasoning (existing default).
- `complex`: architecture, security/auth, migrations, cross-module refactors, or difficult debugging. GPT-6.1 Sol, high reasoning.
- If uncertain, choose `standard`, or `complex` for sensitive or cross-module work. Do not infer complexity from prompt keywords alone.

Inspect git status and relevant diffs first. Establish one writer per file and read applicable project AGENTS.md, GEMINI.md, referenced rules, and any current handoff. Supply repository path, owned files, task, acceptance criteria, and appropriate checks in the prompt.

First validate the invocation:

```sh
python3 <workflow-checkout>/codex-routing/agy-codex --route small --cd /absolute/repository --dry-run 'Task, owned files, acceptance criteria, and checks'
```

Then repeat without `--dry-run`. Use `--read-only` for reviews and analysis. A single `-` prompt reads task text from stdin. The wrapper passes task text as one argument without shell evaluation, preserves base Codex settings, and sets workspace-write for edit tasks.

The wrapper checks the current CODEX_HOME model catalog and refuses stale catalogs, unavailable model IDs, and unsupported efforts. Refresh availability using the signed-in Codex app-server `model/list` if needed; do not edit the cache manually. If a model or effort is unsupported, stop and ask the user to choose a supported option. Never silently substitute or retry under another model. If a small task expands, let the current run stop; reassess scope and explicitly select a route for the next invocation.

Shared and project approval gates remain applicable. This skill does not authorize commits, pushes, merges, deployment, production migrations, or publication. Verify Codex's resulting diff and checks before reporting completion.


## Hybrid pipeline review routing
Read `../hybrid-pipeline/SKILL.md` for substantive handoffs and independent review. Routine implementation uses Ponytail principles; trivial AGY edits do not trigger another reviewer.

For a standard review, invoke the wrapper with `--route standard --review`. For high-risk work, use `--route complex --deep-review`; this folds the thermo-nuclear lens into the same combined reviewer. Both start a new ephemeral read-only session, never a resumed/forked builder. Supply neutral requirements, exact diff scope/baseline (including relevant untracked files), connected code, and raw checks. Do not attach the implementer's transcript or verdict.

`--read-only` alone is analysis; it does not label a run as independent review. `--deep-review` requires the complex route and implies `--review`. The wrapper does not provide a technical Git push lock: explicit human approval remains a mandatory instruction gate.


## Usage-limit recovery
If the selected route is explicitly blocked by exhausted Codex usage, stop Codex delegation and follow `../hybrid-pipeline/SKILL.md` for recorded AGY takeover, preserved partial work and independent review. Do not treat every CLI failure as exhaustion or silently substitute a model. The wrapper itself does not launch AGY or schedule retries; an active AGY orchestrator handles recovery. Revalidate availability and the route before a later retry and transfer ownership before writing.


## Controlled worker allocation
Record the allocation and risk in the existing handoff before launch. Use --workers 1 by default (no child delegation), or --workers 2 for a lead plus at most one direct child. Children must not delegate. Machine-wide cooperative locks preserve two implementation slots and a reserved verification slot. Include direct CLI/app/Work activity in manual accounting; it is outside those locks. Stop all writers before --review; wrapped review acquires both implementation locks to freeze cooperating builders. Review has no children.

Use --risk high --agy-approved for recorded high-risk scope approval and --route complex --risk high --deep-review for high-risk verification. The approval flag is an assertion, not an authenticated permission or release authorization. Preserve sandbox, model validation, one writer per file and all human release gates. At most two autonomous repair attempts per failed cycle, then escalate. Security and architectural conflicts stop affected work immediately. The global three-worker budget includes leads and children; AGY is not a Codex worker.
