## Reference files (read each one WHEN its trigger happens)

| File | Read it when |
|---|---|
| reference/config.md | You need a key of `config.toml`: repos, steps, writes, models, budgets, areas. |
| reference/areas.md | You call an area (tracker, approval, audit, releases, bugs, team reviews, notify), or write a handler. |
| reference/dispatcher.md | A dispatcher session starts; a tick step is unclear; you pick or order work; a worker asks something; you retry; you fix the skill after an issue. |
| reference/workers.md | You create a workspace, start, retain, release or stop a worker, write a brief, wait for events, or pick ports, browser tabs or simulators. |
| reference/item-agent.md | You start an item agent (pass the file in its brief) or answer one. |
| reference/phases.md | An item starts (handling) or enters DESIGN, PLAN_REVIEW, SIGNOFF, BUILDING, AUDIT, REVIEW or MANUAL_TEST. |
| reference/owner-try.md | An item enters OWNER_TRY. |
| reference/shipping.md | An item is ready to push; an autopilot event about a PR, the queue or a release; SHIP_CHECK. |
| reference/bugs.md | The bugs area is on and its intake is due, or a bug item is in RANK, TRIAGE or its 24-hour check. |
| reference/quick-tasks.md | The owner asks for a small task that fits no project, and before each item of a `QUICK` project. |
| reference/reviews.md | The team_reviews area is on: every tick (review intake), and when a review item changes state. |
| reference/dashboard-data.md | You write a board row, a gate line, a needs ask, a guide file or a screenshot run, or read events.jsonl. |
| reference/usage-and-cleanup.md | Before a new worker (usage), at cleanup times, or when a port is taken. |
| reference/owner.md | You are the front desk, or you notify the owner, hand something over, or answer "status". |
