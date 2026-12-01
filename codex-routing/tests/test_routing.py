"""Isolated wrapper contract tests; no model requests or production locks."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.package = self.base / 'routing'
        self.package.mkdir()
        for name in ['agy-codex', 'routes.json', 'spec-review-schema.json']:
            shutil.copy2(ROOT / name, self.package / name)
        for name in ['governance.py', 'governance_windows.py']:
            shutil.copy2(ROOT / name, self.package / name)
        # Keep real checkout resolution, replacing only process execution.
        with (self.package / 'governance.py').open('a') as stream:
            stream.write('\nimport json\ndef run(command,directory,reviewing=False):\n'
                         ' print(json.dumps({"argv":command,"reviewing":reviewing}))\n'
                         ' return int(os.environ.get("ROUTING_TEST_EXIT","0"))\n')
        self.bin = self.base / 'bin'
        self.bin.mkdir()
        executable = self.bin / ('codex.exe' if os.name == 'nt' else 'codex')
        if os.name == 'nt':
            shutil.copy2(sys.executable, executable)
        else:
            executable.write_text('#!/bin/sh\nexit 99\n')
        executable.chmod(0o755)
        self.home = self.base / 'catalog'
        self.home.mkdir()
        self.cache = {'fetched_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      'models': [{'slug': 'gpt-6.2-sol', 'visibility': 'list',
                                  'supported_reasoning_levels': [{'effort': effort} for effort in
                                                                 ('low', 'medium', 'high', 'xhigh', 'max')]}]}
        self.write_cache()
        self.spec = '## Goal\nBuild the thing.\n\n## Acceptance Criteria\n- It works.\n'
        self.digest = hashlib.sha256(self.spec.encode()).hexdigest()
        self.handoff = self.base / '.agent-handoff.md'
        self.write_handoff()
        self.env = dict(os.environ, CODEX_HOME=str(self.home), LOCALAPPDATA=str(self.base / "localappdata"), PATH=str(self.bin)+os.pathsep+os.environ['PATH'], PYTHONUTF8='1')

    def write_handoff(self, verification=None, spec=None):
        if verification is None:
            verification = '- Spec review: Passed (Spec SHA-256: ' + self.digest + ')'
        self.handoff.write_text((self.spec if spec is None else spec) + '\n## Verification Results\n'
                                + verification + '\n', encoding='utf-8')

    def tearDown(self):
        self.temp.cleanup()

    def write_cache(self):
        (self.home / 'models_cache.json').write_text(json.dumps(self.cache))

    def run_wrapper(self, *flags, prompt='neutral task', stdin=None, dry=True, env=None):
        command = [sys.executable, str(self.package / 'agy-codex'), '--cd', str(self.base), '--allow-non-git']
        if dry:
            command.append('--dry-run')
        command += list(flags) + ['--', prompt]
        return subprocess.run(command, input=stdin, capture_output=True, text=True, encoding='utf-8', env=env or self.env, cwd=self.base, timeout=10)

    def result(self, *flags, **kwargs):
        r = self.run_wrapper(*flags, **kwargs)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def refused(self, *flags, **kwargs):
        r = self.run_wrapper(*flags, **kwargs)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertEqual(r.stdout, '')
        return r.stderr

    def test_complete_start_and_escalation_matrix(self):
        small = [('gpt-6.2-sol', 'low'), ('gpt-6.2-sol', 'medium'), ('gpt-6.2-sol', 'high')]
        standard = [('gpt-6.2-sol', 'medium'), ('gpt-6.2-sol', 'high'), ('gpt-6.2-sol', 'xhigh')]
        complex_route = [('gpt-6.2-sol', 'high'), ('gpt-6.2-sol', 'xhigh'), ('gpt-6.2-sol', 'max')]
        review = [('gpt-6.2-sol', 'low'), ('gpt-6.2-sol', 'medium'), ('gpt-6.2-sol', 'high')]
        deep = [('gpt-6.2-sol', 'medium'), ('gpt-6.2-sol', 'high'), ('gpt-6.2-sol', 'xhigh')]
        cases = [
            ('small', [], 'implementation', 'small', small),
            ('standard', [], 'implementation', 'standard', standard),
            ('complex', [], 'implementation', 'complex', complex_route),
            ('complex', ['--risk', 'high', '--agy-approved'], 'implementation', 'complex', complex_route),
            ('standard', ['--review'], 'review', 'standard', review),
            ('complex', ['--review'], 'review', 'standard', review),
            ('complex', ['--deep-review'], 'review', 'high_risk', deep),
            ('complex', ['--risk', 'high', '--deep-review'], 'review', 'high_risk', deep),
        ]
        for route, flags, operation, profile, levels in cases:
            for level, (model, effort) in enumerate(levels):
                with self.subTest(route=route,flags=flags,level=level):
                    args=['--route',route,*flags,'--escalation-level',str(level)]
                    if level:args+=['--escalation-reason','Unresolved contract; see handoff']
                    d=self.result(*args)
                    self.assertEqual((d['operation'],d['profile'],d['model'],d['reasoning_effort'],d['escalation_level']),
                                     (operation,profile,model,effort,level))
                    self.assertEqual(d['argv'][d['argv'].index('--model')+1],model)

    def test_reason_validation_and_profile_level_bounds(self):
        for reason in [None,'','   ']:
            flags=['--route','standard','--escalation-level','1']
            if reason is not None:flags+=['--escalation-reason',reason]
            self.refused(*flags)
        for reason in ['','evidence']:
            self.refused('--route','standard','--escalation-reason',reason)
        for level in ['-1','3']:
            self.refused('--route','standard','--escalation-level',level,'--escalation-reason','evidence')

    def test_high_risk_and_native_scheduling(self):
        self.refused('--route','complex','--risk','high')
        self.refused('--route','standard','--risk','high','--agy-approved')
        self.refused('--route','complex','--risk','high','--review')
        self.refused('--route','standard','--deep-review')
        self.refused('--route','standard','--review','--workers','2')
        self.refused('--route','small','--workers','2')
        self.assertIn('obsolete',self.refused('--route','standard','--workers','1'))
        d=self.result('--route','standard')
        self.assertIn('agents.enabled=true',d['argv'])
        self.assertFalse(any('multi_agent_v2=' in a for a in d['argv']))
        self.assertFalse(any('max_depth' in a for a in d['argv']))
        self.assertFalse(any('max_concurrent_threads' in a for a in d['argv']))
        self.assertNotIn('workers',d)
        self.assertEqual(d['native_concurrency'],'native default')
        self.assertEqual(d['native_depth'],'native default')
        self.assertNotIn('max_depth',d)
        self.assertEqual(Path(d['checkout']), self.base.resolve())

    def test_review_is_ephemeral_readonly_childfree_and_deep_has_lens(self):
        for flags in [['--review'],['--deep-review','--risk','high']]:
            d=self.result('--route','complex',*flags)
            self.assertIn('--ephemeral',d['argv'])
            self.assertEqual(d['argv'][d['argv'].index('--sandbox')+1],'read-only')
            self.assertIn('agents.enabled=false',d['argv'])
            self.assertIn('features.multi_agent_v2=false',d['argv'])
            self.assertNotIn('resume',d['argv']);self.assertNotIn('fork',d['argv'])
            if '--deep-review' in flags:self.assertIn('thermo-nuclear-code-quality-review',d['argv'][-1])

    def test_spec_review_routes_escalation_isolation_and_protocol(self):
        standard = [('gpt-6.2-sol', 'low'), ('gpt-6.2-sol', 'medium'), ('gpt-6.2-sol', 'high')]
        deep = [('gpt-6.2-sol', 'medium'), ('gpt-6.2-sol', 'high'), ('gpt-6.2-sol', 'xhigh')]
        cases = [
            ('small', [], 'standard', standard),
            ('standard', [], 'standard', standard),
            ('complex', [], 'standard', standard),
            ('complex', ['--deep-review'], 'high_risk', deep),
            ('complex', ['--risk', 'high', '--deep-review'], 'high_risk', deep),
        ]
        for route, flags, profile, levels in cases:
            for level, (model, effort) in enumerate(levels):
                with self.subTest(route=route, flags=flags, level=level):
                    args = ['--route', route, '--spec-review', *flags, '--escalation-level', str(level)]
                    if level:
                        args += ['--escalation-reason', 'Unresolved spec boundary; recorded in handoff']
                    data = self.result(*args)
                    self.assertEqual((data['operation'], data['profile'], data['model'], data['reasoning_effort']),
                                     ('spec_review', profile, model, effort))
                    self.assertTrue(data['spec_review'])
                    self.assertTrue(data['independent_review'])
                    self.assertFalse(data['native_subagents'])
                    argv = data['argv']
                    for flag in ['--ephemeral', 'agents.enabled=false', 'features.multi_agent_v2=false']:
                        self.assertIn(flag, argv)
                    self.assertEqual(argv[argv.index('--sandbox') + 1], 'read-only')
                    self.assertNotIn('resume', argv)
                    self.assertNotIn('fork', argv)
                    prompt = argv[-1]
                    for part in ['1. Comprehension Paraphrase', '2. Architectural & Boundary Fit / Zoom-Out',
                                 '3. Adversarial Critic', '4. Implementation Readiness Verdict',
                                 'READY or NOT_READY', 'SHA-256', 'exact bytes', 'ARCHITECTURE.md', 'PRD.md',
                                 'file ownership', 'trust boundaries', 'Do not edit files', 'Do not spawn children']:
                        self.assertIn(part, prompt)
                    self.assertNotIn('Inspect the exact scoped diff', prompt)
                    self.assertEqual('thermo-nuclear-code-quality-review' in prompt, '--deep-review' in flags)
        self.assertFalse(self.result('--route', 'standard')['spec_review'])
        self.assertNotIn('EGM Goldfish Spec Protocol', self.result('--route', 'standard', '--review')['argv'][-1])

    def test_spec_review_rejects_conflicting_modes_and_invalid_risk_or_levels(self):
        for mode in ['--review', '--read-only']:
            self.assertIn('not allowed with argument', self.refused('--route', 'standard', '--spec-review', mode))
        self.assertIn('requires --deep-review', self.refused('--route', 'complex', '--risk', 'high', '--spec-review'))
        self.refused('--route', 'standard', '--spec-review', '--deep-review')
        self.refused('--route', 'standard', '--risk', 'high', '--spec-review', '--deep-review')
        self.assertIn('invalid choice', self.refused(
            '--route', 'complex', '--spec-review', '--deep-review', '--escalation-level', '3',
            '--escalation-reason', 'Unresolved boundary'))

    def test_spec_review_schema(self):
        schema = json.loads((self.package / 'spec-review-schema.json').read_text(encoding='utf-8'))

        def object_fields(definition, expected):
            self.assertEqual(definition['type'], 'object')
            self.assertIs(definition['additionalProperties'], False)
            self.assertCountEqual(definition['required'], expected)
            self.assertEqual(set(definition['properties']), set(expected))
            return definition['properties']

        fields = object_fields(schema, ['verdict', 'canonical_spec_sha256', 'comprehension_paraphrase',
                                        'architectural_fit', 'adversarial_critic', 'coverage_limits',
                                        'blockers', 'linked_specs'])
        for field in fields.keys() - {'blockers', 'linked_specs'}:
            self.assertEqual(fields[field]['type'], 'string')
        self.assertCountEqual(fields['verdict']['enum'], ['READY', 'NOT_READY'])
        pattern = '^[0-9a-f]{64}$'
        self.assertEqual(fields['canonical_spec_sha256']['pattern'], pattern)
        for name, expected in [('blockers', ['title', 'location', 'failure_scenario', 'minimal_remedy']),
                               ('linked_specs', ['path', 'sha256'])]:
            self.assertEqual(fields[name]['type'], 'array')
            items = object_fields(fields[name]['items'], expected)
            for item in items.values():
                self.assertEqual(item['type'], 'string')
        self.assertEqual(fields['linked_specs']['items']['properties']['sha256']['pattern'], pattern)

    def test_structured_verdict_dispatch_and_prompt(self):
        flags = ['--route', 'complex', '--spec-review']
        plain = self.result(*flags)
        self.assertIs(plain['structured_verdict'], False)
        self.assertIsNone(plain['output_schema'])
        self.assertIsNone(plain['output_last_message'])
        self.assertNotIn('--output-schema', plain['argv'])
        self.assertIn('Spec review: Passed', plain['argv'][-1])
        data = self.result(*flags, '--structured-verdict')
        self.assertIs(data['structured_verdict'], True)
        schema = str((self.package / 'spec-review-schema.json').resolve())
        self.assertEqual(data['output_schema'], schema)
        argv = data['argv']
        self.assertEqual(argv[argv.index('--output-schema') + 1], schema)
        prompt = argv[-1]
        for text in ('json', 'only', 'canonical_spec_sha256', 'linked_specs', self.digest):
            self.assertIn(text, prompt.lower())
        self.assertNotIn('Spec review: Passed', prompt)
        self.assertEqual(self.result(*flags, '--structured-verdict', dry=False)['argv'], argv)

    def test_structured_verdict_requires_spec_review_and_readable_json_object(self):
        for flags in ([], ['--read-only'], ['--review'], ['--deep-review']):
            with self.subTest(flags=flags):
                self.refused('--route', 'complex', *flags, '--structured-verdict')
        schema = self.package / 'spec-review-schema.json'
        args = ['--route', 'complex', '--spec-review', '--structured-verdict']
        for content in (b'{', b'[]', b'{"bad": "\xff"}'):
            with self.subTest(content=content):
                schema.write_bytes(content)
                self.refused(*args)
        schema.unlink()
        self.refused(*args)
        schema.mkdir()
        self.refused(*args)

    def test_structured_verdict_refuses_unreadable_schema(self):
        schema = self.package / 'spec-review-schema.json'
        mode = schema.stat().st_mode
        try:
            schema.chmod(0)
            if os.access(schema, os.R_OK):
                self.skipTest('requires enforceable read permissions')
            self.refused('--route', 'complex', '--spec-review', '--structured-verdict')
        finally:
            schema.chmod(mode)

    def test_output_last_message_resolves_from_caller_and_dry_run_preserves_files(self):
        checkout = self.base / 'checkout'
        checkout.mkdir()
        output = self.base / 'review output.json'
        for option in ('-o', '--output-last-message'):
            flags = ['--route', 'standard', '--read-only', '--cd', str(checkout), option, output.name]
            data = self.result(*flags)
            self.assertEqual(data['output_last_message'], str(output.resolve()))
            argv = data['argv']
            self.assertEqual(argv[argv.index('-o') + 1], str(output.resolve()))
            self.assertEqual(self.result(*flags, dry=False)['argv'], argv)
            self.assertFalse(output.exists())
            output.write_bytes(b'keep')
            self.result(*flags)
            self.assertEqual(output.read_bytes(), b'keep')
            output.unlink()
        self.result('--route', 'standard', '-o', str(checkout / 'build.txt'))
        for invalid in ('', '   ', str(checkout)):
            self.refused('--route', 'standard', '-o', invalid)

    def test_read_only_output_refuses_checkout_and_descendants(self):
        for operation in ('--read-only', '--review', '--deep-review', '--spec-review'):
            for target in (self.base, self.base / 'missing' / 'out.txt'):
                with self.subTest(operation=operation, target=target):
                    self.refused('--route', 'complex', operation, '-o', str(target))

    def test_output_via_symlink_respects_resolved_directory(self):
        checkout = self.base / 'checkout'
        checkout.mkdir()
        alias = self.base / 'alias'
        try:
            alias.symlink_to(checkout, target_is_directory=True)
        except OSError as error:
            if os.name == 'nt':
                self.skipTest(str(error))
            raise
        self.refused('--route', 'standard', '--cd', str(checkout), '-o', str(alias))
        self.refused('--route', 'standard', '--review', '--cd', str(checkout), '-o', str(alias / 'out.txt'))

    def test_read_only_output_refuses_case_alias_of_checkout(self):
        checkout = self.base / 'Checkout'
        checkout.mkdir()
        alias = self.base / 'CHECKOUT'
        if not alias.exists() or not alias.samefile(checkout):
            self.skipTest('requires case-insensitive filesystem')
        self.refused('--route', 'standard', '--review', '--cd', str(checkout), '-o', str(alias / 'new.txt'))

    def test_spec_review_live_dispatch_sets_reviewing(self):
        result = self.run_wrapper('--route', 'complex', '--spec-review', dry=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)['reviewing'])
        self.assertIn('Routing spec_review/standard level 0', result.stderr)

    def test_spec_gate_refuses_missing_or_invalid_verdicts_dry_and_live(self):
        for dry in (True, False):
            for verdict, condition in [('', 'no Spec review:'),
                    ('- Spec review: NOT_READY', 'not Passed'),
                    ('- Spec review: Passed (Spec SHA-256: <hash>)', 'malformed'),
                    ('- Spec review: Passed (Spec SHA-256: ' + '0' * 64 + ')', 'hash mismatch'),
                    ('- Spec review: Passed (Spec SHA-256: ' + self.digest.upper() + ')', 'malformed')]:
                with self.subTest(dry=dry, verdict=verdict):
                    self.write_handoff(verdict)
                    error = self.refused('--route', 'complex', dry=dry)
                    self.assertIn(condition, error)
                    self.assertIn('--spec-review', error)
                    if 'hash mismatch' in error:
                        self.assertIn(self.digest, error)
                        self.assertIn('0' * 64, error)
            self.handoff.unlink()
            self.assertIn('handoff', self.refused('--route', 'complex', dry=dry))
            self.write_handoff()

    def test_canonical_hash_tracks_only_spec_and_last_verdict_in_verification(self):
        passed = '- Spec review: Passed (Spec SHA-256: ' + self.digest + ')'
        self.write_handoff('- Spec review: NOT_READY\n' + passed)
        for dry in (True, False):
            self.assertEqual(self.run_wrapper('--route', 'complex', dry=dry).returncode, 0)
        for section in ('Changed Files', 'Owned Files', 'Remaining Work'):
            with self.handoff.open('a') as stream:
                stream.write('\n## ' + section + '\nProgress changed.\n')
            self.assertEqual(self.result('--route', 'complex')['spec_gate'],
                             dict(required=True, status='passed', spec_sha256=self.digest, skip_reason=None))
        with self.handoff.open('a') as stream:
            stream.write('- Spec review: NOT_READY\n')
        self.result('--route', 'complex')  # verdict outside Verification Results is ignored
        self.write_handoff(passed + '\n- Spec review: NOT_READY')
        self.assertIn('not Passed', self.refused('--route', 'complex'))
        self.write_handoff('- Spec review: NOT_READY', spec=self.spec + '\n## Other\n' + passed + '\n')
        self.assertIn('not Passed', self.refused('--route', 'complex'))
        for old in ('Build the thing.', '- It works.'):
            self.write_handoff(spec=self.spec.replace(old, old + ' Changed.'))
            self.assertIn('hash mismatch', self.refused('--route', 'complex'))
        self.write_handoff(passed + '\nInformational check changed.')
        self.result('--route', 'complex')

    def test_missing_duplicate_sections_and_malformed_linked_records(self):
        valid = self.handoff.read_text()
        for title in ('Goal', 'Acceptance Criteria', 'Verification Results'):
            for text in (valid.replace('## ' + title, '## Other'), valid + '\n## ' + title + '\nDuplicate\n'):
                self.handoff.write_text(text)
                self.assertIn('exactly one ' + title, self.refused('--route', 'complex'))
                if title != 'Verification Results':
                    self.refused('--route', 'standard', '--spec-hash')
        for record in ('- Linked spec: a (SHA-256: abc)',
                       '- Linked spec: a (SHA-256: ' + 'A' * 64 + ')',
                       '- Linked spec: a SHA-256: ' + '0' * 64):
            self.write_handoff('- Spec review: Passed (Spec SHA-256: ' + self.digest + ')\n' + record)
            self.assertIn('malformed Linked spec:', self.refused('--route', 'complex'))

    def test_linked_specs_verify_every_record_and_reject_unsafe_paths(self):
        linked = self.base / 'spec café.md'
        linked.write_bytes(b'linked bytes\r\n')
        digest = hashlib.sha256(linked.read_bytes()).hexdigest()
        passed = '- Spec review: Passed (Spec SHA-256: ' + self.digest + ')'
        record = '- Linked spec: spec café.md (SHA-256: ' + digest + ')'
        self.write_handoff(passed + '\n' + record)
        self.result('--route', 'complex')
        outside = self.base.parent / (self.base.name + '-outside.md')
        outside.write_bytes(linked.read_bytes())
        try:
            paths = ['missing.md', str(linked), '../' + outside.name, '.', 'C:\\outside.md']
            try:
                (self.base / 'escape.md').symlink_to(outside)
            except OSError:
                pass  # Native Windows may require symlink privilege.
            else:
                paths.append('escape.md')
            for name in paths:
                with self.subTest(path=name):
                    self.write_handoff(passed + '\n' + record + '\n- Linked spec: ' + name + ' (SHA-256: ' + digest + ')')
                    error = self.refused('--route', 'complex')
                    self.assertIn(name, error)
                    self.assertIn('--spec-review', error)
            linked.write_bytes(b'changed')
            self.write_handoff(passed + '\n' + record)
            error = self.refused('--route', 'complex')
            self.assertIn('hash mismatch', error)
            self.assertIn('spec café.md', error)
        finally:
            outside.unlink()

    def test_checkout_root_decides_gate_even_with_allow_non_git_from_subdirectory(self):
        repo = self.base / 'repo'
        nested = repo / 'nested'
        nested.mkdir(parents=True)
        subprocess.run(['git', 'init', str(repo)], check=True, capture_output=True)
        shutil.copy2(self.handoff, repo / '.agent-handoff.md')
        (nested / '.agent-handoff.md').write_text('invalid')
        for allow in (False, True):
            command = [sys.executable, str(self.package / 'agy-codex'), '--cd', str(nested),
                       '--route', 'complex', '--dry-run']
            if allow:
                command.append('--allow-non-git')
            command.append('task')
            result = subprocess.run(command, capture_output=True, text=True, env=self.env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(Path(json.loads(result.stdout)['checkout']), repo.resolve())
            (repo / '.agent-handoff.md').write_text('invalid')
            shutil.copy2(self.handoff, nested / '.agent-handoff.md')
            result = subprocess.run(command, capture_output=True, text=True, env=self.env)
            self.assertEqual(result.returncode, 2, result.stderr)
            shutil.copy2(self.handoff, repo / '.agent-handoff.md')
            (nested / '.agent-handoff.md').write_text('invalid')
        self.assertEqual(Path(self.result('--route', 'complex')['checkout']), self.base.resolve())

    def test_ungated_shapes_and_spec_review_supplies_canonical_hash(self):
        self.handoff.unlink()
        shape = dict(required=False, status='not_required', spec_sha256=None, skip_reason=None)
        for flags in (['--route', 'small'], ['--route', 'standard'],
                      ['--route', 'complex', '--read-only'], ['--route', 'complex', '--review'],
                      ['--route', 'complex', '--risk', 'high', '--deep-review']):
            self.assertEqual(self.result(*flags)['spec_gate'], shape)
        self.assertIn('handoff', self.refused('--route', 'complex', '--spec-review'))
        self.write_handoff('')  # no passed verdict needed for spec review
        result = self.run_wrapper('--route', 'complex', '--spec-review')
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data['spec_gate'], dict(shape, spec_sha256=self.digest))
        self.assertIn(self.digest, result.stderr)
        self.assertIn(self.digest, data['argv'][-1])
        self.assertIn('never a raw-file hash', data['argv'][-1])

    def test_skip_spec_review_is_explicit_gated_only_and_keeps_other_requirements(self):
        self.handoff.unlink()
        reason = 'review route unavailable'
        for dry in (True, False):
            result = self.run_wrapper('--route', 'complex', '--skip-spec-review', reason, dry=dry)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(reason, result.stderr)
            if dry:
                self.assertEqual(json.loads(result.stdout)['spec_gate'],
                                 dict(required=True, status='skipped', spec_sha256=None, skip_reason=reason))
        for reason in ('', '   '):
            self.refused('--route', 'complex', '--skip-spec-review', reason)
        for flags in (['--route', 'small'], ['--route', 'standard'],
                      ['--route', 'complex', '--read-only'], ['--route', 'complex', '--review'],
                      ['--route', 'complex', '--deep-review'], ['--route', 'complex', '--spec-review']):
            self.assertIn('gated implementation', self.refused(*flags, '--skip-spec-review', 'reason'))
        self.assertIn('approval', self.refused('--route', 'complex', '--risk', 'high', '--skip-spec-review', 'reason'))
        self.result('--route', 'complex', '--risk', 'high', '--agy-approved', '--skip-spec-review', 'reason')
        self.cache['models'] = []
        self.write_cache()
        self.assertIn('unavailable', self.refused('--route', 'complex', '--skip-spec-review', 'reason'))

    def ready_verdict(self):
        return dict(verdict='READY', canonical_spec_sha256=self.digest, comprehension_paraphrase='',
                    architectural_fit='', adversarial_critic='', blockers=[], linked_specs=[], coverage_limits='')

    def test_verify_verdict_from_caller_cwd_and_ordered_raw_link_hashes(self):
        checkout = self.base / 'checkout'
        checkout.mkdir()
        shutil.copy2(self.handoff, checkout / self.handoff.name)
        before = self.handoff.read_bytes()
        data = self.ready_verdict()
        passed = f'- Spec review: Passed (Spec SHA-256: {self.digest})\n'
        lines = []
        for name in (None, 'second.md', 'first.md'):
            if name:
                raw = name.encode() + b'\r\n'
                (checkout / name).write_bytes(raw)
                digest = hashlib.sha256(raw).hexdigest()
                data['linked_specs'].append({'path': name, 'sha256': digest})
                lines.append(f'- Linked spec: {name} (SHA-256: {digest})\n')
            (self.base / 'verdict.json').write_text(json.dumps(data))
            r = self.run_wrapper('--route', 'complex', '--cd', str(checkout), '--verify-verdict', 'verdict.json')
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, passed + ''.join(lines))
            self.assertEqual((checkout / self.handoff.name).read_bytes(), before)

    def test_verify_verdict_validates_structure_before_semantics(self):
        blocker = dict(title='', location='', failure_scenario='', minimal_remedy='')
        data = self.ready_verdict()
        malformed_records = [
            dict(extra=True), dict(verdict=False), dict(verdict='ready'),
            dict(canonical_spec_sha256=self.digest + '\n'), dict(canonical_spec_sha256=123),
            *(dict.fromkeys([key], None) for key in ('comprehension_paraphrase', 'architectural_fit',
                                                      'adversarial_critic', 'coverage_limits')),
            dict(blockers=None), dict(blockers=['bad']), dict(blockers=[dict(blocker, title=1)]),
            dict(blockers=[dict(blocker, extra='')]), dict(blockers=[{}]),
            dict(linked_specs={}), dict(linked_specs=[{}]), dict(linked_specs=[dict(path='', sha256=self.digest)]),
            dict(linked_specs=[dict(path='a\nb', sha256=self.digest)]),
            dict(linked_specs=[dict(path='a', sha256=self.digest + '\n')]),
        ]
        path = self.base / 'review.json'
        args = ['--route', 'small', '--verify-verdict', str(path)]
        for changes in malformed_records:
            with self.subTest(changes=changes):
                path.write_text(json.dumps(dict(data, verdict='NOT_READY') | changes))
                self.assertNotIn('blocker(s)', self.refused(*args))
        path.write_text(json.dumps({key: value for key, value in data.items() if key != 'coverage_limits'}))
        self.refused(*args)
        for changes, expected in [(dict(verdict='NOT_READY', blockers=[blocker]), '1 blocker'),
                                  (dict(blockers=[blocker]), 'unresolved blockers'),
                                  (dict(canonical_spec_sha256='0' * 64), self.digest)]:
            path.write_text(json.dumps(data | changes))
            self.assertIn(expected, self.refused(*args))

    def test_verify_verdict_refuses_bad_linked_targets(self):
        data = self.ready_verdict()
        checkout = self.base / 'repo'
        checkout.mkdir()
        shutil.copy2(self.handoff, checkout / self.handoff.name)
        raw = b'bytes'
        digest = hashlib.sha256(raw).hexdigest()
        (self.base / 'outside').write_bytes(raw)
        (checkout / 'inside').write_bytes(raw)
        names = ['../outside', str(self.base / 'outside'), 'missing', '.', 'inside', 'C:relative']
        if os.name != 'nt':
            (checkout / 'C:relative').write_bytes(raw)
            (checkout / 'escape').symlink_to(self.base / 'outside')
            names.append('escape')
        for name in names:
            with self.subTest(name=name):
                data['linked_specs'] = [dict(path=name, sha256=('0' * 64 if name == 'inside' else digest))]
                (self.base / 'review.json').write_text(json.dumps(data))
                self.refused('--route', 'small', '--cd', str(checkout), '--verify-verdict', 'review.json')

    def test_verify_verdict_file_failures_and_flag_conflict(self):
        args = ['--route', 'small', '--verify-verdict']
        for value in ('', '   ', 'missing.json', '.'):
            self.refused(*args, value)
        for value in ('', 'review.json'):
            self.assertIn('mutually exclusive', self.refused(*args, value, '--spec-hash'))
        path = self.base / 'review.json'
        for raw in (b'', b'{', b'\xff', b' ' * (1024 * 1024 + 1),
                    b'[' * 2000 + b']' * 2000, b'[]', b'null'):
            path.write_bytes(raw)
            self.refused(*args, str(path))
        for value in ('NaN', 'Infinity', '-Infinity'):
            path.write_text('{"value":' + value + '}')
            self.assertIn(value, self.refused(*args, str(path)))
        if os.name == 'posix':
            os.mkfifo(self.base / 'pipe')
            self.refused(*args, 'pipe')
            (self.base / 'loop').symlink_to('loop')
            self.refused(*args, 'loop')
            path.chmod(0)
            if not os.access(path, os.R_OK):
                self.refused(*args, str(path))

    def test_spec_hash_fixed_unicode_whitespace_fixture_and_precedence(self):
        fixture = ('Preamble\n## Acceptance Criteria\n- Café passes.  \n \n'
                   '## Ignored\nnot hashed\n## Goal  \nBuild café.\n  interior space  \nNext line  \n\n')
        # Independent expected digest of the literal canonical blocks, not wrapper output.
        expected = 'e8e631ae4c6c3273422c2a83383463ff1ad77b86e938f267622c123832a8d478'
        (self.home / 'models_cache.json').unlink()
        (self.package / 'routes.json').unlink()
        # Tripwires prove neither executable discovery, stdin nor lock admission runs.
        code = (self.package / 'agy-codex').read_text()
        code = code.replace('def find_codex():', 'def find_codex():\n    raise RuntimeError("must not locate Codex")')
        code = code.replace('    args = parser.parse_args()',
                            '    args = parser.parse_args()\n    sys.stdin = None')
        (self.package / 'agy-codex').write_text(code)
        with (self.package / 'governance.py').open('a') as stream:
            stream.write('\ndef run(*args):\n raise RuntimeError("must not launch")\n'
                         'def capacity(*args):\n raise RuntimeError("must not lock")\n')
        data = self.ready_verdict()
        data['canonical_spec_sha256'] = expected
        (self.base / 'review.json').write_text(json.dumps(data))
        for newline in ('\n', '\r\n', '\r'):
            self.handoff.write_bytes(fixture.replace('\n', newline).encode('utf-8'))
            for extra in ([], ['--risk', 'high', '--review', '--deep-review', '--spec-review',
                              '--read-only', '--skip-spec-review', '', '--escalation-level', '2',
                              '--escalation-reason', '', '--agy-approved', '--structured-verdict', '-o', '   ']):
                result = self.run_wrapper('--route', 'small', '--spec-hash', *extra, prompt='-', dry=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, expected + '\n')
                self.assertEqual(result.stderr, '')
                result = self.run_wrapper('--route', 'small', '--verify-verdict', 'review.json', *extra,
                                          prompt='-', dry=False)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, f'- Spec review: Passed (Spec SHA-256: {expected})\n')
        self.assertIn('obsolete', self.refused('--route', 'small', '--spec-hash', '--workers', '2'))

    def test_unreadable_oversize_and_invalid_utf8_handoffs_fail_closed(self):
        for content in (b'\xff', b'x' * (1024 * 1024 + 1)):
            self.handoff.write_bytes(content)
            for flags in ([], ['--spec-hash'], ['--spec-review']):
                self.assertIn('handoff', self.refused('--route', 'complex', *flags))
        self.handoff.unlink()
        self.refused('--route', 'standard', '--spec-hash')
        self.handoff.mkdir()  # reliably unreadable as a file even under privileged test users
        for flags in ([], ['--spec-hash'], ['--spec-review']):
            self.assertIn('handoff', self.refused('--route', 'complex', *flags))

    @unittest.skipUnless(os.name == 'nt', 'Windows sandbox selection')
    def test_windows_launch_pins_unelevated_without_mxc(self):
        for flags in [[], ['--review'], ['--read-only'], ['--spec-review']]:
            d = self.result('--route', 'standard', *flags)
            self.assertIn('windows.sandbox="unelevated"', d['argv'])
            self.assertIn('features.prefer_mxc=false', d['argv'])
            expected = 'read-only' if flags else 'workspace-write'
            self.assertEqual(d['argv'][d['argv'].index('--sandbox') + 1], expected)

    def test_analysis_retains_implementation_profile_and_no_review_claim(self):
        d=self.result('--route','standard','--read-only','--allow-non-git')
        self.assertEqual((d['operation'],d['profile'],d['model']),('analysis','standard','gpt-6.2-sol'))
        self.assertFalse(d['independent_review']);self.assertNotIn('--ephemeral',d['argv'])
        self.assertIn('--skip-git-repo-check',d['argv'])
        self.assertIn('This is research/read-only analysis. Do not edit files or install dependencies.',d['argv'][-1])

    def test_delegation_prompt_preserves_native_capacity_and_coordinates_mutations(self):
        prompt = self.result('--route', 'standard')['argv'][-1]
        self.assertIn('task-appropriate native agents', prompt)
        self.assertIn('disjoint file ownership', prompt)
        self.assertIn('coordinate worktree-wide mutations and dependency installation with the lead', prompt)

    def test_literal_stdin_reason_and_one_invocation_exit_propagation(self):
        marker=self.base/'must-not-exist'
        text='Quotes " \' `touch '+str(marker)+'` $(touch '+str(marker)+')\nline two'
        flags=['--route','standard','--escalation-level','1','--escalation-reason',text]
        d=self.result(*flags,prompt='-',stdin=text)
        self.assertEqual(d['escalation_reason'],text)
        self.assertEqual(d['argv'][-1].count(text),2)
        env=dict(self.env,ROUTING_TEST_EXIT='7')
        r=self.run_wrapper(*flags,prompt='-',stdin=text,dry=False,env=env)
        self.assertEqual(r.returncode,7,r.stderr)
        capture=json.loads(r.stdout);self.assertEqual(capture['argv'],d['argv'])
        self.assertFalse(capture['reviewing'])
        self.assertFalse(marker.exists())

    def test_dry_run_never_calls_governance(self):
        with (self.package/'governance.py').open('a') as stream:
            stream.write('\ndef run(*args):\n raise RuntimeError("must not launch")\n')
        self.result('--route','standard')

    def test_busy_error_identifies_canonical_checkout(self):
        with (self.package/'governance.py').open('a') as stream:
            stream.write('\ndef run(*args):\n raise ValueError("Checkout lock busy; a lead or reviewer is already active.")\n')
        error = self.refused('--route','standard',dry=False)
        self.assertIn(str(self.base.resolve()),error)
        self.assertIn('Checkout lock busy',error)

    def test_invalid_catalog_and_schema_fail_without_fallback(self):
        self.cache['models'][0]['supported_reasoning_levels']=[];self.write_cache()
        self.assertIn('unsupported',self.refused('--route','standard'))
        self.cache['models']=[];self.write_cache()
        self.assertIn('unavailable',self.refused('--route','standard'))
        self.cache['fetched_at']=(datetime.datetime.now(datetime.timezone.utc)-datetime.timedelta(days=2)).isoformat();self.write_cache()
        self.assertIn('stale',self.refused('--route','standard'))
        self.cache['fetched_at']=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(hours=1)).isoformat();self.write_cache()
        self.assertIn('stale',self.refused('--route','standard'))
        p=self.package/'routes.json';data=json.loads(p.read_text());data['schema_version']=1;p.write_text(json.dumps(data))
        self.assertIn('schema',self.refused('--route','standard'))

    def test_empty_input_and_invalid_target(self):
        self.refused('--route','standard',prompt=' ')
        self.refused('--route','standard',prompt='-',stdin='')
        self.refused('--route','standard','--cd',str(self.base/'missing'))

    @unittest.skipUnless(os.name == 'nt', 'Native npm executable resolution')
    def test_windows_npm_resolution_avoids_shell_shim(self):
        import platform
        architecture = 'arm64' if platform.machine().lower() in ('arm64','aarch64') else 'x64'
        triple = 'aarch64' if architecture == 'arm64' else 'x86_64'
        package = (self.bin / 'node_modules/@openai/codex/node_modules/@openai'
                   / ('codex-win32-' + architecture) / 'vendor'
                   / (triple + '-pc-windows-msvc') / 'bin/codex.exe')
        package.parent.mkdir(parents=True)
        (self.bin / 'codex.exe').rename(package)
        (self.bin / 'codex.cmd').write_text('@echo SHOULD_NOT_RUN')
        env = dict(self.env, PATH=str(self.bin) + os.pathsep + str(Path(shutil.which('git')).parent))
        result = self.result('--route','standard',env=env)
        self.assertEqual(Path(result['argv'][0]), package)
        package.unlink()
        self.assertIn('Native codex.exe not found',self.refused('--route','standard',env=env))

    @unittest.skipUnless(os.name == 'nt', 'Windows absolute executable discovery')
    def test_windows_localappdata_must_be_absolute(self):
        # A plausible desktop executable under CWD must never become a fallback.
        fake = self.base / 'OpenAI/Codex/bin/hash/codex.exe'
        fake.parent.mkdir(parents=True)
        fake.touch()
        relative = self.base / 'relative-localappdata/OpenAI/Codex/bin/hash/codex.exe'
        relative.parent.mkdir(parents=True)
        relative.touch()
        git_bin = str(Path(shutil.which('git')).parent)
        (self.bin / 'codex.exe').unlink()
        for local in (None, '', '.', 'relative-localappdata'):
            with self.subTest(local=local):
                env = dict(self.env, PATH=git_bin)
                if local is None:
                    env.pop('LOCALAPPDATA', None)
                else:
                    env['LOCALAPPDATA'] = local
                self.assertIn('Native codex.exe not found', self.refused('--route', 'standard', env=env))

    @unittest.skipUnless(os.name == 'nt', 'Windows absolute executable discovery')
    def test_windows_relative_and_empty_path_entries_are_ignored(self):
        # Run at the fixture root to exercise actual implicit CWD search behavior.
        (self.base / 'codex.exe').touch()
        relative = self.base / 'relative-bin'
        relative.mkdir()
        (relative / 'codex.exe').touch()
        env = dict(self.env, PATH=os.pathsep.join(['', '.', 'relative-bin', str(self.bin), str(Path(shutil.which('git')).parent)]))
        command = [sys.executable, str(self.package / 'agy-codex'), '--cd', str(self.base),
                   '--allow-non-git', '--dry-run', '--route', 'standard', 'task']
        result = subprocess.run(command, cwd=self.base, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(json.loads(result.stdout)['argv'][0]), self.bin / 'codex.exe')
        (self.bin / 'codex.exe').unlink()
        result = subprocess.run(command, cwd=self.base, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('Native codex.exe not found', result.stderr)

    @unittest.skipUnless(os.name == 'nt', 'Windows quoted absolute PATH entries')
    def test_windows_quoted_absolute_path_entry_is_honored(self):
        env = dict(self.env, PATH=os.pathsep.join([' "" ', ' "." ', ' "relative-bin" ',
                                                 ' "' + str(self.bin) + '" ',
                                                 str(Path(shutil.which('git')).parent)]))
        self.assertEqual(Path(self.result('--route', 'standard', env=env)['argv'][0]), self.bin / 'codex.exe')

    @unittest.skipUnless(os.name == 'nt', 'Windows absolute executable discovery')
    def test_windows_path_precedes_deterministic_desktop_fallback(self):
        desktop = Path(self.env['LOCALAPPDATA']) / 'OpenAI/Codex/bin'
        candidates = [desktop / name / 'codex.exe' for name in ('fff-hash', 'aaa-hash', 'bbb-hash')]
        for index, exe in enumerate(candidates):
            exe.parent.mkdir(parents=True)
            exe.touch()
            os.utime(exe, ns=(1000000000, 1000000000 if index == 0 else 2000000000))
        self.assertEqual(Path(self.result('--route', 'standard')['argv'][0]), self.bin / 'codex.exe')
        first = self.base / 'first-bin'
        first.mkdir()
        (first / 'codex.exe').touch()
        env = dict(self.env, PATH=str(first) + os.pathsep + self.env['PATH'])
        self.assertEqual(Path(self.result('--route', 'standard', env=env)['argv'][0]), first / 'codex.exe')
        (self.bin / 'codex.exe').unlink()
        fallback_env = dict(self.env, PATH=str(self.bin) + os.pathsep + str(Path(shutil.which('git')).parent))
        self.assertEqual(Path(self.result('--route', 'standard', env=fallback_env)['argv'][0]), candidates[2])


if __name__=='__main__':
    unittest.main()
