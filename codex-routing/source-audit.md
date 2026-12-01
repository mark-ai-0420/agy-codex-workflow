# Hybrid pipeline source and compatibility audit

Originally audited 2026-10-10, Asia/Manila. Public Markdown was downloaded from commit-pinned GitHub URLs and inspected. The adaptation decisions below describe the package as it existed then; they are historical. On 2026-10-15, the three packaged skill files were replaced with the exact pinned upstream SKILL.md files listed below, plus the upstream Caveman README. Their current hashes were checked against the staged originals. The Codex skill-installer fetched the pinned skill folders into an isolated staging directory; no upstream plugin/runtime, proxy, provider package, hook, or MCP server was run or installed. Repository identity is provenance, not a security certification.

| Source | Pinned commit | Inspected entry point | SHA-256 of inspected file |
| --- | --- | --- | --- |
| JuliusBrussee/caveman | `2e08b9177c07bb7249a8a2d1a6758e5db281d002` | [skills/caveman/SKILL.md](https://github.com/JuliusBrussee/caveman/blob/2e08b9177c07bb7249a8a2d1a6758e5db281d002/skills/caveman/SKILL.md) | `415d43518f2b1a9498c15a445d4657117b129ee5e81b19454ce348439cc6672b` |
| DietrichGebert/ponytail | `9b58c1ffb790c075ca32e70a89cf1d80588f4abf` | [skills/ponytail/SKILL.md](https://github.com/DietrichGebert/ponytail/blob/9b58c1ffb790c075ca32e70a89cf1d80588f4abf/skills/ponytail/SKILL.md) | `ba68ff26239c3c3b05b2a9a47ee0d9a6b93a69639a2555ec87a5d44bffaf2f0c` |
| phthomas/pstack | `faa4e9fb22e5cd19ac85ca094f6056ba89eaa701` | [.agents/skills/ps-review/SKILL.md](https://github.com/phthomas/pstack/blob/faa4e9fb22e5cd19ac85ca094f6056ba89eaa701/.agents/skills/ps-review/SKILL.md) | `b4d0737cb3cf244a843dbca14cfa4b0b9fdc9449a34761f13d863f95eaaa02e9` |
| cursor/plugins | `d73344bee8cf22e53b9d5f4cf5749d38ba38c174` | [pstack/skills/architect/SKILL.md](https://github.com/cursor/plugins/blob/d73344bee8cf22e53b9d5f4cf5749d38ba38c174/pstack/skills/architect/SKILL.md) | `922238947195f2fb825e90688bb6cfa520b81a35a7bee12223c73a6cf96ae64b` |
| michael-denyer/pstack-claude | `24c96b1eed2b07c62d0f88f0764a2954ed1d911a` | [plugins/pstack/skills/thermo-nuclear-code-quality-review/SKILL.md](https://github.com/michael-denyer/pstack-claude/blob/24c96b1eed2b07c62d0f88f0764a2954ed1d911a/plugins/pstack/skills/thermo-nuclear-code-quality-review/SKILL.md) | `35f68c89a24f690eaba7f77c637d3b7dc1cb0fc7bf17670606ffd83f074fa626` |

## Packaged skill files as of 2026-10-15

Each packaged SKILL.md below is byte-for-byte identical to its staged file from the pinned commit. The Caveman README is copied from the same pinned commit as supporting upstream documentation.

| Source | Pinned commit | Package file | SHA-256 |
| --- | --- | --- | --- |
| [JuliusBrussee/caveman SKILL.md](https://github.com/JuliusBrussee/caveman/blob/2e08b9177c07bb7249a8a2d1a6758e5db281d002/skills/caveman/SKILL.md) | `2e08b9177c07bb7249a8a2d1a6758e5db281d002` | `codex-routing/skills/caveman/SKILL.md` | `415d43518f2b1a9498c15a445d4657117b129ee5e81b19454ce348439cc6672b` |
| [JuliusBrussee/caveman README.md](https://github.com/JuliusBrussee/caveman/blob/2e08b9177c07bb7249a8a2d1a6758e5db281d002/skills/caveman/README.md) | `2e08b9177c07bb7249a8a2d1a6758e5db281d002` | `codex-routing/skills/caveman/README.md` | `e8b22f37ccb204bd00cdf98c723c0df37aeda1f5863e9ad1d634f5c839d99e5d` |
| [DietrichGebert/ponytail SKILL.md](https://github.com/DietrichGebert/ponytail/blob/9b58c1ffb790c075ca32e70a89cf1d80588f4abf/skills/ponytail/SKILL.md) | `9b58c1ffb790c075ca32e70a89cf1d80588f4abf` | `codex-routing/skills/ponytail/SKILL.md` | `ba68ff26239c3c3b05b2a9a47ee0d9a6b93a69639a2555ec87a5d44bffaf2f0c` |
| [michael-denyer/pstack-claude Thermo-Nuclear SKILL.md](https://github.com/michael-denyer/pstack-claude/blob/24c96b1eed2b07c62d0f88f0764a2954ed1d911a/plugins/pstack/skills/thermo-nuclear-code-quality-review/SKILL.md) | `24c96b1eed2b07c62d0f88f0764a2954ed1d911a` | `codex-routing/skills/thermo-nuclear-code-quality-review/SKILL.md` | `35f68c89a24f690eaba7f77c637d3b7dc1cb0fc7bf17670606ffd83f074fa626` |

The three existing package `LICENSE` files were preserved unchanged; they were not replaced with staged files. The Caveman README refers to `ultracave` and `megacave` sibling skills that are not included in this package.

## Historical adaptation decisions (2026-10-10)

- Caveman: the former local adaptation kept clear grammar and host-required progress updates, while removing sibling-command dependencies and persistent-mode machinery. The adaptation retained its skill-specific MIT license. No proxy or memory compression was included.
- Ponytail: the former local adaptation preserved complete scope, reuse, and proportionate verification. It removed argument-hint metadata, session-mode commands, and the mandatory skipped-work footer. Parsimony was handled by the combined review rather than a separate automatic pass.
- PStack: phthomas/pstack is an independent spec-driven ps-* workflow; Cursor's Lauren Tan PStack and michael-denyer's port are a separate family. Cursor architect assumes arena/how/why skills and hardcoded non-Codex model defaults; the port has its own model sheet, routing hooks, and multi-model panel. phthomas uses CLAUDE.md capability maps and ps-* cross-references. Do not install either full stack. The still-packaged hybrid-pipeline skill adapts specification/handoff, check-before-review, fresh context, and risk weighting while retaining the existing AGY owner and routing wrapper.
- Thermo-Nuclear: the former local adaptation was read-only, folded into the combined reviewer, treated 1,000 lines as evidence to investigate rather than an automatic blocker, and separated structural suggestions from evidenced defects. It removed broad automatic restructuring, mandatory report-size/layout, and multi-reviewer dependencies. Maintainability is not security assurance.
- The former adapted package retained MIT attribution/license files for each source. There are no automatic upstream updates; future revisions require a new source inspection and compatibility check.

## Compatibility with the one read-only review

The packaged skill text is unmodified. The existing shared policy and hybrid-pipeline contract govern the workflow where the upstream text assumes host capabilities or actions that this wrapper does not provide. The required package review is one fresh, combined, read-only session: no children, no edits, and no report-file writes.

- Caveman's `/caveman ultra` and `/caveman wenyan` aliases point to sibling skills absent from this package. Its mode-status behavior also refers to hook values or persistent host state; neither is guaranteed in an ephemeral review session.
- Ponytail describes session-persistent modes and levels and asks for a skipped-work/risk footer in every reply. The wrapper's ephemeral reviewer has no persistent mode contract, and its neutral combined-review output follows the review contract.
- Thermo-Nuclear requests a directory of summary and subsystem report files, describes parallel reviewer reports, and sets presumptive blockers for structural heuristics. The wrapper's reviewer is read-only, has no child reviewers, and returns one combined result. Apply its maintainability lens within that result; do not write report files, fan out reviewers, or treat a heuristic alone as an evidenced defect.

These are observed workflow conflicts, not edits to or claims about upstream content. For execution, use the shared rules and hybrid-pipeline review contract; preserve concrete findings, evidence, and coverage limits in the single review result.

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

## Elephant-Goldfish conceptual adaptation (2026-10-26)

Source: [google/elephant-goldfish-model README](https://github.com/google/elephant-goldfish-model#readme), inspected on 2026-10-26 (live main, not a pinned vendored source). The upstream project describes deep-context Elephant specification drafting and isolated Goldfish specification review, with comprehension, architecture, critic and readiness perspectives. This entry records conceptual provenance, not a byte-identical import, upstream certification, or a claim of complete upstream feature parity. No upstream code or skill text was copied; the repository identifies its license as Apache-2.0.

Local adaptation: hybrid-pipeline and shared AGENTS formalize no-substantive-code Elephant brainstorming/drafting, the mandatory complex/high-risk/cross-module pre-code gate and at most two autonomous spec-refinement cycles. codex-routing adds `--spec-review` using existing review profiles and fresh ephemeral read-only child-free isolation, injecting one four-part protocol with exact reviewed spec hashes. context-engineering adds a Spec review template field plus canonical-heading `[HANDOFF]` and explicit path-existence `[DRIFT]` checks. This path check is deliberately narrower than upstream semantic/AST drift analysis; it does not prove implementation compliance.

The existing handoff/ARCHITECTURE.md/PRD.md remain the planning sources. No separate design directory, upstream plugin, swarm, hooks or runtime was installed: the local workflow retains one independent spec reviewer and one post-code combined reviewer, established ownership, bounded repairs, explicit model routing and human Git/release gates. Fresh sessions exclude the brainstorming transcript but still load applicable global/project instructions. Host synchronization remains an AGY follow-up after independent deep review, with backups and verification.

## Enforced Goldfish admission extension (2026-11-01)

Local wrapper extension enforces the pre-code gate for complex or high-risk implementation in dry-run and live mode, using the handoff at the checkout root returned by `governance.checkout_lock`. `--spec-hash` makes the canonical Goal/Acceptance Criteria identity reproducible without Codex, model catalogs or checkout-lock acquisition; normalized line endings give the same hash on POSIX and Windows. `--spec-review` supplies this canonical hash for the reviewer to echo. Raw whole-handoff hashes are informational only; linked-spec records retain raw-byte SHA-256. Verdict and linked-record parsing fail closed; handoff reads are bounded and strict UTF-8. `--skip-spec-review REASON` explicitly bypasses only admission, warns and appears in dry-run output; the caller records it and all other launch requirements remain.

Trust limits: this is cooperative admission control, not authentication. Verdicts can be forged, linked-spec records deleted without changing the canonical hash, files modified between validation and launch, and the gate bypassed via override or direct Codex sessions. The parser treats level-two headings inside fenced blocks as section boundaries; Owned Files and the linked-spec inventory are outside the canonical hash. The wrapper verifies recorded linked specs rather than discovering them. No upstream code/dependency, scaffold audit change, host synchronization or release authorization is introduced. The two autonomous spec-refinement cycles, three review cycles, confirmed-usage-exhaustion recovery and existing human gates remain unchanged.

## Structured spec review and workflow updates (2026-11-29)

Both updated skills come from the staged DietrichGebert/ponytail commit `ebd8654c2c627f721eb8f9c0d1bd4090a29f9e10`. The debt skill reports shortcut markers read-only by default. Persisting its ledger, for example to `PONYTAIL-DEBT.md`, requires an explicit user request. The package includes the same license for both skills.

| Packaged skill | Pinned SKILL.md SHA-256 |
| --- | --- |
| `ponytail` | `9badd22a32e19cb884e46dfa8d3aae82bb81dfa5484105b8b4f0262df823a509` |
| `ponytail-debt` | `b5ec2762f6ba8c4af9ea7173aa6c9f91b88655a25e43f9de0264f6ce8722b25f` |

The local wrapper maps `--spec-review --structured-verdict` to a schema-constrained JSON verdict and `-o / --output-last-message` to a caller-selected final-response file. Read-only launches check the resolved destination and existing ancestor identities against the checkout at launch. This cooperative boundary assumes a stable caller-controlled destination and cannot guard against hard links or concurrent path changes.

The pipeline borrows TracerKit’s thin, independently testable vertical slices for drafting and OpenSpec’s living-spec update at handoff closure. Both patterns fit the existing handoff and planning documents. Adding github/spec-kit or BMAD-METHOD would duplicate that planning workflow. Caveman’s proxy and hook layers would add runtime and host integration for a writing style already provided by the packaged skill.

## 2026-12-01 portable workflow update

Added offline structured spec-review verification with `--verify-verdict FILE` and shared linked-spec validation. The new stdlib sync_host.py checks manifest integrity, renders host instructions, links skills and updates the plugin payload with structured backups. Option B uses gpt-6.2-sol for all implementation and review levels, with effort selected by profile. Compressed shared/AGENTS.md to reduce always-loaded instructions while retaining the governance gates and directing readers to the packaged skills for procedures.
