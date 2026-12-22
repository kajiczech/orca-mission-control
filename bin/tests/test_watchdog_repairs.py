"""Reconcile local board facts and distinguish queued reminders from deliveries."""
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest import mock

from lib import autopilot, config, gh, phases, projects, selfcheck
from tests.test_phases import load_script


class Repairs(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(mock.patch.object(config, 'PROJECTS', root))
        self.folder = Path(root, 'REVIEWS')
        self.folder.mkdir()
        self.board = self.folder / 'board.md'
        self.original = ('| Item | Phase | PR | Waiting for |\n|---|---|---|---|\n'
                         '| review-42 | APPROVED | #42 | author |\n\n## Log\n- Preserve APPROVED here.\n')
        self.board.write_text(self.original)
        self.pr = self.enterContext(mock.patch.object(gh, 'pr_state', return_value={
            'number': 42, 'state': 'OPEN', 'head': 'abcd123456', 'reviewDecision': 'REVIEW_REQUIRED'}))

    def repair(self, apply=True):
        p = projects.Project(str(self.folder))
        for item in p.board.items:
            item['_phase'] = phases.parse(item['Phase'])
        t = autopilot.Tick(apply, mock.Mock(), mock.Mock(projects=[p]))
        autopilot.repair_phases(t)
        return t.lines

    def test_requires_fresh_review_and_never_asks_owner_or_repeats(self):
        self.assertIn('review recheck', self.repair()[0])
        self.assertEqual(self.board.read_text(), self.original.replace('| APPROVED |', '| QUEUED (review recheck) |'))
        self.assertFalse(phases.needs_owner(phases.parse(projects.Board.load(self.board).items[0]['Phase'])))
        self.assertEqual(self.repair(), [])
        self.pr.assert_called_once_with(42, 'acme/shop')
        events = projects.read_jsonl(self.folder / 'events.jsonl')
        self.assertEqual(len(events), 1)
        self.assertIn('abcd123456', events[0]['result'])

    def test_dry_runs_make_no_writes(self):
        self.assertIn('WOULD', self.repair(False)[0])
        with mock.patch.dict(os.environ, MC_DRY='1'):
            self.assertIn('WOULD', self.repair()[0])
        self.assertEqual(self.board.read_text(), self.original)
        self.assertFalse((self.folder / 'events.jsonl').exists())

    def test_skip_missing_ambiguous_or_unrelated_facts(self):
        for change in ({'state': 'CLOSED'}, {'state': 'MERGED'}, {'reviewDecision': None},
                       {'reviewDecision': 'APPROVED'}, {'reviewDecision': 'CHANGES_REQUESTED'}):
            with mock.patch.dict(self.pr.return_value, change):
                self.assertEqual(self.repair(), [])
        self.pr.side_effect = gh.GhError('unavailable')
        self.assertEqual(self.repair(), [])
        self.pr.reset_mock()
        for old, new in [('#42', '#43'), ('#42', '#42 #43'), ('APPROVED', 'APPROVED by team'),
                         ('APPROVED', 'UNKNOWN'), ('APPROVED', 'READY')]:
            self.board.write_text(self.original.replace(old, new))
            self.assertEqual(self.repair(), [])
        self.pr.assert_not_called()

    def test_do_not_clobber_changed_or_duplicate_rows(self):
        changed = self.original.replace('author', 'dispatcher')
        def edit(*args):
            self.board.write_text(changed)
            return self.pr.return_value
        self.pr.side_effect = edit
        self.assertEqual(self.repair(), [])
        self.assertEqual(self.board.read_text(), changed)
        self.pr.side_effect = None
        self.board.write_text(self.original.replace('\n\n', '\n| review-42 | READY | #42 | owner |\n\n'))
        self.assertEqual(self.repair(), [])

    def test_confirmed_approval_is_specific_to_matching_review(self):
        p = dict(id='REVIEWS', items=projects.Board.load(self.board).items,
                 prs=[dict(number=42, reviewDecision='APPROVED')], log=[time.strftime('%Y-%m-%d %H:%M')])
        self.assertFalse(selfcheck.findings({'projects': [p]}))
        p['prs'][0]['number'] = 43
        self.assertIn('unknown-phase:REVIEWS:review-42', selfcheck.findings({'projects': [p]}))


class Reminders(unittest.TestCase):
    def setUp(self):
        self.w = w = load_script('watchdog')
        self.wait = load_script('wait-event')
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.multiple(config, WATCHDOG_STATE=root / 'watchdog.json',
                                              WATCHDOG_RECEIPT=root / '.cache' / 'receipt.json'))
        self.now = self.enterContext(mock.patch.object(time, 'time', return_value=10000))
        self.cap = self.enterContext(mock.patch.object(autopilot, 'State')).return_value
        self.cap.cap_on = False
        self.notify = self.enterContext(mock.patch.object(w, 'notify'))
        self.send = self.enterContext(mock.patch.object(w.orca, 'send'))
        self.enterContext(mock.patch.object(w, 'dispatcher_problems', return_value=({}, 'terminal')))
        self.problems = self.enterContext(mock.patch.object(w, 'problems'))
        self.key = 'unknown-phase:P:x'
        self.state = {'seen': {self.key: dict(sent=4, first=1000, last_sent=8000, pending=True, text='drift')}}

    def tick(self, ready=False, kind='stalled'):
        found = {self.key: (kind, 'drift')}
        if ready:
            found['dispatcher:ready'] = ('idle', 'wake')
        self.problems.return_value = (found, 'terminal')
        self.w.tick(self.state)
        self.w.save(self.state)
        return self.state['seen'][self.key]

    def test_queued_failed_and_capped_messages_never_count(self):
        self.assertEqual(self.tick()['sent'], 0)
        self.cap.cap_on = True
        self.assertEqual(self.tick(True)['sent'], 0)
        self.send.assert_not_called()
        self.assertIsNone(self.wait.watchdog_event())
        self.cap.cap_on = False
        self.send.side_effect = self.w.orca.Refused('no')
        self.assertEqual(self.tick(True)['sent'], 0)
        self.send.side_effect = self.w.orca.OrcaError('offline')
        self.assertEqual(self.tick(True)['sent'], 0)
        self.assertFalse(self.state['alerts'])
        self.notify.assert_not_called()

    def test_waiter_ignores_stale_state_and_terminal_delivery_is_not_replayed(self):
        self.tick()
        self.now.return_value += 601
        self.assertIsNone(self.wait.watchdog_event())
        self.assertEqual(self.tick(True)['sent'], 1)
        self.assertIsNone(self.wait.watchdog_event())
        self.assertEqual(self.tick()['sent'], 1)

    def test_waiter_returns_once_and_escalates_only_after_three_deliveries(self):
        for attempt in range(3):
            self.assertEqual(self.tick()['sent'], attempt)
            event, acknowledge = self.wait.watchdog_event()
            self.assertEqual(event, {'event': 'watchdog', 'messages': ['drift']})
            acknowledge()
            self.assertIsNone(self.wait.watchdog_event())
            self.assertEqual(self.tick()['sent'], attempt + 1)
            self.assertEqual(self.state['alerts'], ['drift'] if attempt == 2 else [])
            self.now.return_value += self.w.RESEND_S
        self.notify.assert_called_once_with('drift')
        self.send.assert_not_called()
        self.problems.return_value = ({}, None)
        self.assertEqual(self.w.tick(self.state)['alerts'], [])

    def test_an_escalated_problem_is_sent_every_few_hours_only(self):
        self.state['seen'] = {}
        for _ in range(20 * 24):  # a day of ticks
            self.tick(True)
            self.now.return_value += self.w.POLL_S
        self.assertLessEqual(sum('drift' in call.args[1] for call in self.send.call_args_list), 3 + 6)
        self.notify.assert_called_once()

    def test_the_owner_never_hears_about_notes_that_only_the_dispatcher_can_repair(self):
        for key, alerts in [('bad-lines:P:gates.jsonl', []), ('doctor:gh', ['drift'])]:
            self.key, self.state['seen'] = key, {}
            for _ in range(30):
                self.tick(True, 'drift')
                self.now.return_value += self.w.POLL_S
            self.assertGreaterEqual(self.state['seen'][key]['sent'], 3)
            self.assertEqual(self.state['alerts'], alerts)
        self.notify.assert_called_once()

    def test_one_unreadable_snapshot_keeps_the_findings_for_a_while(self):
        with mock.patch.object(self.w, 'drift_data', side_effect=[{'x': 1}, None, None]), \
                mock.patch.object(self.w, 'drift_findings', return_value={'k': ('drift', 'x')}):
            self.assertEqual(self.w.drift(), {'k': ('drift', 'x')})
            self.assertEqual(self.w.drift(), {'k': ('drift', 'x')})
            self.now.return_value += self.w.DRIFT_KEEP_S
            self.assertEqual(self.w.drift(), {})

    def test_chats_are_read_before_the_autopilot_can_close_one(self):
        order = []
        with mock.patch.object(self.w, 'read_owner_chats', side_effect=lambda: order.append('read')), \
                mock.patch.object(self.w, 'run_autopilot', side_effect=lambda: order.append('close')), \
                mock.patch.object(self.w, 'tick', return_value={'seen': {}}), mock.patch.object(self.w, 'keep_playbook'), \
                mock.patch.object(self.w, 'save'), mock.patch.object(self.w, 'dry', return_value=False), \
                mock.patch('sys.argv', ['watchdog', '--once', '--panel']), mock.patch('builtins.print'):
            self.w.main()
        self.assertEqual(order, ['read', 'close'])

    def test_dispatcher_outage_can_still_escalate(self):
        self.problems.return_value = ({'dispatcher:ambiguous': ('idle', 'duplicate')}, None)
        for _ in range(4):
            self.w.tick(self.state)
            self.now.return_value += self.w.RESEND_S
        self.assertEqual(self.state['alerts'], ['duplicate'])
