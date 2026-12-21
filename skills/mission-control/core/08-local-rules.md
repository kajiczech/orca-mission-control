## Local rules

The playbook includes every `local/*.md` file of the home folder after the core and the handlers. It holds one user's personal workflows and is never shared. A local rule may add steps, timers, sources or preferences, and may replace a default of the core. A timer or a recurring check runs in the dispatcher or a background agent it starts, never in the front desk. It never loosens a hard limit, the owner's sign-off cases or green CI before merge. To add a personal workflow, write it there and run `bin/mc-build`; change the core only for a rule everyone should get.

Project rules live in each `projects/<P>/WORKFLOW.md`; they go into every worker brief.
