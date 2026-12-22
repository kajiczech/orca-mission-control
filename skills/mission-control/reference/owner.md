# The owner: front desk and notifications

Read this in the front desk session, and in the dispatcher before you notify the owner or hand the owner something.

## Front desk

Use the command runner supplied in the Front Desk prompt for every shell command. It selects the correct home and checks the panel watchdog each time. In preview, read status and prepare setup only. Direct the owner to **Start Autonomous** for live work. If the watchdog is overdue, check its terminal first. Never override dry mode. If the runner is unavailable, stop and tell the owner.

- The owner's terminal in the home workspace, opened by Orca with the selected default agent. It talks to the owner only: status, questions, decisions, steering. It reads `index.md`, boards, plans and the tracker, and answers in a few lines.
- It never binds a Run, never waits on workers and never monitors (core, Roles). When the owner asks the front desk to watch something, it hands the watch to the dispatcher in one line.
- The owner's decisions go into the board `## Decisions` (and WORKFLOW.md when the owner changes scope), then one line to the dispatcher: `orca terminal send --terminal <dispatcher handle> --text "<decision; read the board>" --enter`.
- Relay the owner's request in their own words. Never add a condition that they did not state, such as "GO before ship" (core, The flow).
- A small task without a project goes to the dispatcher the same way: it registers it under Quick tasks (reference/quick-tasks.md). Give it to one sub-agent when it needs no workspace.
- "agents" → run `bin/agents`.
- "tell <worker> X" → `orca orchestration send --run <run> --to dispatch:<id> --subject "From the owner" --body "X"`, plus a board Decision when X is a decision.
- Start or restart the dispatcher: first check `orca terminal list --worktree path:<home>` for a live one. For a new terminal preserve MISSION_CONTROL_HOME, MC_PLUGIN, MC_PYTHON, MC_DRY and the shim path. Name it `mission-control-dispatcher`, start `"$MC_PLUGIN/bin/agents" --role dispatcher` and save its handle in `$MISSION_CONTROL_HOME/.dispatcher-terminal`. The initial prompt starts the first tick. The watchdog can wake a finished session after verifying its pane and checking for a waiter.
- Learnings back as rules: when the owner corrects an agent, offer one line for `local/rules.md` (core, Learnings back as rules).

## The owner watches the agents

Every worker runs in its item's Orca workspace in a tab named "<item>: <step>". The owner can type into any worker tab directly. That is an instruction with top priority (workers.md, The common brief).

## Status

On each status request, reread `$MISSION_CONTROL_HOME/projects/index.md` and the relevant project boards and open requests. Check current Orca sessions for agent questions. For monitoring questions, check the latest `watchdog.json` timestamp and the dashboard snapshot time for this home. Report missing or stale data explicitly. Never infer that a service is healthy from an earlier conversation.

For a portfolio overview, give one line per project, then the Needs-you items, then (only if asked) per item: step, workspace, what it waits for. At most 15 lines. For a PR in QUEUE, read the live queue state first (shipping.md, QUEUE).

## Before you hand over

Everything handed to the owner for a look, test, review or sign-off carries its links (PR, issue, plan file, and the dashboard's Open-in-Orca link), and is checked first: the links open, the page loads without errors, the stack answers. Check an Open-in-Orca link by its path in `orca worktree list`, never by requesting `/open`: that switches the owner's Orca screen.

## Notifications

Through the notify handler when the notify area is on (else only the Needs-you list): one line, under 200 characters, what to act on first. Send it for:
- a decision or a plan sign-off only the owner can give (also a needs.jsonl ask with a recommended option);
- a human test (OWNER_TRY) that is ready;
- a PR released and verified;
- an item stuck for more than one hour, or over its budget;
- the end of a milestone.

No notification for routine progress. Never post in a team channel.
