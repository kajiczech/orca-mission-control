"""Direct feedback is item-scoped and does not imply a gate verdict."""
import io
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from lib import collect, config, critics, needs, orca, projects, workspaces
from tests.test_phases import BASE, load_script


class DirectUpdates(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(config, 'HOME', str(home)))
        self.enterContext(mock.patch.object(config, 'PROJECTS', str(home / 'projects')))
        self.enterContext(mock.patch.object(config, 'dry', return_value=False))
        (home / 'config.toml').write_text(BASE)
        (home / '.cache').mkdir()
        folder = home / 'projects' / 'P'
        folder.mkdir(parents=True)
        (folder / 'WORKFLOW.md').write_text('---\nstatus: ACTIVE\n---\n')
        self.board = folder / 'board.md'
        self.board.write_text('| Item | Phase | Waiting for | Last event |\n|---|---|---|---|\n'
                              '| cart | DESIGN | owner | old |\n\n## Log\n- old\n## Keep\n- keep\n')
        self.path = folder / 'needs.jsonl'
        projects.append_jsonl(self.path, {'item': 'cart', 'ask': 'Start?', 'id': 'ask:one'})
        projects.append_jsonl(self.path, {'item': 'other', 'ask': 'Start?', 'id': 'ask:two'})

    def update(self, *args):
        with mock.patch.object(sys, 'argv', ['mc-update', 'P', 'cart', '--waiting', 'agent',
                                             '--event', 'Owner requested another draft', *args]), \
             mock.patch.object(sys, 'stderr', io.StringIO()):
            load_script('mc-update').main()

    def test_row_and_log_together(self):
        self.update('--resolve', 'ask:one', '--phase', 'DESIGN')
        board = projects.Board.load(self.board)
        self.assertEqual(board.items[0]['Waiting for'], 'agent')
        self.assertTrue(board.log()[-1].endswith('cart: Owner requested another draft'))
        self.assertEqual(board.sections['Keep'], ['keep'])
        self.assertEqual(needs.resolved_ids(projects.read_jsonl(self.path)), {'ask:one'})
        self.assertFalse(self.path.with_name('gates.jsonl').exists())

    def test_an_ask_and_a_gate_go_with_the_row(self):
        with mock.patch('sys.stdout', new=io.StringIO()) as out:
            self.update('--phase', 'OWNER_TRY', '--ask', 'Try it', '--link', 'http://x', '--gate', 'REVIEW=PASS', '--head', 'abc1234')
        ask = projects.read_jsonl(self.path)[-1]
        self.assertEqual((ask['ask'], ask['link'], ask['for_phase']), ('Try it', 'http://x', 'OWNER_TRY'))
        self.assertEqual(out.getvalue().strip(), needs.ask_id('P', ask))
        gate = projects.read_jsonl(self.path.with_name('gates.jsonl'))
        self.assertEqual([(g['step'], g['round'], g['verdict'], g['head']) for g in gate], [('REVIEW', 1, 'PASS', 'abc1234')])

    def test_a_pinned_audit_passes_only_with_its_proven_run(self):
        Path(config.HOME, 'config.toml').write_text(BASE + '\n[models]\nAUDIT = { agent = "claude", model = "opus" }\n')
        config.load.cache_clear()
        with mock.patch.object(orca, 'worktrees', return_value=[]), \
                mock.patch.object(critics, 'newest_run', return_value={'claude-opus-5-5'}):
            with self.assertRaises(SystemExit):
                self.update('--gate', 'AUDIT=PASS')
            self.assertFalse(self.path.with_name('gates.jsonl').exists())
            self.update('--gate', 'AUDIT=FAIL')
            with mock.patch.object(workspaces, 'workspace_path', return_value='/work/cart'):
                self.update('--gate', 'AUDIT=PASS')
        self.assertEqual([g['verdict'] for g in projects.read_jsonl(self.path.with_name('gates.jsonl'))], ['FAIL', 'PASS'])

    def test_a_gate_that_no_reader_knows_changes_nothing(self):
        before = self.board.read_text()
        for args in (['--gate', 'REVIEW=ACCEPT', '--head', 'a'], ['--gate', 'REVIEW=PASS'], ['--gate', 'AUDIT=SKIP'], ['--gate', 'SHIP_CHECK=TODO'],
                     ['--link', 'http://x'], ['--head', 'a']):
            with self.assertRaises(SystemExit):
                self.update(*args)
        self.assertEqual(self.board.read_text(), before)
        self.assertFalse(self.path.with_name('gates.jsonl').exists())

    def test_unknown_id_other_item_bad_row_and_dry_run_change_nothing(self):
        before = self.board.read_text()
        for args in [('--resolve', 'ask:guess'), ('--resolve', 'ask:two'), ('--waiting', 'bad|cell'),
                     ('--phase', 'INVENTED')]:
            with self.assertRaises(SystemExit):
                self.update(*args)
        with mock.patch.object(config, 'dry', return_value=True), self.assertRaises(SystemExit):
            self.update()
        self.assertEqual(self.board.read_text(), before)
        self.assertFalse(needs.resolved_ids(projects.read_jsonl(self.path)))

    def test_phase_observed_late_does_not_hide_step_or_independent_decisions(self):
        rows = [{'id': 'trial', 'item': 'cart', 'ask': 'Try', 'for_phase': 'OWNER_TRY'},
                {'id': 'value', 'item': 'cart', 'ask': 'Pick', 'independent': True}]
        def shown(step):
            return needs.ask_entries('P', rows, {'cart': '2026-01-02 12:00'}, {'cart': step})
        entries = shown('OWNER_TRY')
        self.assertEqual([e['ids'] for e in needs.merge(entries, set())], [['trial'], ['value']])
        self.assertEqual([e['id'] for e in shown('BUILDING')], ['value'])
        self.assertEqual([e['id'] for e in needs.merge(entries, {'trial'})], ['value'])

    def test_same_id_on_another_board_stays_open(self):
        rows = [('P', {'id': 'decision', 'ask': 'First'}), ('P', {'resolved': 'decision'}),
                ('Q', {'id': 'decision', 'ask': 'Second'})]
        data = {'projects': [dict(id=pid, name=pid, items=[], prs=[]) for pid in ('P', 'Q')]}
        with mock.patch.object(collect, 'needs_rows', return_value=rows), \
             mock.patch.object(collect, 'phase_changes', return_value={}):
            self.assertEqual([e['text'] for e in collect.build_needs(data, [])], ['Second'])

    def test_a_chat_marks_its_item_without_copying_its_text(self):
        item = {'Item': 'cart', '_path': '/x/cart', '_phase': {'phase': 'DESIGN'}}
        worker = {'path': '/x/cart', 'title': 'cart: DESIGN'}
        data = [{'id': 'P', 'items': [item], 'workers': []}, {'id': 'Q', 'items': [], 'workers': [worker]}]
        session = {'worktreeId': 'repo::/x/cart', 'title': 'cart: DESIGN', 'state': 'done',
                   'lastAssistantMessage': 'private', 'updatedAt': int(time.time() * 1000) - 100}
        workspaces.match_dashboard_agents(data, [session])
        self.assertTrue(item['_session']['newer'])
        self.assertEqual(data[0]['workers'], [worker])
        self.assertEqual(data[1]['workers'], [])
        self.assertNotIn('private', str(data))

    def test_worker_title_is_an_exact_item_prefix(self):
        item = {'Item': 'ui', '_path': '/x/ui', '_phase': {'phase': 'DESIGN'}}
        worker = {'title': 'ui-polish: DESIGN', 'path': '/x/ui'}
        project = {'items': [item], 'workers': [worker]}
        workspaces.match_dashboard_agents([project], [])
        self.assertIsNone(worker['item'])
        project['items'].append(dict(item, Item='ui-polish'))
        workspaces.match_dashboard_agents([project], [])
        self.assertEqual(worker['item'], 'ui-polish')

    def test_ambiguous_or_unrelated_sessions_do_not_attach(self):
        item = {'Item': 'cart', '_path': '/x/cart', '_phase': {'phase': 'DESIGN'}}
        p = {'items': [item], 'workers': []}
        session = {'worktreeId': 'repo::/x/cart', 'title': 'cart: DESIGN', 'updatedAt': 999}
        workspaces.match_dashboard_agents([p], [dict(session, title='cart-new: DESIGN'),
                                                dict(session, worktreeId='repo::/y/cart')])
        self.assertNotIn('_session', item)
        workspaces.match_dashboard_agents([p, dict(p, items=[dict(item)])], [session])
        self.assertNotIn('_session', item)
