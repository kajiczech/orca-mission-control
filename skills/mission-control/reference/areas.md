# Areas and handlers

Read this when you call an area, or when you write a handler for one.

## The idea

The core knows the flow: steps, gates, boards, agents, the dashboard. Each part that differs between teams is an area. `config.toml` names one handler skill per area (`[areas.<area>] skill = "<name>"`, and `[areas.<area>.settings]` for its settings). A repo can use another handler for an area (`[repos.areas.<area>]`). An area with no skill is off.

A handler is a skill folder with a `SKILL.md` (front matter `name`, `area`, `contract: 1`; the body tells agents how to work with that tool) and, for areas that scripts read, an executable `adapter`. The playbook includes the SKILL.md body of every chosen handler.

Handlers are looked up first in `<home>/local/skills/<name>/`, then in the plugin's `skills/<name>/`. To change a default, copy it into `local/skills/` with a new name, edit it, and point the config at it.

## The areas

| Area | What it decides | Status |
|---|---|---|
| `tracker` | where work comes from, issue status, issue keys and links | required, default `tracker-files` |
| `approval` | who approves a PR, when autopilot may label and queue it | required, default `approval-human` |
| `audit` | the quality gate before the push | required, default `audit-default` |
| `releases` | what is live, what waits for release, how to release and roll back | optional |
| `bugs` | where production bugs come from and how to rank them | optional |
| `team_reviews` | where teammates' review requests come from | optional |
| `notify` | how to reach the owner | optional |

Shipped handlers: tracker-linear, tracker-github, tracker-files; approval-human, approval-bot; audit-default; releases-github-environments; bugs-sentry; reviews-github-requests, reviews-slack-dm; notify-macos, notify-slack-dm.

## The adapter contract (version 1)

Scripts call `bin/lib/areas.call(area, command, *args, repo_id=...)`. It runs `<handler>/adapter <command> [args]` with:
- `MC_SETTINGS`: the handler's settings as JSON;
- `MC_REPO`: the repo of config.toml as JSON (`id`, `github`, `checkout`, `base`, ...), or `null`;
- `MISSION_CONTROL_HOME`: the home folder;
- `MC_PLUGIN`: the plugin folder. A handler in `local/skills/` can run a shipped adapter with it, for example `os.execv(sys.executable, [sys.executable, f"{os.environ['MC_PLUGIN']}/skills/approval-bot/adapter", *sys.argv[1:]])`, and change only the text of its SKILL.md.

The adapter prints one JSON value on stdout and exits 0. The shim is first on the adapter's PATH. It refuses `curl` to a host it does not know, so an adapter for another service makes its HTTP calls in its own language (Python: `urllib.request`). The panel opens issue links only on GitHub, Linear, Sentry and the `https` host in your tracker's `issue_url`. A handler with another `contract` number is refused. Any other exit, bad JSON or a wrong shape is an error (`AreaUnavailable`): the caller reports it and never reads it as "nothing there". A WRITE command runs only when its write kind is on in `[writes]` and `MC_DRY` is not set, and it is logged in `actions.jsonl`.

| Area | Command | Kind | Output |
|---|---|---|---|
| `tracker` | `describe` | READ | `{key_pattern, issue_url}`: a regular expression for issue keys, and a URL with `{key}` |
| `tracker` | `issues` | READ | `[{key, title, state, url}]` for the project given as argument; `state` is one of BACKLOG, TODO, IN_PROGRESS, IN_REVIEW, DONE, CANCELED. Only TODO means "start it"; BACKLOG means "known, not started by itself" |
| `tracker` | `set-status` | WRITE `tracker` | `{ok, message}` for `<key> <state>` |
| `approval` | `verdict` | READ | `{state}` for `<pr number>`: NONE, PENDING, APPROVED, CHANGES or LOCKED |
| `releases` | `status` | READ | one entry per app: live commit, waiting runs, unreleased PRs, history |
| `releases` | `approve` | WRITE `merge` | `{ok, message}` for `<app> <run id>` |
| `releases` | `rerun` | WRITE `merge` | `{ok, message}` for `<app> <run id> <job id>` (a rollback) |
| `bugs` | `rank` | READ | `[{id, title, score, url, users, events, why}]`, best first |
| `team_reviews` | `requests` | READ | `[{number, title, author, url, requested_at}]` |
| `notify` | `send` | WRITE `notify` | `{ok}` for `<title> <text>`; allowed whenever `MC_DRY` is not set |

The `audit` area has no adapter: agents run it from the handler's SKILL.md text.

## What a handler must never do

- Write anything from a READ command.
- Print a key, or put a key in argv, the environment or a file. Keys stay in the login keychain; the wrappers in `bin/` read them at call time (`settings.key_item` names the item).
- Loosen a hard limit, or call another area's tool.
- Post in a team channel. A handler may message the owner only.

## Writing a handler

1. Copy the closest shipped handler into `<home>/local/skills/<your-name>/` and change `name` in its front matter.
2. Edit the SKILL.md body: what agents do with this tool, its settings, and a "Never" list.
3. If the area has commands, edit `adapter` (any language; Python needs only the standard library). Keep the output shapes above.
4. Point `config.toml` at it, run `bin/mc-doctor`, then `bin/mc-build`.
