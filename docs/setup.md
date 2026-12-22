# Setting up Mission Control

**Setup** is the only control while the home is new, incomplete, or needs repair. Selecting it prepares the home, checks the focused local checkout, saves a local proposal when it finds a GitHub origin, and asks Orca to start your default agent in a terminal. The agent may choose its own tab title. A second click focuses the same terminal. If the agent has already exited, close the empty terminal first.

Front Desk checks the proposed repo, the base branch, the signed-in GitHub account, CI, existing rules and connected tools. Tell it which other repos to include. File tracking, human approval and the default audit work without external tracker credentials. Autonomous is the default for new setups. Review the repositories and permissions, then choose **Start Autonomous**. This registers the home folder in Orca and starts background agents. They can update issues, push changes, apply labels, merge after required approvals, submit PR reviews and run release workflows. You can limit these permissions in setup or leave automation stopped for a preview. Production approvals still require confirmation. Give tokens only to the keychain wrapper in a normal terminal.

## Updates

Each plugin version unpacks its own runtime under `~/.local/share/orca-mission-control`. When the panel of a new version opens on a finished setup, it rebuilds the playbook and points the home's `bin` link at that runtime. A watchdog started with `--panel` sees the change within seconds and continues with the new code. The dispatcher is an agent session, so it keeps its version until you restart it. A `bin` folder of your own is never replaced; you then restart the watchdog yourself. The old runtimes stay on disk because running sessions can still use them.

## Release warnings

Front Desk looks for tracked OpenAPI and Swagger contracts, migration filenames and GitHub Actions deployment dependencies. It proposes which files to watch and which app should ship first. You can review the evidence without changing your config by running `bin/mc-setup --suggest-releases <checkout>`.

The GitHub environments handler tracks one schema and one first app per repository. Warnings cover file changes, release order and rollbacks. An API edit can trigger a warning even when it is backward compatible. Confirm the production app mapping before enabling the warnings. Existing configurations stay unchanged unless you request a release setup update.

## Agent selection

Setup, Front Desk, the dispatcher and new item workers inherit **Orca → Settings → Agents**. The launcher checks again for each new session. Existing sessions keep their agent. Preview with `bin/agents --select` or `bin/agents --select --role dispatcher`.

Setup and Front Desk accept any enabled default agent that Orca can launch in a local terminal. Orca starts the agent and delivers the opening prompt. The agent needs shell access to complete setup. The plugin API opens a terminal even if you normally use Chat. If the selected agent cannot start, check Orca’s agent settings. Mission Control never silently switches providers.

The dispatcher uses a separate local launcher that supports Codex and Claude Code. If your Front Desk uses another agent, choose a supported dispatcher under `[models.dispatcher]` before enabling unattended work. This choice leaves Front Desk and item workers unchanged.

Setup continues as Front Desk in the same conversation. **Open Front Desk** focuses an existing session. A new Front Desk always uses Orca’s default independently of the dispatcher and workflow steps. To check the current choice without opening a session, run `bin/agents --select --role desk`. Front Desk reads current information when asked. It has no scheduled polling of its own.

To override a workflow step or the dispatcher, set `agent` in the relevant `[[steps]]` block or `[models.dispatcher]`. A model requires an explicit agent and effort requires a model. For older model-only settings, add the matching agent ID or remove model and effort to inherit the default.

## Monitoring

The panel checks its worker every 15 seconds. The worker starts a private collector and closes it on disconnect. Run `bin/watchdog --panel` in the home workspace to monitor the dispatcher without opening a web server. It labels cached data stale after 90 seconds and flags incomplete reads. Outside dry mode it also flags a missing watchdog timestamp or a check older than 10 minutes. The watchdog sleeps three minutes between passes and only wakes a verified, finished dispatcher with no active event waiter. Keep Orca running and the machine awake.

**Open in Orca** and **Talk to** show the agent of the item. Orca has no command to select a chat tab, so for a chat they open its workspace on the tab that is in front there. To keep that tab the agent's, the autopilot closes the finished Setup tab and the unused first shell once per workspace, after an agent lives in it and nothing has run in its shells for two minutes. Shells you used or opened later stay.

An open item keeps its latest agent open until the item is finished, so you can always talk to it. When a new agent replaces it, the autopilot closes the finished one.

A finished item is one whose pull requests are all merged or closed, or one marked `DONE` without a pull request. The autopilot closes its workspace with the idle agent, terminals and servers. It keeps the workspace, and the dispatcher hears why, while work exists only there: uncommitted changes or commits that are on no remote, also inside a submodule.

Usage caps need a compatible five-hour usage indicator. Workspace token accounting currently reads Claude Code session files only. Use time budgets for other providers.

## Where the rules live

- The home defaults to `~/mission-control`. To override it, set `MISSION_CONTROL_HOME` in the environment Orca inherits. Each installation uses one home across its local workspaces.
- `config.toml` defines repositories, global settings, steps and write switches. Repository overrides select tracker, approval, release and other handlers. One project workflow references one repo. For work spanning two repos, use two linked boards. There is one shared dispatcher and one step sequence.
- Each `projects/<id>/WORKFLOW.md` declares the repo, tracker reference and workflow status. Each `board.md` records work. An empty board or a completed project is valid. Deleting all tasks does not send you back to Setup.
- The generated `PLAYBOOK.md` names the repositories each handler applies to. Edit config, local rules or handlers, then run `bin/mc-build`. Before an automation tick can act, the program verifies the compiled document and rebuilds stale or edited copies. If compilation fails, it skips the automation. Dashboard writes also require a valid build. Prose instructions still rely on agents following them. The program can enforce only its implemented checks.
- The dashboard and Front Desk stay in preview until a live `bin/watchdog --panel` checks in for this home. If the heartbeat expires, the panel returns to read-only mode. Only standalone web users need a dashboard terminal.

## Moving an existing installation

1. Keep the existing system running while rehearsing. Use another home. Leave the rehearsal dispatcher and watchdog stopped. Do not copy runtime session handles.
2. Review write switches, approval modes, custom handlers and keychain item names. Copy agreed boards into a fresh projects directory. Preserve the originals. Map repository IDs, convert Linear project URLs to `tracker_project`, omit missing references and check any phase names that have no matching workflow step.
3. Run `bin/mc-build`, `bin/mc-setup --status` and `bin/mc-doctor` from the plugin root with the rehearsal home selected. Doctor reports absent services separately from config errors. Check project tabs, history, agent routing, approval and release scopes.
4. Before enabling work, stop the old automation for those repos and reconcile any changes since the snapshot. Start exactly one dispatcher. Enable each write kind deliberately. See [the security notes](../SECURITY.md) before changing dry mode.
