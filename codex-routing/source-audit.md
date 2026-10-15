# Hybrid pipeline source and compatibility audit

Audited 2026-10-10, Asia/Manila. Public Markdown was downloaded from commit-pinned GitHub URLs and inspected. No installer, upstream executable, proxy, provider package, hook, or MCP server was run or installed. These are local adaptations, not full upstream installations. Repository identity is provenance, not a security certification.

| Source | Pinned commit | Inspected entry point | SHA-256 of inspected file |
| --- | --- | --- | --- |
| JuliusBrussee/caveman | `2e08b9177c07bb7249a8a2d1a6758e5db281d002` | [skills/caveman/SKILL.md](https://github.com/JuliusBrussee/caveman/blob/2e08b9177c07bb7249a8a2d1a6758e5db281d002/skills/caveman/SKILL.md) | `415d43518f2b1a9498c15a445d4657117b129ee5e81b19454ce348439cc6672b` |
| DietrichGebert/ponytail | `9b58c1ffb790c075ca32e70a89cf1d80588f4abf` | [skills/ponytail/SKILL.md](https://github.com/DietrichGebert/ponytail/blob/9b58c1ffb790c075ca32e70a89cf1d80588f4abf/skills/ponytail/SKILL.md) | `ba68ff26239c3c3b05b2a9a47ee0d9a6b93a69639a2555ec87a5d44bffaf2f0c` |
| phthomas/pstack | `faa4e9fb22e5cd19ac85ca094f6056ba89eaa701` | [.agents/skills/ps-review/SKILL.md](https://github.com/phthomas/pstack/blob/faa4e9fb22e5cd19ac85ca094f6056ba89eaa701/.agents/skills/ps-review/SKILL.md) | `b4d0737cb3cf244a843dbca14cfa4b0b9fdc9449a34761f13d863f95eaaa02e9` |
| cursor/plugins | `d73344bee8cf22e53b9d5f4cf5749d38ba38c174` | [pstack/skills/architect/SKILL.md](https://github.com/cursor/plugins/blob/d73344bee8cf22e53b9d5f4cf5749d38ba38c174/pstack/skills/architect/SKILL.md) | `922238947195f2fb825e90688bb6cfa520b81a35a7bee12223c73a6cf96ae64b` |
| michael-denyer/pstack-claude | `24c96b1eed2b07c62d0f88f0764a2954ed1d911a` | [plugins/pstack/skills/thermo-nuclear-code-quality-review/SKILL.md](https://github.com/michael-denyer/pstack-claude/blob/24c96b1eed2b07c62d0f88f0764a2954ed1d911a/plugins/pstack/skills/thermo-nuclear-code-quality-review/SKILL.md) | `35f68c89a24f690eaba7f77c637d3b7dc1cb0fc7bf17670606ffd83f074fa626` |

## Decisions and compatibility

- Caveman: Markdown skill supports concise updates and exact payloads. Local adaptation keeps clear grammar and host-required progress updates; removes sibling-command dependencies and persistent mode machinery. Root repository has mixed licensing; the skill-specific LICENSE-MIT and NOTICE were inspected. Retain LICENSE-MIT as the adaptation's LICENSE. No proxy or memory compression.
- Ponytail: Markdown-compatible implementation guidance. Local adaptation preserves complete scope, reuse and proportionate verification. Removes argument-hint (outside the local validator's supported metadata), session-mode commands, and mandatory skipped-work footer. Parsimony joins the combined review, not a separate automatic pass.
- PStack is ambiguous: phthomas/pstack is an independent spec-driven ps-* workflow; Cursor's Lauren Tan PStack and michael-denyer's port are a separate family. Cursor architect assumes arena/how/why skills and hardcoded non-Codex model defaults; the port has its own model sheet, routing hooks, and multi-model panel. phthomas uses CLAUDE.md capability maps and ps-* cross-references. Do not install either full stack. hybrid-pipeline adapts specification/handoff, check-before-review, fresh context, and risk weighting while retaining the existing AGY owner and routing wrapper.
- Thermo-nuclear source's verified name is thermo-nuclear-code-quality-review, from the PStack port. The original Cursor path of that exact name returned 404 at the inspected commit; the reviewed port provides the actual skill. Local adaptation is read-only, folds into the combined reviewer, treats 1,000 lines as evidence to investigate rather than an automatic blocker, and separates structural suggestions from evidenced defects. It removes broad automatic restructuring, mandatory report-size/layout, and multi-reviewer dependencies. Maintainability is not security assurance.
- Retain MIT attribution/license files for each adapted source. No automatic upstream updates; future revisions require a new source inspection and compatibility check.

## Model/settings evidence

Installed CLI: codex-cli 0.162.0-alpha.17.2. `codex exec --help` confirms exec, --model, -c, --sandbox read-only/workspace-write, --cd, and --ephemeral. A signed-in local app-server initialize + model/list query returned both routed model IDs and supported efforts, with no pagination remaining. The same model IDs/efforts appear in today's models_cache.json.

| Route | Verified model ID | Verified effort | Use |
| --- | --- | --- | --- |
| small | gpt-6-luna | high | Bounded implementation, excluding sensitive work |
| standard | gpt-6.1-sol | medium | Ordinary implementation and one combined reviewer |
| complex | gpt-6.1-sol | high | High-risk implementation and deep combined reviewer |

Existing routes.json is preserved. The wrapper checks a visible model and supported effort in a catalog at most 24 hours old and refuses unknown/stale/unavailable entries without fallback. Model availability is point-in-time evidence; future invocations revalidate. CLI per-run flags preserve the base configuration. No unverified model aliases, upstream model panels, or profile settings were added. Existing Codex config.toml and AGY config.json, including permissions, are untouched.

[Official configuration reference](https://learn.chatgpt.com/docs/config-file/config-reference) was consulted; installed CLI help and its signed-in catalog determine compatibility with this installed prerelease.

## Discovery and approval boundaries

Existing global rule chain: ~/.gemini/config/AGENTS.md -> ~/.codex/AGENTS.md -> Documents/Codex/agent-instructions/AGENTS.md. Keep both symlinks intact. AGY's enabled agy-codex-routing plugin uses its own copy; synchronize only that plugin's scoped files. Codex skills are individual symlinks under ~/.codex/skills to the canonical shared skill folders, which is the installed desktop's existing skill location. Shared rules point to canonical skills even if a host has delayed its skill discovery refresh.

The native AGY agy-customizations documentation confirms global ~/.gemini/config/, plugin skills/<name>/SKILL.md discovery, required name/description frontmatter, and rule loading. No GEMINI.md is fabricated in an unused legacy global location.

A fresh --review/--deep-review run uses codex exec --ephemeral with read-only sandbox; no resume/fork arguments. This provides a new CLI model session, not a promise of isolation from global rules or project files. Reviewer prompts exclude builder history/verdicts. Freeze file ownership while reviewing; no technical filesystem lock is installed.

Remote-push approval is an explicit human instruction gate, not a Git hook or hard network prohibition. Original commit/release/destructive-action gates remain. Normal implementation authorization is not remote publication authorization.


## Routing schema v2 and explicit escalation (2026-10-15)
User-approved local extension separates implementation scope from review risk. Exact signed-in model IDs are gpt-6-luna and gpt-6.1-sol. Implementation starts Luna xhigh for small/standard and Sol medium for complex/high risk; independent review starts Sol low for standard and Sol medium for high-risk/deep. Explicit higher levels end at Sol high. No automatic provider/model fallback, child-budget changes, hooks or global app-default changes. Evidence-based escalation and bounded repair/review rules are documented in shared AGENTS and both routing/pipeline skills. Catalog availability and successful live inference are distinct checks.
