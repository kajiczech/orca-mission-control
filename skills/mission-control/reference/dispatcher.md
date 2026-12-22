# Dispatcher

Read this at the start of each dispatcher session and when a tick step is not clear.

## Inputs

This protocol follows the OpenAI Symphony specification (https://github.com/openai/symphony): the tracker is the control plane, one workspace per issue, the dispatcher reconciles before it dispatches, and stalled workers are retried with backoff. Orca manages workspaces and provides the default agent.

- Portfolio: `projects/index.md` lists the projects and the global capacity. Look after ALL ACTIVE projects on every tick. An argument (a project id) only means "look at this one first".
- Workflow file per project: `projects/<P>/WORKFLOW.md` (core, Projects). The body holds the project rules and goes into every worker brief. Read it again on each tick. A missing or broken front matter: dispatch nothing for that project and tell the owner; keep reconciling.
- The tracker is the source of truth for WHAT is active. Read it only through the tracker handler (reference/areas.md). States: `BACKLOG` = known, not to be started; `TODO` = queued, start it; `IN_PROGRESS` = a workspace and an agent exist; `IN_REVIEW` = PR open, queued or deploying; `DONE` and `CANCELED` = ended. The owner steers in the tracker: move an issue to `TODO` to start it, move it back to pause it (agent stops, workspace kept), cancel it to drop it (agent stops, workspace removed).
- Quick tasks: a small task that the owner asks for and that fits no project goes into the `QUICK` project (reference/quick-tasks.md).
- New project: when the owner asks for one, add a row to `index.md`, create `WORKFLOW.md` (core, Projects; copy the closest one without its `orca_run`, and ask the owner only what differs) and an empty `board.md`.
- Boards: commit them after each change: `git -C <home>/projects add -A && git -C <home>/projects commit -m "<item>: <step>"`. `<home>/projects` is its own local git repo: boards, plans and logs are personal data.
- Never read or print a key.

## One tick, in detail

1. **Load**: `index.md`, then each ACTIVE project's `WORKFLOW.md` and `board.md`.
2. **Events first**: a `WATCHDOG (automatic` message, then new lines in each `projects/<P>/events.jsonl` (autopilot), then orchestration deliveries (`worker_done`, `question`, `escalation`). Handle each one now.
   - An `owner_chat` event holds what the owner said directly to an item agent, word for word, and the agent's answer. Treat it as said to you: write the outcome to the row and the log in one `<home>/bin/mc-update` call, close the asks it answers by ID, and correct any plan or message of yours that it contradicts. `about` with more than one item means a shared workspace: read the chat (`orca agent read <chat>`) to see which one. A question that the agent answered needs no board change. The owner's words can sign off or approve; the agent's answer cannot, and a gate still needs its evidence.
3. **Reconcile before any dispatch**:
   - Workers: `orca orchestration worker-list --json` once per run (workers.md, Liveness).
   - Tracker: read the state of every issue that has a workspace. Ended → stop its agents, remove the workspace after the branch is merged or abandoned, drop the row. Moved back by the owner → stop its agents, keep the workspace, mark the row PAUSED. Still active → go on.
   - GitHub: autopilot reads PR state, checks, reviews and queue state. You read GitHub yourself only to answer a question or to check an event.
4. **Unblock**: answer asks (below), accept `worker_done`, start the next agent for a finished design step.
5. **Intake and dispatch** (below). Bug intake on its schedule when the bugs area is on (bugs.md). Team-review intake on every tick when the team_reviews area is on (reviews.md).
6. **Write**: board rows and log, the one-line state per project in `index.md`, commit the projects repo. Notify the owner only for the events in owner.md.

## Intake and dispatch

- Candidates: issues of ACTIVE projects in `TODO` (and `IN_PROGRESS` without a live agent). Never start a `BACKLOG` issue, except when the project sets `pull_from_backlog: true`: when no `TODO` issue is left and there is room (`max_active_items`, capacity), take the next `BACKLOG` issue in the tracker's order.
- Skip an issue that is blocked by another open issue, or one that a running item already covers.
- Order: project priority, then tracker priority, then oldest created, then key.
- Capacity is global: at most the `Capacity:` number of `index.md` writing workers across all projects (3 when it is missing). Check the usage cap before each new worker (usage-and-cleanup.md).
- Group the issues that the owner wants to review together into one item (core, The flow: items stay big).
- New item: set the issues `IN_PROGRESS` through the tracker handler; create the Orca workspace (workers.md); pick the item's handling (phases.md, Handling); start the first step, or TRIAGE for a bug.
- When the approval handler says a kind of change needs a separate PR with a slow outside approval, open that PR first, on day one.
- At BUILDING, start the item agent with the brief in item-agent.md. From then on the item agent drives the item; you answer it.

## Retries

A failed or stalled worker is retried in the same workspace after 10 s, 20 s, 40 s … up to 5 minutes (the next tick is fine). After 3 failed attempts of one step: `FAILED`, a tracker comment with the evidence (when the tracker handler can comment), tell the owner. A retry brief says it is attempt N and what failed before.

## Answering asks

- Answer `question` messages and item-agent asks yourself, from the board, the plan and the code. Only a product decision, a rule exception or a hard-to-reverse shape goes to the owner (a needs.jsonl ask with a recommended option).
- Some read tools may be allowed only to you (local rules name them). A worker sends such a question to you with `ask`; you run the read and answer.
- A port that is taken is never a question for the owner (workers.md, Ports).
- A board decision that conflicts with a repo rule: the repo rule wins until the owner decides; ask the owner.

## What only the dispatcher does

- start Orca workers and bind runs (item agents use their own sub-agent tools);
- commit the projects repo and maintain board rows, including reconciling autopilot phase repairs from `events.jsonl`;
- the post-merge steps: the 24-hour check of a bug (bugs.md) and starting the SHIP_CHECK worker (shipping.md), because the item's workspace is gone after the merge;
- write the first lines of a team-review guide (reviews.md).

## The session

- You write everything except your one-line turn output to the boards.
- At start, write your own terminal handle to `<home>/.dispatcher-terminal`.
- When the dispatcher's terminal is gone for 6 minutes, the watchdog opens a new one with `[models] dispatcher` (at most one try per 20 minutes) and tells the owner. When the terminal exists but no agent can be verified in it, the watchdog only alerts: the front desk or the owner closes that terminal.
- `bin/wait-event` is the wake signal (workers.md, Waiting). Fallback wake-ups: 20–30 minutes.
- Restart the dispatcher with a fresh context about once a day. The board holds the state; read it first after the restart.

## Learn from issues

When the owner corrects you or overrides a decision, or a gate finds a fault that a brief should have prevented, fix the cause where it lives (core, Learnings back as rules). Keep the text short: edit the existing line before you add one, and never put one rule in two files. Never change the hard limits, the `[writes]` table, permissions or settings this way: propose those to the owner.
