"""Unit tests for the pure decisions: phases, label and queue, cleanup selection, the Needs-you list, board parsing.

Run: python3 -m unittest discover -s bin/tests"""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
from lib import autopilot, collect, config, gh, needs, phases, projects, shipping, usage  # noqa: E402

GATE_FILES = ['.github/gate/', 'ci/example_gate.py']
APPROVAL = {'mode': 'BOT_THEN_LABEL', 'label': 'self-approve', 'protected_paths': list(shipping.DEFAULT_PROTECTED),
            'gate_files': GATE_FILES}
HEAD = 'a' * 40


def facts(**changes):
    base = {'number': 42, 'state': 'OPEN', 'draft': False, 'head': HEAD, 'review_decision': 'REVIEW_REQUIRED',
            'merge_state': 'BLOCKED', 'in_queue': False, 'labels': [], 'unresolved_threads': 0,
            'checks': [{'name': 'Quality', 'bucket': 'pass'}, {'name': 'e2e', 'bucket': 'skipping'}],
            'files': ['app/orders/views.py']}
    return {**base, **changes}


ITEM = {'Item': 'fix', '_phase': phases.parse('PUSHED')}
REVIEW_PASS = [{'item': 'fix', 'step': 'REVIEW', 'verdict': 'PASS', 'head': HEAD[:10]}]


def decide(f, gates=REVIEW_PASS, label_ok=True, merge_ok=True, item=ITEM, human=None, settings=APPROVAL, verdict=None):
    return shipping.decide(f, item, gates, label_ok, merge_ok, settings, human, verdict)


class OwnerTryGatesQueue(unittest.TestCase):
    """An approved, green PR must not queue before OWNER_TRY."""
    def approved(self):
        return facts(review_decision='APPROVED', merge_state='CLEAN', labels=['self-approve'])

    def test_always_without_try_blocks_queue(self):
        found = decide(self.approved(), human='always')
        self.assertIsNone(found['action'])
        self.assertTrue(any('OWNER_TRY' in b for b in found['queue_blockers']))

    def test_always_with_pass_queues(self):
        gates = REVIEW_PASS + [{'item': 'fix', 'step': 'OWNER_TRY', 'verdict': 'PASS'}]
        self.assertEqual(decide(self.approved(), gates=gates, human='always')['action'], 'merge')

    def test_always_skip_needs_the_owner(self):
        skip = lambda why: REVIEW_PASS + [{'item': 'fix', 'step': 'OWNER_TRY', 'verdict': 'SKIP', 'reason': why}]
        self.assertIsNone(decide(self.approved(), gates=skip('dispatcher: no UI risk'), human='always')['action'])
        self.assertEqual(decide(self.approved(), gates=skip('owner said skip'), human='always')['action'], 'merge')

    def test_open_try_blocks_queue_for_any_default(self):
        gates = REVIEW_PASS + [{'item': 'fix', 'step': 'OWNER_TRY', 'verdict': 'FAIL'}]
        self.assertIsNone(decide(self.approved(), gates=gates, human='when_unsure')['action'])


class LabelAndQueue(unittest.TestCase):
    def test_all_green_labels(self):
        found = decide(facts())
        self.assertEqual(found['action'], 'label')
        self.assertEqual(found['label_blockers'], [])

    def test_gate_file_blocks_label(self):
        found = decide(facts(files=['.github/gate/guard.cjs']))
        self.assertIsNone(found['action'])
        self.assertIn('approval-gate file: .github/gate/guard.cjs', found['label_blockers'])

    def test_exact_gate_file_outside_github_blocks_label(self):
        found = decide(facts(files=['ci/example_gate.py']))
        self.assertIsNone(found['action'])

    def test_infra_file_blocks_label(self):
        found = decide(facts(files=['apps/x.py', 'infra/terraform/zone/main.tf']))
        self.assertIn('protected path infra/: infra/terraform/zone/main.tf', found['label_blockers'])
        self.assertIsNone(found['action'])

    def test_payments_path_blocks_label(self):
        self.assertIsNone(decide(facts(files=['app/payments/views.py']))['action'])
        self.assertIsNone(decide(facts(files=['widgets/subscription-demo/x.ts']))['action'])

    def test_review_pass_must_be_on_the_head(self):
        self.assertIsNone(decide(facts(), gates=[{'item': 'fix', 'step': 'REVIEW', 'verdict': 'PASS', 'head': 'abcdef1234'}])['action'])
        self.assertIsNone(decide(facts(), gates=[{'item': 'fix', 'step': 'REVIEW', 'verdict': 'PASS'}])['action'])
        later_fail = REVIEW_PASS + [{'item': 'fix', 'step': 'REVIEW', 'verdict': 'FAIL', 'head': HEAD}]
        self.assertIsNone(decide(facts(), gates=later_fail)['action'])

    def test_ci_draft_threads_block(self):
        self.assertIsNone(decide(facts(checks=[{'name': 'Quality', 'bucket': 'pending'}]))['action'])
        self.assertIsNone(decide(facts(checks=[{'name': 'Quality', 'bucket': 'fail'}]))['action'])
        self.assertIsNone(decide(facts(checks=[]))['action'])
        self.assertIsNone(decide(facts(draft=True))['action'])
        self.assertIsNone(decide(facts(unresolved_threads=1))['action'])

    def test_label_not_allowed(self):
        found = decide(facts(), label_ok=False)
        self.assertIsNone(found['action'])
        self.assertTrue(found['label_blockers'][0].startswith('label not allowed'))

    def test_owner_hold_blocks_label(self):
        item = {'Item': 'fix', '_phase': phases.parse('SIGNOFF_OWNER')}
        self.assertIsNone(decide(facts(), item=item)['action'])
        owner_try_fail = REVIEW_PASS + [{'item': 'fix', 'step': 'OWNER_TRY', 'verdict': 'FAIL'}]
        self.assertIsNone(decide(facts(), gates=owner_try_fail)['action'])

    def test_labelled_and_approved_queues(self):
        found = decide(facts(labels=['self-approve'], review_decision='APPROVED', merge_state='CLEAN'))
        self.assertEqual(found['action'], 'merge')

    def test_labelled_waits_for_approval(self):
        self.assertIsNone(decide(facts(labels=['self-approve']))['action'])

    def test_human_approved_gate_file_pr_queues_without_label(self):
        found = decide(facts(files=['.github/workflows/deploy.yaml', 'infra/terraform/x.tf'],
                             review_decision='APPROVED', merge_state='CLEAN'), label_ok=False, gates=[])
        self.assertEqual(found['action'], 'merge')

    def test_queue_needs_merge_queue_allowed_green_and_mergeable(self):
        approved = dict(labels=['self-approve'], review_decision='APPROVED', merge_state='CLEAN')
        self.assertIsNone(decide(facts(**approved), merge_ok=False)['action'])
        self.assertIsNone(decide(facts(**{**approved, 'merge_state': 'BLOCKED'}))['action'])
        self.assertIsNone(decide(facts(**approved, in_queue=True))['action'])
        self.assertIsNone(decide(facts(**{**approved, 'checks': [{'name': 'Quality', 'bucket': 'fail'}]}))['action'])
        self.assertIsNone(decide(facts(**approved, unresolved_threads=2))['action'])


class CleanupSelection(unittest.TestCase):
    PATH = '/w/alice-shop-1-x'

    def pr(self, state, branch='alice/shop-1-x'):
        return {'state': state, 'headRefName': branch, 'headRefOid': HEAD}

    def test_open_pr_is_left_alone(self):
        self.assertEqual(autopilot.select_cleanup([1, 2], [self.pr('MERGED'), self.pr('OPEN', 'infra')], self.PATH,
                                                  'alice/shop-1-x', []), (None, None))

    def test_merged_frees_the_branch_pr(self):
        verdict, pr = autopilot.select_cleanup([1, 2], [self.pr('MERGED', 'other'), self.pr('CLOSED')], self.PATH,
                                               'alice/shop-1-x', [])
        self.assertEqual((verdict, pr['number'], pr['state']), ('free', 2, 'CLOSED'))

    def test_waits_for_running_worker_and_failed_reads(self):
        self.assertEqual(autopilot.select_cleanup([1], [self.pr('MERGED')], self.PATH, 'alice/shop-1-x', ['ctx_1'])[0], 'wait')
        self.assertEqual(autopilot.select_cleanup([1], [None], self.PATH, 'alice/shop-1-x', []), ('wait', 'GitHub read failed'))

    def test_pr_of_another_branch_never_frees(self):
        self.assertEqual(autopilot.select_cleanup([1], [self.pr('MERGED', 'other')], self.PATH, 'alice/shop-1-x', [])[0], 'wait')

    def test_no_workspace(self):
        self.assertEqual(autopilot.select_cleanup([1], [self.pr('MERGED')], None, None, [])[0], 'gone')

    def test_stacks_and_slot(self):
        stacks = [{'name': 'pa1', 'compose': True, 'folder': self.PATH + '/apps/be'},
                  {'name': 'other', 'compose': True, 'folder': '/w/alice-shop-1-xy'},
                  {'name': 'review2', 'compose': True, 'folder': '/w/review-9'},
                  {'name': 'mcp', 'compose': False, 'folder': ''}]
        self.assertEqual(autopilot.stacks_to_stop(stacks, self.PATH, None), ['pa1'])
        self.assertEqual(autopilot.stacks_to_stop(stacks, '/w/review-9', 2), ['review2'])
        self.assertEqual(autopilot.review_slot({'Ports': 'slot 1 (9210-9219)'}), 1)
        self.assertEqual(autopilot.review_slot({'Ports': 'web 9231'}), 3)


class NeedsList(unittest.TestCase):
    ITEM = {'Item': 'promo', 'PR': '#43', 'Issues': 'SHOP-7', 'Waiting for': 'try the redeem page',
            '_phase': phases.parse('OWNER_TRY'), '_round': 4}

    def build(self, rows=(), legacy=()):
        entries = [needs.phase_entry('P', self.ITEM)]
        entries.append(needs.release_entry('P', 'promo', 43, {'state': 'failed', 'url': 'https://x/runs/9', 'run_id': 9}))
        entries += needs.ask_entries('P', list(rows))
        entries += needs.legacy_entries(list(legacy), [('P', self.ITEM)])
        return needs.merge(entries, needs.resolved_ids(list(rows)))

    def test_one_entry_per_item(self):
        merged = self.build(rows=[{'time': 't', 'item': 'promo', 'ask': 'pick a reviewer'}],
                            legacy=['- Approve #43 deploy'])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]['kind'], 'phase')
        self.assertEqual(len(merged[0]['ids']), 4)
        self.assertTrue(merged[0]['test'])
        self.assertFalse(merged[0]['legacy'])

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

    def test_legacy_line_without_item_stays_alone(self):
        merged = self.build(legacy=['- Ask about the sample shipping rates', '- (none)'])
        legacy = [e for e in merged if e['legacy']]
        self.assertEqual(len(legacy), 1)
        self.assertIsNone(legacy[0]['item'])

    def test_resolved_ask_and_released_deploy(self):
        rows = [{'time': 't', 'item': None, 'ask': 'renew the token', 'id': 'ask:token'}, {'resolved': 'ask:token'}]
        self.assertFalse(any(e['kind'] == 'ask' for e in self.build(rows=rows)))
        self.assertIsNone(needs.release_entry('P', 'promo', 1, {'state': 'released', 'url': 'u'}))
        self.assertIsNone(needs.release_entry('P', 'promo', 1, {'state': 'approval', 'url': 'u', 'run_id': 9}))


class BoardAndUsage(unittest.TestCase):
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

    def test_decision_line_allows_label(self):
        class Fake:
            id = 'P'
            board = projects.Board(self.BOARD)

            def allows(self, key):
                return False
        self.assertTrue(shipping.allowed(Fake(), 43, APPROVAL))
        self.assertFalse(shipping.allowed(Fake(), 45, APPROVAL))

    def test_front_matter(self):
        text = '---\nstatus: ACTIVE\norca_run: run_ab12   # note\nallow:\n  self_approve_label: true   # x\n  merge_queue: false\n---\n'
        found = projects.front_matter(text)
        self.assertEqual(found['orca_run'], 'run_ab12')
        self.assertEqual(found['allow'], {'self_approve_label': 'true', 'merge_queue': 'false'})

    def test_usage(self):
        lines = ['x', '  ➜ shop git:(main) | Sonnet 5.5 $65.57 5h 23% 7d 82%   ✔ Update installed', '  ⏵⏵ auto mode on']
        self.assertEqual(usage.parse(lines), {'five_hour': 23, 'seven_day': 82})
        self.assertIsNone(usage.parse(['nothing here']))
        self.assertTrue(usage.cap_state(92, False))
        self.assertTrue(usage.cap_state(85, True))
        self.assertFalse(usage.cap_state(85, False))
        self.assertFalse(usage.cap_state(79, True))


if __name__ == '__main__':
    unittest.main()


class PhaseFromPrs(unittest.TestCase):
    def item(self, phase):
        from lib import phases
        return {'PR': '#46', 'Phase': phase, '_phase': phases.parse(phase)}

    def test_queue_and_merge_move_a_lagging_phase_forward(self):
        from lib import collect
        queued = self.item('SHEPHERD (CI)')
        collect.phase_from_prs(queued, {46: {'state': 'OPEN', 'isInMergeQueue': True}})
        self.assertEqual(queued['_phase']['phase'], 'QUEUE')
        merged = self.item('QUEUE')
        collect.phase_from_prs(merged, {46: {'state': 'MERGED'}})
        self.assertEqual(merged['_phase']['phase'], 'SHIP_CHECK')

    def test_never_moves_back_or_without_facts(self):
        from lib import collect
        done = self.item('DONE')
        collect.phase_from_prs(done, {46: {'state': 'MERGED'}})
        self.assertEqual(done['Phase'], 'DONE')
        building = self.item('BUILDING')
        collect.phase_from_prs(building, {46: {'state': 'OPEN', 'isInMergeQueue': False}})
        self.assertEqual(building['Phase'], 'BUILDING')



class AgentsIdle(unittest.TestCase):
    def run_with(self, terms):
        from unittest import mock
        from lib import autopilot
        with mock.patch.object(autopilot.orca, 'terminals', return_value=terms):
            return autopilot.agents_idle('/w/item', now_ms=10_000_000)

    def test_all_quiet_terminals_are_idle(self):
        self.assertTrue(self.run_with([{'worktreePath': '/w/item', 'lastOutputAt': 10_000_000 - 31 * 60_000}]))

    def test_one_recent_terminal_keeps_the_workspace(self):
        self.assertFalse(self.run_with([{'worktreePath': '/w/item', 'lastOutputAt': 10_000_000 - 31 * 60_000},
                                        {'worktreePath': '/w/item', 'lastOutputAt': 10_000_000 - 5 * 60_000}]))

    def test_other_workspaces_and_no_terminals_do_not_count(self):
        self.assertFalse(self.run_with([{'worktreePath': '/w/item-2', 'lastOutputAt': 0}]))


class AskAnsweredByPhaseChange(unittest.TestCase):
    def test_ask_hidden_after_phase_moved_on(self):
        from lib import needs
        rows = [{'time': '2026-12-14 11:50', 'item': 'a', 'ask': 'choose'}, {'time': '2026-12-14 12:30', 'item': 'a', 'ask': 'new question'}]
        shown = [e['text'] for e in needs.ask_entries('P', rows, {'a': '2026-12-14 12:00'})]
        self.assertEqual(shown, ['new question'])

    def test_phase_changes_records_only_seen_changes(self):
        from lib import collect
        with tempfile.TemporaryDirectory() as d:
            path = f'{d}/seen.json'
            item = {'Item': 'a', '_phase': {'phase': 'SIGNOFF', 'side': None}}
            self.assertEqual(collect.phase_changes([('P', item)], path, '2026-12-14 10:00'), {('P', 'a'): None})
            self.assertEqual(collect.phase_changes([('P', item)], path, '2026-12-14 10:30'), {('P', 'a'): None})
            item['_phase'] = {'phase': 'BUILDING', 'side': None}
            self.assertEqual(collect.phase_changes([('P', item)], path, '2026-12-14 11:00'), {('P', 'a'): '2026-12-14 11:00'})


class TerminalIdle(unittest.TestCase):
    def test_agent_state_beats_terminal_title_or_silence(self):
        from lib import autopilot
        now = 10_000_000
        term = {'title': '✳ SHOP-1', 'agentIdentity': 'example', 'lastOutputAt': now - 31 * 60_000}
        with mock.patch.object(autopilot.orca, 'terminal_agent_state', return_value='working') as state:
            self.assertFalse(autopilot.terminal_idle(term, now))
            state.return_value = 'done'
            self.assertTrue(autopilot.terminal_idle(term, now))
            term['lastOutputAt'] = now - 30_000
            self.assertFalse(autopilot.terminal_idle(term, now))


class ReviewsIntakeStale(unittest.TestCase):
    def keys(self, log, now):
        from lib import selfcheck
        return [k for k in selfcheck.findings({'projects': [{'id': 'REVIEWS', 'items': [], 'workers': [], 'log': log}]}, now)]

    def test_stale_intake_alarms(self):
        import time
        now = time.mktime(time.strptime('2026-12-15 18:30', '%Y-%m-%d %H:%M'))
        self.assertEqual(self.keys(['- 2026-12-11 17:15 intake'], now), ['reviews-intake:REVIEWS'])
        self.assertEqual(self.keys(['- 2026-12-15 17:45 intake'], now), [])


class DispatcherState(unittest.TestCase):
    def setUp(self):
        from tests.test_phases import load_script
        self.watchdog = load_script('watchdog')
        self.term = dict(title=config.TITLES['dispatcher'], connected=True, worktreePath=config.HOME,
                         agentIdentity='example', handle='dispatcher', tabId='tab', leafId='leaf')
        self.row = dict(agent='example', state='done', kind='terminal', paneKey='tab:leaf')
        patch = self.enterContext
        patch(mock.patch.object(config, 'dispatcher_handle', return_value='dispatcher'))
        self.terminals = patch(mock.patch.object(self.watchdog.orca, 'terminals', return_value=[self.term]))
        self.call = patch(mock.patch.object(self.watchdog.orca, 'call', return_value={'agents': [self.row]}))
        self.waiting = patch(mock.patch.object(self.watchdog, 'waiter_running', return_value=False))

    def test_only_exact_done_pane_without_waiter_is_ready(self):
        check = self.watchdog.dispatcher_problems
        self.assertEqual(check()[1], 'dispatcher')
        self.waiting.return_value = True
        self.assertIsNone(check()[1])
        self.waiting.return_value = False
        for changes in (dict(state='working'), dict(state='blocked'), dict(state='waiting'), dict(paneKey='other'),
                        dict(kind='chat'), dict(agent='other')):
            with self.subTest(changes=changes), mock.patch.dict(self.row, changes):
                self.assertIsNone(check()[1])
        self.call.return_value['truncated'] = True
        self.assertIsNone(check()[1])

    def test_autopilot_buffers_updates_while_dispatcher_waits_for_input(self):
        autopilot = self.watchdog.autopilot
        t = mock.Mock(tells=['update'], lines=[], state=mock.Mock(pending_tells=[]))
        with mock.patch.object(autopilot.orca, 'send') as send:
            self.row['state'] = 'waiting'
            autopilot.send_tells(t)
            send.assert_not_called()
            self.assertEqual(t.state.pending_tells, ['update'])
            self.row['state'] = 'done'
            t.tells = []
            autopilot.send_tells(t)
            send.assert_called_once()
            self.assertFalse(t.state.pending_tells)

    def test_cleanup_keeps_any_agent_workspace(self):
        with self.assertRaises(self.watchdog.orca.OrcaError):
            self.watchdog.orca.worktree_rm(config.HOME)
        self.call.assert_called_once_with('agent', 'list', '--worktree', 'path:' + config.HOME)

    def test_shell_or_duplicate_never_receives_commands(self):
        self.term['agentIdentity'] = None
        self.assertIsNone(self.watchdog.dispatcher_problems()[1])
        self.assertFalse(self.watchdog.restart_dispatcher())
        self.terminals.return_value *= 2
        self.assertFalse(self.watchdog.restart_dispatcher())
        self.call.assert_not_called()

    def test_missed_alert_retries_when_agent_finishes(self):
        w = self.watchdog
        def problems():
            found, handle = w.dispatcher_problems()
            found['finished:one'] = ('finished', 'Check the finished worker')
            return found, handle

        with mock.patch.object(w, 'problems', side_effect=problems), \
                mock.patch.object(w.autopilot, 'State', return_value=mock.Mock(cap_on=False)), \
                mock.patch.object(w.orca, 'send') as send, mock.patch.object(w, 'dry', return_value=False):
            self.row['state'] = 'working'
            state = w.tick({})
            state['seen']['finished:one']['first'] -= 300
            w.tick(state)
            send.assert_not_called()
            self.row['state'] = 'done'
            w.tick(state)
            self.assertIn('Check the finished worker', send.call_args.args[1])
            self.assertFalse(state['seen']['finished:one']['pending'])

    def test_automatic_tick_respects_usage_cap_and_dry_run(self):
        w = self.watchdog
        with mock.patch.object(w, 'problems', side_effect=w.dispatcher_problems), \
                mock.patch.object(w.autopilot, 'State') as state, mock.patch.object(w.orca, 'send') as send, \
                mock.patch.object(w, 'dry', return_value=False) as dry:
            state.return_value.cap_on = True
            w.tick({})
            state.return_value.cap_on = False
            dry.return_value = True
            w.tick({})
            send.assert_not_called()
            dry.return_value = False
            w.tick({})
            send.assert_called_once()
            self.assertIn('next Mission Control tick', send.call_args.args[1])


class ApprovalFromConfig(unittest.TestCase):
    def use(self, extra):
        home = tempfile.mkdtemp()
        base = open(os.path.join(config.PLUGIN, 'bin', 'testing', 'home_config.toml')).read()
        open(os.path.join(home, 'config.toml'), 'w').write(base.replace('label = "self-approve"\n', '') + extra)
        patcher = mock.patch.object(config, 'load', return_value=config.load(home))
        patcher.start()
        self.addCleanup(patcher.stop)

    def project(self, allow='true', repo=None):
        p = mock.Mock(id='P', repo_id=repo)
        p.allows = lambda key: allow == 'true'
        p.board.decisions.return_value = []
        return p

    def test_short_pr_never_inherits_a_longer_pr_decision(self):
        project = self.project(allow='false')
        project.board.decisions.return_value = ['#123 self-approve']
        settings = {'mode': 'BOT_THEN_LABEL', 'label': 'self-approve'}
        self.assertFalse(shipping.allowed(project, 12, settings))
        self.assertTrue(shipping.allowed(project, 123, settings))
        self.assertEqual(needs.match_items('Check #12', [('P', {'PR': '#123'})]), [])

    def test_mode_human_never_labels(self):
        self.use('')
        settings = shipping.approval()
        self.assertEqual(settings['mode'], 'HUMAN')
        self.assertFalse(shipping.allowed(self.project(), 7, settings))
        found = decide(facts(), label_ok=False, settings=settings)
        self.assertIsNone(found['action'])
        self.assertIn('approval mode is HUMAN', found['label_blockers'][0])

    def test_protected_path_blocks_label(self):
        settings = {**APPROVAL, 'protected_paths': ['deploy/']}
        found = decide(facts(files=['deploy/prod.yaml']), settings=settings)
        self.assertIsNone(found['action'])
        self.assertIn('protected path deploy/: deploy/prod.yaml', found['label_blockers'])

    def test_money_pattern_is_default_protected(self):
        self.assertIsNone(decide(facts(files=['app/billing/charge.py']), settings={**APPROVAL, 'protected_paths': []})['action'])
        self.assertEqual(shipping.approval.__defaults__, (None,))
        self.assertEqual(list(shipping.DEFAULT_PROTECTED), ['infra/', '.github/'])

    def test_queue_after_human_approval_in_human_mode(self):
        human = {**APPROVAL, 'mode': 'HUMAN', 'label': ''}
        found = decide(facts(review_decision='APPROVED', merge_state='CLEAN'), label_ok=False, gates=[], settings=human)
        self.assertEqual(found['action'], 'merge')

    def test_graphql_names_the_pr_repo(self):
        pr = {'title': 't', 'url': 'u', 'state': 'OPEN', 'isDraft': False, 'headRefOid': 'abc', 'headRefName': 'b',
              'reviewDecision': None, 'isInMergeQueue': False, 'mergeQueueEntry': None, 'mergeCommit': None,
              'files': {'nodes': []}, 'commits': {'nodes': []}}
        with mock.patch.object(gh.proc, 'run', return_value=mock.Mock(
                returncode=0, stdout=json.dumps({'data': {'repository': {'pullRequest': pr}}}))) as run:
            found = gh.pr_state(7, 'acme/docs')
        argv = run.call_args[0][0]
        self.assertIn('o=acme', argv)
        self.assertIn('r=docs', argv)
        self.assertEqual(argv[argv.index('o=acme') - 1], '-f')
        self.assertEqual(found['repo'], 'acme/docs')
        self.assertEqual(found['number'], 7)  # release_state reads the files of a long PR by its number

    def test_graphql_empty_output_is_a_gh_error(self):
        with mock.patch.object(gh.proc, 'run', return_value=mock.Mock(returncode=0, stdout='')):
            with self.assertRaises(gh.GhError):
                gh.graphql('query { viewer { login } }')

    def test_approval_override_per_repo(self):
        second = """
[[repos]]
id = "docs"
github = "acme/docs"
checkout = "~/src/docs"
base = "main"
orca_repo = "docs"
workspaces_root = "~/orca/workspaces/docs"

[repos.areas.approval]
skill = "approval-bot"

[repos.areas.approval.settings]
mode = "BOT_THEN_LABEL"
label = "bot-ok"
"""
        self.use(second)
        self.assertEqual(shipping.approval('shop')['mode'], 'HUMAN')
        self.assertEqual(shipping.approval('docs')['label'], 'bot-ok')
        self.assertTrue(shipping.allowed(self.project(repo='docs'), 7, shipping.approval('docs')))

    def test_bot_verdict_read_through_approval_area(self):
        with mock.patch.object(collect.areas, 'call', return_value={'state': 'LOCKED'}) as call:
            verdict = collect.approval_verdict('shop', 7, {'bot': {'login': 'review-bot[bot]'}})
        call.assert_called_once_with('approval', 'verdict', 7, repo_id='shop')
        self.assertEqual(verdict, 'LOCKED')
        self.assertIsNone(collect.approval_verdict('shop', 7, {}))
        self.assertIn('the review bot is reviewing (lock review)', decide(facts(), verdict='LOCKED')['label_blockers'])
        with mock.patch.object(collect.areas, 'call', side_effect=collect.areas.AreaUnavailable('x')):
            self.assertEqual(collect.approval_verdict('shop', 7, {'bot': {'login': 'x'}}), 'UNAVAILABLE')
