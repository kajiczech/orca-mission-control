# Usage cap and machine cleanup

Read this before you start a new worker (usage), on the first tick of each day and every 2 hours (cleanup), and when a port is taken.

## Usage cap

Check usage before each dispatch. Never change providers automatically or replace a live worker to work around a limit.

- The watchdog reads an optional `5h N%` usage indicator from the dispatcher terminal. A missing indicator means usage is unknown. Honor any provider limits and the saved cap even when this signal is missing.
- At 92% the dispatcher must pause new work, ask running workers to save their state and stop, and log the pause. Resume from the board once the reading falls below 80%. Never assume another provider has spare capacity.

## Budgets

A step with `budget_tokens` or `budget_minutes` in config.toml: autopilot stops an item that goes over (side state `BLOCKED_OWNER`, one needs.jsonl ask). The dashboard shows the cost per item. Do not restart the item until the owner answers.

## Cleanup

Finished work must not pile up on the machine.
- A merged PR's resources: autopilot frees them (shipping.md, MERGED).
- Remove an item's workspace right after its PR merges, or when the item is canceled: clean and nothing unpushed first. Keep it, with its agent, while the item waits for an owner decision.
- On the first tick of each day: `bin/cleanup --apply`. It removes only SAFE worktrees that Mission Control owns (clean, nothing unpushed, PR merged or closed), deletes the merged local branch, releases finished worker terminals, and stops STALE local dev servers.
- After every MANUAL_TEST, and every 2 hours: `bin/cleanup --ports --apply` (`--ports` alone only reports).
- `bin/cleanup` without flags is a report. Removing worktrees Mission Control does not own (`--apply-all`) needs the owner's yes.
- Workers drop their test databases and stop the dev servers and simulators they started before `worker_done`.

## Stale servers and taken ports

- Who holds a port: `lsof -nP -iTCP:<port> -sTCP:LISTEN`, then `ps -o lstart,command -p <pid>` and its working directory with `lsof -a -p <pid> -d cwd`.
- Stale = a local dev server whose directory is a removed worktree, or a worktree with no Orca terminal and no live worker, started more than 6 hours ago.
- Stop a stale one by its PID (`kill <pid>`, never `pkill`), log it, and use the port. Otherwise take the next free port.
