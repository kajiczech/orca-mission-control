---
name: approval-bot
area: approval
contract: 1
description: A review bot gives the verdict on a PR; with BOT_THEN_LABEL, no verdict leads to a fresh audit and the self-approve label.
---

## Approval: review bot

- Mode (`settings.mode`): `BOT` (the bot's approval is the approval) or `BOT_THEN_LABEL` (the bot first; without a verdict, autopilot may add the self-approve label).
- Trigger the bot right after `gh pr ready <n>`: with `bot.trigger = "REQUEST"` request it as a reviewer (`gh pr edit <n> --add-reviewer <bot.login>`); with `"MENTION"` post one comment that mentions it. No verdict 10 minutes later: trigger once more.
- The `verdict` command reads its newest review: APPROVED, CHANGES (fix the findings, push, trigger again), LOCKED (a review with `bot.lock_marker` in its body: the bot is still working; wait), PENDING (requested, no review yet) or NONE.
- With `BOT_THEN_LABEL` and still no verdict: run a fresh audit (the audit handler) on the full diff, fix the findings, then let autopilot add `settings.label`. Autopilot adds it only when every condition of reference/shipping.md, APPROVAL holds, and NEVER on a PR that touches a protected path, a gate file or a payment path (below). Such a PR waits for the approval its owners give; it goes to the owner as a decision, never as a review ask.
- A bot CHANGES verdict blocks the label until a newer verdict.

Settings (`[areas.approval.settings]`):
- `mode`: `BOT` or `BOT_THEN_LABEL`.
- `label`: the self-approve label (only with `BOT_THEN_LABEL`).
- `bot`: `{ login = "<bot login>", trigger = "REQUEST" | "MENTION", lock_marker = "<text in a lock review>" }`.
- `protected_paths`: path prefixes that never take the label (default `infra/`, `.github/`). A path with `payment`, `subscription` or `billing` in a folder or file name never takes it either; no setting changes that.
- `gate_files`: more paths that never take the label; `gate_files_from`: a JSON file in the repo with such a list.

Never: dismiss a review, approve a PR as a person, or add the label by hand.
