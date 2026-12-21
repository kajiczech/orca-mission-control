# Security

## How keys are kept

- API keys (for example Linear and Sentry) live only in the macOS login keychain. Store one with `bin/mc-key <item>` in a normal terminal: `security` asks for the value itself, so it is never on a command line, in the shell history or in an agent transcript.
- The name of each keychain item is a setting of the handler that uses it (`key_item` in `config.toml`). The config holds names only, never values.
- Only the key wrappers in `bin/` (`linear-gql`, `sentry-api`) read a key, at call time. A wrapper passes the key to `curl` in a config on stdin (`curl -K -`), so the key is never in argv, an environment variable or a file, and never in the output.
- Agents never read or print a key, and never run `security find-generic-password` themselves. Under `MC_DRY=1` the PATH shim refuses every `security` call except a key wrapper's read of an item that `config.toml` names.
- Setup never asks for a key in an agent session.

## What Mission Control may change

- Setup proposes Autonomous with tracker updates, pushes, labels, merges, PR reviews and GitHub release commands enabled. Review the repositories and permissions before selecting **Start Autonomous**. The plugin registers the local home folder if needed and starts the watchdog and dispatcher. Existing switches are preserved and missing switches stay off. An explicit `MC_DRY=1` blocks activation.
- The shim sees a command only when its folder (`bin/shim`) is first on PATH. Every script of the plugin puts it there for its own children (`lib/proc.py`). The dispatcher inherits that path from its terminal command. Front Desk uses the command runner described below. Item agents that Orca starts do not get it yet: their own commands are not checked by the shim (an open point).
- A command is a read only in a known read shape (an allowlist). Every other form is a write.
- `writes.approval` gates GitHub PR reviews. `writes.release` gates workflow dispatch and GitHub release changes. Existing environment approvals and job re-runs use `writes.merge`. Unknown HTTP writes are refused. Existing homes must explicitly enable new switches.
- Every outside write that runs is logged in `actions.jsonl` with an undo hint.
- Fixed hard limits (never push to the base branch, never `--admin`, never merge over red checks, never self-approve a protected path) cannot be removed by config or local files.
- Personal files in the home folder (config, rules, boards, issues, logs) are git-ignored; setup checks that with `git check-ignore`.

## Report a problem

Please do not open a public issue for a security problem. Use GitHub's private vulnerability reporting on this repository ("Security" tab, "Report a vulnerability"). Give the steps to reproduce and the version (`orca-plugin.json`). You get an answer within 7 days.

## Orca sidebar

The panel runs in an isolated frame. Its trusted worker runs as your account. It needs workspace read access for discovery, workspace write access for focusing terminals, agent launch access for Front Desk, private storage for the home and workspace and terminal IDs. These are powerful grants. The code targets local workspaces. It does not change Orca or agent permission settings.

The installed worker unpacks the bundled, readable runtime to a versioned directory under `~/.local/share/orca-mission-control`. Personal answers and project files live separately in the selected home. Clicking Setup may create that home, Git ignore entries, a private project repository and a setup proposal. Orca launches the default terminal agent with local setup instructions. The launch API has no environment parameter. The plugin creates a private command runner under `~/.local/share/orca-mission-control/desk` and instructs the agent to use it for every command. This sets the home, repository candidate and shim path. Each command runs in dry mode unless this home has a recent panel watchdog heartbeat. An explicit `MC_DRY=1` still takes precedence. The agent’s own tools and commands outside the runner do not inherit those restrictions. Review agent permissions before setup.

The Orca panel uses a private pipe to a local Python collector. The collector saves a private snapshot in the home cache for watchdog checks. A fresh live watchdog started with `--panel` in the same home is required for panel writes. A dry session cannot enable them. The optional standalone web view is independent.

The dashboard can show private plans, reviews and screenshots. Keep it on loopback. GitHub reviews, releases, rollback and replies can have real effects when a separately started service has dry mode off. The write switches control the operations described above. They do not sandbox a trusted worker or override the credentials of a separate terminal.
