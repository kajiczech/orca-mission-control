"""mc-doctor: one fix line per problem; --permissions prints and writes nothing; self-check reuses the findings."""
import os
import sys
import tempfile
import unittest
from unittest import mock

from lib import config, doctor, proc, selfcheck

BASE = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()


class Doctor(unittest.TestCase):
    def test_doctor_lists_missing_tool_with_fix_line(self):
        found = {c.name: c for c in doctor.tool_checks(which=lambda name: None if name == 'orca' else f'/bin/{name}')}
        self.assertFalse(found['tool:orca'].ok)
        self.assertIn('fix: install Orca', found['tool:orca'].line())
        self.assertTrue(found['tool:gh'].ok)

    def test_doctor_requires_repo_scope(self):
        def run(text, code=0):
            return lambda *a, **k: mock.Mock(returncode=code, stdout=text, stderr='')
        self.assertTrue(doctor.gh_scope_check(run("Token scopes: 'gist', 'read:org', 'repo'")).ok)
        missing = doctor.gh_scope_check(run("Token scopes: 'gist', 'read:org'"))
        self.assertFalse(missing.ok)
        self.assertEqual(missing.fix, 'gh auth refresh -s repo')
        self.assertEqual(doctor.gh_scope_check(run('', 1)).name, 'gh:login')

    def test_doctor_rejects_python_below_3_11(self):
        self.assertFalse(doctor.python_check((3, 9, 6)).ok)
        self.assertTrue(doctor.python_check((3, 11, 0)).ok)

    def test_doctor_config_reports_incomplete_config(self):
        home = tempfile.mkdtemp()
        open(os.path.join(home, 'config.toml'), 'w').write('version = 1\n')
        found = doctor.config_checks(home)
        self.assertEqual([c.name for c in found], ['config'])
        self.assertIn('tracker', found[0].message)
        no_login = tempfile.mkdtemp()
        open(os.path.join(no_login, 'config.toml'), 'w').write(BASE.replace('github_login = "alice"', ''))
        found = {c.name: c for c in doctor.config_checks(no_login)}
        self.assertFalse(found['config:owner'].ok)
        self.assertTrue(found['config:repos'].ok)
        self.assertTrue(found['config:area:audit'].ok)
        broken = tempfile.mkdtemp()
        open(os.path.join(broken, 'config.toml'), 'w').write('version = 1\n[writes]\ndeploy = true\n')
        self.assertEqual([c.name for c in doctor.config_checks(broken)], ['config'])

    def test_doctor_permissions_prints_rules_and_writes_nothing(self):
        home = os.path.realpath(tempfile.mkdtemp())
        open(os.path.join(home, 'config.toml'), 'w').write(BASE)
        before = sorted(os.listdir(home))
        env = {**os.environ, 'MISSION_CONTROL_HOME': home}
        result = proc.run([sys.executable, os.path.join(config.PLUGIN, 'bin', 'mc-doctor'), '--permissions'], env=env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('bin/linear-gql:*)', result.stdout)
        self.assertIn(os.path.join('skills', 'tracker-files', 'adapter') + ':*)', result.stdout)
        self.assertEqual(sorted(os.listdir(home)), before)

    def test_doctor_without_config_reports_and_does_not_crash(self):
        home = tempfile.mkdtemp()
        self.assertFalse(doctor.dashboard_check(home=home).ok)
        self.assertFalse(doctor.playbook_check(home).ok)
        with mock.patch.object(doctor, 'gh_scope_check', return_value=doctor.Check('gh:scope', True)), \
                mock.patch.object(doctor, 'terminal_checks', return_value=[]):
            names = [c.name for c in doctor.checks(home) if not c.ok]
        self.assertIn('config', names)

    def test_prose_handler_without_adapter_is_fine(self):
        home = tempfile.mkdtemp()
        open(os.path.join(home, 'config.toml'), 'w').write(BASE)
        found = {c.name: c for c in doctor.adapter_checks(home)}
        self.assertNotIn('area:approval', found)
        self.assertTrue(found['area:tracker'].ok)

    def test_selfcheck_uses_doctor_findings(self):
        data = {'projects': [], 'needs': [], 'doctor': [{'name': 'tool:orca', 'ok': False, 'message': 'orca is not on PATH',
                                                         'fix': 'install Orca'}]}
        found = selfcheck.findings(data)
        self.assertEqual(found['doctor:tool:orca'], 'orca is not on PATH; fix: install Orca')


if __name__ == '__main__':
    unittest.main()
