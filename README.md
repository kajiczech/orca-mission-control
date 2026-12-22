# Mission Control for Orca

Mission Control lets one developer run many pieces of work at the same time with Orca agents, and stay in charge of the decisions only. It takes issues from your tracker, gives each item its own Orca workspace, and has agents design, build, test, review and ship it. You see everything on one local dashboard, and you get asked only when a person must decide.

![Mission Control with a sample storefront and a pending decision](orca/cover.png)

## Start in Orca

1. In Orca open **Settings → Plugins → Add plugin → From a Git URL** and paste `https://github.com/kajiczech/orca-mission-control`. Orca picks the newest version tag. Review the requested access, then install. In a terminal, `orca plugin install kajiczech/orca-mission-control` prints the access request and the exact command that approves it.
2. Open a local checkout, select **Mission Control** in the sidebar and click **Setup**. Front Desk opens with your default Orca agent. It proposes a repository, checks the tools and helps you choose a tracker and approval rules. You can add other repositories and resume a partial setup.
3. Autonomous is the default for new setups. Review the proposed permissions and choose **Start Autonomous** to start background work. The same panel follows you between workspaces.

Update from **Settings → Plugins**, or with `orca plugin update kajiczech.mission-control`. The panel moves your home to the new version and the watchdog follows. Your settings and boards stay. A running dispatcher keeps its version until you restart it. Install one copy only: a second copy, for example a local build, would share the same home.

The sidebar uses a trusted worker with your macOS account access. Orca asks for workspace read and write access, agent launch, and private plugin storage. The worker uses these to locate local workspaces, start and refocus Front Desk across workspaces, and run the panel through a private pipe. The sidebar needs no browser tab or web server. Review [the permission and data boundaries](SECURITY.md) before approving.

To try a local source copy, run `orca plugin install . --json` in the repository root and review the exact approval request Orca returns. The checked-in panel includes the runtime and Markdown renderer. End users do not need npm. See [the demo script](docs/demo/script.md) and [setup and migration notes](docs/setup.md).

In **Needs you**, press **Enter** or choose **Respond** to hand the task back. The request disappears after delivery. A new question or test round brings it back. Use **Mark resolved** when you have already handled the request.

## What it does

- **Takes in work** from your tracker (Linear, GitHub Issues, or plain files), and optionally from Sentry errors and from your teammates' review requests.
- **Gets each item done** in its own Orca workspace: design, plan, build test-first, audit, review, and a manual test in an Orca browser tab or simulator, with screenshots.
- **Ships it**: one pull request, CI fixes, the approval your rules ask for, the merge queue, and a release check.
- **Asks you only when a person is needed**: a product decision, a plan sign-off, a look-and-feel test, a production approval.
- **Shows everything on one dashboard**: what needs you, each item step by step, agents, pull requests, screenshots, the action log, cost per item.
- **Autonomous by default**. Agents can update issues, push code, apply labels, merge, submit PR reviews and run release workflows under your approval rules. Leave automation stopped to preview.

## Requirements

- macOS (the keychain, notifications and Orca simulators are macOS features).
- Orca (the desktop app for agent workspaces) with its command line tool on `PATH`.
- Any [Orca terminal agent](docs/setup.md#agent-selection) with shell access as your default for Front Desk. Unattended dispatch has separate requirements.
- git and the [GitHub CLI](https://cli.github.com), logged in with the `repo` scope.
- Python 3.11 or newer as `python3` (standard library only; nothing to install).

## Try the demo first (5 minutes, no repo needed)

```sh
git clone https://github.com/kajiczech/orca-mission-control.git ~/orca-mission-control
~/orca-mission-control/bin/mc-demo
```

`bin/mc-demo` makes a sample home in a temp folder: a sample repo, issues in files, and one item at each step. It starts the dashboard with `MC_DRY=1`, so nothing outside the temp folder changes. Open the printed URL in an Orca browser tab:

```sh
orca tab create --url http://127.0.0.1:8790
```

## Standalone Claude Code setup

1. If you prefer to run without the sidebar, install the plugin in Claude Code:

   ```
   /plugin marketplace add kajiczech/orca-mission-control
   /plugin install orca-mission-control@orca-mission-control
   ```

   Or load it from a clone without installing: `claude --plugin-dir ~/orca-mission-control`.
2. In your repo, type `/mission-control-setup`. Setup:
   - checks the tools and stops with a fix line for each missing one;
   - asks first which repo or repos to work with;
   - reads each repo and GitHub (read-only): CI, required checks, merge queue, CODEOWNERS, environments, who approves, your naming habits;
   - asks only what it could not find, each question with a proposed answer;
   - writes a git-ignored home (default `~/mission-control`) with `config.toml`, `local/`, `projects/` and the compiled `PLAYBOOK.md`;
   - tells you how to store each API key in the keychain (`bin/mc-key <item>` in a normal terminal), shows the permission rules (it never adds them), and proposes the permissions for Autonomous mode.
3. Review the repositories and permissions before starting the dashboard, watchdog and dispatcher. For a rehearsal keep `MC_DRY=1`.

Run `/mission-control-setup <area>` at any time to change one area. `bin/mc-doctor` checks the machine, the config and the playbook, with one fix line per problem.

## How it works

```mermaid
flowchart LR
  you([You]) <--> desk[Front desk<br/>Orca agent]
  desk --> boards[(Home folder<br/>config.toml, boards,<br/>PLAYBOOK.md)]
  dispatcher[Dispatcher<br/>Orca agent] --> boards
  dispatcher --> items[Item agents<br/>one Orca workspace each]
  items --> repo[(Your repo<br/>branches and PRs)]
  watchdog[bin/watchdog] --> dispatcher
  autopilot[bin/autopilot] --> repo
  autopilot --> boards
  boards --> dashboard[bin/dashboard<br/>local web page]
  dashboard --> you
  handlers[Area handlers<br/>tracker, approval, audit,<br/>releases, bugs, reviews, notify] --- dispatcher
  shim[PATH shim<br/>dry mode and write kinds] --- items
  shim --- autopilot
```

- **Front desk**: the agent you talk to. It answers and steers. It never runs timers or monitoring.
- **Dispatcher**: a second agent that handles events and watchdog messages. It takes in work, starts item agents, and writes the boards.
- **Item agents**: one long-lived agent per item, in its own Orca workspace. It drives the item from build to merge.
- **Watchdog and autopilot**: scripts for the mechanical work: restart and nudge sessions, add labels, queue PRs, clean up, keep each item's latest agent open, close replaced agents and finished setup tabs, track releases, stop items over budget, pause at the usage limit.
- **Dashboard**: a local page with what needs you, the pipeline per item, and links: Open in Orca, Watch, Test here, PR, Release.

### Areas and handlers

Each part of the flow that differs between teams is an **area**. `config.toml` names a **handler skill** for each area. A handler is a `SKILL.md` (text for the agents) and an optional `adapter` (a script that prints JSON). Shipped handlers:

| Area | Shipped handlers |
|---|---|
| tracker (required) | `tracker-linear`, `tracker-github` (labels as status), `tracker-files` (one Markdown file per issue) |
| approval (required) | `approval-human` (default), `approval-bot` (a review bot, optionally then a self-approve label) |
| audit (required) | `audit-default` |
| releases | `releases-github-environments` |
| bugs | `bugs-sentry` |
| team_reviews | `reviews-github-requests`, `reviews-slack-dm` |
| notify | `notify-macos`, `notify-slack-dm` |

Your own handler goes in `~/mission-control/local/skills/<name>/`. Start from a copy of a shipped one; the contract is in `skills/mission-control/reference/areas.md`.

### Workflow steps

The default steps are `DESIGN`, `PLAN_REVIEW`, `SIGNOFF`, `BUILDING`, `OWNER_TRY`, `AUDIT`, `REVIEW`, `MANUAL_TEST`, `PUSHED`, `SHEPHERD`, `APPROVAL`, `QUEUE`, `SHIP_CHECK`, `DONE`. In `config.toml` you can turn steps off, add your own step with a spec file in `local/steps/`, and set an agent, model, effort and token or time budget per step. New workers inherit the [Orca default agent](docs/setup.md#agent-selection) unless pinned. `bin/mc-build` compiles the core, the steps, your handlers and your local rules into one `PLAYBOOK.md`, so agents read one file.

## Safety

- **Dry mode**: `MC_DRY=1` refuses every outside write. A PATH shim classifies every `gh`, `git`, `orca`, `curl`, `docker`, `osascript` and `security` call that finds it first on PATH (the plugin's scripts and the terminals that setup starts; see SECURITY.md).
- **Write kinds**: New setups propose all six: `tracker`, `push`, `label`, `merge`, `approval` (submit PR reviews) and `release` (run workflows, manage GitHub releases). You can turn off any of them before you start. Existing settings are preserved. Missing switches stay off. A refused write becomes a question on the dashboard.
- **Action log**: every outside write is a line in `actions.jsonl` with an undo hint; the dashboard shows the last 50.
- **Fixed hard limits**: never push to the base branch, never `--admin`, never merge over red checks, never put the self-approve label on a PR that touches a protected path or a gate file. Your local files can add limits, never remove these; `mc-build` refuses a playbook without them.
- **Keys**: in the macOS keychain only; see [SECURITY.md](SECURITY.md).

## Tests

```sh
python3 bin/run-tests
```

Run `cd bin && python3 -m unittest tests.test_workspace_setup` for the two-repository rehearsal. For sidebar development, run `npm ci --ignore-scripts` and `npm run check` at the repository root with the Orca CLI on PATH. The check regenerates both packaged sources, typechecks the plugin, runs mock panel and worker tests, and checks the manifest. See [release preparation](docs/orca-release.md).

The Python tests use only the standard library. Each test package runs in a temp home with the shim first on `PATH` and fake tools, so no test reaches your real home or a live service. `evals/scan/` holds fixture repos with the facts the setup scan must find. The scripted setup test with the real Claude CLI runs only with `MC_LLM_TESTS=1`.

## License

MIT, see [LICENSE](LICENSE).
