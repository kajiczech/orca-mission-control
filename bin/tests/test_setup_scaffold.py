"""The scaffold of a new portfolio: the owner's merge permission reaches each project, and existing work stays."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from lib import config, proc, projects

BASE = Path(config.PLUGIN, 'bin', 'testing', 'home_config.toml').read_text()


class Scaffold(unittest.TestCase):
    def scaffold(self, writes=''):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve() / 'home'
        self.home.mkdir()
        (self.home / 'config.toml').write_text(BASE + writes)
        self.run_setup()
        return projects.Project(str(self.home / 'projects' / 'shop'))

    def run_setup(self):
        proc.check([sys.executable, f'{config.PLUGIN}/bin/mc-setup', '--scaffold'],
                   env=dict(os.environ, MISSION_CONTROL_HOME=str(self.home)), timeout=60)

    def test_the_merge_permission_comes_from_the_agreed_writes(self):
        project = self.scaffold('\n[writes]\nmerge = true\n')
        self.assertTrue(project.active)
        self.assertTrue(project.allows('merge_queue'))
        self.assertFalse(project.allows('self_approve_label'))
        self.assertIn('Capacity: 3 writing workers.', (self.home / 'projects/index.md').read_text())

    def test_no_merge_permission_without_the_write(self):
        self.assertEqual(self.scaffold().workflow['allow'], {'merge_queue': 'false'})

    def test_a_second_run_changes_nothing(self):
        project = self.scaffold()
        workflow = Path(project.path('WORKFLOW.md'))
        workflow.write_text('mine')
        with self.assertRaisesRegex(proc.CommandFailed, 'already exists'):
            self.run_setup()
        self.assertEqual(workflow.read_text(), 'mine')


if __name__ == '__main__':
    unittest.main()
