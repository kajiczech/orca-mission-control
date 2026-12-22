"""When autopilot may label, queue or merge a PR, and which approval settings apply."""
import unittest
from unittest import mock

from lib import config, phases, projects, shipping
from testing.homes import BASE, make_home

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


class ApprovalFromConfig(unittest.TestCase):
    def use(self, extra):
        base = BASE.replace('label = "self-approve"\n', '')
        self.enterContext(mock.patch.object(config, 'load', return_value=config.load(make_home(extra, base))))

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
        self.assertEqual(list(shipping.DEFAULT_PROTECTED), ['infra/', '.github/'])

    def test_queue_after_human_approval_in_human_mode(self):
        human = {**APPROVAL, 'mode': 'HUMAN', 'label': ''}
        found = decide(facts(review_decision='APPROVED', merge_state='CLEAN'), label_ok=False, gates=[], settings=human)
        self.assertEqual(found['action'], 'merge')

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
        with mock.patch.object(shipping.areas, 'call', return_value={'state': 'LOCKED'}) as call:
            verdict = shipping.approval_verdict('shop', 7, {'bot': {'login': 'review-bot[bot]'}})
        call.assert_called_once_with('approval', 'verdict', 7, repo_id='shop')
        self.assertEqual(verdict, 'LOCKED')
        self.assertIsNone(shipping.approval_verdict('shop', 7, {}))
        self.assertIn('the review bot is reviewing (lock review)', decide(facts(), verdict='LOCKED')['label_blockers'])
        with mock.patch.object(shipping.areas, 'call', side_effect=shipping.areas.AreaUnavailable('x')):
            self.assertEqual(shipping.approval_verdict('shop', 7, {'bot': {'login': 'x'}}), 'UNAVAILABLE')

    def test_decision_line_allows_label(self):
        class Fake:
            id = 'P'
            board = projects.Board('## Decisions\n- 2026-12-11: #43 may take self-approve\n')

            def allows(self, key):
                return False
        self.assertTrue(shipping.allowed(Fake(), 43, APPROVAL))
        self.assertFalse(shipping.allowed(Fake(), 45, APPROVAL))


if __name__ == '__main__':
    unittest.main()
