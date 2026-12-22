# OWNER_TRY

Read this when an item reaches OWNER_TRY. The item agent runs it directly with the owner.

## When

- The default for an item with a visible or behaviour change, by the WORKFLOW's `human_test_default`.
- Skip it when you are confident the owner does not need to see it (for example a small fix whose result the screenshots and tests prove). Write a SKIP line with the reason.
- The quick loop with the owner comes BEFORE any review round. Build fast, show it, iterate until the owner is happy; only then AUDIT, REVIEW, MANUAL_TEST and the rest.

## One round

1. Start the stack in the item's workspace and open the first page in an Orca tab (or the simulator).
2. FIRST take screenshots of every changed screen into a new run folder (dashboard-data.md, Screenshots). The owner may judge from the screenshots alone.
3. Write `plans/<item>-human-test.md` (header format in dashboard-data.md, Guide files): what changed and what to click (at most 8 steps, test accounts).
4. Before the ping, prove it opens from the owner's side: the URL answers, sign-in works, the workspace path exists (owner.md, Before you hand over).
5. Ping through the notify handler: "Try it: <item> — screenshots on the dashboard, Test here: <url>", and the same line as a needs.jsonl ask.

## Feedback rounds

- The owner gives feedback on the dashboard, to the front desk, or typed into the item agent's terminal.
- Each round: change it, commit, restart what changed, take a new screenshot run, ping again.
- No review, audit or full test suite between rounds; only the tests of the touched files.

## Done

- Done when the owner says it is good: record it with `bin/mc-update --gate OWNER_TRY=PASS --resolve <ask id>` (dashboard-data.md), and go on to AUDIT.
- After the review rounds, ping the owner again only if a fix changed what the owner sees.
