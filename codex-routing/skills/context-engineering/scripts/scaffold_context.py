#!/usr/bin/env python3
"""Scaffold, update, and audit repository context using only the stdlib."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import SplitResult, unquote, urlsplit


SKILL_DIR = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = SKILL_DIR / "templates"
FULL_ROUTES = """| System components, data flow, and operational constraints | [`ARCHITECTURE.md`](ARCHITECTURE.md) | Ask the technical owner; verify assumptions before changing system boundaries. |
| Visual tokens and reusable interface patterns | [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md) | Follow existing accessible patterns and ask the design owner. |
| User journeys and failure states | [`docs/UX_FLOWS.md`](docs/UX_FLOWS.md) | Ask the product or design owner; document unresolved paths. |
| Past technical decisions and trade-offs | [`docs/adr/0001-template.md`](docs/adr/0001-template.md) | Ask the decision owner; do not infer an undocumented decision. |
| Current task, ownership, checks, and remaining work | [`.agent-handoff.md`](.agent-handoff.md) | Ask the task owner; do not infer that a stale handoff is active. |"""

README_TEMPLATE = """# {{PROJECT_NAME}}

## Overview

[Describe what this project does and who it is for.]

## Getting started

[List prerequisites and verified setup commands.]

## Development

[List verified run, test, build, and lint commands.]

## Project context

- Product requirements: [PRD.md](PRD.md)
- Agent instructions: [AGENTS.md](AGENTS.md)

## Support

[Explain how to report issues or contact the maintainers.]
"""

LEAN_FILES = ("README.md", "AGENTS.md", "PRD.md")
FULL_FILES = LEAN_FILES + (
    "ARCHITECTURE.md",
    "docs/DESIGN_SYSTEM.md",
    "docs/UX_FLOWS.md",
    "docs/adr/0001-template.md",
    ".agent-handoff.md",
)
TEMPLATE_FILES = {
    "AGENTS.md": "AGENTS.md.template",
    "PRD.md": "PRD.md.template",
    "ARCHITECTURE.md": "ARCHITECTURE.md.template",
    "docs/DESIGN_SYSTEM.md": "DESIGN_SYSTEM.md.template",
    "docs/UX_FLOWS.md": "UX_FLOWS.md.template",
    "docs/adr/0001-template.md": "ADR.md.template",
    ".agent-handoff.md": "HANDOFF.md.template",
}
ROUTED_FILES = {
    "lean": ("PRD.md", "README.md"),
    "full": (
        "PRD.md",
        "README.md",
        "ARCHITECTURE.md",
        "docs/DESIGN_SYSTEM.md",
        "docs/UX_FLOWS.md",
        "docs/adr/0001-template.md",
        ".agent-handoff.md",
    ),
}
SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "vendor", "dist", "build",
    "target", ".next", ".tox", ".venv", "venv", "__pycache__",
    ".mypy_cache", ".pytest_cache",
}

LINK_RE = re.compile(r"!?\[[^\]]*\]\((<[^>]+>|[^)\s]+)(?:\s+[^)]*)?\)")
REFERENCE_DEFINITION_RE = re.compile(
    r"^[ \t]{0,3}\[([^\]]+)\]:[ \t]*(?:\n[ \t]*)?(?:<([^>\n]+)>|([^\s]+))[^\n]*$",
    re.MULTILINE,
)
REFERENCE_LINK_RE = re.compile(r"!?\[([^\]]+)\](?:[ \t]*\[([^\]]*)\])?(?![ \t]*\()")
HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$", re.MULTILINE)
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)
SECRET_PATTERNS = (
    ("cloud access key", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("OpenAI-style API key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("JWT-like token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("private key material", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)
ASSIGNMENT_SECRET_RE = re.compile(
    r"\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|password|secret|token)\b"
    r"\s*[:=]\s*[\"']?([A-Za-z0-9_./+=-]{12,})",
    re.IGNORECASE,
)
DIAGNOSTIC_SECRET_ASSIGNMENT_RE = re.compile(
    r"\b(?:api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|password|secret|token)\b"
    r"\s*[:=]\s*(\S+)",
    re.IGNORECASE,
)
SAFE_PLACEHOLDERS = ("placeholder", "redacted", "your_", "your-", "example", "changeme", "change_me", "replace", "dummy", "fake")


def selected_files(mode: str) -> tuple[str, ...]:
    return LEAN_FILES if mode == "lean" else FULL_FILES


def render_file(root: Path, relative: str, mode: str) -> str:
    project_name = root.name or "Project"
    if relative == "README.md":
        content = README_TEMPLATE
    else:
        template_name = TEMPLATE_FILES[relative]
        content = (TEMPLATES_DIR / template_name).read_text(encoding="utf-8")
    content = content.replace("{{PROJECT_NAME}}", project_name)
    content = content.replace("{{FULL_ROUTING_ROWS}}", FULL_ROUTES if mode == "full" else "")
    return content.rstrip() + "\n"


def safe_destination(root: Path, relative: str) -> Path:
    destination = root / relative
    resolved = destination.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"refusing path outside project: {relative}") from exc
    if destination.is_symlink():
        raise ValueError(f"refusing to write through symlink: {relative}")
    return destination


def section_blocks(content: str) -> list[tuple[str, str]]:
    matches = list(SECTION_RE.finditer(content))
    blocks = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        blocks.append((match.group(1).strip(), content[match.start():end].strip()))
    return blocks


def heading_key(heading: str) -> str:
    return re.sub(r"\s+", " ", heading.strip().rstrip("#")).casefold()


def existing_headings(content: str) -> set[str]:
    return {heading_key(match.group(1)) for match in HEADING_RE.finditer(content)}


def plan_changes(root: Path, mode: str, update: bool, force: bool) -> list[tuple[str, str, str]]:
    """Return (action, path, content) without writing to the project."""
    changes = []
    for relative in selected_files(mode):
        destination = safe_destination(root, relative)
        generated = render_file(root, relative, mode)
        if not destination.exists():
            changes.append(("create", relative, generated))
            continue
        current = destination.read_text(encoding="utf-8")
        if force:
            changes.append(("overwrite", relative, generated))
        elif not update:
            changes.append(("skip", relative, current))
        else:
            known = existing_headings(current)
            missing = [block for title, block in section_blocks(generated) if heading_key(title) not in known]
            if missing:
                suffix = "\n\n".join(missing)
                updated = current.rstrip() + "\n\n" + suffix + "\n"
            else:
                updated = current
            if relative == "AGENTS.md":
                updated = add_missing_routes(updated, generated, mode)
            if updated != current:
                details = [f"append {len(missing)} section(s)"] if missing else []
                if relative == "AGENTS.md" and routing_targets(updated) != routing_targets(current):
                    details.append("add missing context routes")
                changes.append((" and ".join(details), relative, updated))
            else:
                changes.append(("keep", relative, current))
    return changes


def apply_changes(root: Path, changes: list[tuple[str, str, str]], dry_run: bool) -> None:
    for action, relative, content in changes:
        print(f"{action}: {relative}")
        if dry_run or action in {"skip", "keep"}:
            continue
        destination = safe_destination(root, relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        # Recheck after parent creation in case an existing path component is a symlink.
        safe_destination(root, relative)
        destination.write_text(content, encoding="utf-8")


def strip_code(text: str) -> str:
    text = re.sub(r"```.*?```|~~~.*?~~~", "", text, flags=re.DOTALL)
    return re.sub(r"`[^`]*`", "", text)


def reference_key(label: str) -> str:
    return re.sub(r"\s+", " ", label.strip()).casefold()


def markdown_links(content: str) -> list[str]:
    source = strip_code(content)
    definitions: dict[str, str] = {}
    for match in REFERENCE_DEFINITION_RE.finditer(source):
        definitions.setdefault(reference_key(match.group(1)), match.group(2) or match.group(3))
    source = REFERENCE_DEFINITION_RE.sub("", source)

    links = [match.group(1).strip("<>") for match in LINK_RE.finditer(source)]
    for match in REFERENCE_LINK_RE.finditer(source):
        label = match.group(2) if match.group(2) else match.group(1)
        target = definitions.get(reference_key(label))
        if target is not None:
            links.append(target.strip("<>"))
    return links


def parse_link_target(target: str) -> SplitResult | None:
    try:
        return urlsplit(target)
    except ValueError:
        return None


def safe_link_target(target: str) -> str:
    """Keep diagnostics useful without printing query values or recognizable secrets."""
    parsed = parse_link_target(target)
    if parsed is None:
        return "[invalid URL target]"

    def redact_part(text: str) -> str:
        for _, pattern in SECRET_PATTERNS:
            text = pattern.sub("[REDACTED]", text)

        def redact_assignment(match: re.Match[str]) -> str:
            value_start = match.start(1) - match.start()
            return match.group(0)[:value_start] + "[REDACTED]"

        return DIAGNOSTIC_SECRET_ASSIGNMENT_RE.sub(redact_assignment, text)

    display = redact_part(unquote(parsed.path))
    if parsed.query:
        display += "?[redacted]"
    if parsed.fragment:
        display += "#" + redact_part(unquote(parsed.fragment))
    return display


def heading_anchors(content: str) -> set[str]:
    anchors: set[str] = set()
    counts: dict[str, int] = {}
    for match in HEADING_RE.finditer(content):
        heading = match.group(1).strip().lower()
        heading = re.sub(r"<[^>]+>", "", heading)
        slug = re.sub(r"[^\w -]", "", heading, flags=re.UNICODE)
        slug = re.sub(r"\s+", "-", slug).strip("-")
        count = counts.get(slug, 0)
        counts[slug] = count + 1
        anchors.add(slug if count == 0 else f"{slug}-{count}")
    return anchors


def iter_markdown(root: Path):
    for current, directories, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        directories[:] = [name for name in directories if name not in SKIP_DIRS and not (current_path / name).is_symlink()]
        for name in filenames:
            path = current_path / name
            if name.lower().endswith(".md") and not path.is_symlink():
                yield path


def secret_findings(path: Path, content: str) -> list[tuple[int, str]]:
    findings = []
    for line_number, line in enumerate(content.splitlines(), 1):
        seen = set()
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                seen.add(label)
        for match in ASSIGNMENT_SECRET_RE.finditer(line):
            value = match.group(1).lower()
            if not any(placeholder in value for placeholder in SAFE_PLACEHOLDERS):
                seen.add("secret-like assignment")
        findings.extend((line_number, label) for label in sorted(seen))
    return findings


def detect_stack(root: Path) -> list[str]:
    stack = []
    package_json = root / "package.json"
    if package_json.is_file():
        manager = None
        for name, lock in (("pnpm", "pnpm-lock.yaml"), ("yarn", "yarn.lock"),
                           ("bun", "bun.lock"), ("bun", "bun.lockb"), ("npm", "package-lock.json")):
            if (root / lock).is_file():
                manager = name
                break
        if manager is None:
            try:
                package_manager = json.loads(package_json.read_text(encoding="utf-8")).get("packageManager", "")
            except (OSError, json.JSONDecodeError, AttributeError):
                package_manager = ""
            manager = next((name for name in ("pnpm", "yarn", "bun", "npm") if package_manager.startswith(name + "@")), "npm")
        stack.append(f"Node.js ({manager})")

    pyproject = root / "pyproject.toml"
    python_project = (pyproject.is_file() or any(root.glob("requirements*.txt"))
                      or (root / "setup.py").is_file() or (root / "setup.cfg").is_file()
                      or (root / "Pipfile").is_file())
    if python_project:
        try:
            project_config = pyproject.read_text(encoding="utf-8") if pyproject.is_file() else ""
        except OSError:
            project_config = ""
        manager = "poetry" if (root / "poetry.lock").is_file() or "[tool.poetry" in project_config else "pip"
        stack.append(f"Python ({manager})")
    if (root / "go.mod").is_file():
        stack.append("Go")
    if (root / "Cargo.toml").is_file():
        stack.append("Rust")
    return stack


def check_link(source: Path, target: str, root: Path, contents: dict[Path, str]) -> str | None:
    parsed = parse_link_target(target)
    if parsed is None:
        return "invalid URL target"
    if parsed.scheme and parsed.scheme != "file" or parsed.netloc:
        return None
    path_part = unquote(parsed.path)
    anchor = unquote(parsed.fragment)
    destination = (source.parent / path_part).resolve() if path_part else source.resolve()
    try:
        destination.relative_to(root.resolve())
    except ValueError:
        return f"target escapes project root {safe_link_target(target)}"
    if not destination.exists():
        return f"missing target {safe_link_target(target)}"
    if anchor and destination.suffix.lower() == ".md":
        content = contents.get(destination)
        if content is None:
            try:
                content = destination.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                content = ""
        if anchor not in heading_anchors(content):
            return f"missing anchor #{safe_link_target('#' + anchor)[1:]} in {safe_link_target(target)}"
    return None


def routing_targets(agents_content: str) -> set[str]:
    section = routing_section(agents_content)
    if section is None:
        return set()
    return {target for _, target in routing_rows(section[2])}


def routing_section(content: str) -> tuple[int, int, str] | None:
    match = re.search(r"^##\s+Context routing table\s*$", content, re.IGNORECASE | re.MULTILINE)
    if match is None:
        return None
    next_section = re.search(r"^##\s+", content[match.end():], re.MULTILINE)
    end = match.end() + next_section.start() if next_section else len(content)
    return match.start(), end, content[match.start():end]


def routing_rows(section: str) -> list[tuple[str, str]]:
    rows = []
    for line in section.splitlines():
        if "|" not in line or re.match(r"\s*\|?\s*:?-{3,}", line):
            continue
        for target in markdown_links(line):
            parsed = parse_link_target(target)
            if parsed is None:
                continue
            path = unquote(parsed.path)
            if path:
                rows.append((line, path))
    return rows


def add_missing_routes(current: str, generated: str, mode: str) -> str:
    current_section = routing_section(current)
    generated_section = routing_section(generated)
    if current_section is None or generated_section is None:
        return current
    current_targets = {target for _, target in routing_rows(current_section[2])}
    generated_rows = dict((target, line) for line, target in routing_rows(generated_section[2]))
    missing = [generated_rows[path] for path in ROUTED_FILES[mode]
               if path not in current_targets and path in generated_rows]
    if not missing:
        return current
    _, end, _ = current_section
    additional = "\n\n### Additional context routes\n\n| Work or question | Primary source | Fallback |\n| --- | --- | --- |\n"
    additional += "\n".join(missing) + "\n"
    return current[:end].rstrip() + additional + current[end:]


HANDOFF_HEADINGS = (
    "Goal", "Repository and Branch", "Owned Files", "Acceptance Criteria",
    "Changed Files", "Verification Results", "Remaining Work",
)


def handoff_findings(root: Path, content: str) -> list[str]:
    # Ignore fenced examples, but retain inline code containing actual file paths.
    content = re.sub(r"^\s*(`{3,}|~{3,})[^\n]*\n.*?^\s*\1[^\n]*$", "", content,
                     flags=re.MULTILINE | re.DOTALL)
    sections = section_blocks(content)
    titles = {heading_key(title) for title, _ in sections}
    findings = [f"[HANDOFF] .agent-handoff.md missing required section: {title}"
                for title in HANDOFF_HEADINGS if heading_key(title) not in titles]
    paths: set[str] = set()
    for title, section in sections:
        if heading_key(title) not in {"owned files", "changed files"}:
            continue
        for line in section.splitlines()[1:]:
            text = re.sub(r"^\s*(?:[-*+] |\d+[.)] )", "", line).strip()
            if not text or text.startswith(("#", "[")):
                continue
            if re.match(r"(?:Current owner|Status|Diff identity|Untracked file hashes):", text, re.I):
                continue
            text = re.sub(r"^Files:\s*", "", text, flags=re.I)
            # Description delimiters count only outside quoted file names.
            entry_parts = list(re.finditer(r"`[^`]*`|\"[^\"]*\"|'[^']*'|:\s| [—–-] ", text))
            for part in entry_parts:
                if part.group()[0] not in "`\"'":
                    text = text[:part.start()]
                    break
            candidates = [part.group()[1:-1] for part in re.finditer(r"`[^`]+`|\"[^\"]+\"|'[^']+'", text)]
            explicit_code = bool(candidates)
            if not candidates:
                # Bare list entries may append a description after whitespace/colon.
                candidates = [re.split(r"\s|: ", text, maxsplit=1)[0].rstrip(":")]
            for candidate in candidates:
                if (not candidate or any(char in candidate for char in "[]<>*?{}")
                        or ":" in candidate or "\\" in candidate
                        or candidate.startswith(("/", "~", "#"))):
                    continue
                path = Path(candidate)
                if ".." in path.parts or not (explicit_code or "/" in candidate or path.suffix or candidate.startswith(".")):
                    continue
                destination = root / path
                if not destination.resolve().is_relative_to(root.resolve()):
                    continue
                paths.add(candidate)
    for path in sorted(paths):
        if not (root / path).exists():
            findings.append(f"[DRIFT] .agent-handoff.md references missing path: {safe_link_target(path)}")
    return findings


def audit(root: Path, mode: str) -> int:
    issues = 0
    print(f"Project: {root}")
    stack = detect_stack(root)
    print("Detected stack: " + (", ".join(stack) if stack else "none detected"))

    missing = [relative for relative in selected_files(mode) if not (root / relative).is_file()]
    for relative in missing:
        print(f"[MISSING] {relative}")
        issues += 1
    if not missing:
        print(f"[DOCS] all {mode} documents are present")

    markdown_files = list(iter_markdown(root))
    contents: dict[Path, str] = {}
    for path in markdown_files:
        try:
            contents[path.resolve()] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            print(f"[UNREADABLE] {path.relative_to(root)}")
            issues += 1

    handoff = contents.get((root / ".agent-handoff.md").resolve())
    if handoff is not None:
        for finding in handoff_findings(root, handoff):
            print(finding)
            issues += 1

    agents_path = root / "AGENTS.md"
    if agents_path.is_file():
        agents_content = contents.get(agents_path.resolve(), "")
        declared_routes = routing_targets(agents_content)
        for relative in ROUTED_FILES[mode]:
            if relative not in declared_routes:
                print(f"[ROUTING] AGENTS.md has no routing-table link for {relative}")
                issues += 1

    for path in markdown_files:
        content = contents.get(path.resolve())
        if content is None:
            continue
        relative = path.relative_to(root).as_posix()
        for target in markdown_links(content):
            problem = check_link(path, target, root, contents)
            if problem:
                print(f"[BROKEN LINK] {relative}: {problem}")
                issues += 1
        for line_number, label in secret_findings(path, content):
            print(f"[SECRET] {relative}:{line_number}: possible {label}; value omitted")
            issues += 1

    if issues:
        print(f"Audit found {issues} issue(s).")
        return 1
    print("Audit passed with no findings.")
    return 0


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("init", "audit", "update"):
        subparser = subparsers.add_parser(command)
        subparser.add_argument("path", nargs="?", default=".", help="project directory (default: current directory)")
        subparser.add_argument("--mode", choices=("lean", "full"), default="lean", help="document set to create or audit (default: lean)")
        if command in ("init", "update"):
            subparser.add_argument("--dry-run", action="store_true", help="show planned changes without writing")
        if command == "init":
            subparser.add_argument("--force", action="store_true", help="replace selected existing files")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    try:
        root = Path(args.path).expanduser().resolve()
        if not root.is_dir():
            raise ValueError(f"project directory does not exist: {root}")
        if args.command == "audit":
            return audit(root, args.mode)
        changes = plan_changes(root, args.mode, args.command == "update", getattr(args, "force", False))
        apply_changes(root, changes, args.dry_run)
        if args.dry_run:
            print("Dry run: no files written.")
        return 0
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
