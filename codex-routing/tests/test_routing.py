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
        # Exercise complete subprocess argv construction without production admission locks.
        (self.package / 'governance.py').write_text(
            'import json,os\ndef run(command,directory,workers,reviewing):\n'
            ' print(json.dumps({"argv":command,"workers":workers,"reviewing":reviewing}))\n'
            ' return int(os.environ.get("ROUTING_TEST_EXIT","0"))\n')
        self.bin = self.base / 'bin'
        self.bin.mkdir()
        executable = self.bin / 'codex'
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
        self.env = dict(os.environ, CODEX_HOME=str(self.home), PATH=str(self.bin)+os.pathsep+os.environ['PATH'])

    def tearDown(self):
        self.temp.cleanup()

    def write_cache(self):
        (self.home / 'models_cache.json').write_text(json.dumps(self.cache))

    def run_wrapper(self, *flags, prompt='neutral task', stdin=None, dry=True, env=None):
        command = [sys.executable, str(self.package / 'agy-codex'), '--cd', str(self.base)]
        if dry:
            command.append('--dry-run')
        command += list(flags) + ['--', prompt]
        return subprocess.run(command, input=stdin, capture_output=True, text=True, env=env or self.env)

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

    def test_high_risk_and_capacity_gates(self):
        self.refused('--route','complex','--risk','high')
        self.refused('--route','standard','--risk','high','--agy-approved')
        self.refused('--route','complex','--risk','high','--review')
        self.refused('--route','standard','--deep-review')
        self.refused('--route','standard','--review','--workers','2')
        self.refused('--route','small','--workers','2')
        d=self.result('--route','standard','--workers','2')
        self.assertIn('agents.enabled=true',d['argv'])
        self.assertIn('agents.max_concurrent_threads_per_session=1',d['argv'])

    def test_review_is_ephemeral_readonly_childfree_and_deep_has_lens(self):
        for flags in [['--review'],['--deep-review','--risk','high']]:
            d=self.result('--route','complex',*flags)
            self.assertIn('--ephemeral',d['argv'])
            self.assertEqual(d['argv'][d['argv'].index('--sandbox')+1],'read-only')
            self.assertIn('agents.enabled=false',d['argv'])
            self.assertNotIn('resume',d['argv']);self.assertNotIn('fork',d['argv'])
            if '--deep-review' in flags:self.assertIn('thermo-nuclear-code-quality-review',d['argv'][-1])

    def test_analysis_retains_implementation_profile_and_no_review_claim(self):
        d=self.result('--route','standard','--read-only','--allow-non-git')
        self.assertEqual((d['operation'],d['profile'],d['model']),('analysis','standard','gpt-6-luna'))
        self.assertFalse(d['independent_review']);self.assertNotIn('--ephemeral',d['argv'])
        self.assertIn('--skip-git-repo-check',d['argv'])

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
        self.assertEqual(capture['workers'],1);self.assertFalse(capture['reviewing'])
        self.assertFalse(marker.exists())

    def test_dry_run_never_calls_governance(self):
        (self.package/'governance.py').write_text('def run(*args):\n raise RuntimeError("must not launch")\n')
        self.result('--route','standard')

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


if __name__=='__main__':
    unittest.main()
