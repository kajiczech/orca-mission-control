"""The Needs-you list: one entry per item, stable ids, and what removes an entry."""
import unittest

from lib import needs, phases


class NeedsList(unittest.TestCase):
    ITEM = {'Item': 'promo', 'PR': '#43', 'Issues': 'SHOP-7', 'Waiting for': 'try the redeem page',
            '_phase': phases.parse('OWNER_TRY'), '_round': 4}

    def build(self, rows=()):
        entries = [needs.phase_entry('P', self.ITEM)]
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
        self.assertEqual(self.build()[0]['id'], 'phase:P:promo:OWNER_TRY:4')

    def test_resolve_removes_only_that_entry(self):
        rows = [{'resolved': 'phase:P:promo:OWNER_TRY:4'}]
        merged = self.build(rows=rows)
        self.assertEqual([e['kind'] for e in merged], ['deploy_failed'])
        self.assertEqual(merged[0]['link'], 'https://x/runs/9')

    def test_new_round_comes_back(self):
        rows = [{'resolved': 'phase:P:promo:OWNER_TRY:3'}]
        self.assertEqual(self.build(rows=rows)[0]['kind'], 'phase')

    def test_resolved_ask_and_released_deploy(self):
        rows = [{'time': 't', 'item': None, 'ask': 'renew the token', 'id': 'ask:token'}, {'resolved': 'ask:token'}]
        self.assertFalse(any(e['kind'] == 'ask' for e in self.build(rows=rows)))
        self.assertIsNone(needs.release_entry('P', 'promo', 1, {'state': 'released', 'url': 'u'}))
        self.assertIsNone(needs.release_entry('P', 'promo', 1, {'state': 'approval', 'url': 'u', 'run_id': 9}))

    def test_ask_hidden_after_phase_moved_on(self):
        rows = [{'time': '2026-12-14 11:50', 'item': 'a', 'ask': 'choose'}, {'time': '2026-12-14 12:30', 'item': 'a', 'ask': 'new question'}]
        shown = [e['text'] for e in needs.ask_entries('P', rows, {'a': '2026-12-14 12:00'})]
        self.assertEqual(shown, ['new question'])


if __name__ == '__main__':
    unittest.main()
