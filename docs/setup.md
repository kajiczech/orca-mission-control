# Setting up Mission Control

## The first setup

1. Select **Setup** in the panel. It is the only control while the home is new, incomplete or needs repair. It prepares the home, checks the open local checkout, and asks Orca to start your default agent in a terminal. A second click shows the same terminal. When that agent has already exited, close the empty terminal first.
2. The agent, the Front Desk, checks the repo, the base branch, your GitHub login, CI, existing rules and connected tools. Tell it which other repos to include. The defaults need no extra account: issues in files, approval by a person, and the default audit.
3. Review the repos and the six permissions. You can limit them. Enter tokens only with `bin/mc-key` in a normal terminal.
4. Choose **Start Autonomous**. This registers the home folder in Orca and starts the watchdog and the dispatcher. Leave it for a preview. A production release still needs your confirmation.

An interrupted setup continues where it stopped. To change one area later, ask the Front Desk, for example "change the tracker". `bin/mc-doctor` checks the machine, the config and the playbook, and prints one fix per problem.

## Without the Orca panel

You can run Mission Control from Claude Code, with a web page instead of the panel. Orca is still required for the workspaces.

1. In Claude Code:

   ```
   /plugin marketplace add kajiczech/orca-mission-control
   /plugin install orca-mission-control@orca-mission-control
   ```

   Or start it from a clone: `claude --plugin-dir <clone>`.
2. Type `/mission-control-setup` in your repo. It asks for the repos, reads them, proposes the settings and writes the home. Type `/mission-control-setup <area>` later to change one area.
3. Review the permissions.
4. Setup starts three Orca terminals: `mission-control-dashboard`, `mission-control-watchdog` and `mission-control-dispatcher`. For a rehearsal, set `MC_DRY=1` before you start.

To stop, close the watchdog terminal first, then the other two.

## Updates

Each version unpacks its own runtime under `~/.local/share/orca-mission-control`. When the panel of a new version opens on a finished setup, it rebuilds the playbook and points the home's `bin` link at the new runtime.

- A watchdog started with `--panel` continues with the new code within seconds.
- The dispatcher is an agent session. It keeps its version until you restart it.
- A `bin` folder of your own is never replaced. Restart the watchdog yourself then.
- Old runtimes stay on disk, because running sessions can still use them.
- Install one copy of the plugin only. A second copy, for example a local build, would share the same home.

## Release warnings

Front Desk looks for tracked OpenAPI and Swagger contracts, migration filenames and GitHub Actions deployment dependencies. It proposes which files to watch and which app should ship first. You can review the evidence without changing your config by running `bin/mc-setup --suggest-releases <checkout>`.

The GitHub environments handler tracks one schema and one first app per repository. Warnings cover file changes, release order and rollbacks. An API edit can trigger a warning even when it is backward compatible. Confirm the production app mapping before enabling the warnings. Existing configurations stay unchanged unless you request a release setup update.

## Agent selection

Setup, Front Desk, the dispatcher and new item workers inherit **Orca → Settings → Agents**. The launcher checks again for each new session. Existing sessions keep their agent. Preview with `bin/agents --select` or `bin/agents --select --role dispatcher`.

Setup and Front Desk accept any enabled default agent that Orca can launch in a local terminal. Orca starts the agent and delivers the opening prompt. The agent needs shell access to complete setup. The plugin API opens a terminal even if you normally use Chat. If the selected agent cannot start, check Orca’s agent settings. Mission Control never silently switches providers.

The dispatcher uses a separate local launcher that supports Codex and Claude Code. If your Front Desk uses another agent, choose a supported dispatcher under `[models.dispatcher]` before enabling unattended work. This choice leaves Front Desk and item workers unchanged.

Setup continues as Front Desk in the same conversation. **Open Front Desk** focuses an existing session. A new Front Desk always uses Orca’s default independently of the dispatcher and workflow steps. To check the current choice without opening a session, run `bin/agents --select --role desk`. Front Desk reads current information when asked. It has no scheduled polling of its own.

To choose the model of one step, add it to `[models]` in `config.toml`:

```toml
[models]
AUDIT = { agent = "claude", model = "opus" }
```

For the critic steps (`PLAN_REVIEW`, `AUDIT`, `REVIEW`, `MANUAL_TEST`) on Claude Code this is enforced: autopilot does not label or merge a pull request until the session files prove that the step ran on that model. Only you can skip such a step.

You can also set `agent` in a `[[steps]]` block or in `[models.dispatcher]`. A model requires an explicit agent and effort requires a model. For older model-only settings, add the matching agent ID or remove model and effort to inherit the default.

## Monitoring

The panel checks its worker every 15 seconds. The worker starts a private collector and closes it on disconnect. Run `bin/watchdog --panel` in the home workspace to monitor the dispatcher without opening a web server. It labels cached data stale after 90 seconds and flags incomplete reads. Outside dry mode it also flags a missing watchdog timestamp or a check older than 10 minutes. The watchdog sleeps three minutes between passes and only wakes a verified, finished dispatcher with no active event waiter. Keep Orca running and the machine awake.

### Agents and workspaces

**Open in Orca** and **Talk to** show the agent of the item. Orca has no command to select a chat tab, so for a chat they open its workspace on the tab that is in front there. To keep that tab the agent's, the autopilot closes the finished Setup tab and the unused first shell once per workspace, after an agent lives in it and nothing has run in its shells for two minutes. Shells you used or opened later stay.

An open item keeps its latest agent open until the item is finished, so you can always talk to it. When a new agent replaces it, the autopilot closes the finished one.

A finished item is one whose pull requests are all merged or closed, or one marked `DONE` without a pull request. The autopilot closes its workspace with the idle agent, terminals and servers. It keeps the workspace, and the dispatcher hears why, while work exists only there: uncommitted changes or commits that are on no remote, also inside a submodule.

### Usage limits

Usage caps need a compatible five-hour usage indicator. Workspace token accounting currently reads Claude Code session files only. Use time budgets for other providers.

## Change the workflow

Ask the Front Desk in your own words, or edit the files. Every default can change:

| You want to | Change |
|---|---|
| Skip or add a step, or give it another agent, model or budget | `[[steps]]` in `config.toml` |
| Approve no plans, or try no changes yourself | `on = false` for the step `SIGNOFF` or `OWNER_TRY` |
| Try every change before the merge | `human_test_default: always` in the project's `WORKFLOW.md` |
| Give a GO before every merge | a new step with `driver = "OWNER"` before `PUSHED` in `[[steps]]` |
| Let approved pull requests of a project merge by themselves, or not | `allow.merge_queue` in `WORKFLOW.md` |
| Keep each released item open until you have checked it fully | `close_unchecked: never` in `WORKFLOW.md` |
| Use another tracker, approval, audit, release or notification handler | `[areas]` in `config.toml`, also per repo |
| Add a rule of your own | a line in `local/rules.md` |
| Limit what may leave your machine | `[writes]` in `config.toml` |

You cannot turn off the [fixed limits](../README.md#safety-and-its-limits).

## Where the rules live

- The home defaults to `~/mission-control`. To override it, set `MISSION_CONTROL_HOME` in the environment Orca inherits. Each installation uses one home across its local workspaces.
- `config.toml` defines repositories, global settings, steps and write switches. Repository overrides select tracker, approval, release and other handlers. One project workflow references one repo. For work spanning two repos, use two linked boards. There is one shared dispatcher and one step sequence.
- Each `projects/<id>/WORKFLOW.md` declares the repo, the tracker reference, the status and what the autopilot may do in this project (`allow`). The generated playbook lists all keys with their defaults (Projects). Each `board.md` records work. An empty board or a completed project is valid. Deleting all tasks does not send you back to Setup.
- Each repo has a **Quick tasks** project (`projects/QUICK`) for small work without a project of its own. The panel shows it when it has an item. In a home from before 0.1.1 it may not merge until you set `allow.merge_queue: true` in its `WORKFLOW.md`. If you do not want it, set `status: DONE` there; a deleted folder comes back.
- The generated `PLAYBOOK.md` names the repositories each handler applies to. Edit config, local rules or handlers, then run `bin/mc-build`. The autopilot and the dashboard rebuild a stale or edited playbook before they act, and do nothing when the build fails. Agents follow the text of the playbook; only the checks in code are enforced.
- The dashboard and Front Desk stay in preview until a live `bin/watchdog --panel` checks in for this home. If the heartbeat expires, the panel returns to read-only mode. Only standalone web users need a dashboard terminal.

## Moving an existing installation

1. Keep the existing system running while rehearsing. Use another home. Leave the rehearsal dispatcher and watchdog stopped. Do not copy runtime session handles.
2. Review write switches, approval modes, custom handlers and keychain item names. Copy agreed boards into a fresh projects directory. Preserve the originals. Map repository IDs, convert Linear project URLs to `tracker_project`, set `allow.merge_queue` for each project where the autopilot may merge, omit missing references and check any phase names that have no matching workflow step.
3. Run `bin/mc-build`, `bin/mc-setup --status` and `bin/mc-doctor` from the plugin root with the rehearsal home selected. Doctor reports absent services separately from config errors. Check project tabs, history, agent routing, approval and release scopes.
4. Before enabling work, stop the old automation for those repos and reconcile any changes since the snapshot. Start exactly one dispatcher. Enable each write kind deliberately. See [the security notes](../SECURITY.md) before changing dry mode.
