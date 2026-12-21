"""Self-check findings against the tracker area, and the tracker read in collect (through a fake adapter)."""
import json
import os
import stat
import tempfile
import unittest
from unittest import mock

from lib import collect, config, projects, selfcheck

BASE = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()


def data(phase='SIGNOFF_OWNER', need_text='Read the design doc https://x and choose A or B (recommend A)', workers=(),
         state='IN_PROGRESS', issues=True, tracker_project='P'):
    item = {'Item': 'a', 'Phase': phase, 'Issues': 'SHOP-1'}
    needs = [{'id': 'phase:P:a', 'kind': 'phase', 'project': 'P', 'item': 'a', 'text': need_text}] if 'SIGNOFF' in phase else []
    rows = [{'key': 'SHOP-1', 'title': 't', 'state': state, 'url': 'u'}] if issues else None
    return {'projects': [{'id': 'P', 'items': [item], 'workers': list(workers), 'tracker_project': tracker_project,
                          'issues': rows}], 'needs': needs}


def keys(found):
    return sorted(k.split(':')[0] for k in selfcheck.findings(found))


class Findings(unittest.TestCase):
    def test_owner_wait_without_agent(self):
        self.assertEqual(keys(data()), ['no-agent'])

    def test_agent_named_by_issue_counts(self):
        self.assertEqual(keys(data(workers=[{'title': 'SHOP-1 design v3', 'workspace': 'shop-1-x'}])), [])

    def test_clean_with_agent(self):
        self.assertEqual(keys(data(workers=[{'title': 'a: design discussion'}])), [])

    def test_vague_need_text(self):
        self.assertIn('vague-need', keys(data(need_text='Owner plan sign-off pending.', workers=[{'title': 'a: x'}])))

    def test_tracker_open_when_board_done_but_issue_in_progress(self):
        self.assertEqual(keys(data(phase='DONE')), ['idle', 'tracker-open'])

    def test_tracker_ended_but_board_open(self):
        self.assertIn('tracker-ended', keys(data(phase='BUILDING', state='CANCELED')))

    def test_finished_when_no_open_item_and_no_open_issue(self):
        self.assertEqual(keys(data(phase='DONE', state='DONE')), ['finished'])

    def test_finished_not_reported_when_tracker_unavailable(self):
        found = keys(data(phase='DONE', issues=False))
        self.assertNotIn('finished', found)
        self.assertNotIn('idle', found)

    def test_linear_project_key_not_read(self):
        found = keys(data(phase='BUILDING', issues=False, tracker_project=None))
        self.assertIn('no-tracker-project', found)

    def test_key_pattern_from_tracker(self):
        found = data(phase='DONE')
        found['projects'][0]['items'][0]['Issues'] = '#12'
        found['projects'][0]['issues'][0]['key'] = '#12'
        found['projects'][0]['tracker'] = {'key_pattern': r'#\d+', 'issue_url': 'https://github.com/acme/shop/issues/{n}'}
        self.assertIn('tracker-open', keys(found))


class TrackerRead(unittest.TestCase):
    def home(self, adapter):
        home = os.path.realpath(tempfile.mkdtemp())
        open(os.path.join(home, 'config.toml'), 'w').write(BASE.replace('tracker-files', 'fake-tracker'))
        folder = os.path.join(home, 'local', 'skills', 'fake-tracker')
        os.makedirs(folder)
        open(os.path.join(folder, 'SKILL.md'), 'w').write('---\nname: fake-tracker\narea: tracker\ncontract: 1\n---\n')
        path = os.path.join(folder, 'adapter')
        open(path, 'w').write('#!/usr/bin/env python3\nimport json, sys\n' + adapter)
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        os.makedirs(os.path.join(home, 'projects', 'P'))
        return home

    def project(self, home, front):
        open(os.path.join(home, 'projects', 'P', 'WORKFLOW.md'), 'w').write(f'---\nstatus: ACTIVE\n{front}\n---\n')
        return projects.Project(os.path.join(home, 'projects', 'P'))

    def test_issues_through_the_adapter(self):
        rows = [{'key': 'SHOP-1', 'title': 't', 'state': 'DONE', 'url': 'u'}]
        home = self.home(f'print(json.dumps({rows!r}) if sys.argv[1] == "issues" and sys.argv[2] == "P-1" else "x")')
        with mock.patch.object(config, 'load', side_effect=lambda h=None, _real=config.load: _real(home)):
            errors = {}
            self.assertEqual(collect.tracker_issues(self.project(home, 'tracker_project: P-1'), errors), rows)
            self.assertEqual(errors, {})

    def test_unavailable_tracker_gives_none_and_an_error(self):
        home = self.home('sys.exit(2)')
        with mock.patch.object(config, 'load', side_effect=lambda h=None, _real=config.load: _real(home)):
            errors = {}
            self.assertIsNone(collect.tracker_issues(self.project(home, 'tracker_project: P-1'), errors))
            self.assertIn('tracker:P', errors)

    def test_linear_project_key_is_not_a_tracker_project(self):
        home = self.home('print("[]")')
        with mock.patch.object(config, 'load', side_effect=lambda h=None, _real=config.load: _real(home)):
            self.assertIsNone(collect.tracker_issues(self.project(home, 'linear_project: https://x'), {}))


if __name__ == '__main__':
    unittest.main()
