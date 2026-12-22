# Shipping: PUSHED to DONE

Read this when an item is ready to push, and when an autopilot event about a PR, a queue or a release needs a decision. The approval and releases handlers in the playbook hold the team's own rules; they win over the defaults here.

## Before the first push

Run the repo's quality gates for the affected code locally (lint, types, unit tests, the end-to-end checks), so CI does not fail on what a local run finds.

## PUSHED (item agent)

- Push once (`[writes] push` must be on).
- Open the PR: the title holds the issue key; the body in plain words with the object model, the screenshots, the OWNER_TRY result, the rule exceptions, and any manual steps for the owner.
- Link the PR in the tracker and in the Orca workspace (`orca worktree set --pr <n>`). Move the issues to `IN_REVIEW`.

## SHEPHERD (item agent)

- Watch CI: fix failures, rerun flaky jobs on your own PR, resolve merge conflicts, answer review findings. Fix a finding of the review bot, or answer it in its thread with the evidence that it does not apply, and trigger the bot again; never ask the owner to overrule it with the self-approve label. Stop at merge-ready, or with `STOPPED: <why>`.
- Never edit the PR title or body while CI runs.
- A STOP goes back to BUILDING or to the dispatcher, by its reason.

## APPROVAL

The approval handler decides who approves (reference/areas.md):
- `HUMAN` (default): a person approves. Set the side state `BLOCKED_APPROVAL` and write no review ask unless the handler says so.
- `BOT`: the review bot's verdict counts. The `verdict` command reads it.
- `BOT_THEN_LABEL`: the bot first; with no verdict, the handler's fallback, then the self-approve label.

Autopilot adds the self-approve label when ALL hold:
- the mode is `BOT_THEN_LABEL` with a label, and `[writes] label` is on;
- the project allows it: `allow.self_approve_label: true` in WORKFLOW.md, or a `## Decisions` line that names the PR and the label;
- CI is green, the PR is not a draft, and no review thread is open;
- the item's last REVIEW gate line for the PR head sha is PASS;
- the bot is not reviewing and gave no CHANGES verdict;
- no changed file is under a protected path, is a gate file, or has `payment`, `subscription` or `billing` in a folder or file name.

You only read its events and handle what it reports.

A PR with a protected or gate file never takes the label: it waits for the approval the handler names, and it goes to the owner as a decision.

## QUEUE

- Autopilot merges a PR, approved by a person, the bot or the label, when ALL hold: `[writes] merge` is on, WORKFLOW.md has `allow.merge_queue: true`, CI is green, no review thread is open, and GitHub calls the PR mergeable. The hard limits apply.
- With a merge queue on the base branch, the PR goes into the queue. Without one, autopilot merges it with a merge method the repo allows.
- OWNER_TRY gates the queue: never queue an item the owner must try (WORKFLOW `human_test_default: always`, or the item's Handling says OWNER_TRY) until gates.jsonl has its OWNER_TRY PASS, or a SKIP the owner gave. Autopilot enforces this.
- A queued PR is OPEN, not waiting: read the queue state (`isInMergeQueue`, `mergeQueueEntry`, `autoMergeRequest`) before you report it. Say "in the merge queue, position N", "auto-merge armed", "merged", or "not queued" with the reason.
- If the queue drops the PR, it is OPEN again: back to SHEPHERD.

## MERGED

Autopilot closes the workspace (usage-and-cleanup.md, Cleanup). Only the board row, plans and screenshots stay.

## Release

With the releases area on, autopilot tracks the deploy of the merge commit through the releases handler, and the dashboard's Releases tab shows what waits. A failed deploy becomes a Needs-you entry by itself. You only read its events. Without the releases area, a merge counts as released.

## SHIP_CHECK (after autopilot reports the release)

- The dispatcher starts one read-only worker in the home workspace. It checks that the merged change is live (deploy runs green, the app answers) and repeats the core click path in an Orca tab of the home workspace.
- Production access is READ-ONLY. Never roll back, re-sync, restart or apply by hand: rollbacks go through the Releases tab, which the owner clicks.
- A failure → tell the owner with the rollback options.
- It cannot finish, because the rest needs a login, a log or a database read that no agent has. Decide by the WORKFLOW's `close_unchecked` and the risk. Do this also for the items that already wait with `SHIP_CHECK=TODO`:
  - **Low risk** and `close_unchecked: low_risk` (the default), the change is live and nothing failed since the release → close it without asking: `bin/mc-update <P> <item> --gate SHIP_CHECK=SKIP --note "live, no failures; not checked: <what>"`, then go on as on success.
  - **Risky**, or `close_unchecked: never` → `bin/mc-update <P> <item> --gate SHIP_CHECK=TODO --note "<what is missing>" --waiting "<what is missing>"`. The item stays open and the watchdog stops reminding you. When the missing part is there, check again and record the result.
  - Risky means that a hidden fault could lock people out (bans, sign-in, permissions), move money or accounts, change or delete stored data, or open a security hole. Not sure → risky.
- On success: mark the row DONE and set the issues `DONE` through the tracker handler. A bug item then waits for its 24-hour check (bugs.md).
- Then notify the owner (owner.md, Notifications).
