---
name: tracker-github
area: tracker
contract: 1
description: GitHub Issues as the tracker. Status is a label; keys are #123.
---

## Tracker: GitHub Issues

- A project's `tracker_project` is a label that marks its issues (or `*` for every issue of the repo). 1000 or more matching issues, closed ones included, are an error: use a label.
- Status: one of three labels (`settings.labels`, default `status: todo`, `status: in progress`, `status: in review`). TODO needs its label: an open issue without a status label is in the BACKLOG and is not started by itself. Closed = DONE; closed as not planned = CANCELED. Setting an open status reopens a closed issue. With two status labels, the most advanced one wins.
- Before the first status write, the three labels must exist in the repo. Creating them needs the owner's yes: ask once, then `gh label create "<name>" --repo <repo>` for each.
- Create an issue with `gh issue create --repo <repo> --label <project label>`. Link the PR by `Closes #<n>` in the PR body.
- Close a project: close its milestone when it has one. Otherwise only the board says DONE.

Settings (`[areas.tracker.settings]`): `labels` = a map from TODO, IN_PROGRESS, IN_REVIEW to your label names.

Never: delete an issue or a label, edit another person's issue text, or lock a conversation.
