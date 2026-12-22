---
name: mission-control
description: Mission Control runs a developer's flow of work with AI agents in Orca. It takes issues from a tracker, has agents design, build, test and ship each one in its own Orca workspace, watches CI, merges and releases, and brings the owner only the decisions, tests and approvals that need a human, on one local dashboard. Use when the owner says "mission control", "run Mission Control", "continue the project", "status", or the dispatcher starts a tick.
---

# Mission Control

Run the installed plugin’s `bin/mc-build` before each session or dispatch tick. If it fails, stop and report the error. Read `$MISSION_CONTROL_HOME/PLAYBOOK.md` (default home `~/mission-control`) and follow it. It holds the core rules, the hard limits, the workflow steps and the chosen handlers.

If there is no `config.toml`, start with the `mission-control-setup` skill. Select only the handlers listed for the repository in the project’s WORKFLOW.md. Never use another repository’s approval or deployment rules.
