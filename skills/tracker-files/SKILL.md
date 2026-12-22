---
name: tracker-files
area: tracker
contract: 1
description: Issue files in the home folder as the tracker, for a start without a tracker tool and for the demo.
---

## Tracker: issue files

- Issues are files `<home>/issues/<REPO>-<n>.md` (REPO = the repo id in upper case, so two repos never share a file name). They are personal and git-ignored.
- The first lines of a file: `key: SHOP-12`, `title: <one line>`, `status: BACKLOG|TODO|IN_PROGRESS|IN_REVIEW|DONE|CANCELED`, `repo: <repo id>`, and optionally `project: <tracker_project>`. The rest is the issue text.
- A project's `tracker_project` is the `project:` value of its issues, or `*` for every issue of the repo. An issue without `project:` belongs only to `*`.
- Create an issue: the next free number for the repo, the lines above with `status: TODO` (start it) or `status: BACKLOG` (keep it for later). Set status through the adapter (`set-status`); it needs `[writes] tracker = true` like any tracker.
- Link a PR: add a line `pr: <url>` to the issue text.

No settings.

Never: renumber or delete an issue file; a dropped issue gets `status: CANCELED`.
