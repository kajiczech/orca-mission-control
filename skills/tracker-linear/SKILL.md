---
name: tracker-linear
area: tracker
contract: 1
description: Linear as the tracker. Issues of a Linear project, their status, keys like TEAM-123.
---

## Tracker: Linear

- A project's `tracker_project` is the Linear project URL or its exact name.
- Read issues and set status through the adapter (`describe`, `issues`, `set-status`). For what it cannot do (comments, labels, linking a PR, creating an issue), use the Linear MCP tools when they are connected, else `bin/linear-gql '<query>'`.
- Status by Linear state type: Backlog and Triage = BACKLOG (not started by itself), Unstarted = TODO, Started = IN_PROGRESS (IN_REVIEW when the name contains "review"), Completed = DONE, Canceled or Duplicate = CANCELED.
- Create an issue in the project's team, with the label in `settings.label` when it is set. Link the PR by a comment with its URL (Linear also links PRs whose branch or title holds the key).
- Close a project: set the Linear project to Completed. Revive: set it back to In Progress.

Settings (`[areas.tracker.settings]`):
- `team`: the team key (for example `SHOP`); it makes the key pattern exact.
- `workspace`: the Linear workspace slug, for issue links.
- `states`: a map from your Linear state names to BACKLOG, TODO, IN_PROGRESS, IN_REVIEW, DONE, CANCELED, when the state types are not enough (for example `{ "Ready for QA" = "IN_REVIEW" }`).
- `label`: a label added to every issue Mission Control works on.
- `key_item`: the keychain item of the Linear API key (default `mission-control-linear`; add it with `bin/mc-key`).

Never: delete an issue, change another person's assignment, or post in a team channel.
