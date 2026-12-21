---
name: notify-slack-dm
area: notify
contract: 1
description: Reach the owner with a Slack direct message to themselves.
---

## Notify: Slack direct message

This handler has no adapter: the sender uses the Slack tools that the current agent has (an MCP connector).

- Send the one-line notification (reference/owner.md, Notifications) as a direct message to `settings.owner_slack_user` only.
- Under `MC_DRY=1`, send nothing; say in the session that you would have sent it.

Settings (`[areas.notify.settings]`): `owner_slack_user` = the owner's Slack user id.

Never: post in a channel, message another person, or send the same event twice.
