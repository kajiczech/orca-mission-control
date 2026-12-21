## The flow

The steps and their order come from `config.toml` `[[steps]]`; the playbook lists them (Workflow steps). The default order is:

`DESIGN → PLAN_REVIEW → SIGNOFF → BUILDING → OWNER_TRY → AUDIT → REVIEW → MANUAL_TEST → PUSHED → SHEPHERD → APPROVAL → QUEUE → SHIP_CHECK → DONE`

- Each step has a driver: WORKER (an agent does it), OWNER (the owner does it), or AUTOPILOT (code does it). A step that is off is not in the flow. APPROVAL, QUEUE, SHIP_CHECK and DONE are always on.
- Who drives: you run the design steps (bugs start at TRIAGE, reference/bugs.md). The item agent runs BUILDING to merge. Autopilot labels, queues, frees resources and tracks the release. You start SHIP_CHECK after autopilot reports the release.
- Tracker status (through the tracker handler): `IN_PROGRESS` from the first step to MANUAL_TEST, `IN_REVIEW` from PUSHED to SHIP_CHECK, `DONE` after SHIP_CHECK passes. A status write needs `[writes] tracker = true`.
- Side states, written after the step name on the board: `SIGNOFF_OWNER` (the owner signs off the plan), `BLOCKED_OWNER` (waits for the owner), `BLOCKED_APPROVAL` (waits for a required approval that is not ours to give), `FAILED` (with the reason), `QUEUED`, `PAUSED`, and `READY` (a team review is ready).
- **Each item gets its own handling**: the steps and gates are defaults (reference/phases.md, Handling).
- **Any step may be skipped** when it does not make sense for the item, the owner's steps included, when you are confident they are not needed. Each skip gets a SKIP gate line with a short reason.
- **Any step may be added** when the item needs it (a performance check, a migration dry run, a security review, a device matrix), with an upper-case id and a gate line (reference/dashboard-data.md).
- **What never bends**: the hard limits, the owner's sign-off cases (reference/phases.md, SIGNOFF), green CI before merge, and a test that fails when a fix is reverted.
- Items stay big: one item = one PR with all its changes, unless the approval handler or a project rule asks for a separate PR (for example infrastructure).

## Projects

Each project is a folder `projects/<P>/` with `WORKFLOW.md` (front matter: `name`, `repo` (a repo id of config.toml), `tracker_project`, `status`, `priority`, `max_active_items`, `pull_from_backlog`, `human_test_default`; the body holds the project rules) and `board.md`. `projects/index.md` lists them.

- `ACTIVE`: has open items; the loop runs it.
- `IDLE`: no open item now, but its goal is not met. The loop skips it.
- `DONE`: finished. When the last item reaches DONE and the tracker project has no open issue (self-check `finished:`): set `status: DONE`, write a one-line closing summary in `index.md`, close the tracker project through the tracker handler, log it on the board, and make sure no workspace of it is left. Ask the owner first only when unsure whether the goal is met.
- Revive: when the owner asks for a done or idle project again, set `status: ACTIVE`, reopen the tracker project, log it, and register the new item as usual.
