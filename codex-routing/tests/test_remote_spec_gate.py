"""Cloud spec admission and offline parity with the local routing wrapper."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROUTING = Path(__file__).resolve().parents[1]
WRAPPER = ROUTING / 'agy-codex'
CLOUD = ROUTING.parent / 'cloud' / 'remote-workflow'
GATE = CLOUD / 'scripts' / 'spec_gate.py'
SPEC = '## Goal\nBuild café.\n\n## Acceptance Criteria\n- It works.\n'.encode('utf-8')
DIGEST = hashlib.sha256(SPEC).hexdigest()
PASSED = f'- Spec review: Passed (Spec SHA-256: {DIGEST})'
MODES = ('--verify-verdict', '--check-handoff')
LOCAL_CHECK = '''
from pathlib import Path
import runpy
import sys

wrapper, repo = map(Path, sys.argv[1:])
sys.path.insert(0, str(wrapper.parent))
local = runpy.run_path(str(wrapper))
try:
    sections = local['spec_sections'](repo)
    local['check_spec_gate'](repo, sections, local['canonical_spec_hash'](sections))
except ValueError as exc:
    print(exc, file=sys.stderr)
    sys.exit(2)
'''


class RemoteSpecGateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.handoff = self.repo / '.agent-handoff.md'
        self.verdict = self.root / 'verdict.json'
        docs = self.repo / 'docs'
        docs.mkdir()
        self.a = 'docs/a.md', hashlib.sha256(b'alpha\r\n').hexdigest()
        self.b = 'docs/b.md', hashlib.sha256(b'beta\r\n').hexdigest()
        (self.repo / self.a[0]).write_bytes(b'alpha\r\n')
        (self.repo / self.b[0]).write_bytes(b'beta\r\n')
        self.write_inputs()

    def write_inputs(self, records=(), verdicts=(PASSED,), **changes):
        verification = '\n'.join([*verdicts, *(self.link_line(*record) for record in records)])
        self.handoff.write_bytes(SPEC + f'\n## Verification Results\n{verification}\n'.encode('utf-8'))
        entries = [dict(path=name, sha256=sha256) for name, sha256 in records]
        verdict = dict(verdict='READY', canonical_spec_sha256=DIGEST, comprehension_paraphrase='',
                       architectural_fit='', adversarial_critic='', coverage_limits='', blockers=[], linked_specs=entries)
        self.verdict.write_text(json.dumps(verdict | changes), encoding='utf-8')

    @staticmethod
    def link_line(name, sha256):
        return f'- Linked spec: {name} (SHA-256: {sha256})'

    def run_python(self, *args, stdin=None):
        return subprocess.run([sys.executable, '-X', 'utf8', *map(str, args)], input=stdin,
                              capture_output=True, cwd=self.root, timeout=10)

    def run_gate(self, mode, *, handoff=None, stdin=None, expected=()):
        flags = [mode]
        if mode == '--verify-verdict':
            flags += [self.verdict]
        flags += ['--handoff-file', self.handoff if handoff is None else handoff]
        if mode in MODES:
            flags += ['--repo', self.repo]
        for name in expected:
            flags += ['--expected-linked-spec', name]
        return self.run_python(GATE, *flags, stdin=stdin)

    def run_wrapper(self, *flags):
        return self.run_python(WRAPPER, '--route', 'small', '--cd', self.repo, '--allow-non-git', *flags, '-')

    def assert_refused(self, result, diagnostic=None):
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, b'')
        self.assertTrue(result.stderr)
        if diagnostic:
            self.assertIn(diagnostic.encode('utf-8'), result.stderr)

    def assert_parity(self, remote, local, expected_code, *, compare_output=True):
        self.assertEqual(local.returncode, expected_code, local.stderr)
        self.assertEqual(remote.returncode, local.returncode, remote.stderr)
        if expected_code == 2:
            self.assert_refused(remote)
        if compare_output:
            self.assertEqual(remote.stdout, local.stdout)

    def symlink(self, path, target, *, directory=False):
        try:
            path.symlink_to(target, target_is_directory=directory)
        except OSError as exc:
            if os.name == 'nt' and exc.winerror == 1314:
                self.skipTest('Windows symlink privilege unavailable')
            raise

    def test_schema_byte_parity(self):
        self.assertEqual((CLOUD / 'spec-review-schema.json').read_bytes(),
                         (ROUTING / 'spec-review-schema.json').read_bytes())

    def test_spec_hash_oracle_parity(self):
        cases = [
            (SPEC, 0), (SPEC.replace(b'\n', b'\r\n'), 0), (SPEC.replace(b'\n', b'\r'), 0),
            (b'Preamble\n## Acceptance Criteria  \n- Required. \n\n## Goal\n```\n## Ignored\n```\n', 0),
            (b'## Goal\nOnly one.\n', 2), (b'## Acceptance Criteria\nOnly one.\n', 2),
            (SPEC + b'## Goal\nDuplicate.\n', 2), (SPEC + b'```\n## Acceptance Criteria\n```\n', 2),
        ]
        for raw, code in cases:
            with self.subTest(raw=raw):
                self.handoff.write_bytes(raw)
                local = self.run_wrapper('--spec-hash')
                self.assert_parity(self.run_gate('--spec-hash'), local, code)
                self.assert_parity(self.run_gate('--spec-hash', handoff='-', stdin=raw), local, code)

    def test_verdict_oracle_parity(self):
        blocker = dict(title='A', location='B', failure_scenario='C', minimal_remedy='D')
        cases = [({}, 0), ({'verdict': 'NOT_READY'}, 2), ({'blockers': [blocker]}, 2),
                 ({'canonical_spec_sha256': '0' * 64}, 2), ({'extra': True}, 2),
                 ({'coverage_limits': 0}, 2), ({'linked_specs': [{}]}, 2),
                 ({'linked_specs': [dict(path='a\nb', sha256=self.a[1])]}, 2)]
        for fields, code in cases:
            with self.subTest(fields=fields):
                self.write_inputs([self.b, self.a], **fields)
                self.assert_parity(self.run_gate('--verify-verdict'), self.run_wrapper('--verify-verdict', self.verdict), code)
        for raw in (b'{', b'{"field": NaN}', b'{"field": Infinity}', b'{"field": -Infinity}'):
            with self.subTest(raw=raw):
                self.verdict.write_bytes(raw)
                self.assert_parity(self.run_gate('--verify-verdict'), self.run_wrapper('--verify-verdict', self.verdict), 2)

    def test_invalid_link_oracle_parity(self):
        outside = self.root / 'outside.md'
        outside.write_bytes(b'alpha\r\n')
        cases = [str(outside), '../outside.md', 'docs', 'missing', 'C:relative', 'C:\\absolute', '\\rooted', self.a[0]]
        for name in cases:
            with self.subTest(name=name):
                sha256 = '0' * 64 if name == self.a[0] else self.a[1]
                self.write_inputs([(name, sha256)])
                self.assert_parity(self.run_gate('--verify-verdict'), self.run_wrapper('--verify-verdict', self.verdict), 2)

    def test_outside_symlink_oracle_parity(self):
        self.symlink(self.repo / 'escape', self.root, directory=True)
        (self.root / 'outside.md').write_bytes(b'alpha\r\n')
        self.write_inputs([('escape/outside.md', self.a[1])])
        self.assert_parity(self.run_gate('--verify-verdict'), self.run_wrapper('--verify-verdict', self.verdict), 2)

    def test_check_handoff_oracle_parity(self):
        invalid = '- Spec review: Pending'
        stale = f"- Spec review: Passed (Spec SHA-256: {'0' * 64})"
        for records, code in [((), 2), ((invalid, PASSED), 0), ((PASSED, invalid), 2), ((PASSED, stale), 2)]:
            with self.subTest(records=records):
                self.write_inputs([self.a], verdicts=records)
                local = self.run_python('-c', LOCAL_CHECK, WRAPPER, self.repo)
                self.assert_parity(self.run_gate('--check-handoff'), local, code, compare_output=False)
        malformed = (b'\n- Linked spec: malformed\n', b'\n## Verification Results\n')
        for suffix in malformed:
            with self.subTest(suffix=suffix):
                self.write_inputs([self.a])
                self.handoff.write_bytes(self.handoff.read_bytes() + suffix)
                local = self.run_python('-c', LOCAL_CHECK, WRAPPER, self.repo)
                self.assert_parity(self.run_gate('--check-handoff'), local, 2)

    def test_handoff_bounds_and_utf8_in_both_modes(self):
        limit = 1024 * 1024
        padded = (self.handoff.read_bytes() + b'\n## Ignored\n').ljust(limit, b' ')
        for mode in MODES:
            with self.subTest(mode=mode):
                self.handoff.write_bytes(padded)
                for result in (self.run_gate(mode), self.run_gate(mode, handoff='-', stdin=padded)):
                    self.assertEqual(result.returncode, 0, result.stderr)
                for raw, error in [(padded + b' ', 'exceeds 1 MiB'), (b'\xff', 'must be UTF-8')]:
                    self.handoff.write_bytes(raw)
                    self.assert_refused(self.run_gate(mode), error)
                    self.assert_refused(self.run_gate(mode, handoff='-', stdin=raw), error)

    def test_regular_file_requirement_in_both_modes(self):
        for mode in MODES:
            with self.subTest(mode=mode):
                self.assert_refused(self.run_gate(mode, handoff=self.repo))
        self.verdict = self.repo
        self.assert_refused(self.run_gate('--verify-verdict'))

    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'POSIX FIFO')
    def test_handoff_and_verdict_fifo_refused_without_blocking(self):
        fifo = self.root / 'pipe'
        os.mkfifo(fifo)
        for mode in MODES:
            with self.subTest(mode=mode):
                self.assert_refused(self.run_gate(mode, handoff=fifo), 'must be a regular file')
        self.verdict = fifo
        self.assert_refused(self.run_gate('--verify-verdict'), 'must be a regular file')

    def test_verdict_bounds_and_utf8(self):
        for raw, error in [(b' ' * (1024 * 1024 + 1), 'exceeds 1 MiB'), (b'\xff', 'must be UTF-8')]:
            with self.subTest(error=error):
                self.verdict.write_bytes(raw)
                self.assert_refused(self.run_gate('--verify-verdict'), error)

    def test_inside_symlinks_refused_as_recorded_and_expected(self):
        self.symlink(self.repo / 'file-link', self.repo / self.a[0])
        self.symlink(self.repo / 'dir-link', self.repo / 'docs', directory=True)
        for mode in MODES:
            for alias in ('file-link', 'dir-link/a.md', 'dir-link/../docs/a.md'):
                with self.subTest(mode=mode, alias=alias):
                    self.write_inputs([(alias, self.a[1])])
                    self.assert_refused(self.run_gate(mode), 'symlink components')
                    self.write_inputs([self.a])
                    self.assert_refused(self.run_gate(mode, expected=[alias]), 'symlink components')

    def test_duplicate_normalized_paths_refused_in_both_modes(self):
        for mode in MODES:
            for alias in ('./docs/a.md', 'docs//a.md', 'docs/../docs/a.md'):
                with self.subTest(mode=mode, alias=alias):
                    self.write_inputs([self.a, (alias, self.a[1])])
                    self.assert_refused(self.run_gate(mode), 'duplicate normalized path')
                    self.write_inputs([self.a])
                    self.assert_refused(self.run_gate(mode, expected=[self.a[0], alias]), 'duplicate normalized path')

    def test_case_aliases_in_both_modes(self):
        alias = 'docs/A.md', self.a[1]
        if not (self.repo / alias[0]).exists():
            self.skipTest('temporary filesystem is case-sensitive')
        for mode in MODES:
            with self.subTest(mode=mode, inventory='recorded duplicate'):
                self.write_inputs([self.a, alias])
                self.assert_refused(self.run_gate(mode), 'duplicate normalized path')
            with self.subTest(mode=mode, inventory='expected duplicate'):
                self.write_inputs([self.a])
                result = self.run_gate(mode, expected=[self.a[0], alias[0]])
                self.assert_refused(result, 'duplicate normalized path')
            with self.subTest(mode=mode, inventory='matching alias'):
                result = self.run_gate(mode, expected=[alias[0]])
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_exact_frozen_inventory_in_both_modes(self):
        (self.root / 'outside.md').write_bytes(b'alpha\r\n')
        cases = [([], ['docs/a.md'], 'missing'), ([self.a], ['docs/a.md', 'docs/b.md'], 'missing'),
                 ([self.a, self.b], ['docs/a.md'], 'unexpected'),
                 ([self.a], ['../outside.md'], 'path escapes --repo'),
                 ([self.a], ['docs/missing.md'], 'linked spec'), ([self.a], ['docs'], 'regular file')]
        for mode in MODES:
            for records, expected, error in cases:
                with self.subTest(mode=mode, records=records, expected=expected):
                    self.write_inputs(records)
                    self.assert_refused(self.run_gate(mode, expected=expected), error)
            self.write_inputs([self.b, self.a])
            result = self.run_gate(mode, expected=['./docs/a.md', 'docs//b.md'])
            self.assertEqual(result.returncode, 0, result.stderr)
            expected = ([PASSED, self.link_line(*self.b), self.link_line(*self.a)] if mode == '--verify-verdict'
                        else [f'OK (Spec SHA-256: {DIGEST})'])
            self.assertEqual(result.stdout.decode('utf-8').splitlines(), expected)
