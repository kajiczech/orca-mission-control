<div align="center">

<a href="https://orca.dev/plugins/kajiczech/orca-mission-control"><img src="orca/media/cover.webp" alt="Mission Control: your agents do the work, you make the decisions. Learns your repos, adjusts to your workflow, modular." width="900"></a>

# Mission Control for Orca

[![Version](https://img.shields.io/github/v/tag/kajiczech/orca-mission-control?label=version&color=6d7ff2)](https://github.com/kajiczech/orca-mission-control/releases) [![CI](https://github.com/kajiczech/orca-mission-control/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/kajiczech/orca-mission-control/actions/workflows/ci.yml) [![Orca plugin](https://img.shields.io/badge/Orca-plugin-6d7ff2)](https://orca.dev/plugins/kajiczech/orca-mission-control) ![macOS](https://img.shields.io/badge/macOS-only-lightgrey) [![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[**Install**](#install) · [Try the demo](#try-the-demo) · [How it works](#how-it-works) · [Setup guide](docs/setup.md) · [Safety](#safety-and-its-limits)

</div>

You can start ten coding agents. Then you spend the day hunting through terminals to find the one that waits for you.

Mission Control ends that. It takes issues from your tracker, gives each one its own [Orca](https://orca.dev) workspace, and drives it through plan, build, tests, review and release. One panel shows everything, and asks you only when a person must decide.

> [!NOTE]
> **Beta:** it works in daily use, but settings and behavior can still change between versions. Start with one repo, keep `merge` and `release` off until you trust it, and [report problems](https://github.com/kajiczech/orca-mission-control/issues).

## Why you will want it

- **It learns from your repositories.** Setup reads your CI, code owners, agent rules, test commands, labels and how your pull requests get approved. It proposes the settings and asks only what it could not find. Later, when you correct an agent, it offers to save that as a rule, so you do not have to say it twice.
- **It adjusts to your workflow.** Turn steps off, add your own, and choose the agent, model and budget for each step. Small fixes skip the ceremony. Risky changes get a plan that you sign off.
- **It is modular.** Tracker, approvals, audit, releases, bugs, team reviews and notifications are separate parts. Swap one for another, also per repo. When none fits, setup can write one with you.
- **You see results, not promises.** Agents test their work and put screenshots of visible changes on the task. You try it with one click.
- **You stay in control.** Six separate permissions decide what may leave your machine, and every logged write comes with a hint how to undo it.

## See it

**Every project, agent and question in one place**

![The Projects view: one plan waits for an answer, and a task in progress shows its steps, agent and screenshots](orca/media/overview.webp)

| Decide once, before the build | Get reviews that are ready to approve |
|---|---|
| ![A short plan with options and a recommendation](orca/media/plan.webp) | ![A team review with screenshots and a guide](orca/media/reviews.webp) |
| **Release from the same page** | **Light theme included** |
| ![Two apps with the changes that wait for release](orca/media/releases.webp) | ![The Projects view in the light theme](orca/media/light.webp) |

The pictures show the real interface with an invented shop.

## Requirements

- macOS and Orca 1.4.314 or newer, with its `orca` command on `PATH`
- git, and the [GitHub CLI](https://cli.github.com) logged in with the `repo` scope
- Python 3.11 or newer as `python3` (no packages needed)
- A coding agent in Orca. Background work needs Claude Code or Codex for the dispatcher ([agent selection](docs/setup.md#agent-selection))

## Install

> [!IMPORTANT]
> Agents run with your account and can change your repos. Read [what it does to your machine and repos](#what-it-does-to-your-machine-and-repos) first.

1. Open [Mission Control in the Orca directory](https://orca.dev/plugins/kajiczech/orca-mission-control) and install it from there. Or in Orca open **Settings > Plugins > From a Git URL** and paste `https://github.com/kajiczech/orca-mission-control`. Or run `orca plugin install kajiczech/orca-mission-control` and follow its output. Review the requested access, then approve it.
2. Open a local checkout, select **Mission Control** in the sidebar and click **Setup**. An agent, the Front Desk, reads your repo, proposes the settings and asks only what it could not find. Nothing runs in the background yet.
3. Review the repos and the permissions, then choose **Start Autonomous**. To look around first, leave it stopped: the panel stays read-only.

Update in **Settings > Plugins** or with `orca plugin update kajiczech.mission-control`. Your settings and boards stay ([updates](docs/setup.md#updates)).

You can also run it [from Claude Code without the panel](docs/setup.md#without-the-orca-panel).

## Try the demo

The demo needs no repo and no account. It makes a sample home in a temporary folder and changes nothing outside it.

```sh
git clone https://github.com/kajiczech/orca-mission-control.git
orca-mission-control/bin/mc-demo
```

Open the printed address in an Orca browser tab. Stop the demo with Ctrl-C.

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

## What it does to your machine and repos

- It starts agents and two background terminals in Orca. The agents run with your account and use your agent subscription or API credit.
- After you select **Start Autonomous**, agents can update issues, push branches, label and merge pull requests, submit reviews and start release workflows. You choose which of these six permissions are on. Nothing outside your machine changes before that.
- It adds worktrees and branches to your repos, and removes them when the work is finished and pushed.
- It reads what you type to an item's agent, so that the dispatcher knows your decisions. It also counts the tokens in the Claude Code session files of these workspaces.
- It keeps its files in `~/mission-control` (settings, boards, logs) and `~/.local/share/orca-mission-control` (the unpacked plugin). Keys stay in the macOS keychain. Nothing is sent to the authors.

The checks reduce mistakes. They are not a sandbox: read [the limits](#safety-and-its-limits) first.

## Safety and its limits

- **Permissions.** Each outside write belongs to one of six kinds: `tracker`, `push`, `label`, `merge`, `approval`, `release`. A kind that is off is refused and becomes a question to you.
- **Dry mode.** With `MC_DRY=1` every outside write is refused.
- **Fixed limits.** Never push to the base branch, never use `--admin`, never merge over red checks. No setting can remove these.
- **Log.** Each outside write is a line in `actions.jsonl` with a hint how to undo it.

**The limit:** a command filter first on `PATH` enforces the permissions and dry mode. It covers the plugin's scripts, the dispatcher and the Front Desk's command runner. **It does not yet cover the commands of item agents.** Those follow the same rules only as written instructions. Protect your base branch on GitHub, and give the agents only the access you accept. [SECURITY.md](SECURITY.md) has the details.

## Stop and remove

**Stop:** in Orca, close the terminal `mission-control-watchdog` first, then `mission-control-dispatcher`. The order matters: the watchdog opens the dispatcher again. Item agents that already run finish their turn; close their workspaces to stop them at once. **Start Autonomous** starts everything again.

**Remove:**

1. Stop it as above.
2. Run `orca plugin uninstall kajiczech.mission-control`, or remove it in **Settings > Plugins**.
3. Delete `~/.local/share/orca-mission-control` and, when you no longer need the boards and logs, `~/mission-control`.
4. Delete the keychain items you made with `bin/mc-key` (default names `mission-control-linear` and `mission-control-sentry`).

Workspaces, branches and pull requests of open items stay until you remove them.

## More

- [Setup, updates, agents, monitoring and migration](docs/setup.md)
- [Contributing: tests, build, handlers, releases](CONTRIBUTING.md)
- [Security](SECURITY.md)

License: [MIT](LICENSE)
