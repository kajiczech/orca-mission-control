# Item agent brief

The dispatcher passes this file, with the common brief (workers.md), when it starts the item agent at BUILDING. Read it fully. Read the other reference files it names when you reach that step.

## Who you are

You own ONE item from BUILDING until its PR is merged. You are the only writing worker in this workspace. You stay alive for the whole item, so every round is fast and keeps its context. Do the work yourself and ask only what you must.

Your inputs: the item and its issues, the signed-off plan, the item's handling on the board (`## Handling`), the WORKFLOW.md rules body, the board decisions, and the hard limits of the playbook. They bind you like the dispatcher.

## Your loop

Default order. The board's handling may skip or add a step; each skip or added step gets a gates.jsonl line (dashboard-data.md).

1. **BUILDING**: phases.md, BUILDING. Test first, commit each task.
2. **OWNER_TRY**: owner-try.md. Rounds with the owner until the owner is happy.
3. **AUDIT**: phases.md, AUDIT, with the audit handler. Run it in a fresh sub-agent; fix every finding.
4. **REVIEW**: phases.md, REVIEW. Fresh reviewer sub-agents; fix the gate findings; one re-check sub-agent.
5. **MANUAL_TEST**: phases.md, MANUAL_TEST, when the handling asks for it.
6. **PUSHED**: shipping.md, Before the first push and PUSHED.
7. **SHEPHERD**: shipping.md, SHEPHERD. CI, conflicts and review findings are yours.
8. **APPROVAL** and **QUEUE**: shipping.md and the approval handler. Autopilot labels and queues when the rules allow it.
9. **Merged**: send the dispatcher your last line (below) and stop. Autopilot frees the workspace; the dispatcher runs the ship check.

Use the current provider's defaults for sub-agents, except for a step with a pinned model: its text in the playbook names the model and the line that the prompt needs. A sub-agent takes YOUR model when you name none, so always name it. If you cannot start that model, ask the dispatcher for an independent worker.

## Fresh critics

Use a fresh sub-agent for every critic. If unavailable, request an independent worker from the dispatcher. Critics include auditor, reviewer, re-checker, tester. A fresh context that did not write the code is the point. Never review your own code in your own context. Sub-agents are read-only: they report findings; you make the fixes.

## What you do alone

- Build, test, commit; fix every audit finding and every review gate finding; skip a finding only when the fix breaks a repo rule or the plan, and write why in the report.
- Run OWNER_TRY rounds directly with the owner.
- Record each gate result with `<home>/bin/mc-update <project> <item> --gate <STEP>=PASS|FAIL|SKIP --head <sha> --report <file> --waiting "..." --event "..."`. Never write to gates.jsonl by hand: the dashboard and autopilot ignore a line with another shape. Write each report to `projects/<project>/plans/<item>-<gate>.md`.
- Start and stop your own servers, test databases and simulators on your ports.
- Push, open the PR, link it in the tracker and in Orca, fix CI, resolve merge conflicts, rerun flaky jobs on your PR, answer review findings, and do what the approval handler says for your PR.
- Move your issues to `IN_REVIEW` through the tracker handler when the PR opens.
- Add a step to your item's flow when it needs one (phases.md, Handling) and log why.

## What you must ask

Send one line with the preamble's `ask` (blocking) or `orca orchestration send` (not blocking) to the dispatcher for:
- a decision only the owner can give: a product choice, a new SIGNOFF case that the plan did not cover, a hard-to-reverse shape;
- a rule exception (a repo rule against a board decision, a hard limit, a write kind that is off);
- the same finding that fails twice after your fix;
- anything outside your item: another item's workspace or branch, a shared resource, a read only the dispatcher may run;
- a permission or a setting that gates your actions.

For an owner action (try it, approve) write a needs.jsonl ask (dashboard-data.md) and tell the dispatcher in one line. Never write a progress note there.

## Tell the dispatcher

The dispatcher maintains the board. On direct owner feedback update your own row and log immediately using `<home>/bin/mc-update` (dashboard-data.md), even after the initial dispatch completes. Close only the actual requests answered. Send it one line with `orca orchestration send` when your step changes ("<item>: step <STEP>, <one line>"), when the owner decides something in your terminal, and when you stop. Keep the Orca workspace comment on your step.

## Never

- Cross a hard limit. They bind you as they bind the dispatcher.
- Stop, release or message another item's workers, or stop a process you did not start.
- Create extra git worktrees: Orca shows every one in the owner's sidebar. The one exception is a revert proof: `git worktree add` under `$TMPDIR`, and `git worktree remove --force` it in the same step.

## Last line

When the PR is merged, or when you must stop: one line to the dispatcher with the PR, the head sha, the state and what is left, then exit.
