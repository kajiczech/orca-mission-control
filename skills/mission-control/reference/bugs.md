# Bug intake

Read this when the bugs area is on: for the intake (first tick of each day, then every 2 hours) and when a bug item is in RANK, TRIAGE or its 24-hour check. The bugs handler in the playbook names the source, the bug project and the state file. The goal: fix real code bugs automatically, include the old backlog, report infrastructure causes only.

## Ranking

Fix the most impactful bug first. `areas.call('bugs', 'rank')` (or the handler's adapter `rank --top 10`) returns the open bugs that Mission Control has not handled, best first, with the reason for each score.

## RANK (only when the bug project has a free slot)

One read-only worker in the home workspace, with no worktree, gets the top 10 rows. For each row it reads the latest event and the code it points at, and writes `projects/<bug project>/plans/ranking-<YYYY-MM-DD-HHMM>.md`:
- it groups the rows by root cause (one cause = one item);
- per group: what the user loses, real reach, likely cause, verdict guess (FIX, NOISE, INFRA), fix size (S, M, L) and confidence;
- the pick: the group with the highest impact per fix effort, among FIX guesses with medium or high confidence. One line on why it beats the second.

The dispatcher files the pick as a tracker issue in the bug project (with the ranking line and the source links), writes every bug of the group into the state file under "filed", and starts it at TRIAGE. INFRA guesses go to "ignored" only after TRIAGE confirms them.

## TRIAGE

One read-only worker in the item's workspace reads the stack trace and the code. Verdict:
- FIX → write the short plan (cause, fix, failing test) and go on to PLAN_REVIEW or SIGNOFF (phases.md).
- NOISE → if the right fix is to report less, that is a FIX. Otherwise add it to "ignored" with the reason and cancel the issue.
- INFRA → add it to "ignored" with `infra: <reason>`, cancel the issue, and tell the owner in one line.

Never resolve or mute a bug in the source tool.

## The 24-hour check (dispatcher)

After the release, the item waits 24 hours. Then the dispatcher reads the bugs of the group for new events after the release. None → issue `DONE`. New events → back to TRIAGE (attempt + 1).
