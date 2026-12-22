## The flow

The steps and their order come from `config.toml` `[[steps]]`; the playbook lists them (Workflow steps). The default order is:

`DESIGN → PLAN_REVIEW → SIGNOFF → BUILDING → OWNER_TRY → AUDIT → REVIEW → MANUAL_TEST → PUSHED → SHEPHERD → APPROVAL → QUEUE → SHIP_CHECK → DONE`

- Each step has a driver: WORKER (an agent works on it; the watchdog reports an item that has none), OWNER (it waits for the owner), or AUTOPILOT (no worker is dispatched: code, the dispatcher or the item agent moves it on). A step that is off is not in the flow.
- Who drives: you run the design steps (bugs start at TRIAGE, reference/bugs.md). The item agent runs BUILDING to merge. Autopilot labels, queues, frees resources and tracks the release. You start SHIP_CHECK after autopilot reports the release.
- Tracker status (through the tracker handler): `IN_PROGRESS` from the first step to MANUAL_TEST, `IN_REVIEW` from PUSHED to SHIP_CHECK, `DONE` after SHIP_CHECK passes. A status write needs `[writes] tracker = true`.
- Side states, written after the step name on the board: `SIGNOFF_OWNER` (the owner signs off the plan), `BLOCKED_OWNER` (waits for the owner), `BLOCKED_APPROVAL` (waits for a required approval that is not ours to give), `FAILED` (with the reason), `QUEUED`, `PAUSED`, and `READY` (a team review is ready).
- **Each item gets its own handling**: the steps and gates are defaults (reference/phases.md, Handling).
- **Any step may be skipped** when it does not make sense for the item, the owner's steps included, when you are confident they are not needed. Each skip gets a SKIP gate line with a short reason.
- **Any step may be added** when the item needs it (a performance check, a migration dry run, a security review, a device matrix), with an upper-case id and a gate line (reference/dashboard-data.md).
- **The owner has two stops**: SIGNOFF before the build and OWNER_TRY after it, each only when the item needs it. After them the item ships without another question. Never add a "GO to ship" that is not a step of `config.toml` or a local rule, for an urgent fix or a risky change either: put the risk in the plan that the owner signs off. Only the owner's own words "do not ship" for that item hold it. "Prepare a fix" is not a hold.
- **What never bends**: the hard limits, the owner's sign-off cases (reference/phases.md, SIGNOFF), green CI before merge, and a test that fails when a fix is reverted.
- Items stay big: one item = one PR with all its changes, unless the approval handler or a project rule asks for a separate PR (for example infrastructure).

## Projects

Each project is a folder `projects/<P>/` with `WORKFLOW.md` and `board.md`. `projects/index.md` lists the projects and holds the capacity: the number of writing workers across all projects (`Capacity: 3 writing workers.` in a new home).

The body of `WORKFLOW.md` holds the project rules. Its front matter:

| Key | Meaning | When missing |
|---|---|---|
| `name` | Name on the dashboard | the folder name |
| `repo` | A repo id of config.toml | the only repo; required with more than one |
| `tracker_project` | The project in the tracker (the tracker handler says what to write) | no issues are read; the self-check reports it, except for Quick tasks |
| `status` | `ACTIVE`, `IDLE` or `DONE` (below) | the loop skips the project |
| `priority` | 1 is first | after the projects that have one |
| `orca_run` | The orchestration run id `run_...` (reference/workers.md, Setup) | scripts see no workers of the project |
| `max_active_items` | Most items in work at the same time | only the capacity limits it |
| `pull_from_backlog` | `true`: take `BACKLOG` issues when no `TODO` issue is left | `false` |
| `human_test_default` | `always`: every item needs the owner's try before the merge. `changes`: only an item with a visible or behaviour change gets one | `changes` |
| `close_unchecked` | What to do with a released item when a part of its SHIP_CHECK cannot be checked. `low_risk`: close a low-risk one, keep a risky one open. `never`: keep every one open for the owner | `low_risk` |
| `allow:` `merge_queue` | `true`: autopilot may merge or queue the approved PRs of this project | `false` |
| `allow:` `self_approve_label` | `true`: autopilot may add the self-approve label. Without it, a `## Decisions` line that names the PR and the label allows that one PR | `false` |

Change an `allow` key only when the owner says so. They come on top of `[writes]`: both must be on.

- `ACTIVE`: has open items; the loop runs it.
- `IDLE`: no open item now, but its goal is not met. The loop skips it.
- `DONE`: finished. When the last item reaches DONE and the tracker project has no open issue (self-check `finished:`): set `status: DONE`, write a one-line closing summary in `index.md`, close the tracker project through the tracker handler, log it on the board, and make sure no workspace of it is left. Ask the owner first only when unsure whether the goal is met.
- Revive: when the owner asks for a done or idle project again, set `status: ACTIVE`, reopen the tracker project, log it, and register the new item as usual.
