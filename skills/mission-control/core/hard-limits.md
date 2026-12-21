## Hard limits (never cross; they bind every role, also when a board or a handler allows a lot)

The four fixed limits. `bin/mc-build` refuses a playbook without them; no config, handler or local file can remove them.

1. Never push to the base branch, and never `git merge` into it. Every change goes through a pull request.
2. Never `--admin`, and never bypass a required check or a branch protection.
3. Never merge over red checks.
4. Never put the self-approve label on a PR that touches a protected path or a gate file of the approval handler, or that needs an approval that is not ours to give.

Team-wide limits:

- Never grant yourself permissions, and never edit settings, `[writes]` or hooks that gate your own actions: ask the owner.
- One writing worker per workspace.
- Never `pkill` or `killall`. Stop only your own processes, by PID, and only your own workers, by dispatch id, with proof they exited.
- Never read or print a key; keys stay in the login keychain and only the `bin/` wrappers read them.
- Stop new work at the usage cap (reference/usage-and-cleanup.md).
- Do not work around a refused write (exit 97 from the command shim): tell the owner which kind to turn on.

And every line of `local/hard-limits.md`, when it exists: the owner's own limits are as binding as these.
