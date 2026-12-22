# The interview, area by area

Ask only what the facts do not answer. Each question comes with your proposal and the evidence for it ("42 of 50 merged PRs were approved by review-bot[bot], so I propose…"). One question at a time. Save each answer to the draft at once.

| Key | Question in plain words | Facts that answer it |
|---|---|---|
| `owner` | "Your GitHub login is alice, right?" | `gh api user` through mc-scan's own PRs |
| `repos` | "This repo's base branch is main and Orca knows it as shop, right?" | `github`, `base_branch`, `orca worktree list` |
| `areas.tracker` | "Where do you track work?" Linear, GitHub Issues, or issue files in the home | `tracker_keys` (KEY-123 in commits), `hash_refs`, connected tools |
| `areas.approval` | "Who approves a PR?" A person, a review bot, or the bot and then a self-approve label | `approver`, `merged_without_approval`, `required_approvals`, CODEOWNERS |
| `areas.approval.settings.protected_paths` | "Which paths must never get a self-approval?" | CODEOWNERS paths, infrastructure folders, `.github/` |
| `areas.audit` | "Which quality check runs before a push?" | `repo_skills` (an audit or review skill), else `audit-default` |
| `areas.releases` | Propose release warnings and deployment order using the evidence below. | `deploy_workflow`, `environment`, `workflow_runs`, `api_schema`, `migration_files`, `deployment_dependency`, `deployment_schema` |
| `areas.bugs` | "Should I take bugs from an error tracker?" | connected tools; off by default |
| `areas.team_reviews` | "Should I prepare the reviews teammates ask you for?" | `own_reviews`; off by default |
| `areas.notify` | "How should I reach you?" A macOS notification, a Slack message to yourself, or only the dashboard | the platform; connected tools |
| `steps` | "Here is the default flow. Any step to turn off or add?" | `repo_skills`, the team's habits; keep the default when unsure |
| `models`, budgets | "Any limit per item?" | inherit the worker from Orca Settings → Agents, no model pins or budget unless requested |

For a new home propose Autonomous with tracker-files, approval-human, audit-default and the default steps. Show all six proposed permissions (`tracker`, `push`, `label`, `merge`, `approval`, `release`) in plain words before saving. Keep the owner’s restrictions, and leave all six off for a rehearsal.

A wrong guess costs a question; a wrong config costs trust. When the evidence is thin, say so and ask.

## Release warnings

Use the read-only `bin/mc-setup --suggest-releases <checkout>` result for each repo. If there is evidence, proactively offer a short recommendation during setup. Name the apps, the schema file and an example migration with its count. Explain which app should ship first and why. For example, “The web deployment references the API’s OpenAPI file. I can warn you to release the API before Web when it changes, and flag new database migrations. Enable those warnings?”

- Match `deployment_order` jobs and `schema_consumers` to actual production apps using GitHub environments, reviewers, workflow runs and app paths. A workflow referencing a backend schema can indicate a dependency across separate workflows. Treat `deploy_first_candidate` as a hint and confirm the provider. Build jobs, stages of one app and unresolved expressions are insufficient evidence of an app dependency.
- Prefer a contract referenced by a deployment. If several remain, ask which to track. Check the migration family and scope against that service. Offer only the relevant warnings. If there is no evidence, skip the warning questions.
- After acceptance, use `releases-github-environments` for confirmed GitHub deployments. Merge only the approved `settings.schema_path` and `settings.migration_pattern` into the release settings. Set `deploy_first = true` on the confirmed provider in `settings.apps`, never on a consumer. Verify the app paths cover those files. Keep each repo’s settings separate using `repos[].areas.releases` for overrides. Preserve existing settings on resume or repair. Never copy candidate lists into config.
- The handler supports one schema and one first app per repo. Explain conflicts instead of silently choosing. These warnings flag file changes and release order. They do not determine compatibility or authorize a deployment.
