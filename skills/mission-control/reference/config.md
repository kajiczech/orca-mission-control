# config.toml

Read this when you need a key of `$MISSION_CONTROL_HOME/config.toml`. One line per key. `bin/mc-doctor` checks the file; `bin/mc-build` compiles the playbook from it.

| Key | Meaning |
|---|---|
| `version` | Format version of this file (1). Any other value is refused. |
| `owner.github_login` | The owner's GitHub login. Without it, scripts ask `gh api user`. |
| `owner.name`, `owner.timezone` | Shown in briefs and notifications. |
| `home.dashboard_port` | Port of the local dashboard (default 8765). |
| `repos[].id` | Short id of a repo; a project's `repo:` names it. |
| `repos[].github` | `owner/name` on GitHub. |
| `repos[].checkout` | The main local checkout (fetches, worktree list, release reads). |
| `repos[].base` | The base branch (default `main`). |
| `repos[].orca_repo` | The repo name in Orca (`--repo name:<orca_repo>`). |
| `repos[].workspaces_root` | The folder where Orca creates this repo's workspaces. |
| `repos[].areas.<area>` | Another handler for one area in this repo only. |
| `steps[]` | The workflow, in order. Without it, the default steps (core, The flow). |
| `steps[].name` | Upper-case step id. |
| `steps[].driver` | `WORKER`, `OWNER` or `AUTOPILOT`. |
| `steps[].on` | `false` takes the step out of the flow. APPROVAL, QUEUE, SHIP_CHECK and DONE must stay in the list, in this order. |
| `steps[].spec` | A spec file in `local/steps/` that replaces the shipped `steps/<STEP>.md`. |
| `steps[].agent` | Optional worker override (an enabled Orca agent ID). Otherwise inherit Orca Settings → Agents on each fresh launch. |
| `steps[].model`, `steps[].effort` | Optional model and effort. Effort requires a model. Set an explicit agent whenever you pin a model. |
| `steps[].budget_tokens`, `steps[].budget_minutes` | Over budget, autopilot stops the item and asks the owner. 0 = no budget. |
| `writes.tracker`, `writes.push`, `writes.label`, `writes.merge`, `writes.approval`, `writes.release` | Write kinds that are on (core, Dry run and write kinds). A missing one is `false`; setup proposes all six. |
| `models.<STEP>` | `{ agent, model, effort }` for one step, for example `AUDIT = { agent = "claude", model = "opus" }`, without a `[[steps]]` list. For PLAN_REVIEW, AUDIT, REVIEW and MANUAL_TEST with the agent `claude`, a pin (here or in `[[steps]]`) is enforced: a PASS counts only when Claude Code's session files show that the newest run used this model, and autopilot does not label or merge before it. `opus` fits every Opus version. The runs of other agents cannot be checked. |
| `models.dispatcher` | Optional `{ agent, model, effort }` for a new dispatcher. A model requires an agent. |
| `machine.review_slots` | Number of port slots for team reviews. |
| `machine.scan_services` | `false` hides this machine's dev servers and Docker stacks from the dashboard (the demo uses it). Default `true`. |
| `machine.test_db_prefix` | Prefix of the test databases agents create and drop. |
| `phases.aliases` | Old step or side-state names on boards, mapped to current names (for example `{ PLAN = "DESIGN", SIGNOFF_ME = "SIGNOFF_OWNER" }`). |
| `areas.<area>.skill` | The handler skill of an area; no skill = area off (reference/areas.md). |
| `areas.<area>.settings` | The handler's own settings, keychain item names included. |

Environment: `MISSION_CONTROL_HOME` (the home folder), `MC_DRY=1` (refuse every outside write; a key wrapper may still read a keychain item that a handler's `key_item` names).
