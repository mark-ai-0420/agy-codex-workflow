"""Isolated wrapper contract tests; no model requests or production locks."""
import datetime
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
        for name in ['agy-codex', 'routes.json']:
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
                      'models': [{'slug': name, 'visibility': 'list',
                                  'supported_reasoning_levels': [{'effort': v} for v in efforts]}
                                 for name, efforts in [('gpt-6-luna', ['xhigh']),
                                                       ('gpt-6.1-sol', ['low', 'medium', 'high'])]]}
        self.write_cache()
        self.env = dict(os.environ, CODEX_HOME=str(self.home), LOCALAPPDATA=str(self.base / "localappdata"), PATH=str(self.bin)+os.pathsep+os.environ['PATH'], PYTHONUTF8='1')

    def tearDown(self):
        self.temp.cleanup()

    def write_cache(self):
        (self.home / 'models_cache.json').write_text(json.dumps(self.cache))

    def run_wrapper(self, *flags, prompt='neutral task', stdin=None, dry=True, env=None):
        command = [sys.executable, str(self.package / 'agy-codex'), '--cd', str(self.base), '--allow-non-git']
        if dry:
            command.append('--dry-run')
        command += list(flags) + ['--', prompt]
        return subprocess.run(command, input=stdin, capture_output=True, text=True, encoding='utf-8', env=env or self.env, cwd=self.base)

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
        cases = [('small', [], 'implementation', 'small', [('gpt-6-luna','xhigh'),('gpt-6.1-sol','medium'),('gpt-6.1-sol','high')]),
                 ('standard', [], 'implementation', 'standard', [('gpt-6-luna','xhigh'),('gpt-6.1-sol','medium'),('gpt-6.1-sol','high')]),
                 ('complex', [], 'implementation', 'complex', [('gpt-6.1-sol','medium'),('gpt-6.1-sol','high')]),
                 ('complex', ['--risk','high','--agy-approved'], 'implementation', 'complex', [('gpt-6.1-sol','medium'),('gpt-6.1-sol','high')]),
                 ('standard', ['--review'], 'review', 'standard', [('gpt-6.1-sol','low'),('gpt-6.1-sol','medium'),('gpt-6.1-sol','high')]),
                 ('complex', ['--review'], 'review', 'standard', [('gpt-6.1-sol','low'),('gpt-6.1-sol','medium'),('gpt-6.1-sol','high')]),
                 ('complex', ['--deep-review'], 'review', 'high_risk', [('gpt-6.1-sol','medium'),('gpt-6.1-sol','high')]),
                 ('complex', ['--risk','high','--deep-review'], 'review', 'high_risk', [('gpt-6.1-sol','medium'),('gpt-6.1-sol','high')])]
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
        for flags in [[],['--deep-review']]:
            self.refused('--route','complex',*flags,'--escalation-level','2','--escalation-reason','evidence')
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
        cases = [
            ('small', [], 'standard', ['low', 'medium', 'high']),
            ('standard', [], 'standard', ['low', 'medium', 'high']),
            ('complex', [], 'standard', ['low', 'medium', 'high']),
            ('complex', ['--deep-review'], 'high_risk', ['medium', 'high']),
            ('complex', ['--risk', 'high', '--deep-review'], 'high_risk', ['medium', 'high']),
        ]
        for route, flags, profile, efforts in cases:
            for level, effort in enumerate(efforts):
                with self.subTest(route=route, flags=flags, level=level):
                    args = ['--route', route, '--spec-review', *flags, '--escalation-level', str(level)]
                    if level:
                        args += ['--escalation-reason', 'Unresolved spec boundary; recorded in handoff']
                    data = self.result(*args)
                    self.assertEqual((data['operation'], data['profile'], data['model'], data['reasoning_effort']),
                                     ('spec_review', profile, 'gpt-6.1-sol', effort))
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
        self.assertIn('Unsupported escalation level', self.refused(
            '--route', 'complex', '--spec-review', '--deep-review', '--escalation-level', '2',
            '--escalation-reason', 'Unresolved boundary'))

    def test_spec_review_live_dispatch_sets_reviewing(self):
        result = self.run_wrapper('--route', 'complex', '--spec-review', dry=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)['reviewing'])
        self.assertIn('Routing spec_review/standard level 0', result.stderr)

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
        self.assertEqual((d['operation'],d['profile'],d['model']),('analysis','standard','gpt-6-luna'))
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
