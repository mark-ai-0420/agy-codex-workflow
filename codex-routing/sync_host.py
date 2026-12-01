#!/usr/bin/env python3
"""Verify, preview, or apply the portable workflow files on one host."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from datetime import datetime


TOP_LEVEL = ("agy-codex", "governance.py", "governance_windows.py", "routes.json",
             "plugin.json", "spec-review-schema.json", "source-audit.md", "sync_host.py")
EXECUTABLES = {"agy-codex", "sync_host.py"}


def safe_resolve(path: Path) -> Path:
    path = path.expanduser()
    try:
        return path.resolve(strict=True)
    except FileNotFoundError:
        return path.resolve(strict=False)


def is_same_or_inside(path: Path, root: Path) -> bool:
    if path.is_relative_to(root):
        return True
    if root.exists():
        return any(p.exists() and p.samefile(root) for p in (path, *path.parents))
    return False


def is_link(path: Path) -> bool:
    if os.path.islink(path) or getattr(os.path, "isjunction", lambda _: False)(path):
        return True
    if os.name == "nt" and os.path.lexists(path):
        return getattr(os.lstat(path), "st_reparse_tag", 0) in (
            getattr(stat, "IO_REPARSE_TAG_SYMLINK", 0xA000000C),
            getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003),
        )
    return False


def windows_cmd() -> Path:
    root = os.environ.get("SystemRoot")
    cmd = Path(root) / "System32" / "cmd.exe" if root else Path(os.environ.get("COMSPEC", ""))
    if not cmd.is_absolute() or cmd.name.casefold() != "cmd.exe" or not cmd.is_file():
        raise ValueError("SystemRoot or COMSPEC must identify an absolute existing cmd.exe")
    return cmd.resolve(strict=True)


def validate_junction_path(path: Path) -> None:
    if any(c in str(path) for c in '&|<>^%!"\r\n();,=\x00'):
        raise ValueError(f"unsafe cmd.exe junction path: {path!r}")


def directory(path: Path) -> Path:
    resolved = safe_resolve(path)
    if os.path.lexists(path) and not resolved.is_dir():
        raise ValueError(f"expected directory: {path}")
    return resolved


def portable_bytes(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def manifest_files(repo: Path) -> tuple[dict[str, bytes | None], list[str]]:
    manifest = safe_resolve(repo / "MANIFEST.json")
    if not manifest.is_file() or not is_same_or_inside(manifest, repo):
        raise ValueError(f"invalid manifest: {manifest}")
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, dict):
        raise ValueError("expected a manifest object")
    payload = {}
    drift = []
    for key, digest in entries.items():
        if (not key or Path(key).is_absolute() or PureWindowsPath(key).anchor
                or not isinstance(digest, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", digest)):
            raise ValueError(f"invalid manifest entry: {key!r}")
        path = safe_resolve(repo / key)
        if path == repo or not is_same_or_inside(path, repo):
            raise ValueError(f"manifest entry outside repository: {key}")
        if not path.exists():
            drift.append(f"missing manifest target: {key}")
            payload[key] = None
            continue
        if not stat.S_ISREG(path.stat().st_mode):
            raise ValueError(f"manifest entry is not a regular file: {key}")
        data = portable_bytes(path)
        if hashlib.sha256(data).hexdigest() != digest.lower():
            drift.append(f"manifest hash mismatch: {key}")
            payload[key] = None
        else:
            payload[key] = data
    return payload, drift


@dataclass
class FileUpdate:
    dest: Path
    backup_key: Path
    data: bytes
    write: bool
    executable: bool


@dataclass
class Plan:
    backups: Path
    files: list[FileUpdate] = field(default_factory=list)
    links: list[tuple[Path, Path]] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    cmd: Path | None = None

    def file(self, dest: Path, key: Path, data: bytes | None, executable: bool = False) -> None:
        if dest.exists() and not stat.S_ISREG(dest.stat().st_mode):
            raise ValueError(f"expected regular destination file: {dest}")
        if data is None:
            return
        write = not dest.exists() or portable_bytes(dest) != data
        if write or (executable and not os.access(dest, os.X_OK)):
            self.files.append(FileUpdate(dest, key, data, write, executable))


def skill_files(skills: Path):
    for root, dirs, files in os.walk(skills, onerror=raise_os_error):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in dirs:
            if is_link(Path(root) / name):
                raise ValueError(f"unexpected skill directory link: {Path(root) / name}")
        for name in sorted(files):
            if name != ".DS_Store" and not name.endswith(".pyc"):
                yield Path(root) / name


def raise_os_error(exc: OSError) -> None:
    raise exc


def plan_sync(args) -> Plan:
    repo = directory(args.repo)
    data, drift = manifest_files(repo)
    agents = safe_resolve(args.agents_dest)
    skills_dir = directory(args.codex_skills_dir.expanduser())
    raw_plugin = args.plugin_dest.expanduser()
    if is_link(raw_plugin):
        raise ValueError(f"plugin destination is a link: {raw_plugin}")
    plugin = directory(raw_plugin)
    backups = directory((args.backup_dir or agents.parent / "backups").expanduser())
    routing = repo / "codex-routing"
    skills = routing / "skills"

    template = repo / "shared" / "AGENTS.md"
    if is_same_or_inside(agents, template):
        raise ValueError(f"AGENTS.md destination identifies its source: {agents}")
    if is_same_or_inside(agents, repo) or is_same_or_inside(plugin, repo):
        raise ValueError("AGENTS.md and plugin destinations must be outside the source checkout")
    if (is_same_or_inside(skills_dir, repo) or is_same_or_inside(skills, skills_dir)
            or is_same_or_inside(backups, repo)):
        raise ValueError("skill or backup destination overlaps source files")
    if agents.exists() and not stat.S_ISREG(agents.stat().st_mode):
        raise ValueError(f"expected regular AGENTS.md file: {agents}")
    if agents.name.casefold() in {"auth.json", "config.toml", "config.json", "credentials"}:
        raise ValueError(f"protected configuration destination: {agents}")

    # A host may keep AGENTS.md and skills under the same parent. Only the
    # actual managed destinations must be disjoint.
    managed = [agents, skills_dir, plugin, backups]
    home = Path.home()
    codex_home = Path(os.environ.get("CODEX_HOME", str(home / ".codex"))).absolute()
    protected_names = {"checkout.lock", "agy-codex-checkouts", "models_cache.json"}
    wrapper_locations = (
        home / ".cache/agy-codex-checkouts",
        home / ".codex/models_cache.json",
        codex_home / "models_cache.json",
    )
    protected_paths = [safe_resolve(path) for path in wrapper_locations if os.path.lexists(path)]
    for i, path in enumerate(managed):
        if (any(p.name.casefold() in protected_names for p in (path, *path.parents))
                or any(is_same_or_inside(path, protected) for protected in protected_paths)):
            raise ValueError(f"protected wrapper lock or cache destination: {path}")
        for other in managed[:i]:
            if is_same_or_inside(path, other) or is_same_or_inside(other, path):
                raise ValueError(f"overlapping host destinations: {path} and {other}")

    plan = Plan(backups)

    def source(path: Path) -> bytes | None:
        key = path.relative_to(repo).as_posix()
        if key not in data:
            raise ValueError(f"portable payload missing from manifest: {key}")
        return data[key]

    source_agents = source(template)
    rendered = None
    if source_agents is not None:
        template_text = source_agents.decode("utf-8")
        rendered = template_text.replace("<workflow-checkout>", str(repo)).encode("utf-8")
    plan.file(agents, Path("agents/AGENTS.md"), rendered)

    skill_dirs = [] if drift and not skills.exists() else sorted(skills.iterdir())
    for skill in skill_dirs:
        if not skill.is_dir() or not (skill / "SKILL.md").is_file():
            continue
        target = skill.resolve(strict=True)
        if not is_same_or_inside(target, repo):
            raise ValueError(f"skill outside source checkout: {skill}")
        link = skills_dir / skill.name
        if os.name == "nt":
            validate_junction_path(link)
            validate_junction_path(target)
        if os.path.lexists(link):
            if not is_link(link):
                plan.problems.append(f"occupied skill destination: {link}")
                continue
            try:
                if link.resolve(strict=True).samefile(target):
                    continue
            except (FileNotFoundError, NotADirectoryError):
                pass
        plan.links.append((link, target))
    if os.name == "nt" and plan.links:
        plan.cmd = windows_cmd()

    if not plugin.exists() and not args.create_plugin_dest:
        plan.notes.append(f"skipping absent plugin destination: {plugin}")
        return Plan(backups, problems=drift) if drift else plan
    sources = [routing / name for name in TOP_LEVEL]
    for subdir in skill_dirs:
        if subdir.name != "__pycache__" and subdir.is_dir():
            if is_link(subdir):
                raise ValueError(f"unexpected source skill link: {subdir}")
            sources.extend(skill_files(subdir))
    # Retain managed destinations for skill files missing from the checkout.
    for key, contents in data.items():
        if contents is None and key.startswith("codex-routing/skills/"):
            manifest_path = Path(key)
            rel = manifest_path.relative_to("codex-routing/skills")
            if (len(rel.parts) > 1 and ".." not in rel.parts and key == manifest_path.as_posix()
                    and "__pycache__" not in rel.parts[:-1]
                    and rel.name != ".DS_Store" and not rel.name.endswith(".pyc")):
                sources.append(skills / rel)
    for path in dict.fromkeys(sources):
        rel = path.relative_to(routing)
        dest = plugin / rel
        for parent in dest.relative_to(plugin).parents:
            parent_path = plugin / parent
            if is_link(parent_path) or (parent_path.exists() and not parent_path.is_dir()):
                raise ValueError(f"unsafe plugin parent: {parent_path}")
        if is_link(dest):
            raise ValueError(f"plugin target is a link: {dest}")
        plan.file(dest, Path("plugin") / rel, source(path),
                  os.name != "nt" and rel.as_posix() in EXECUTABLES)
    return Plan(backups, problems=drift) if drift else plan


def new_backup(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("sync-%Y%m%d-%H%M%S")
    i = 0
    while True:
        path = root / (stamp if i == 0 else f"{stamp}-{i}")
        try:
            path.mkdir()
            return path
        except FileExistsError:
            i += 1


def replace_file(change: FileUpdate) -> None:
    dest = change.dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(dest.stat().st_mode) if dest.exists() else 0o644
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            out.write(change.data if change.write else dest.read_bytes())
            out.close()
            temp.chmod(0o755 if change.executable else mode)
            temp.replace(dest)
        finally:
            temp.unlink(missing_ok=True)


def apply(plan: Plan) -> None:
    backup = None
    for change in plan.files:
        if change.write and change.dest.exists():
            if backup is None:
                backup = new_backup(plan.backups)
                print(f"backup: {backup}")
            saved = backup / change.backup_key
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(change.dest, saved)
    for change in plan.files:
        # Detach a hard-linked script before changing permissions on it.
        if change.write or change.dest.stat().st_nlink > 1:
            replace_file(change)
        else:
            change.dest.chmod(0o755)
    for link, target in plan.links:
        link.parent.mkdir(parents=True, exist_ok=True)
        if os.path.lexists(link):
            if os.name == "nt" and stat.S_ISDIR(os.lstat(link).st_mode):
                os.rmdir(link)
            else:
                os.unlink(link)
        if os.name == "nt":
            subprocess.run([str(plan.cmd), "/d", "/c", "mklink", "/J", str(link), str(target)],
                           check=True)
        else:
            os.symlink(target, link)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    home = Path.home()
    for command in ("verify", "dry-run", "apply"):
        sub = commands.add_parser(command)
        sub.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
        sub.add_argument("--agents-dest", type=Path, default=home / ".codex/AGENTS.md")
        sub.add_argument("--codex-skills-dir", type=Path, default=home / ".codex/skills")
        sub.add_argument("--plugin-dest", type=Path, default=home / ".gemini/config/plugins/agy-codex-routing")
        sub.add_argument("--create-plugin-dest", action="store_true")
        sub.add_argument("--backup-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        plan = plan_sync(args)
        for note in plan.notes:
            print(note)
        for problem in plan.problems:
            print(problem, file=sys.stderr)
        for change in plan.files:
            print(f"{'write' if change.write else 'chmod'} {change.dest}")
        for link, target in plan.links:
            print(f"link {link} -> {target}")
        if args.command == "verify":
            return int(bool(plan.problems or plan.files or plan.links))
        if plan.problems:
            return 2
        if args.command == "apply":
            apply(plan)
        return 0
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"sync_host: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
