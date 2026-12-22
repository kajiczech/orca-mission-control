---
name: releases-github-environments
area: releases
contract: 1
description: What is live per app from GitHub deployments; release and roll back from the dashboard's Releases tab.
---

## Releases: GitHub environments

- Each app deploys to production through a GitHub Actions job that waits for an environment approval. GitHub records a deployment for each run; a newer run contains everything older.
- Use squash merges: the PR number comes from the `(#<number>)` that GitHub puts at the end of the commit subject. A rebase merge shows its commits without the PR. A PR that arrives as a merge commit is not shown.
- The dashboard's Releases tab shows, per app: what is live, the merged PRs that wait, the waiting run that ships them, and the older deploys that can be restored. The owner clicks Release or Rollback there; agents never approve a deploy.
- Autopilot reads `status` to know when an item's merge commit is live, and reports a failed deploy in Needs you.
- `approve` and `rerun` are writes of kind `merge`: they run only from the dashboard buttons, never from an agent.

Settings (`[areas.releases.settings]`):
- `apps`: a list of `{ key, title, environment, workflow_name, paths, deploy_first }`. `workflow_name` (a regular expression on the deploy run name) says which runs ship this app. `paths` are the folders whose changes the app ships; `deploy_first = true` marks the app that must be live before the others (for example the API).
- `migration_pattern`: a regular expression for new migration files (a rollback across them gets a warning).
- `schema_path`: the API schema file; a release that needs a newer schema of the deploy-first app gets a warning.
- `deploy_run_pattern`: a regular expression for the names of deploy workflow runs.
- `run_filters`: deploy runs of things that are not on the Releases tab, as `{ workflow_name, paths, except_paths }`: such a run concerns only a PR that touches `paths` and not `except_paths`. Checked before `apps`.
- `applied_before_merge`: path prefixes whose changes are applied before the merge (for example infrastructure); such a PR counts as released at merge.

Never: approve a deploy for the owner, re-run a deploy that the owner did not click, or change an environment's protection rules.
