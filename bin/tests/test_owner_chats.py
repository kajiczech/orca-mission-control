"""The dispatcher gets the owner's words from every item chat, once the owner said them there."""
import io
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from lib import chats, config, orca, projects, workspaces
from tests.test_phases import BASE, load_script

NOW = int(time.time() * 1000)
BRIEF = 'You are working inside Orca, a multi-agent IDE. You are a dispatched worker.\nYour task ID is: task_1'
MAIL = '──── From: TERM_1 (term_1) (status) ────\nSubject: cart'


def owner(text):
    return {'kind': 'message', 'role': 'user', 'text': text}


def agent(text):
    return {'kind': 'message', 'role': 'assistant', 'text': text}


class Home(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(config, 'HOME', str(self.home)))
        self.enterContext(mock.patch.object(config, 'PROJECTS', str(self.home / 'projects')))
        self.enterContext(mock.patch.object(config, 'dry', return_value=False))
        (self.home / 'config.toml').write_text(BASE)
        folder = self.home / 'projects' / 'P'
        folder.mkdir(parents=True)
        (folder / 'WORKFLOW.md').write_text('---\nstatus: ACTIVE\n---\n')
        self.board = folder / 'board.md'
        self.items('| cart | feat/cart | BUILDING |')
        self.enterContext(mock.patch.object(orca, 'worktrees', return_value=[
            {'path': '/w/cart', 'branch': 'refs/heads/feat/cart'}, {'path': '/w/main', 'branch': 'refs/heads/main'}]))
        self.session = {'orcaSessionId': 's1', 'worktreeId': 'r::/w/cart', 'title': 'Clarify request', 'state': 'done',
                        'updatedAt': NOW}
        self.enterContext(mock.patch.object(orca, 'workspace_agents', side_effect=lambda: [dict(self.session)]))
        self.entries = []
        self.read = self.enterContext(mock.patch.object(
            orca, 'read_agent', side_effect=lambda key: {'entries': list(self.entries), 'state': self.session['state']}))

    def items(self, *rows):
        self.board.write_text('\n'.join(['| Item | Worktree | Phase |', '|---|---|---|', *rows]) + '\n')

    def say(self, *entries, state='done'):
        self.entries += entries
        self.session.update(state=state, updatedAt=self.session['updatedAt'] + 1)
        chats.refresh()

    def take(self):
        messages = chats.unread()
        chats.delivered(messages)
        return messages


class Chats(Home):
    def test_the_owners_words_and_the_answer_arrive_once(self):
        self.say(owner(BRIEF), agent('Built it.'), owner(MAIL), owner('Skip the transition period'), agent('Removed it.'))
        found = self.take()
        self.assertEqual([(m['owner'], m['answer'], m['about']) for m in found],
                         [(['Skip the transition period'], 'Removed it.', [{'project': 'P', 'item': 'cart'}])])
        self.say(agent('CI is green.'))
        self.assertEqual(self.take(), [])

    def test_a_chat_with_no_owner_message_stays_silent(self):
        self.say(owner(BRIEF), agent('Built it.'), owner('AUTOPILOT (automatic, facts): x'), owner('<task-notification>x'))
        self.assertEqual(self.take(), [])

    def test_words_arrive_while_the_agent_works_and_its_answer_follows(self):
        self.say(owner('Stop the rollout'), agent('Looking.'), state='working')
        self.assertEqual([(m['owner'], m['answer']) for m in self.take()], [(['Stop the rollout'], None)])
        self.say(agent('Reading.'), state='working')
        self.assertEqual(self.take(), [])
        self.say(agent('Stopped.'))
        self.assertEqual([(m['owner'], m['answer']) for m in self.take()], [([], 'Stopped.')])

    def test_the_same_words_twice_count_twice_and_a_sliding_window_repeats_nothing(self):
        self.say(owner('yes'), agent('One.'))
        self.say(owner('yes'), agent('Two.'))
        self.assertEqual([m['answer'] for m in self.take()], ['One.', 'Two.'])
        self.entries = self.entries[2:]
        self.say(owner('no'), agent('Three.'))
        self.assertEqual([m['owner'] for m in self.take()], [['no']])

    def test_a_transcript_that_doubles_a_message_reports_it_once(self):
        self.say(owner('Ship it'), owner('Ship it'), agent('Done.'))
        self.assertEqual(self.take()[0]['owner'], ['Ship it'])

    def test_unread_words_survive_a_new_dispatcher_and_later_ones_are_not_dropped(self):
        self.say(owner('First'), agent('1'))
        printed = chats.unread()
        self.say(owner('Second'), agent('2'))
        chats.delivered(printed)
        self.assertEqual([m['owner'] for m in chats.unread()], [['Second']])

    def test_an_unchanged_chat_is_not_read_again_and_a_failed_read_is_retried(self):
        self.read.side_effect = orca.OrcaError('offline')
        self.say(owner('Ship it'), agent('Done.'))
        self.assertEqual(self.take(), [])
        self.read.side_effect = lambda key: {'entries': self.entries, 'state': 'done'}
        chats.refresh()
        chats.refresh()
        self.assertEqual(len(self.take()), 1)
        self.assertEqual(self.read.call_count, 2)

    def test_only_workspaces_of_items_are_read(self):
        self.session['worktreeId'] = 'r::/w/main'
        self.say(owner('Private question'))
        self.read.assert_not_called()

    def test_a_shared_workspace_names_the_item_of_the_title_or_every_open_item(self):
        self.items('| cart | feat/cart | BUILDING |', '| till | feat/cart | DESIGN |', '| old | feat/cart | DONE |')
        self.say(owner('Hello'))
        self.assertEqual([a['item'] for a in self.take()[0]['about']], ['cart', 'till'])
        self.session['title'] = 'Till: DESIGN'
        self.say(owner('Again'))
        self.assertEqual([a['item'] for a in self.take()[0]['about']], ['till'])


class Waiter(Home):
    def setUp(self):
        super().setUp()
        self.wait = load_script('wait-event')
        self.enterContext(mock.patch.object(self.wait, 'runs', return_value=[]))
        self.enterContext(mock.patch.object(self.wait, 'prs', return_value=[('o/r', 7)]))
        self.pr = self.enterContext(mock.patch.object(self.wait, 'pr_state', return_value={'state': 'OPEN', 'checks': 'PENDING'}))
        self.enterContext(mock.patch.object(time, 'sleep'))

    def run_waiter(self, minutes='0.001'):
        with mock.patch.object(sys, 'argv', ['wait-event', '--timeout-min', minutes]), \
             mock.patch('sys.stdout', new=io.StringIO()) as out:
            self.wait.main()
        return json.loads(out.getvalue())

    def test_a_direct_message_wakes_the_dispatcher_once(self):
        self.entries = [owner('Ship it'), agent('Done.')]
        event = self.run_waiter()
        self.assertEqual((event['event'], event['messages'][0]['owner']), ('owner_chat', ['Ship it']))
        self.assertEqual(self.run_waiter()['event'], 'timeout')

    def test_a_pr_change_between_two_waiters_is_reported_once(self):
        self.assertEqual(self.run_waiter()['event'], 'timeout')
        self.pr.return_value = {'state': 'OPEN', 'checks': 'SUCCESS'}
        event = self.run_waiter()
        self.assertEqual((event['event'], event['before']['checks'], event['after']['checks']), ('pr', 'PENDING', 'SUCCESS'))
        self.assertEqual(self.run_waiter()['event'], 'timeout')

    def test_a_merged_pr_is_not_read_again(self):
        self.pr.return_value = {'state': 'MERGED', 'checks': 'SUCCESS'}
        self.run_waiter()
        self.pr.reset_mock()
        self.run_waiter()
        self.pr.assert_not_called()

    def test_an_old_waiter_continues_as_the_installed_version(self):
        (self.home / 'bin').mkdir()
        (self.home / 'bin' / 'wait-event').write_text('')
        with mock.patch.object(self.wait.proc, 'exec_self', side_effect=SystemExit) as run, self.assertRaises(SystemExit):
            self.run_waiter()
        self.assertEqual(run.call_args.args[0], str((self.home / 'bin' / 'wait-event').resolve()))


class WorkspaceOfACell(unittest.TestCase):
    def test_a_branch_matches_as_a_whole_name(self):
        rows = [('/w/main', 'main'), ('/w/cart', 'feat/cart'), ('/w/cart-main', 'feat/cart-main')]
        for cell, path in (('feat/cart-main', '/w/cart-main'), ('feat/cart (x)', '/w/cart'), ('feat/domain', None),
                           ('main', '/w/main')):
            self.assertEqual(workspaces.workspace_path(cell, rows), path, cell)


if __name__ == '__main__':
    unittest.main()
