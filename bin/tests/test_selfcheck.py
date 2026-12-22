"""Self-check findings against the tracker area, and the tracker read in collect (through a fake adapter)."""
import json
import os
import stat
import tempfile
import time
import unittest
from unittest import mock

from lib import collect, config, projects, selfcheck

BASE = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()


def data(phase='SIGNOFF_OWNER', need_text='Read the design doc https://x and choose A or B (recommend A)', workers=(),
         state='IN_PROGRESS', issues=True, tracker_project='P', path=None, **cells):
    item = {'Item': 'a', 'Phase': phase, 'Issues': 'SHOP-1', '_path': path, **cells}
    needs = [{'id': 'phase:P:a', 'kind': 'phase', 'project': 'P', 'item': 'a', 'text': need_text}] if 'SIGNOFF' in phase else []
    rows = [{'key': 'SHOP-1', 'title': 't', 'state': state, 'url': 'u'}] if issues else None
    return {'projects': [{'id': 'P', 'items': [item], 'workers': list(workers), 'tracker_project': tracker_project,
                          'issues': rows}], 'needs': needs}


def keys(found):
    return sorted(k.split(':')[0] for k in selfcheck.findings(found))


class Findings(unittest.TestCase):
    def test_owner_wait_without_agent(self):
        self.assertEqual(keys(data()), ['no-agent'])

    def test_an_unmatched_agent_in_the_workspace_counts(self):
        self.assertEqual(keys(data(workers=[{'title': 'SHOP-1 design v3', 'path': '/w/a'}], path='/w/a')), [])

    def test_clean_with_agent(self):
        self.assertEqual(keys(data(workers=[{'item': 'a'}])), [])

    def test_vague_need_text(self):
        self.assertIn('vague-need', keys(data(need_text='Owner plan sign-off pending.', workers=[{'item': 'a'}])))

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


class BoardAgainstReality(unittest.TestCase):
    LOG = {'at': '2026-03-02 10:00', 'text': 'owner decided: one PR'}

    def test_a_log_line_newer_than_the_row(self):
        for event, expected in (('2026-03-01 09:00 built', ['row-behind-log']), ('no date', ['row-behind-log']),
                                ('2026-03-02 11:00 later', []), ('2026-03-02 9:05 built', ['row-behind-log']),
                                ('2026-03-02 10:00 owner decided: one PR', [])):
            row = {'Last event': event, '_latest': self.LOG}
            self.assertEqual(keys(data(phase='BUILDING', **row)), expected, event)
        for phase in ('SHIP_CHECK', 'DONE'):
            self.assertNotIn('row-behind-log', keys(data(phase=phase, _latest=self.LOG)))

    def test_a_done_item_with_a_workspace(self):
        done = data(phase='DONE', state='DONE', path='/w/a')
        self.assertIn('workspace-left', keys(done))
        other = {'Item': 'b', 'Phase': 'BUILDING', '_path': '/w/b'}
        done['projects'].append({'id': 'Q', 'items': [other], 'workers': [], 'tracker_project': 'Q', 'issues': None})
        self.assertIn('workspace-left', keys(done))
        other['_path'] = '/w/a'
        self.assertNotIn('workspace-left', keys(done))

    def test_a_merged_item_with_a_workspace_and_a_released_one_that_is_not_done(self):
        found = data(phase='SHIP_CHECK (from GitHub; board: SHEPHERD)', path='/w/a', PR='#1')
        pull = {'number': 1, 'state': 'MERGED', 'release': {'state': 'releasing'}}
        found['projects'][0]['prs'] = [pull]
        self.assertEqual(keys(found), ['workspace-left'])
        found['projects'][0]['items'][0]['_path'] = None
        self.assertEqual(keys(found), [])
        pull['release']['state'] = 'released'
        self.assertEqual(keys(found), ['released'])
        for verdict, expected in (('TODO', []), ('FAIL', ['released'])):
            found['projects'][0]['items'][0]['_gates'] = projects.gate_summary(
                [{'item': 'a', 'step': 'SHIP_CHECK', 'verdict': verdict}], 'a')
            self.assertEqual(keys(found), expected, verdict)

    def test_no_text_changes_by_itself(self):
        found = {'projects': [], 'needs': [{'id': 'ask:1', 'kind': 'ask', 'text': 'Pick', 'since': '2026-03-01 10:00'}]}
        found['projects'].append({'id': 'REVIEWS', 'items': [], 'workers': [], 'log': ['2026-03-01 9:00 REVIEWS intake']})
        first, later = (selfcheck.findings(found, now=1_790_000_000 + hours * 3600) for hours in (0, 5))
        self.assertEqual(len(first), 2)
        self.assertEqual(first, later)

    def test_an_open_item_past_the_worker_steps_keeps_an_agent(self):
        self.assertEqual(keys(data(phase='SHEPHERD', path='/w/a')), ['no-agent'])
        self.assertEqual(keys(data(phase='SHEPHERD', path='/w/a', workers=[{'item': 'a'}])), [])
        self.assertEqual(keys(data(phase='SHIP_CHECK', path='/w/a')), [])
        self.assertEqual(keys(data(phase='SHEPHERD', path='/w/a', _open_chat=True)), [])
        self.assertEqual(keys(data(phase='BUILDING', path='/w/a')), [])  # the stalled rule of the watchdog
        self.assertEqual(keys(data(phase='SHEPHERD')), [])

    def test_a_row_that_names_a_closed_agent(self):
        cell = {'Workers (dispatch ids)': 'ctx_1 (item agent, live)'}
        self.assertEqual(keys(data(phase='SHEPHERD', path='/w/a', workers=[{'item': 'a', 'id': 'ctx_2'}], **cell)),
                         ['row-names-old-agent'])
        self.assertEqual(keys(data(phase='SHEPHERD', path='/w/a', workers=[{'item': 'a', 'id': 'ctx_1'}], **cell)), [])

    def test_lines_that_no_reader_can_use(self):
        found = data(phase='BUILDING')
        found['projects'][0]['bad_lines'] = {'gates.jsonl': ['cart']}
        self.assertEqual(keys(found), ['bad-lines'])

    def test_a_wrong_line_counts_for_a_day_or_until_a_correct_one_follows(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        project = mock.Mock(path=lambda name: f'{folder}/{name}')
        new = time.strftime('%Y-%m-%d %H:%M')
        good = {'item': 'a', 'step': 'REVIEW', 'verdict': 'PASS', 'time': new}
        old, other = {**good, 'time': '2020-01-01 10:00'}, {**good, 'item': 'b'}
        wrong = {'item': 'a', 'gate': 'REVIEW', 'verdict': 'PASS'}

        def items(*rows):
            with open(f'{folder}/gates.jsonl', 'w') as f:
                f.write('\n'.join(row if isinstance(row, str) else json.dumps(row) for row in rows) + '\n')
            return collect.bad_lines(project, 'gates.jsonl')
        self.assertEqual(items(wrong, '{broken', old), [])
        self.assertEqual(items(old, '{broken', wrong), ['?', 'a'])
        self.assertEqual(items(wrong, '{broken', other), ['a'])
        self.assertEqual(items(wrong, '{broken', good), [])
        self.assertEqual(items(good, {**good, 'verdict': 'FIX'}), ['a'])
        self.assertEqual(collect.bad_lines(project, 'needs.jsonl'), [])

    def test_a_failed_orca_read_reports_no_missing_agent(self):
        self.assertEqual(keys({**data(phase='SHEPHERD', path='/w/a'), 'errors': {'workers:run_1': 'offline'}}), [])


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
