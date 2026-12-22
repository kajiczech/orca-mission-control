# Mission Control for Orca (beta)

> **Beta:** it works in daily use, but settings and behavior can still change between versions. Start with one repo, keep `merge` and `release` off until you trust it, and [report problems](https://github.com/kajiczech/orca-mission-control/issues).

Mission Control is a plugin for [Orca](https://orca.dev), the desktop app for coding agents. It is for a developer who runs many coding agents at the same time and wants to make only the decisions.

It takes issues from your tracker and gives each one its own Orca workspace. Agents design, build, test, review and ship the change. One panel shows every item, and asks you only when a person must decide.

![Mission Control with a sample storefront and a pending decision](orca/cover.png)

## What it does to your machine and repos

- It starts agents and two background terminals in Orca. The agents run with your account and use your agent subscription or API credit.
- After you select **Start Autonomous**, agents can update issues, push branches, label and merge pull requests, submit reviews and start release workflows. You choose which of these six permissions are on. Nothing outside your machine changes before that.
- It adds worktrees and branches to your repos, and removes them when the work is finished and pushed.
- It reads what you type to an item's agent, so that the dispatcher knows your decisions. It also counts the tokens in the Claude Code session files of these workspaces.
- It keeps its files in `~/mission-control` (settings, boards, logs) and `~/.local/share/orca-mission-control` (the unpacked plugin). Keys stay in the macOS keychain. Nothing is sent to the authors.

The checks reduce mistakes. They are not a sandbox: read [the limits](#safety-and-its-limits) first.

## Requirements

- macOS and Orca 1.4.314 or newer, with its `orca` command on `PATH`
- git, and the [GitHub CLI](https://cli.github.com) logged in with the `repo` scope
- Python 3.11 or newer as `python3` (no packages needed)
- A coding agent in Orca. Background work needs Claude Code or Codex for the dispatcher ([agent selection](docs/setup.md#agent-selection))

## Try the demo

The demo needs no repo and no account. It makes a sample home in a temporary folder and changes nothing outside it.

```sh
git clone https://github.com/kajiczech/orca-mission-control.git
orca-mission-control/bin/mc-demo
```

Open the printed address in an Orca browser tab. Stop the demo with Ctrl-C.

## Install

1. In Orca open **Settings > Plugins > From a Git URL** and paste `https://github.com/kajiczech/orca-mission-control`. Or run `orca plugin install kajiczech/orca-mission-control` and follow its output. Review the requested access, then approve it.
2. Open a local checkout, select **Mission Control** in the sidebar and click **Setup**. An agent, the Front Desk, reads your repo, proposes the settings and asks only what it could not find. Nothing runs in the background yet.
3. Review the repos and the permissions, then choose **Start Autonomous**. To look around first, leave it stopped: the panel stays read-only.

Update in **Settings > Plugins** or with `orca plugin update kajiczech.mission-control`. Your settings and boards stay ([updates](docs/setup.md#updates)).

You can also run it [from Claude Code without the panel](docs/setup.md#without-the-orca-panel).

## Stop and remove

**Stop:** in Orca, close the terminal `mission-control-watchdog` first, then `mission-control-dispatcher`. The order matters: the watchdog opens the dispatcher again. Item agents that already run finish their turn; close their workspaces to stop them at once. **Start Autonomous** starts everything again.

**Remove:**

1. Stop it as above.
2. Run `orca plugin uninstall kajiczech.mission-control`, or remove it in **Settings > Plugins**.
3. Delete `~/.local/share/orca-mission-control` and, when you no longer need the boards and logs, `~/mission-control`.
4. Delete the keychain items you made with `bin/mc-key` (default names `mission-control-linear` and `mission-control-sentry`).

Workspaces, branches and pull requests of open items stay until you remove them.

## How it works

```mermaid
flowchart LR
  you([You]) <--> desk[Front Desk]
  you <--> panel[Panel]
  desk --> home[(Home folder<br/>settings and boards)]
  home --> panel
  dispatcher[Dispatcher] <--> home
  dispatcher --> items[Item agents<br/>one workspace each]
  items --> repo[(Your repo<br/>branches and PRs)]
  watchdog[Watchdog and autopilot] --> dispatcher
  watchdog --> repo
```

- **Front Desk** is the agent you talk to. It answers questions and passes on your decisions.
- **Dispatcher** is a second agent. It takes in issues, starts the item agents and keeps the boards.
- **Item agents** each drive one item from build to merge, in one workspace. The latest agent stays open until its item is finished, so you can always talk to it.
- **Watchdog and autopilot** are scripts for the mechanical work: restart a stopped dispatcher, label and merge ready pull requests, track releases, close finished workspaces.

An item goes through these steps: design, plan review, sign-off, build, your try, audit, code review, manual test, push, CI, approval, merge, release check. You can turn steps off, add your own, and choose an agent, a model and a budget for each step.

The parts that differ between teams are **handlers**. `config.toml` selects one for each area, also per repo:

| Area | Handlers |
|---|---|
| Tracker | `tracker-files` (default), `tracker-github`, `tracker-linear` |
| Approval | `approval-human` (default), `approval-bot` |
| Audit | `audit-default` |
| Releases (optional) | `releases-github-environments` |
| Bugs (optional) | `bugs-sentry` |
| Review requests from your team (optional) | `reviews-github-requests`, `reviews-slack-dm` |
| Notifications (optional) | `notify-macos`, `notify-slack-dm` |

You can [write your own](CONTRIBUTING.md#write-a-handler).

## Safety and its limits

- **Permissions.** Each outside write belongs to one of six kinds: `tracker`, `push`, `label`, `merge`, `approval`, `release`. A kind that is off is refused and becomes a question to you.
- **Dry mode.** With `MC_DRY=1` every outside write is refused.
- **Fixed limits.** Never push to the base branch, never use `--admin`, never merge over red checks. No setting can remove these.
- **Log.** Each outside write is a line in `actions.jsonl` with a hint how to undo it.

**The limit:** a command filter first on `PATH` enforces the permissions and dry mode. It covers the plugin's scripts, the dispatcher and the Front Desk's command runner. **It does not yet cover the commands of item agents.** Those follow the same rules only as written instructions. Protect your base branch on GitHub, and give the agents only the access you accept. [SECURITY.md](SECURITY.md) has the details.

## More

- [Setup, updates, agents, monitoring and migration](docs/setup.md)
- [Contributing: tests, build, handlers, releases](CONTRIBUTING.md)
- [Security](SECURITY.md)

License: [MIT](LICENSE)
