# Steps: DESIGN to MANUAL_TEST

Read the section of a step when an item enters it. OWNER_TRY is in owner-try.md; PUSHED to DONE are in shipping.md; bug TRIAGE and RANK are in bugs.md. A step spec in the playbook (Workflow steps) wins over this file.

## Handling (pick it when the item starts)

Each item gets its own handling. The table below is a default, not a rule. When an item starts, the dispatcher picks the handling and writes it on the board under `## Handling` in 1–3 lines: the gates, who runs them, the models, and why. Change it when the task turns out different, and log why.

| Item | Plan | Item agent's checks | Manual test | OWNER_TRY |
|---|---|---|---|---|
| Bug fix: small, no data model, no payments, no public API change | triage writes a 5-line plan; the dispatcher signs off | audit + one review | only if a screen changes | no |
| Quick task (the `QUICK` project, quick-tasks.md) | no | audit + one review | only if a screen changes | only if a screen or a behaviour changes |
| Feature, or any data model, payments or public API change | DESIGN + PLAN_REVIEW + SIGNOFF cases | audit + one review + re-check | yes, every role | by the WORKFLOW's `human_test_default` |

Examples of departures: a one-line config fix needs no audit; a UI-only change gets the manual test and screenshots but a light review; a risky concurrency fix gets an extra reviewer or a reproduction test first; a spike needs no PR gates at all. Write each skip or added step to gates.jsonl (dashboard-data.md).

## DESIGN

One worker (plan writer, retained) in the item's workspace writes the design doc from the issues, then the plan from its own design, in the same session. It may use planning skills that its agent has.

Tell it:
- The owner may look in or type in that terminal, but does not wait there. Every question it would ask the user goes to the dispatcher with `ask`. It answers from the code, the board and sensible defaults, and logs each default.
- Trace every CI, deploy and preview claim through the real workflow files, and every auth or cache flow through the real library behavior, not from memory.

Design doc `<home>/projects/<project>/plans/<item>-design.md`: the goal in one sentence, 2–3 approaches with cost and risk, the choice, what to reuse, what to cut from the scope (no reader → out).

Plan `<home>/projects/<project>/plans/<item>-plan.md`. It holds:
- the object model in half a page: objects, fields, owner of each fact, lifecycle, the reader of every new table, column, setting and command, and what was deleted;
- the API contract: endpoints, shapes, permissions;
- the PR shape: one PR per item unless the approval handler or a project rule asks for a split;
- each exception to the project rules;
- the tests that fail when the change is reverted;
- the manual click-through script per role;
- the rollback.

The plan holds diagrams for the owner: the architecture, the data model when tables change, and the sequence of each main flow. Draw them as plain text in code blocks: the plan page shows Mermaid as source code. The plan header names the worker that wrote it, so the owner can iterate with it directly.

Show the owner the plan as soon as the first version exists: a needs.jsonl ask "read the draft plan (critic running)" with the dashboard plan link. The critic and the owner read in parallel.

## PLAN_REVIEW

Run it only for the owner's sign-off cases (SIGNOFF, below). Otherwise skip it (SKIP line).

A FRESH read-only critic on the plan file. Ask for the deletion test, simpler shapes and missing failure cases. Revise with the retained writer until clean.

## SIGNOFF

- The owner signs off when the plan adds or changes a data model, an API contract used by other clients, payments, or an exception to a project rule (and the WORKFLOW's own cases). Then: board side state `SIGNOFF_OWNER`, a tracker comment starting "Waiting for the owner:" when the tracker handler can comment, a needs.jsonl ask, and a notification. Work on other items meanwhile.
- Otherwise the dispatcher signs off and logs it.
- Every plan sign-off writes a `SIGNOFF` gate line: PASS when the owner signed off, SKIP with reason `dispatcher signed off` when no owner sign-off was needed.

## BUILDING

The item agent (item-agent.md) executes the signed-off plan test first and commits each task. It follows the repo rules.
- Every fix has a test that fails when the fix is reverted.
- End-to-end tests with every client change, when the repo has them: the flow covers the new happy path and one refusal, runs locally before the push, and is listed in the PR body.

## AUDIT

The audit comes first, and its findings are fixed without asking.
- A fresh sub-agent runs the audit handler (its SKILL.md in the playbook) on the real `origin/<base>...HEAD` diff.
- The item agent fixes every finding, with no question to the owner or the dispatcher. It skips a finding only when the fix would break a repo rule or the plan, and says why; the dispatcher logs each skip.
- No second audit round.

## REVIEW

One round, sized by risk. It runs after the audit fixes, so it checks them too.
- Default: one fresh reviewer sub-agent on the `origin/<base>...HEAD` diff and the plan.
- A large or risky diff: first a risk scout that names the risk sites, then one reviewer per risk site.
- Auth, data migrations, payments and security endpoints always get at least one reviewer.
- Gate findings (BLOCKER, SHOULD) and cheap NITs go into one fix round; the other NITs are dropped. Then one fresh sub-agent re-checks only those findings. No review loop.
- The REVIEW PASS gate line carries the reviewed head sha (`head`; dashboard-data.md). Autopilot labels only a PR whose head has that line.

## MANUAL_TEST

Run when the handling asks for it. The item agent, or a sub-agent it starts, runs the stack in the item's workspace, opens Orca tabs there, and runs the plan's click-through script with every role.
- It checks: the control shows only with the permission, the API refuses without it, the action changes the data.
- Screenshots go straight into a new run folder `<home>/projects/<project>/screenshots/<item>/run-<date-time>/` (dashboard-data.md, Screenshots). One screenshot per checked step and role, also for each refusal. File name `NN-<role>-<what it proves>.png`; the dashboard turns it into the caption. Crop to the page. Never commit screenshots to the repo.
- A failure goes back to BUILDING with exact steps.
- Leave the stack running if OWNER_TRY is still open. Afterwards run `bin/cleanup --ports --apply`.
