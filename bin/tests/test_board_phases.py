"""The phase of an item follows its PR, and each phase change is remembered."""
import tempfile
import unittest

from lib import collect, phases


class PhaseFromPrs(unittest.TestCase):
    def item(self, phase):
        return {'PR': '#46', 'Phase': phase, '_phase': phases.parse(phase)}

    def test_queue_and_merge_move_a_lagging_phase_forward(self):
        queued = self.item('SHEPHERD (CI)')
        collect.phase_from_prs(queued, {46: {'state': 'OPEN', 'isInMergeQueue': True}})
        self.assertEqual(queued['_phase']['phase'], 'QUEUE')
        merged = self.item('QUEUE')
        collect.phase_from_prs(merged, {46: {'state': 'MERGED'}})
        self.assertEqual(merged['_phase']['phase'], 'SHIP_CHECK')

    def test_never_moves_back_or_without_facts(self):
        done = self.item('DONE')
        collect.phase_from_prs(done, {46: {'state': 'MERGED'}})
        self.assertEqual(done['Phase'], 'DONE')
        building = self.item('BUILDING')
        collect.phase_from_prs(building, {46: {'state': 'OPEN', 'isInMergeQueue': False}})
        self.assertEqual(building['Phase'], 'BUILDING')


class PhaseChanges(unittest.TestCase):
    def test_phase_changes_records_only_seen_changes(self):
        with tempfile.TemporaryDirectory() as d:
            path = f'{d}/seen.json'
            item = {'Item': 'a', '_phase': {'phase': 'SIGNOFF', 'side': None}}
            self.assertEqual(collect.phase_changes([('P', item)], path, '2026-12-14 10:00'), {('P', 'a'): None})
            self.assertEqual(collect.phase_changes([('P', item)], path, '2026-12-14 10:30'), {('P', 'a'): None})
            item['_phase'] = {'phase': 'BUILDING', 'side': None}
            self.assertEqual(collect.phase_changes([('P', item)], path, '2026-12-14 11:00'), {('P', 'a'): '2026-12-14 11:00'})


if __name__ == '__main__':
    unittest.main()
