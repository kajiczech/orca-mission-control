# Mission Control

Mission Control lets one developer run many pieces of work at the same time with AI agents. It takes issues from the tracker, gets each one designed, built, tested and shipped in its own Orca workspace, and brings the owner only the decisions, tests and approvals that need a human. Everything else it decides itself and logs.

## Where things are

- The plugin (this skill, `bin/` scripts, the handler skills) is code. It holds no personal data.
- The home folder `$MISSION_CONTROL_HOME` (default `~/mission-control`) holds the state: `config.toml`, `local/` (personal rules, handler skills and step specs), `projects/` (boards, plans, gates, needs, screenshots), `issues/` (tracker-files issues), `PLAYBOOK.md`, `actions.jsonl` and `shim.log`. Everything personal there is git-ignored.
- `config.toml` names the repos, the workflow steps, the area handlers, the write kinds that are on, the models and the budgets (reference/config.md).
- `PLAYBOOK.md` is compiled by `bin/mc-build` from this core, the steps, the chosen handlers and the local rules. Agents read the playbook; the sources stay the source of truth.
