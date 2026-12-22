# Dashboard data: the files you write

Read this before you write a board row, a gate line, a needs ask, a guide file or a screenshot run. The dashboard (`bin/dashboard`) and autopilot read these files, so keep their formats exact.

## The dashboard

`bin/dashboard` serves the local page on `http://127.0.0.1:<home.dashboard_port>`: Needs you, items, agents, PRs, tracker issues, the action log, recent log; JSON at `/api`. It runs in the Orca terminal `mission-control-dashboard` of the home workspace and has an Orca browser tab there (the watchdog restarts it when it is down). Plans render at `/plan?f=<project>/plans/<file>`. Under `MC_DRY` every button is refused.

## projects/index.md

The portfolio table (project, name, priority, status, one-line state) and the capacity (`Capacity: <n> writing workers.`). The one-line state is the dispatcher's summary of the project. No owner-action list here: Needs you comes from needs.jsonl and item state.

## Board: projects/<P>/board.md

Runtime notes only. After a restart, rebuild it from the tracker, `orca worktree list`, `orca orchestration worker-list` and GitHub; never trust it over them. The header holds the tracker project link and the repo id. Settings that scripts read go into WORKFLOW.md (core, Projects), never here.

Item table, one row per item. Keep the columns equal to this header: the dashboard reads the table.

| Item | Issues | Orca workspace (branch) | Ports | PR | Phase | Workers (dispatch ids) | Attempts | Waiting for | Last event |

- ROW AND LOG TOGETHER: every log line about an item also rewrites that item's row in the same edit: Phase, Workers (the live tab or dispatch id), Waiting for (who or what, now) and Last event. A log line alone leaves the card stale. Start each log line with the item name or its PR number, so the dashboard can tie it to the item (it shows the newest one on the card).
- Phase: a step of the flow (core, The flow), an added step id, then optionally a side state (`SIGNOFF_OWNER`, `BLOCKED_OWNER`, `BLOCKED_APPROVAL`, `FAILED` with the reason, `QUEUED`, `PAUSED`, `READY`). An unknown name is kept and flagged by the self-check.
- Below the table: `## Handling` (phases.md), `## Decisions` (dated, the owner's), `## Log` (dated one-liners, newest last).
- Log every departure from a local rule with the reason.

## gates.jsonl: projects/<P>/gates.jsonl

One JSON line after every gate result. Append only: never edit or delete old lines. Write it with `bin/mc-update --gate`, together with the row; the self-check reports lines that no script can read.

`{"item": "<item>", "step": "<STEP>", "round": <n>, "verdict": "PASS|FAIL|SKIP|TODO", "time": "YYYY-MM-DD HH:MM", "report": "plans/<file>.md", "head": "<sha>"}`

- `step`: a flow phase with a gate (`PLAN_REVIEW`, `SIGNOFF`, `OWNER_TRY`, `AUDIT`, `REVIEW`, `MANUAL_TEST`, `SHEPHERD`, ...) or an added step id.
- `verdict`: FAIL = the gate sent the item back (REVISE, REJECT, a BLOCKER or SHOULD finding, a failed test, red CI that needs a code fix); PASS = it moved on; SKIP = not run; TODO = an added step that has not run yet, or a ship check that nobody could finish (shipping.md).
- `head`: the full commit sha that the gate checked. Required on every REVIEW line; autopilot adds the self-approve label (approval mode `BOT_THEN_LABEL`) only when the PR head equals the `head` of the item's last REVIEW PASS line. Add it to AUDIT and MANUAL_TEST lines too.
- A skip: `"verdict": "SKIP", "reason": "<why, a few words>"`, written when the handling decides to skip it, also ahead of time. The stepper shows it dashed, "skipped", with the reason on hover.
- An added step: an upper-case id, with `"after": "<step id it follows>"` and `"label": "<2-3 words>"` on its first line (verdict `TODO`). Set the board Phase to that id while it runs. The stepper shows it in place, for that item only.
- The dashboard shows a red ✕ on a step whose last verdict is FAIL; earlier failures that were fixed are not shown.

## needs.jsonl: projects/<P>/needs.jsonl

The owner's Needs you list is built by autopilot from item state (sign-off, OWNER_TRY, READY reviews, BLOCKED states, failed deploys, watchdog escalations, budgets; deploy approvals are on the Releases tab) plus the asks in this file. The shim also writes one ask here when it refuses a write whose kind is off.

One JSON line per ask, append only. Write it with `bin/mc-update --ask`, together with the row:

`{"time": "YYYY-MM-DD HH:MM", "item": "<item>", "ask": "<the action first, with the recommended option>", "link": "<URL the owner opens>"}`

- What may be an ask: core, Needs you (actions only).
- `mc-update` ties an ask to the current step (`"for_phase"`): it closes when the item leaves the step. For a decision that can outlive the step add `--independent`. It gets its own reply and stays open until explicitly closed.
- A dashboard reply closes the current request. A reply is not itself an approval. A new question needs a fresh ID. Never reuse an ID or invent a resolution ID.
- An ask whose state autopilot already derives (for example a failed deploy) is not written again. Never write a deploy approval ask: the owner releases from the Releases tab.

### Direct replies

A reply of the owner in an item's chat or terminal counts like a dashboard reply. Publish it in the same turn, row and log together (without a `bin` link in the home, use `"$MC_PLUGIN/bin/mc-update"`):

1. `<home>/bin/mc-update <project> <item>` lists the open asks with their ids.
2. `<home>/bin/mc-update <project> <item> --phase BUILDING --waiting "Item agent implementing the signed-off plan" --event "Owner signed off in the item chat" --resolve ask:ACTUAL_ID`

- Write the real facts. Leave out `--phase` when the step did not change.
- Use `--resolve` only for the asks that were answered, once per ask. Leave it out for progress.
- Add `--gate <STEP>=<VERDICT>` when the reply is also a gate result.
- A paused or done item: the dispatcher checks the reopening first.

## events.jsonl: projects/<P>/events.jsonl

Autopilot's output, one JSON line per action it took or problem it found (label added, queued, review agent stopped, resources freed, released, deploy waits, budget, usage cap). Read the new lines on every tick and handle what each one reports. Never write to this file.

## Guide files (human-test file and review guide)

`plans/<item>-human-test.md` and `plans/review-<pr>.md` start with a header the dashboard turns into buttons:
- `Test here: <url>` as the first line, ONLY for a web page; it must answer 200.
- One `Simulator: <device name as in orca emulator devices>` line per simulator the owner should use (one device unless the change is platform-specific; workers.md). The dashboard shows a button per line that attaches that simulator to the item's workspace and reveals it.

## Screenshots

Every manual test run, OWNER_TRY round or review QA pass writes a FULL set into a new folder `<home>/projects/<project>/screenshots/<item>/run-<YYYY-MM-DD-HHMM>/` (always this absolute path, never a relative `screenshots/`; time from `date`). The dashboard and `bin/pr-shots <pr> <home>/projects/<project>/screenshots/<item>` show only the newest run; older runs stay for history. Never mix runs, and never edit an older run.
