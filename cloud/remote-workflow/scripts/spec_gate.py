#!/usr/bin/env python3
"""Verify a frozen cloud workflow handoff offline with Python 3.11+."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
from typing import BinaryIO


LIMIT = 1024 * 1024
SHA256 = r'[0-9a-f]{64}'
VERDICT_LINE = rf'- Spec review: Passed \(Spec SHA-256: ({SHA256})\)'
LINK_LINE = rf'- Linked spec: (.+) \(SHA-256: ({SHA256})\)'
SPEC_SECTIONS = ('Goal', 'Acceptance Criteria')


def open_regular(path: Path) -> BinaryIO:
    flags = os.O_RDONLY | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0)
    fd = os.open(path, flags)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError(f'{path} must be a regular file')
        return os.fdopen(fd, 'rb')
    except BaseException:
        os.close(fd)
        raise


def read_bounded_utf8(stream: BinaryIO, label: str) -> str:
    raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError(f'{label} exceeds 1 MiB')
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise ValueError(f'{label} must be UTF-8: {exc}') from exc


def split_sections(text: str) -> list[tuple[str, list[str]]]:
    """Match the local wrapper's section parser, including headings in fences."""
    sections: list[tuple[str, list[str]]] = []
    for line in text.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        heading = re.fullmatch(r'## (.+?)\s*', line)
        if heading:
            sections.append((heading[1].strip(), [line]))
        elif sections:
            sections[-1][1].append(line)
    return sections


def canonical_spec_hash(sections: list[tuple[str, list[str]]]) -> str:
    for title in SPEC_SECTIONS:
        if sum(name == title for name, _ in sections) != 1:
            raise ValueError(f'handoff requires exactly one {title} section')
    blocks = ['\n'.join(lines).rstrip() for title, lines in sections if title in SPEC_SECTIONS]
    return hashlib.sha256(('\n\n'.join(blocks) + '\n').encode('utf-8')).hexdigest()


def reject_constant(value: str) -> None:
    raise ValueError(f'invalid JSON constant: {value}')


def verdict_links(filename: str, digest: str) -> list[tuple[str, str]]:
    if not filename.strip():
        raise ValueError('--verify-verdict requires a nonempty file path')
    path = Path(filename).expanduser()
    with open_regular(path) as stream:
        data = json.loads(read_bounded_utf8(stream, str(path)), parse_constant=reject_constant)
    narrative = {'comprehension_paraphrase', 'architectural_fit', 'adversarial_critic', 'coverage_limits'}
    fields = narrative | {'verdict', 'canonical_spec_sha256', 'blockers', 'linked_specs'}
    if not isinstance(data, dict) or data.keys() != fields:
        raise ValueError('verdict must contain exactly the eight spec-review fields')
    if data['verdict'] not in ('READY', 'NOT_READY') or not all(isinstance(data[k], str) for k in narrative):
        raise ValueError('invalid verdict or narrative field')
    recorded = data['canonical_spec_sha256']
    if not isinstance(recorded, str) or not re.fullmatch(SHA256, recorded):
        raise ValueError('invalid canonical_spec_sha256')
    for field, keys in [('blockers', {'title', 'location', 'failure_scenario', 'minimal_remedy'}),
                        ('linked_specs', {'path', 'sha256'})]:
        if not isinstance(data[field], list):
            raise ValueError(f'{field} must be an array')
        for entry in data[field]:
            if not isinstance(entry, dict) or entry.keys() != keys or not all(isinstance(v, str) for v in entry.values()):
                raise ValueError(f'invalid {field} record')
    links = [(entry['path'], entry['sha256']) for entry in data['linked_specs']]
    for name, sha256 in links:
        if not re.fullmatch(r'[^\r\n]+', name) or not re.fullmatch(SHA256, sha256):
            raise ValueError('invalid linked_specs path or SHA-256')
    if data['verdict'] == 'NOT_READY':
        raise ValueError(f"NOT_READY verdict with {len(data['blockers'])} blocker(s)")
    if data['blockers']:
        raise ValueError('READY verdict has unresolved blockers')
    if recorded != digest:
        raise ValueError(f'spec hash mismatch: expected {digest}, recorded {recorded}')
    return links


def handoff_links(sections: list[tuple[str, list[str]]], digest: str) -> list[tuple[str, str]]:
    verification = [lines for title, lines in sections if title == 'Verification Results']
    if len(verification) != 1:
        raise ValueError('handoff requires exactly one Verification Results section')
    lines = verification[0]
    verdicts = [line for line in lines if line.startswith('- Spec review:')]
    verdict = re.fullmatch(VERDICT_LINE, verdicts[-1]) if verdicts else None
    if not verdict:
        raise ValueError('last Spec review: record is missing, malformed or not Passed')
    if verdict[1] != digest:
        raise ValueError(f'spec hash mismatch: expected {digest}, recorded {verdict[1]}')
    links = []
    for line in lines:
        if line.startswith('- Linked spec:'):
            linked = re.fullmatch(LINK_LINE, line)
            if not linked:
                raise ValueError('malformed Linked spec: record')
            links.append((linked[1], linked[2]))
    return links


def add_link(repo: Path, name: str, inventory: dict[tuple[int, int], str]) -> Path:
    relative = Path(name)
    windows = PureWindowsPath(name)
    try:
        if not re.fullmatch(r'[^\r\n]+', name) or relative.is_absolute() or windows.anchor or windows.drive:
            raise ValueError('must be a nonempty relative path')
        component = repo
        for part in relative.parts:
            if part == '..':
                if component == repo:
                    raise ValueError('path escapes --repo')
                component = component.parent
            else:
                component /= part
                if component.is_symlink():
                    raise ValueError('symlink components are not allowed')
        resolved = (repo / relative).resolve(strict=True)
        if not resolved.is_relative_to(repo):
            raise ValueError('must be a regular file inside --repo')
        info = resolved.stat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('must be a regular file inside --repo')
        identity = info.st_dev, info.st_ino
        if identity in inventory:
            raise ValueError(f'duplicate normalized path or file alias: already listed as {inventory[identity]!r}')
        inventory[identity] = resolved.relative_to(repo).as_posix()
        return resolved
    except (OSError, ValueError, RuntimeError) as exc:
        raise ValueError(f'linked spec {name!r}: {exc}') from exc


def verify_links(repo: Path, links: list[tuple[str, str]], expected: list[str]) -> None:
    recorded_files: dict[tuple[int, int], str] = {}
    for name, recorded in links:
        path = add_link(repo, name, recorded_files)
        with open_regular(path) as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != recorded:
            raise ValueError(f'linked spec {name!r}: hash mismatch: expected {actual}, recorded {recorded}')
    expected_files: dict[tuple[int, int], str] = {}
    for name in expected:
        add_link(repo, name, expected_files)
    if expected and recorded_files.keys() != expected_files.keys():
        missing = sorted(expected_files[key] for key in expected_files.keys() - recorded_files.keys())
        extra = sorted(recorded_files[key] for key in recorded_files.keys() - expected_files.keys())
        raise ValueError(f'linked-spec inventory mismatch: missing {missing!r}, unexpected {extra!r}')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--spec-hash', action='store_true', help='Print the canonical spec SHA-256')
    modes.add_argument('--verify-verdict', metavar='VERDICT_JSON', help='Verify READY and print handoff records')
    modes.add_argument('--check-handoff', action='store_true', help='Verify the recorded verdict and linked specs')
    parser.add_argument('--handoff-file', metavar='PATH_OR_DASH', required=True, help='Read the handoff from a file or stdin')
    parser.add_argument('--repo', type=Path, metavar='DIR', help='Repository root for linked specs')
    parser.add_argument('--expected-linked-spec', action='append', default=[], metavar='REL_PATH',
                        help='File from the frozen linked-spec inventory (repeat for each file)')
    args = parser.parse_args()
    if args.spec_hash and args.expected_linked_spec:
        parser.error('--expected-linked-spec requires --verify-verdict or --check-handoff')
    if not args.spec_hash and args.repo is None:
        parser.error('--repo is required for --verify-verdict and --check-handoff')

    if args.handoff_file == '-':
        text = read_bounded_utf8(sys.stdin.buffer, 'handoff stdin')
    else:
        with open_regular(Path(args.handoff_file)) as stream:
            text = read_bounded_utf8(stream, args.handoff_file)
    sections = split_sections(text)
    digest = canonical_spec_hash(sections)
    if args.spec_hash:
        print(digest)
        return

    repo = args.repo.expanduser().resolve(strict=True)
    if not repo.is_dir():
        raise ValueError('--repo must be a directory')
    links = handoff_links(sections, digest) if args.check_handoff else verdict_links(args.verify_verdict, digest)
    verify_links(repo, links, args.expected_linked_spec)
    if args.check_handoff:
        print(f'OK (Spec SHA-256: {digest})')
    else:
        print(f'- Spec review: Passed (Spec SHA-256: {digest})')
        for name, sha256 in links:
            print(f'- Linked spec: {name} (SHA-256: {sha256})')


if __name__ == '__main__':
    if os.name == 'nt':
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'Spec gate refused: {exc}', file=sys.stderr)
        sys.exit(2)
