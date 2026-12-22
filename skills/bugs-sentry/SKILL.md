---
name: bugs-sentry
area: bugs
contract: 1
description: Rank unresolved Sentry issues by impact with configured weights; fix real code bugs.
---

## Bugs: Sentry

- The intake runs `rank --top 10` (reference/bugs.md). Impact = reach (users in 14 days, or events / 50 without user data) x level x priority x area weight x trend x new or regressed x unhandled; a likely infrastructure error counts 0.3.
- The latest event of an issue: `bin/sentry-api /api/0/organizations/<org>/issues/<id>/events/latest/`.
- The state file (`settings.state_file`, under the home) holds `"filed"` (issue id -> tracker key) and `"ignored"` (issue id -> reason). The dispatcher writes it; ranked rows skip both.

Settings (`[areas.bugs.settings]`):
- `org`, `projects` (Sentry project slugs), `environment` (default `production`).
- `weights`: a list of `{ name, pattern, weight }`; the first pattern that matches the title or culprit sets the area weight (upper and lower case are the same). No weights = every area counts 1.
- `infra_pattern`: a regular expression for errors that are likely infrastructure.
- `bugs_project`: the project id on the boards that holds bug items.
- `state_file`: for example `projects/BUGS/sentry.json`.
- `key_item`: the keychain item of the Sentry token (read scopes only; default `mission-control-sentry`).

Never: resolve, mute, assign or comment on a Sentry issue.
