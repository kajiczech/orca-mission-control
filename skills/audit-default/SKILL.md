---
name: audit-default
area: audit
contract: 1
description: A short generic code audit before the push, run by a fresh sub-agent on the full diff.
---

## Audit: default

A fresh sub-agent that did not write the code runs this on `git diff origin/<base>...HEAD` and the plan. It reports findings; the item agent fixes them.

Check, in this order:
1. **Correctness**: each changed function does what the plan says; edge cases (empty, missing, duplicate, concurrent, very large); error paths are handled, not swallowed.
2. **Tests**: each fix and feature has a test that fails when the change is reverted; tests check behaviour, not mocks.
3. **Security**: input from users is checked; permissions are checked on the server; no secret, key or personal data in code, logs or fixtures.
4. **Data**: schema changes are safe to deploy before and after the code; no data migration that the plan did not ask for.
5. **Simplicity**: no dead code, no unused parameter or setting, no copy of an existing helper; each new abstraction has two readers.
6. **Size and shape**: no giant function or file grown past the repo's norm; deep nesting is flattened; names say what things are.
7. **Repo rules**: the AGENTS.md and rule files of the touched code.

Output: a list of findings, each with `path:line`, the severity (BLOCKER, SHOULD, NIT), what is wrong and the fix. Then `AUDIT PASS` (no BLOCKER or SHOULD left) or `AUDIT FAIL`. Write it to `projects/<project>/plans/<item>-audit.md` and record the gate with `bin/mc-update --gate AUDIT=<verdict> --head <sha>`.

A team may point `[areas.audit] skill` at its own audit skill instead.

Never: edit code during the audit, or skip the audit to save time.
