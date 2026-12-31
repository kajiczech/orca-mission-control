## One tick

Load, handle events first, reconcile, answer, dispatch, write: reference/dispatcher.md, One tick.

## Dry run and write kinds

- `MC_DRY=1` (a rehearsal): every outside write is refused by the command shim (exit 97). Reads go on. The dashboard shows a DRY RUN banner and its buttons do nothing.
- Without `MC_DRY`, a write runs only when its kind is on in `config.toml` `[writes]`: `tracker` (issue status), `push` (branches, PRs and their comments), `label`, `merge` (merge or queue a PR, approve or re-run a deploy), `approval` (submit a PR review), `release` (start a workflow, change a GitHub release). A write of a kind that is off is refused. The owner gets one ask per kind in Needs you, which ends when the kind is on. Do not work around a refusal; tell the owner which kind to turn on.
- Every outside write that ran is in `actions.jsonl` with an undo hint; the dashboard shows the last 50.
