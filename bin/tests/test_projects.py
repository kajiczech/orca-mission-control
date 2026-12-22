"""Boards and WORKFLOW.md front matter."""
import tempfile
import unittest

from lib import projects


class BoardAndWorkflow(unittest.TestCase):
    BOARD = ('# x\n\n| Item | Ports | PR | Phase |\n|---|---|---|---|\n| a | slot 0 | #44 | READY |\n'
             '| b | - | #1 | BUILDING |\n\n## Decisions\n- 2026-12-11: #43 may take self-approve\n'
             '\n| Other | Table |\n|---|---|\n| x | y |\n\n## Log\n- one\n- two\n')

    def test_header_keyed_items_stop_at_table_end(self):
        board = projects.Board(self.BOARD)
        self.assertEqual([i['Item'] for i in board.items], ['a', 'b'])
        self.assertEqual(board.items[0]['Phase'], 'READY')
        self.assertEqual(board.log(), ['one', 'two'])

    def test_set_phase(self):
        with tempfile.TemporaryDirectory() as folder:
            path = f'{folder}/board.md'
            with open(path, 'w') as f:
                f.write(self.BOARD)
            self.assertTrue(projects.set_phase(path, 'a', 'DONE (PR merged)'))
            board = projects.Board.load(path)
            self.assertEqual(board.items[0]['Phase'], 'DONE (PR merged)')
            self.assertEqual(board.items[1]['Phase'], 'BUILDING')

    def test_front_matter(self):
        text = '---\nstatus: ACTIVE\norca_run: run_ab12   # note\nallow:\n  self_approve_label: true   # x\n  merge_queue: false\n---\n'
        found = projects.front_matter(text)
        self.assertEqual(found['orca_run'], 'run_ab12')
        self.assertEqual(found['allow'], {'self_approve_label': 'true', 'merge_queue': 'false'})


if __name__ == '__main__':
    unittest.main()
