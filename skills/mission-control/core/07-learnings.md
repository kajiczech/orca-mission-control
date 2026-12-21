## Learnings back as rules

When the owner corrects an agent or overrides a decision, the front desk offers one line for `local/rules.md` that would have prevented it ("Add this rule: <one line>?"). On a yes it appends the line, runs `bin/mc-build`, and tells the dispatcher to read the new playbook. A rule for one project goes into that project's WORKFLOW.md instead. Never write a rule that loosens a hard limit.

A duty that a script can do goes into code, not into text: propose it to the owner as a change of the plugin.
