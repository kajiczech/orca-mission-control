"""The Quick tasks project: always there, one per repo, and never a rewrite of what the owner has."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from lib import config, projects, quick, selfcheck


class Ensure(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(config, 'PROJECTS', str(self.root)))
        self.load = self.enterContext(mock.patch.object(config, 'load')).return_value
        self.repos('shop')

    def repos(self, *names):
        self.load.repos = [SimpleNamespace(id=name) for name in names]

    def found(self):
        return {p.id: p for p in projects.all_projects()}

    def test_an_existing_home_gets_one_without_the_permission_to_merge(self):
        quick.ensure()
        project = self.found()['QUICK']
        self.assertEqual((project.workflow['name'], project.repo_id, project.active), ('Quick tasks', 'shop', True))
        self.assertFalse(project.allows('merge_queue'))
        self.assertEqual(project.board.items, [])
        self.assertIn('Item', project.board.header)

    def test_a_new_home_passes_on_the_agreed_permission(self):
        quick.ensure(merge=True)
        self.assertTrue(self.found()['QUICK'].allows('merge_queue'))

    def test_the_owners_changes_stay(self):
        quick.ensure()
        workflow = self.root / 'QUICK/WORKFLOW.md'
        workflow.write_text(workflow.read_text().replace('ACTIVE', 'DONE'))
        quick.ensure(merge=True)
        self.assertEqual(self.found()['QUICK'].workflow['status'], 'DONE')
        self.assertFalse(self.found()['QUICK'].allows('merge_queue'))

    def test_a_second_repo_gets_its_own_and_the_first_one_stays(self):
        quick.ensure()
        self.repos('shop', 'api')
        quick.ensure()
        self.assertEqual({p.id: p.repo_id for p in self.found().values()}, {'QUICK': 'shop', 'QUICK-api': 'api'})

    def test_a_copy_that_shows_another_home_creates_nothing(self):
        with mock.patch.object(config, 'BOARDS_HOME', '/another/home'):
            quick.ensure()
        self.assertEqual(self.found(), {})

    def test_no_complaint_about_the_missing_tracker_project(self):
        def rules(project_id):
            return [key.split(':')[0] for key in selfcheck.project_findings({'id': project_id, 'items': []})]
        self.assertEqual(rules('QUICK'), [])
        self.assertEqual(rules('SHOP'), ['no-tracker-project'])


if __name__ == '__main__':
    unittest.main()
