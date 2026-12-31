"""The Needs-you list: one entry per item, stable ids, and what removes an entry."""
import unittest
from unittest import mock

from lib import collect, needs, phases


class NeedsList(unittest.TestCase):
    ITEM = {'Item': 'promo', 'PR': '#43', 'Issues': 'SHOP-7', 'Waiting for': 'try the redeem page',
            '_phase': phases.parse('OWNER_TRY')}

    def build(self, rows=()):
        entries = [needs.phase_entry('P', self.ITEM, '2026-12-14 12:00')]
        entries.append(needs.release_entry('P', 'promo', 43, {'state': 'failed', 'url': 'https://x/runs/9', 'run_id': 9}))
        entries += needs.ask_entries('P', list(rows))
        return needs.merge(entries, needs.resolved_ids(list(rows)))

    def test_one_entry_per_item(self):
        merged = self.build(rows=[{'time': 't', 'item': 'promo', 'ask': 'pick a reviewer'}])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]['kind'], 'phase')
        self.assertEqual(len(merged[0]['ids']), 3)
        self.assertTrue(merged[0]['test'])

    def test_stable_ids(self):
        self.assertEqual([e['ids'] for e in self.build()], [e['ids'] for e in self.build()])

    def test_resolve_removes_only_that_entry(self):
        rows = [{'resolved': self.build()[0]['id']}]
        merged = self.build(rows=rows)
        self.assertEqual([e['kind'] for e in merged], ['deploy_failed'])
        self.assertEqual(merged[0]['link'], 'https://x/runs/9')

    def test_new_round_comes_back(self):
        def request(phase='BUILDING BLOCKED_OWNER', since='2026-12-14 12:00', question='Which queue?'):
            return needs.phase_entry('P', {'Item': 'a', '_phase': phases.parse(phase), 'Waiting for': question}, since)['id']
        rounds = [request(), request(since='2026-12-15 09:00'), request('MANUAL_TEST BLOCKED_OWNER'), request(question='Which name?')]
        self.assertEqual(len(set(rounds)), 4)

    def test_resolved_ask_and_released_deploy(self):
        rows = [{'time': 't', 'item': None, 'ask': 'renew the token', 'id': 'ask:token'}, {'resolved': 'ask:token'}]
        self.assertFalse(any(e['kind'] == 'ask' for e in self.build(rows=rows)))
        self.assertIsNone(needs.release_entry('P', 'promo', 1, {'state': 'released', 'url': 'u'}))
        self.assertIsNone(needs.release_entry('P', 'promo', 1, {'state': 'approval', 'url': 'u', 'run_id': 9}))

    def test_an_ask_about_a_write_kind_ends_when_the_kind_is_on(self):
        rows = [{'id': f'write-off:{name}', 'ask': 'x'} for name in ('push', 'merge', '0a1b2c3d4e')] + [{'id': 'ask:x', 'ask': 'x'}]
        self.assertEqual(needs.settled_write_asks(rows, {'push': True, 'merge': False}),
                         {'write-off:push', 'write-off:0a1b2c3d4e'})

    def test_a_gate_passed_in_this_phase_answers_the_request(self):
        def shown(verdict, at, phase='OWNER_TRY', step='OWNER_TRY', event=''):
            item = {**self.ITEM, 'Last event': event, '_phase': phases.parse(phase), '_gates': {step: {'last': verdict, 'time': at}}}
            return needs.phase_entry('P', item, '2026-12-14 12:00') is not None
        self.assertFalse(shown('PASS', '2026-12-14 12:00'))
        self.assertTrue(shown('PASS', '2026-12-14 11:59'))
        self.assertTrue(shown('FAIL', '2026-12-14 13:00'))
        self.assertFalse(shown('PASS', '2026-12-14 13:00', 'SIGNOFF_OWNER', 'SIGNOFF'))
        self.assertTrue(shown('PASS', '2026-12-14 13:00', event='2026-12-14 15:00 a second plan'))

    def test_an_ask_written_just_before_its_row_stays(self):
        rows = [{'time': '2026-12-22 10:10', 'item': 'a', 'ask': 'add the label'}]
        for since, count in (('2026-12-22 10:11', 1), ('2026-12-22 10:20', 1), ('2026-12-22 10:21', 0)):
            self.assertEqual(len(needs.ask_entries('P', rows, {'a': since})), count, since)

    def test_ask_hidden_after_phase_moved_on(self):
        rows = [{'time': '2026-12-14 11:30', 'item': 'a', 'ask': 'choose'}, {'time': '2026-12-14 12:30', 'item': 'a', 'ask': 'new question'}]
        shown = [e['text'] for e in needs.ask_entries('P', rows, {'a': '2026-12-14 12:00'})]
        self.assertEqual(shown, ['new question'])

    def test_an_ask_names_the_step_of_the_board_not_of_github(self):
        item = {'Item': 'a', 'PR': '#1', 'Phase': 'SHEPHERD', '_phase': phases.parse('SHEPHERD'), '_path': None}
        collect.phase_from_prs(item, {1: {'state': 'MERGED'}})
        self.assertEqual(item['_phase']['phase'], 'SHIP_CHECK')
        ask = {'time': '2026-12-22 10:00', 'item': 'a', 'ask': 'Turn the flag on?', 'for_phase': 'SHEPHERD'}
        data = {'projects': [{'id': 'P', 'name': 'P', 'items': [item], 'prs': []}]}
        with mock.patch.object(collect, 'needs_rows', return_value=[('P', ask)]), \
                mock.patch.object(collect, 'phase_changes', return_value={}):
            self.assertEqual([n['text'] for n in collect.build_needs(data, [])], ['Turn the flag on?'])


if __name__ == '__main__':
    unittest.main()
