---
name: approval-human
area: approval
contract: 1
description: A person approves every PR. Mission Control never labels or approves by itself.
---

## Approval: a person

- Mode `HUMAN`: every PR needs the approval that the repo's branch protection asks for (CODEOWNERS, required reviewers).
- After `gh pr ready <n>`, request the reviewers that CODEOWNERS or the project rules name, when GitHub does not request them itself. Then set the side state `BLOCKED_APPROVAL` and wait; do not write a needs.jsonl ask for a review unless the owner asked for one.
- When the approval is in and CI is green, autopilot queues or merges the PR. Both switches must be on: `[writes] merge = true` in config.toml and `allow.merge_queue: true` in the project's WORKFLOW.md (reference/shipping.md, QUEUE).
- Review comments from the approvers are findings: the item agent fixes them and answers each thread.

Settings (`[areas.approval.settings]`): `protected_paths` and `gate_files` as in approval-bot (shown on the dashboard; no label is ever added in this mode).

Never: approve your own PR, add a self-approve label, or ask a person to approve again before their comments are fixed.
