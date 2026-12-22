# Security

## Report a problem

Please do not open a public issue for a security problem. Use GitHub's private vulnerability reporting on this repository ("Security" tab, "Report a vulnerability"). Give the steps to reproduce and the version (`orca-plugin.json`). You get an answer within 7 days.

## What enforces the rules

A command filter (`bin/shim`) stands in for `gh`, `git`, `orca`, `curl`, `docker`, `osascript` and `security`. It works only when its folder is first on `PATH`.

| Who runs the command | Filtered? |
|---|---|
| The plugin's scripts: watchdog, autopilot, dashboard | Yes |
| The dispatcher | Yes, it inherits the path from its terminal |
| Setup and Front Desk | Only commands that go through the private command runner. The agent is told to use it for every command. |
| Item agents that Orca starts | **No.** They follow the rules as written instructions only (an open point). |

The filter prevents mistakes. It is not a sandbox. It does not limit the agent's own tools, a command called by its full path, or the credentials in another terminal. Review the permissions of your agents before setup, and protect your base branch on GitHub.

## What Mission Control may change

- Setup proposes six write kinds, all on: `tracker`, `push`, `label`, `merge`, `approval` and `release`. Review them before you select **Start Autonomous**. A kind that is missing in `config.toml` is off, and an update never turns one on.
- `approval` covers GitHub reviews. `release` covers starting workflows and changing GitHub releases. `merge` also covers environment approvals and job re-runs.
- A merge also needs `allow.merge_queue: true` in the project's `WORKFLOW.md`. The self-approve label needs `allow.self_approve_label: true` or a decision line for that pull request.
- A command is a read only when its form is on a list of known reads. Every other form is a write. Unknown HTTP writes are refused.
- `MC_DRY=1` refuses every outside write and blocks activation.
- Each outside write that ran is logged in `actions.jsonl` with an undo hint.
- Config and local files cannot remove the fixed limits: never push to the base branch, never `--admin`, never merge over red checks, never self-approve a protected path.

## Keys

- API keys (for example Linear and Sentry) live only in the macOS login keychain. Store one with `bin/mc-key <item>` in a normal terminal. `security` asks for the value itself, so it is never on a command line, in the shell history or in an agent transcript.
- `config.toml` holds only the name of the keychain item (`key_item`).
- Only the wrappers `bin/linear-gql` and `bin/sentry-api` read a key, at call time. They pass it to `curl` on stdin, so it is never in an argument, an environment variable, a file or the output.
- Setup never asks for a key in an agent session. In dry mode the filter refuses every `security` call except a wrapper's read of an item that `config.toml` names.

## The Orca panel

The panel runs in an isolated frame. Its worker runs as your macOS account. These are powerful grants:

| Access | Used for |
|---|---|
| Read workspaces | Find your local workspaces |
| Write workspaces | Bring a terminal to the front |
| Launch agents | Start Setup and Front Desk |
| Private storage | Remember the home, workspace and terminal ids |

The plugin does not change Orca settings or agent permissions.

- The worker unpacks the readable runtime to a folder per version under `~/.local/share/orca-mission-control`. The command runner for Front Desk is in its `desk` folder.
- **Setup** may create the home, its Git ignore entries, a private Git repository for the boards, and a setup proposal.
- The panel is read-only until a watchdog started with `--panel` runs live for the same home. Front Desk commands stay in dry mode until then too.
- The panel talks to a local Python process through a private pipe and opens no port. That process saves a private snapshot in the home for the watchdog's checks.

## Your data

- Config, rules, boards, issues and logs stay in the home. They are git-ignored, and setup checks that with `git check-ignore`.
- The watchdog and the dispatcher read the chats of the agents in the workspaces of your items. What you type there, with the agent's answer, waits in `.cache/owner-chats.json` in the home until the dispatcher has read it. Then it is part of the dispatcher's session, and the dispatcher may note a decision on the board. Do not type a key into an item's chat.
- The dashboard can show private plans, reviews and screenshots. The optional web view listens on this machine only (`127.0.0.1`). Keep it there.
