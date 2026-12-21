# Mission Control

## What it does

Mission Control lets one developer run many pieces of work at the same time with AI agents, and stay in charge of the decisions only.

- **Takes in work** from the tracker (the tracker handler), and, when those areas are on, from production errors (the bugs handler) and from teammates' review requests (the team_reviews handler).
- **Gets each item done** in its own Orca workspace: agents design and plan it, build it test-first, audit and review the code, and test it by hand in a browser or simulator, with screenshots.
- **Ships it**: opens one pull request, fixes CI and review findings, gets the approval the approval handler asks for, queues it, and checks the release.
- **Asks the owner only when a human is needed**: a product decision, a plan sign-off, a look-and-feel test, a production approval. Everything else it decides itself and logs.
- **Shows everything on one local dashboard**: what needs the owner, every item's progress step by step, agents, pull requests, screenshots, the action log, cost per item, services and ports.
- **Keeps itself running**: a watchdog nudges it when it misses an event, an autopilot script does the mechanical steps (labels, queue, cleanup, release tracking, budgets, the usage cap), and it pauses at the usage limit.

## Where things are

- The plugin (this skill, `bin/` scripts, the handler skills) is code. It holds no personal data.
- The home folder `$MISSION_CONTROL_HOME` (default `~/mission-control`) holds the state: `config.toml`, `local/` (personal rules, handler skills and step specs), `projects/` (boards, plans, gates, needs, screenshots), `issues/` (tracker-files issues), `PLAYBOOK.md`, `actions.jsonl` and `shim.log`. Everything personal there is git-ignored.
- `config.toml` names the repos, the workflow steps, the area handlers, the write kinds that are on, the models and the budgets (reference/config.md).
- `PLAYBOOK.md` is compiled by `bin/mc-build` from this core, the steps, the chosen handlers and the local rules. Agents read the playbook; the sources stay the source of truth.
