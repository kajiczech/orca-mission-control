"""The phase of an item follows its PR, and each phase change is remembered."""
import os
import tempfile
import threading
import unittest
from unittest import mock

from lib import atomic, collect, config, gh, phases


class ReadPrs(unittest.TestCase):
    def test_projects_are_read_side_by_side_and_one_failure_stays_one(self):
        both = threading.Barrier(2, timeout=5)  # breaks when one read waits for the other

        def state(number, repo):
            if number == 3:
                raise gh.GhError('down')
            both.wait()
            return {'state': 'OPEN'}
        found, errors = [mock.Mock(id=name) for name in ('A', 'B')], {}
        found[0].board.items, found[1].board.items = [{'PR': '#1 #3'}], [{'PR': '#2'}]
        with mock.patch.object(gh, 'pr_state', side_effect=state):
            prs = collect.read_prs(found, errors)
        self.assertEqual(prs, {'A': [{'number': 1, 'state': 'OPEN'}], 'B': [{'number': 2, 'state': 'OPEN'}]})
        self.assertEqual(errors, {'pr:3': 'down'})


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
    def test_a_test_copy_reads_the_record_of_the_real_home_and_leaves_it(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'seen.json')
            seen = {'P|a': {'phase': 'REVIEW', 'since': '2026-12-14 10:00'}}
            atomic.write_json(path, seen)
            item = {'Item': 'a', '_phase': {'phase': 'REVIEW', 'side': None}}
            new = {'Item': 'b', '_phase': {'phase': 'REVIEW', 'side': None}}
            with mock.patch.object(config, 'BOARDS_HOME', '/another/home'):
                found = collect.phase_changes([('P', item), ('P', new)], path, '2026-12-14 11:00')
            self.assertEqual(found, {('P', 'a'): '2026-12-14 10:00', ('P', 'b'): None})
            self.assertEqual(atomic.read_json(path), seen)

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
