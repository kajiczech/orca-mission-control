# Workers and Orca

Read this before you create a workspace, start or stop a worker, or wait for events.

## Setup

- Load `orca skills get orchestration` and `orca skills get orca-cli` once per session before the first worker. Follow the orchestration guide for liveness and recovery.
- One orchestration Run per project: `orca orchestration run-create --objective "<project>: <name>" --json`. Write the run id as `orca_run: <run id>` in the front matter of the project's WORKFLOW.md: the watchdog, the dashboard and `bin/wait-event` find the project's workers only through it. Reuse it after restarts.
- The coordinator terminal is bound to one run at a time: before a mutation (task-create, worker-start, reply, send) on another project's run, `orca orchestration run-use --id <run>`; else it fails with `consumer_fenced`.

## Workspaces

- One Orca workspace per item, created by the dispatcher in the project's repo (config.toml `repos[]`):
  `orca worktree create --repo name:<orca_repo> --name <branch> --base-branch <base> --comment "mission-control <project>/<item>" --no-parent --json`. The comment prefix `mission-control` marks the workspace as ours for `bin/cleanup`.
- Right after it, give it a readable name: `orca worktree set --worktree branch:<branch> --display-name "<project short name>: <what it does, 2–5 words>"`.
- Branch name: `<github login>/<issue key in lower case>-<slug>`. Write the workspace on the board.
- Keep the workspace comment on the current step: `orca worktree set --worktree branch:<branch> --comment "<step>: <what runs>"`.

## Starting a worker

- Every worker of an item runs IN that item's workspace: `orca orchestration worker-start --run <project-run-id> --worktree branch:<branch> <flags from selection> --task-title "<item>: <step>" --spec "<brief>" --json`. Verify the returned run matches the board. The home workspace holds only the front desk, the dispatcher, the watchdog and the dashboard. Exception: a read-only worker that needs no worktree (bug ranking, the ship check) runs in the home workspace.
- If `worker-start` returns an agent terminal handle, name its tab: `orca terminal rename --terminal <agentTerminalHandle> --title "<item>: <step>"`.
- Before you start a worker for a watchdog "no worker" message, check for sessions started outside Orca: inspect `lsof -d cwd` for agent processes in the workspace. A live session with that workspace as cwd is the writer: do not start a second one.
- One WRITING worker per workspace at a time; a code writer and a reviewer of the same code never overlap. A worker that writes only plan files under the home folder counts as read-only for the worktree.
- Reuse first. Before any `worker-start` for an item, check its active dispatches and `orca agent list --worktree path:<path> --json` for both chats and terminals. Use `orca orchestration send` for a live dispatch without a terminal. For a live terminal session, give it the next step (`worker-start --task <new task> --terminal <its handle>`, or `orca terminal send` for a plain session, with `[Mission Control]` as the first words of the text: without them it comes back to you as words of the owner). Start a new worker only when no agent lives in the workspace, or the live one's context is full, and log the reason. Fresh critics (audit, review, re-check, tests) are independent sub-agents. If the agent cannot start one, ask the dispatcher to assign a fresh reviewer.

## Agents and models

1. Check reference/usage-and-cleanup.md before every new worker. Respect the hard stop for all agents.
2. Run `"$MC_PLUGIN/bin/agents" --select --worktree branch:<branch> --step <STEP>` using the same workspace selector as the launch. For home tasks without a workflow step, omit `--step`.
3. Supply the returned `flags` array as separate arguments to `worker-start`. Never use shell eval. The selector checks enabled agents on the target host at launch time. Stop on error. Never guess a replacement.
4. Without a pin, inherit Orca's default agent and leave model and effort unset. An explicit step agent wins. A critic step with a pinned model needs the line `Mission Control step: <STEP>` in the task of its worker. Give every agent a plain-language brief and paths to the relevant instructions.

## The common brief

Every worker brief holds:
- the item, its issue keys and links, the plan path, the WORKFLOW.md rules body, the board decisions;
- the repo rules to read from its own worktree (`AGENTS.md`, other applicable instruction files and the rule folders of the repo and of each app it touches). A board decision that conflicts with a repo rule goes to the dispatcher with `ask`; the repo rule wins until the owner decides;
- "verify every link, constant, path, number and name in this brief against the codebase before you use it; report a mismatch to the dispatcher with `ask`";
- "commit only, never push" (the item agent is the only worker that pushes);
- "name test databases `<test_db_prefix><item>_<purpose>` and drop them, and stop the servers and simulators you started, before worker_done";
- "set `MC_PROJECT=<project>` and `MC_ITEM=<item>` in your shell", so a refused write lands on the right item;
- the local rules that apply to workers, copied from the playbook;
- "Orca browser and Orca simulators only, never another browser";
- "use the `ask` command from your preamble for blocking questions";
- the absolute home path, and: "The owner may reply directly in this chat or terminal, also after your worker_done. When a reply changes the work, a decision or the next action, publish it at once with `<home>/bin/mc-update` (reference/dashboard-data.md, Direct replies), then send the dispatcher one line. Report a failed publish too."

## Waiting for events

- Main wake signal: `bin/wait-event`, run in the background. It binds each run before it checks it, acks heartbeat-only deliveries itself, watches every PR on the boards, and exits with one JSON line:
  - an orchestration delivery: it is not acked, so process it, then ack;
  - a PR state change;
  - `watchdog`: messages of the watchdog (below);
  - `agent_activity`: a direct conversation in an item's workspace (dispatcher.md, One tick);
  - a timeout.
- Exactly ONE `bin/wait-event` at a time (it holds a lock and exits with `already_running` otherwise). Before you restart the waiter, let it exit by itself; if you must stop it, `orchestration check` every run first and handle what it returns.
- Validate each `worker_done` against its dispatch, give the same agent its next step or leave it open, then ack. Never release the only agent of an open item.
- Heartbeat messages: read, ack, answer in one line; act only on `worker_done`, `question` and `escalation`.
- Live status: `bin/status`. The board's item table is a summary written from it, never the source.

## Liveness

- On every tick, read `worker-list` for each run: a worker whose dispatch is done and not yet handled gets handled now.
- A worker with no event and no terminal output for 30 minutes is stalled: read its terminal. With positive proof that it is dead or stuck, stop it by dispatch id and queue a retry (dispatcher.md, Retries). Never stop or retry a worker without positive proof.
- Housekeeping on every tick: `worker-release --dispatch <id>` every worker whose process has exited. Never release one whose terminal is still alive and retained.
- An open item always has its latest agent open, so the owner can talk to it. The selector adds `--keep-open` for every step except the fresh critics (PLAN_REVIEW, AUDIT, REVIEW, MANUAL_TEST), which Orca closes after their report. The autopilot keeps the newest agent open when nobody did, and closes a finished older one once a newer kept agent of the same run is open. Start a new agent only for the reasons under Reuse first. The agent closes with its workspace (usage-and-cleanup.md, Cleanup).

## Watchdog

`bin/watchdog` checks workers, the dispatcher and board consistency every three minutes. It runs autopilot and rebuilds a stale playbook. Autopilot corrects unrecognized `PARKED` to `PAUSED` and queues stale review approvals for recheck (see reviews.md). Each repair changes only the phase cell and leaves a record in the project's `events.jsonl`. Preview these changes with `bin/autopilot --dry repair_phases`.

Handle a `watchdog` event from `bin/wait-event` or a `WATCHDOG (automatic` reminder first. Verify the current facts and resolve the problem if possible. Queued reminders do not count toward the three deliveries that trigger an owner alert. Dispatcher outages escalate independently.

## Browser, simulators and ports

- Everything visible for an item lives in its workspace: dev servers in its terminals, browser tabs with `orca tab create --worktree branch:<branch> --url <url>`, simulators attached with `orca emulator attach <device>` from that workspace. Orca only.
- One device is enough unless the change is platform-specific.
- Ports: give each workspace its own ports; write them on the board; check each one free with `lsof -nP -iTCP:<port> -sTCP:LISTEN` first. A taken port is never a question for the owner: if the holder is stale, stop it (usage-and-cleanup.md); otherwise take the next free port.
- Keep few servers: stop an item's servers when its tests finish, unless OWNER_TRY is still open.
