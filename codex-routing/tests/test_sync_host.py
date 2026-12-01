"""Exercise the host sync CLI against a disposable checkout and home."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / 'sync_host.py'
TOP_LEVEL = (
    'agy-codex', 'governance.py', 'governance_windows.py', 'routes.json',
    'plugin.json', 'spec-review-schema.json', 'source-audit.md', 'sync_host.py',
)


class SyncHostTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = self.root / 'workflow'
        self.source = self.repo / 'codex-routing'
        self.home = self.root / 'home'
        self.home.mkdir()
        self.host = self.home / '.codex'
        self.agents = self.host / 'AGENTS.md'
        self.skills = self.host / 'skills'
        self.plugin = self.home / '.gemini/config/plugins/agy-codex-routing'
        self.backups = self.host / 'backups'
        self.manifest = self.repo / 'MANIFEST.json'
        self.template = self.repo / 'shared/AGENTS.md'
        self.template.parent.mkdir(parents=True)
        self.template.write_bytes(b'Path: <workflow-checkout>\r\n')
        self.payload = [*TOP_LEVEL, 'skills/one/SKILL.md', 'skills/two/SKILL.md',
                        'skills/one/LICENSE', 'skills/two/LICENSE', 'skills/one/scripts/tool.py']
        for name in self.payload:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(name.encode() + b'\r\n')
        self.hashes = {
            path.relative_to(self.repo).as_posix():
                hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
            for path in self.repo.rglob('*') if path.is_file()
        }
        self.manifest.write_text(json.dumps(self.hashes), encoding='utf-8')

    def check(self, command, expected, *options):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), command, '--repo', str(self.repo), *map(str, options)],
            env={**os.environ, 'HOME': str(self.home), 'USERPROFILE': str(self.home),
                 'CODEX_HOME': str(self.home / 'custom-codex'),
                 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1'},
            cwd=self.root, capture_output=True, text=True, encoding='utf-8', timeout=10,
        )
        self.assertEqual(result.returncode, expected,
                         f'{command} {options}: {result.stdout}\n{result.stderr}')
        return result

    def all_modes(self, expected, *options):
        for mode in ('verify', 'dry-run', 'apply'):
            with self.subTest(mode=mode):
                self.check(mode, expected, *options)

    def make_link(self, path, target, *, directory=False):
        try:
            path.symlink_to(target, target_is_directory=directory)
        except OSError as error:
            if os.name == 'nt' and getattr(error, 'winerror', None) == 1314:
                self.skipTest('Windows symlink privilege unavailable')
            raise

    def test_dry_run_zero_writes_and_absent_plugin_policy(self):
        self.check('verify', 1)
        self.check('dry-run', 0, '--create-plugin-dest')
        self.assertEqual(list(self.home.iterdir()), [])
        self.check('apply', 0)
        self.check('verify', 0)
        self.check('verify', 1, '--create-plugin-dest')
        self.check('dry-run', 0, '--create-plugin-dest')
        self.assertFalse(self.plugin.exists())
        self.check('apply', 0, '--create-plugin-dest')
        self.check('verify', 0, '--create-plugin-dest')
        self.assertFalse(self.backups.exists())

    def test_payload_render_links_and_additive_sync(self):
        self.skills.mkdir(parents=True)
        extra_skill = self.skills / 'user-skill'
        extra_skill.mkdir()
        self.plugin.mkdir(parents=True)
        extra = self.plugin / 'tests/local.py'
        extra.parent.mkdir()
        extra.write_bytes(b'local')
        for excluded in ('__pycache__/a', 'cache.pyc', '.DS_Store'):
            file = self.source / 'skills/one' / excluded
            file.parent.mkdir(exist_ok=True)
            file.write_bytes(b'ignored')
        self.check('apply', 0)
        self.assertEqual(self.agents.read_bytes(), f'Path: {self.repo}\n'.encode())
        for skill in ('one', 'two'):
            self.assertTrue((self.skills / skill).samefile(self.source / 'skills' / skill))
        self.assertEqual({p.relative_to(self.plugin).as_posix() for p in self.plugin.rglob('*')
                          if p.is_file()}, set(self.payload) | {'tests/local.py'})
        for name in self.payload:
            self.assertEqual((self.plugin / name).read_bytes().replace(b'\r\n', b'\n'),
                             name.encode() + b'\n')
        self.assertEqual(extra.read_bytes(), b'local')
        self.assertTrue(extra_skill.is_dir())
        self.agents.write_bytes(self.agents.read_bytes().replace(b'\n', b'\r\n'))
        (self.plugin / 'routes.json').write_bytes(b'routes.json\r\n')
        self.check('verify', 0)
        self.check('apply', 0)
        self.assertFalse(self.backups.exists())

    def test_structured_backup_and_idempotence(self):
        self.check('apply', 0, '--create-plugin-dest')
        backup = self.root / 'explicit-backups'
        changed = {self.agents: 'agents/AGENTS.md'}
        for name in ('skills/one/SKILL.md', 'skills/two/SKILL.md',
                     'skills/one/LICENSE', 'skills/two/LICENSE'):
            changed[self.plugin / name] = 'plugin/' + name
        for path, relative in changed.items():
            path.write_bytes(b'\xff' + relative.encode())
        self.check('verify', 1)
        self.check('dry-run', 0, '--backup-dir', backup)
        self.assertFalse(backup.exists())
        self.check('apply', 0, '--backup-dir', backup)
        generation, = backup.iterdir()
        self.assertRegex(generation.name, r'^sync-\d{8}-\d{6}$')
        for relative in changed.values():
            self.assertEqual((generation / relative).read_bytes(), b'\xff' + relative.encode())
        self.check('verify', 0)
        self.check('apply', 0, '--backup-dir', backup)
        self.assertEqual(list(backup.iterdir()), [generation])
        self.assertFalse(self.backups.exists())

    @unittest.skipIf(os.name == 'nt', 'POSIX executable permission')
    def test_chmod_only_repair_creates_no_backup(self):
        self.check('apply', 0, '--create-plugin-dest')
        for name in ('agy-codex', 'sync_host.py'):
            (self.plugin / name).chmod(0o644)
        self.check('verify', 1)
        self.check('apply', 0)
        self.check('verify', 0)
        for name in ('agy-codex', 'sync_host.py'):
            self.assertEqual((self.plugin / name).stat().st_mode & 0o777, 0o755)
        self.assertFalse(self.backups.exists())

    def test_instruction_symlink_chain_and_corrupt_bytes(self):
        self.host.mkdir()
        backing = self.home / 'backing.md'
        backing.write_bytes(b'\xff')
        intermediate = self.home / 'intermediate'
        self.make_link(intermediate, backing)
        self.make_link(self.agents, intermediate)
        self.check('verify', 1)
        self.check('apply', 0)
        self.assertEqual(self.agents.readlink(), intermediate)
        self.assertEqual(intermediate.readlink(), backing)
        self.assertEqual(backing.read_bytes(), f'Path: {self.repo}\n'.encode())
        saved, = (self.home / 'backups').glob('*/agents/AGENTS.md')
        self.assertEqual(saved.read_bytes(), b'\xff')
        self.check('verify', 0)

    def test_dangling_and_wrong_skill_links_are_repaired(self):
        self.skills.mkdir(parents=True)
        other = self.home / 'other'
        other.mkdir()
        marker = other / 'keep'
        marker.touch()
        self.make_link(self.skills / 'one', self.home / 'missing', directory=True)
        self.make_link(self.skills / 'two', other, directory=True)
        self.check('verify', 1)
        self.check('dry-run', 0)
        self.check('apply', 0)
        self.check('verify', 0)
        self.assertTrue(marker.is_file())
        self.assertFalse(self.backups.exists())

    def test_nonlink_skill_collision_fails_before_mutations(self):
        self.skills.mkdir(parents=True)
        self.agents.write_bytes(b'original')
        for directory in (False, True):
            with self.subTest(directory=directory):
                collision = self.skills / 'two'
                if directory:
                    collision.mkdir()
                else:
                    collision.touch()
                self.check('verify', 1)
                for mode in ('dry-run', 'apply'):
                    self.check(mode, 2, '--create-plugin-dest')
                self.assertEqual(self.agents.read_bytes(), b'original')
                self.assertFalse((self.skills / 'one').exists())
                self.assertFalse(self.plugin.exists())
                self.assertFalse(self.backups.exists())
                if directory:
                    collision.rmdir()
                else:
                    collision.unlink()

    def test_plugin_file_directory_and_parent_collisions(self):
        self.host.mkdir()
        self.agents.write_bytes(b'original')
        self.plugin.parent.mkdir(parents=True)
        self.plugin.touch()
        self.all_modes(2)
        self.plugin.unlink()
        self.plugin.mkdir()
        nested = self.plugin / 'skills'
        nested.touch()
        self.all_modes(2)
        nested.unlink()
        (self.plugin / 'routes.json').mkdir()
        self.all_modes(2)
        self.assertEqual(self.agents.read_bytes(), b'original')
        self.assertFalse(self.skills.exists())
        self.assertFalse(self.backups.exists())

    def test_plugin_links_refused_at_root_leaf_and_parent(self):
        other = self.home / 'other'
        other.mkdir()
        marker = other / 'marker'
        marker.write_bytes(b'keep')
        self.plugin.parent.mkdir(parents=True)
        self.make_link(self.plugin, other, directory=True)
        self.all_modes(2)
        self.plugin.unlink()
        self.plugin.mkdir()
        self.make_link(self.plugin / 'routes.json', marker)
        self.all_modes(2)
        (self.plugin / 'routes.json').unlink()
        self.make_link(self.plugin / 'skills', other, directory=True)
        self.all_modes(2)
        self.assertEqual(list(other.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b'keep')
        self.assertFalse(self.host.exists())

    def test_self_overlap_and_non_directory_destinations(self):
        outside = self.home / 'file'
        outside.touch()
        for option, dest in (
                ('--agents-dest', self.template), ('--agents-dest', self.home),
                ('--plugin-dest', self.repo), ('--plugin-dest', self.repo / 'nested'),
                ('--codex-skills-dir', self.source / 'skills'),
                ('--codex-skills-dir', self.source / 'skills/one/new'),
                ('--codex-skills-dir', outside), ('--backup-dir', outside)):
            with self.subTest(option=option, dest=dest):
                self.all_modes(2, option, dest)
        self.assertFalse(self.host.exists())

    def test_skills_destination_ancestor_or_inside_checkout(self):
        workspace = self.root / 'workspace'
        workspace.mkdir()
        self.repo = self.repo.rename(workspace / self.repo.name)
        for dest in (self.repo / 'codex-routing', self.repo / 'unrelated', workspace):
            with self.subTest(dest=dest):
                self.all_modes(2, '--codex-skills-dir', dest)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_wrapper_lock_and_cache_destinations_are_protected(self):
        locks = self.home / '.cache/agy-codex-checkouts'
        lock = self.home / 'checkout.lock'
        cache = self.home / 'custom-codex/models_cache.json'
        cache.parent.mkdir()
        for path in (lock, cache):
            path.write_bytes(b'keep')
        for option, dest in (
                ('--agents-dest', lock), ('--agents-dest', cache),
                ('--codex-skills-dir', locks), ('--plugin-dest', locks / 'plugin'),
                ('--backup-dir', locks / 'backups')):
            with self.subTest(option=option, dest=dest):
                self.all_modes(2, option, dest, '--create-plugin-dest')
        self.assertEqual(lock.read_bytes(), b'keep')
        self.assertEqual(cache.read_bytes(), b'keep')
        self.assertFalse(locks.exists())
        self.assertFalse(self.host.exists())

    def test_symlink_aliases_to_wrapper_state_are_protected(self):
        state = self.home / 'wrapper-state'
        state.mkdir()
        lock = state / 'checkout.lock'
        lock.write_bytes(b'keep')
        self.make_link(self.home / 'instruction-link', lock)
        self.all_modes(2, '--agents-dest', self.home / 'instruction-link')
        locks = self.home / '.cache/agy-codex-checkouts'
        locks.parent.mkdir()
        self.make_link(locks, state, directory=True)
        self.make_link(self.home / 'state-link', state, directory=True)
        self.all_modes(2, '--plugin-dest', self.home / 'state-link/plugin', '--create-plugin-dest')
        cache = self.home / 'catalog'
        cache.write_bytes(b'keep')
        codex_home = self.home / 'custom-codex'
        codex_home.mkdir()
        self.make_link(codex_home / 'models_cache.json', cache)
        self.all_modes(2, '--agents-dest', cache)
        self.assertEqual(list(state.iterdir()), [lock])
        self.assertEqual(lock.read_bytes(), b'keep')
        self.assertEqual(cache.read_bytes(), b'keep')
        self.assertFalse(self.host.exists())

    def test_case_aliases_fail_closed_on_case_insensitive_volumes(self):
        alias = self.repo.with_name(self.repo.name.swapcase())
        if not alias.exists() or not alias.samefile(self.repo):
            self.skipTest('Requires a case-insensitive temporary volume')
        self.all_modes(2, '--plugin-dest', alias / 'new')
        self.all_modes(2, '--agents-dest', alias / 'shared/AGENTS.md')
        self.all_modes(2, '--codex-skills-dir', alias / 'codex-routing/skills/new')
        self.assertFalse(self.host.exists())

    def test_loop_and_dangling_directory_destinations(self):
        loop = self.home / 'loop'
        self.make_link(loop, loop, directory=True)
        for option in ('--agents-dest', '--codex-skills-dir', '--plugin-dest', '--backup-dir'):
            with self.subTest(option=option):
                self.all_modes(2, option, loop)
        dangling = self.home / 'dangling'
        self.make_link(dangling, self.home / 'missing', directory=True)
        for option in ('--codex-skills-dir', '--backup-dir'):
            with self.subTest(option=option):
                self.all_modes(2, option, dangling)
        self.assertFalse(self.host.exists())

    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'POSIX FIFO')
    def test_nonregular_targets_refused_without_opening_fifo(self):
        fifo = self.home / 'fifo'
        os.mkfifo(fifo)
        self.all_modes(2, '--agents-dest', fifo)
        self.all_modes(2, '--plugin-dest', fifo)
        self.plugin.mkdir(parents=True)
        os.mkfifo(self.plugin / 'routes.json')
        self.all_modes(2)
        self.assertFalse(self.host.exists())

    def test_manifest_drift_missing_file_and_corrupted_hash(self):
        for case in ('mismatch', 'missing'):
            with self.subTest(case=case):
                target = self.source / 'source-audit.md'
                if case == 'mismatch':
                    target.write_bytes(b'changed')
                else:
                    target.unlink()
                self.check('verify', 1, '--create-plugin-dest')
                self.check('dry-run', 2)
                self.check('apply', 2)
                self.assertEqual(list(self.home.iterdir()), [])

    def test_manifest_drift_does_not_hide_managed_plugin_symlink(self):
        name = 'skills/one/SKILL.md'
        source = self.source / name
        dest = self.plugin / name
        dest.parent.mkdir(parents=True)
        backing = self.home / 'backing'
        backing.write_bytes(b'keep')
        self.make_link(dest, backing)
        source.write_bytes(b'changed')
        for case in ('mismatch', 'missing'):
            if case == 'missing':
                source.unlink()
            for mode in ('verify', 'dry-run', 'apply'):
                with self.subTest(case=case, mode=mode):
                    result = self.check(mode, 2)
                    self.assertIn('plugin target is a link', result.stderr)
        self.assertEqual(backing.read_bytes(), b'keep')
        self.assertFalse(self.host.exists())

    def test_manifest_shape_encoding_hash_and_containment(self):
        self.manifest.unlink()
        self.all_modes(2)
        for content in (b'\xff', b'{', b'[]', b'{"foo": 7}', b'{"foo": "invalid"}'):
            with self.subTest(content=content):
                self.manifest.write_bytes(content)
                self.all_modes(2)
        for escaped in ('../outside', 'C:drive-relative', str(self.template)):
            with self.subTest(escaped=escaped):
                self.manifest.write_text(json.dumps({escaped: '0' * 64}), encoding='utf-8')
                self.all_modes(2)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_manifest_link_escape(self):
        outside = self.root / 'outside'
        outside.write_bytes(b'outside')
        self.make_link(self.repo / 'escape', outside)
        self.manifest.write_text(json.dumps({
            **self.hashes, 'escape': hashlib.sha256(outside.read_bytes()).hexdigest(),
        }), encoding='utf-8')
        self.all_modes(2)
        self.assertEqual(list(self.home.iterdir()), [])


class WindowsJunctionSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(SCRIPT.parent))
        try:
            import sync_host
        finally:
            sys.path.pop(0)
        cls.sync = sync_host

    def test_cmd_delimiters_rejected(self):
        for character in '&|<>^%"\r\n();,=\x00':
            with self.subTest(character=repr(character)), self.assertRaises(ValueError):
                self.sync.validate_junction_path(Path('skill' + character + 'target'))
        self.sync.validate_junction_path(Path('skill with spaces'))

    def test_cmd_path_validated_before_junction_creation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            cmd = root / 'System32/cmd.exe'
            cmd.parent.mkdir()
            with mock.patch.dict(os.environ, {'SystemRoot': str(root)}, clear=True):
                with self.assertRaises((OSError, ValueError)):
                    self.sync.windows_cmd()
                cmd.mkdir()
                with self.assertRaises((OSError, ValueError)):
                    self.sync.windows_cmd()
                cmd.rmdir()
                cmd.touch()
                self.assertEqual(Path(self.sync.windows_cmd()), cmd)
            with mock.patch.dict(os.environ, {'COMSPEC': str(cmd)}, clear=True):
                self.assertEqual(Path(self.sync.windows_cmd()), cmd)
            for environ in ({}, {'SystemRoot': '.'}, {'COMSPEC': 'cmd.exe'}):
                with self.subTest(environ=environ), mock.patch.dict(os.environ, environ, clear=True):
                    with self.assertRaises((OSError, ValueError)):
                        self.sync.windows_cmd()

    def test_python_311_windows_reparse_tags(self):
        path = Path('entry')
        with (mock.patch.object(os.path, 'islink', return_value=False),
              mock.patch.object(os.path, 'isjunction', return_value=False, create=True),
              mock.patch.object(os, 'name', 'nt'),
              mock.patch.object(os, 'lstat') as lstat):
            for tag, expected in ((0xA000000C, True), (0xA0000003, True),
                                  (0x9000001A, False), (0, False)):
                with self.subTest(tag=hex(tag)):
                    lstat.return_value.st_reparse_tag = tag
                    self.assertEqual(self.sync.is_link(path), expected)
