"""Tests for the repository context scaffolder and auditor."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "context-engineering" / "scripts" / "scaffold_context.py"
SKILL = SCRIPT.parents[1] / "SKILL.md"
TEMPLATES = SCRIPT.parents[1] / "templates"


class ScaffoldContextTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.project = Path(self.temp.name) / "sample-project"
        self.project.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.project,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_skill_frontmatter_and_workflows_are_present(self):
        content = SKILL.read_text(encoding="utf-8")
        frontmatter, body = content.split("---", 2)[1:]
        self.assertIn("name: context-engineering", frontmatter)
        self.assertIn("description:", frontmatter)
        self.assertIn("triggers:", frontmatter)
        self.assertIn("Workflow for a new project", body)
        self.assertIn("Workflow for an existing project", body)

    def test_lean_init_creates_minimum_documents_and_audits_cleanly(self):
        result = self.run_cli("init", "--mode", "lean")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            {path.relative_to(self.project).as_posix() for path in self.project.rglob("*.md")},
            {"README.md", "AGENTS.md", "PRD.md"},
        )
        self.assertIn("sample-project agent instructions", (self.project / "AGENTS.md").read_text())
        audit = self.run_cli("audit", "--mode", "lean")
        self.assertEqual(audit.returncode, 0, audit.stdout + audit.stderr)
        self.assertIn("Audit passed", audit.stdout)

    def test_full_init_creates_all_files_and_routing_links_resolve(self):
        result = self.run_cli("init", "--mode", "full")
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = {
            "README.md", "AGENTS.md", "PRD.md", "ARCHITECTURE.md",
            "docs/DESIGN_SYSTEM.md", "docs/UX_FLOWS.md",
            "docs/adr/0001-template.md", ".agent-handoff.md",
        }
        self.assertEqual(
            {path.relative_to(self.project).as_posix() for path in self.project.rglob("*.md")}
            | {".agent-handoff.md"},
            expected,
        )
        audit = self.run_cli("audit", "--mode", "full")
        self.assertEqual(audit.returncode, 0, audit.stdout + audit.stderr)
        self.assertIn("Audit passed", audit.stdout)

    def test_audit_reports_each_missing_canonical_handoff_heading(self):
        self.run_cli("init", "--mode", "full")
        handoff = self.project / ".agent-handoff.md"
        original = handoff.read_text()
        for title in ("Goal", "Repository and Branch", "Owned Files", "Acceptance Criteria",
                      "Changed Files", "Verification Results", "Remaining Work"):
            with self.subTest(title=title):
                handoff.write_text(original.replace("## " + title, "## Other section"))
                result = self.run_cli("audit", "--mode", "full")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn("[HANDOFF] .agent-handoff.md missing required section: " + title, result.stdout)
                self.assertEqual(result.stdout.count("[HANDOFF]"), 1)

    def test_audit_handoff_paths_detects_drift_and_ignores_templates_and_metadata(self):
        self.run_cli("init", "--mode", "full")
        handoff = self.project / ".agent-handoff.md"
        original = handoff.read_text()
        handoff.write_text(original.replace(
            "- Files: [Exact paths; one writer per file]",
            "- Files:\n  - `README.md`\n  - `Dockerfile`\n  - src/missing.py — implementation\n"
            "  - [Exact paths...]\n  - `src/*.py`\n"
            "- Current owner: `owner/name.md`\n- Status: `status/missing.md`\n"
            "- Diff identity: `diff/missing.sha`\n- Untracked file hashes: `hash/missing.md`\n"
            "```md\n## Fake heading\n- `example/missing.py`\n```"
        ).replace("- [Path and concise change description]",
                  "- `docs/new file.md` — document\n- PRD.md: updated requirements"))
        result = self.run_cli("audit", "--mode", "full")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("[DRIFT] .agent-handoff.md references missing path: src/missing.py", result.stdout)
        self.assertIn("[DRIFT] .agent-handoff.md references missing path: docs/new file.md", result.stdout)
        self.assertIn("[DRIFT] .agent-handoff.md references missing path: Dockerfile", result.stdout)
        self.assertEqual(result.stdout.count("[DRIFT]"), 3, result.stdout)
        self.assertNotIn("[HANDOFF]", result.stdout)
        (self.project / "src").mkdir()
        (self.project / "src/missing.py").touch()
        (self.project / "Dockerfile").touch()
        (self.project / "docs/new file.md").touch()
        result = self.run_cli("audit", "--mode", "full")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_handoff_paths_ignore_inline_code_in_descriptions(self):
        self.run_cli("init", "--mode", "full")
        handoff = self.project / ".agent-handoff.md"
        original = handoff.read_text()
        for placeholder in ("- Files: [Exact paths; one writer per file]",
                            "- [Path and concise change description]"):
            for entry, expected in (
                ('- `README.md`: replace `npm` with `pnpm`', []),
                ('- src/missing.py — align with `README.md`', ['src/missing.py']),
            ):
                with self.subTest(placeholder=placeholder, entry=entry):
                    handoff.write_text(original.replace(placeholder, entry))
                    result = self.run_cli("audit", "--mode", "full")
                    drift = [line for line in result.stdout.splitlines() if line.startswith("[DRIFT]")]
                    self.assertEqual(drift, ["[DRIFT] .agent-handoff.md references missing path: " + path
                                             for path in expected], result.stdout + result.stderr)
                    self.assertEqual(result.returncode, int(bool(expected)), result.stdout + result.stderr)

    def test_handoff_paths_preserve_quoted_spaces_and_delimiters(self):
        self.run_cli("init", "--mode", "full")
        handoff = self.project / ".agent-handoff.md"
        original = handoff.read_text()
        for quote in ('`', '"', "'"):
            for delimiter in (": ", " — ", " - ", " – "):
                with self.subTest(quote=quote, delimiter=delimiter):
                    path = "docs/new - file.md"
                    entry = f"- {quote}{path}{quote}{delimiter}align with `README.md`"
                    handoff.write_text(original.replace("- [Path and concise change description]", entry))
                    result = self.run_cli("audit", "--mode", "full")
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn("[DRIFT] .agent-handoff.md references missing path: " + path, result.stdout)
                    self.assertEqual(result.stdout.count("[DRIFT]"), 1, result.stdout)

    def test_lean_audit_checks_existing_handoff_and_redacts_drift_diagnostics(self):
        self.run_cli("init", "--mode", "lean")
        token = "sk-proj-abcdefghijklmnopqrstuvwxyz1234567890"
        (self.project / ".agent-handoff.md").write_text(
            "## Owned Files\n- `missing-" + token + ".py`\n"
            "- `/outside/missing.py`\n- `../outside.py`\n- `https://example.org/file.py`\n"
            "## Changed Files\n- [Path and concise change description]\n"
        )
        result = self.run_cli("audit", "--mode", "lean")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[HANDOFF]", result.stdout)
        self.assertIn("[DRIFT] .agent-handoff.md references missing path: missing-[REDACTED].py", result.stdout)
        self.assertEqual(result.stdout.count("[DRIFT]"), 1)
        self.assertNotIn(token, result.stdout)

    def test_dry_run_does_not_write(self):
        result = self.run_cli("init", "--mode", "full", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Dry run: no files written", result.stdout)
        self.assertEqual(list(self.project.iterdir()), [])

    def test_init_skips_existing_files_and_force_replaces_selected_files(self):
        (self.project / "README.md").write_text("Human README\n", encoding="utf-8")
        first = self.run_cli("init", "--mode", "lean")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("skip: README.md", first.stdout)
        self.assertEqual((self.project / "README.md").read_text(), "Human README\n")

        forced = self.run_cli("init", "--mode", "lean", "--force")
        self.assertEqual(forced.returncode, 0, forced.stderr)
        self.assertIn("overwrite: README.md", forced.stdout)
        self.assertIn("## Overview", (self.project / "README.md").read_text())

    def test_update_preserves_authored_text_adds_missing_sections_and_is_idempotent(self):
        agents = self.project / "AGENTS.md"
        agents.write_text("# Local rules\n\n## Instruction precedence\n\nKeep this authored text.\n", encoding="utf-8")
        readme = self.project / "README.md"
        readme.write_text("# Existing project\n\nKeep the introduction.\n", encoding="utf-8")

        updated = self.run_cli("update", "--mode", "lean")
        self.assertEqual(updated.returncode, 0, updated.stderr)
        agents_text = agents.read_text(encoding="utf-8")
        readme_text = readme.read_text(encoding="utf-8")
        self.assertIn("Keep this authored text.", agents_text)
        self.assertIn("## Context routing table", agents_text)
        self.assertIn("Keep the introduction.", readme_text)
        self.assertIn("## Getting started", readme_text)
        self.assertTrue((self.project / "PRD.md").is_file())

        second = self.run_cli("update", "--mode", "lean")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("keep: AGENTS.md", second.stdout)
        self.assertEqual(agents.read_text(encoding="utf-8"), agents_text)

    def test_full_update_adds_routes_when_upgrading_a_lean_scaffold(self):
        self.run_cli("init", "--mode", "lean")
        updated = self.run_cli("update", "--mode", "full")
        self.assertEqual(updated.returncode, 0, updated.stderr)
        self.assertIn("add missing context routes", updated.stdout)
        agents = (self.project / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("[`ARCHITECTURE.md`](ARCHITECTURE.md)", agents)
        self.assertIn("[`.agent-handoff.md`](.agent-handoff.md)", agents)
        audit = self.run_cli("audit", "--mode", "full")
        self.assertEqual(audit.returncode, 0, audit.stdout + audit.stderr)

    def test_audit_detects_supported_stacks_missing_docs_broken_links_and_secrets(self):
        (self.project / "package.json").write_text('{"name":"fixture"}', encoding="utf-8")
        (self.project / "pnpm-lock.yaml").write_text("lockfileVersion: '9.0'\n", encoding="utf-8")
        (self.project / "pyproject.toml").write_text("[tool.poetry]\nname = 'fixture'\n", encoding="utf-8")
        (self.project / "go.mod").write_text("module example.test/app\n", encoding="utf-8")
        (self.project / "Cargo.toml").write_text("[package]\nname = 'fixture'\n", encoding="utf-8")
        (self.project / "AGENTS.md").write_text("# Instructions\n\n| Work | Source | Fallback |\n| --- | --- | --- |\n", encoding="utf-8")
        (self.project / "PRD.md").write_text("# Requirements\n", encoding="utf-8")
        docs = self.project / "docs"
        docs.mkdir()
        exposed = "sk-proj-abcdefghijklmnopqrstuvwxyz1234567890"
        (docs / "notes.md").write_text(
            f"[missing](absent.md)\n[bad anchor](../PRD.md#unknown)\nAPI_KEY={exposed}\n",
            encoding="utf-8",
        )

        result = self.run_cli("audit", "--mode", "full")
        self.assertEqual(result.returncode, 1)
        for expected in (
            "Node.js (pnpm)", "Python (poetry)", "Go", "Rust", "[MISSING] ARCHITECTURE.md",
            "[ROUTING]", "[BROKEN LINK] docs/notes.md", "[SECRET] docs/notes.md",
        ):
            self.assertIn(expected, result.stdout)
        self.assertNotIn(exposed, result.stdout)

    def test_audit_ignores_external_links_code_examples_and_safe_placeholders(self):
        self.run_cli("init", "--mode", "lean")
        notes = self.project / "notes.md"
        notes.write_text(
            "[site](https://example.org)\n`[fake](missing.md)`\n"
            "```md\n[also fake](missing.md)\n```\n"
            "token: <REDACTED>\napi_key=YOUR_TOKEN_PLACEHOLDER\n",
            encoding="utf-8",
        )
        result = self.run_cli("audit", "--mode", "lean")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_audit_does_not_follow_markdown_links_outside_project(self):
        self.run_cli("init", "--mode", "lean")
        outside = Path(self.temp.name) / "outside.md"
        outside.write_text("# Private title\n", encoding="utf-8")
        (self.project / "outside-link.md").write_text("[outside](../outside.md#private-title)\n", encoding="utf-8")
        result = self.run_cli("audit", "--mode", "lean")
        self.assertEqual(result.returncode, 1)
        self.assertIn("target escapes project root", result.stdout)
        self.assertNotIn("Private title", result.stdout)

    def test_audit_redacts_queries_and_secrets_from_broken_link_diagnostics(self):
        self.run_cli("init", "--mode", "lean")
        token = "sk-proj-abcdefghijklmnopqrstuvwxyz1234567890"
        (self.project / "links.md").write_text(
            f"[query link](missing.md?session=private-query-value&api_key={token})\n"
            f"[secret path](missing-{token}.md)\n"
            "[short secret path](missing-token=short.md)\n"
            "[slash secret path](missing-token=part-one/part-two.md)\n"
            "[encoded amp secret path](missing-token=part-one%26part-two.md)\n"
            "[encoded hash secret path](missing-token=part-one%23part-two.md)\n"
            "[encoded hash secret anchor](README.md#token=part-one%23part-two)\n",
            encoding="utf-8",
        )

        result = self.run_cli("audit", "--mode", "lean")
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing target missing.md?[redacted]", result.stdout)
        self.assertIn("missing target missing-[REDACTED].md", result.stdout)
        self.assertIn("missing target missing-token=[REDACTED]", result.stdout)
        self.assertIn("missing anchor #token=[REDACTED] in README.md", result.stdout)
        self.assertNotIn("session=", result.stdout)
        self.assertNotIn("private-query-value", result.stdout)
        self.assertNotIn("api_key=", result.stdout)
        self.assertNotIn("part-one", result.stdout)
        self.assertNotIn("part-two", result.stdout)
        self.assertNotIn(token, result.stdout)

    def test_audit_reports_malformed_bracketed_urls_without_exposing_values(self):
        self.run_cli("init", "--mode", "lean")
        secret = "token=private-value"
        (self.project / "links.md").write_text(
            f"[malformed host](http://[{secret}]/missing.md)\n",
            encoding="utf-8",
        )

        result = self.run_cli("audit", "--mode", "lean")
        self.assertEqual(result.returncode, 1)
        self.assertIn("invalid URL target", result.stdout)
        self.assertNotIn(secret, result.stdout)

    def test_audit_checks_reference_and_image_markdown_links(self):
        self.run_cli("init", "--mode", "lean")
        (self.project / "links.md").write_text(
            "[broken reference][reference-doc]\n"
            "![broken inline image](images/missing-inline.png)\n"
            "![broken reference image][reference-image]\n"
            "[collapsed][]\n"
            "[shortcut]\n"
            "[broken multiline reference][multiline-reference]\n"
            "[broken four space reference][four-space-reference]\n"
            "[reference-doc]: absent-reference.md\n"
            "[multiline-reference]:\n  absent-multiline.md\n"
            "[four-space-reference]:\n    absent-four-space.md\n"
            "[reference-image]: images/missing-reference.png\n"
            "[collapsed]: absent-collapsed.md\n"
            "[shortcut]: absent-shortcut.md\n",
            encoding="utf-8",
        )

        result = self.run_cli("audit", "--mode", "lean")
        self.assertEqual(result.returncode, 1)
        for target in (
            "absent-reference.md", "images/missing-inline.png",
            "images/missing-reference.png", "absent-collapsed.md", "absent-shortcut.md",
            "absent-multiline.md", "absent-four-space.md",
        ):
            self.assertIn(target, result.stdout)

    @unittest.skipIf(os.name == "nt", "Symlink creation may require elevated privileges on Windows")
    def test_init_refuses_directory_symlink_that_escapes_project(self):
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (self.project / "docs").symlink_to(outside, target_is_directory=True)
        result = self.run_cli("init", "--mode", "full")
        self.assertEqual(result.returncode, 2)
        self.assertIn("refusing path outside project", result.stderr)
        self.assertEqual(list(outside.iterdir()), [])

    def test_templates_cover_precedence_routing_trust_and_handoff_hashes(self):
        agents = (TEMPLATES / "AGENTS.md.template").read_text(encoding="utf-8")
        handoff = (TEMPLATES / "HANDOFF.md.template").read_text(encoding="utf-8")
        self.assertIn("Instruction precedence", agents)
        self.assertIn("Context routing table", agents)
        self.assertIn("Trust boundaries", agents)
        self.assertIn("SHA-256", agents)
        self.assertIn("SHA-256", handoff)
        self.assertIn("- Spec review: Pending (Spec SHA-256: <canonical hash>)", handoff)
        self.assertIn("- Linked spec: <relative/path> (SHA-256: <raw-byte hash>)", handoff)
        self.assertIn("hashes do not replace redaction", handoff)


if __name__ == "__main__":
    unittest.main()
