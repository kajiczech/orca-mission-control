---
name: notify-macos
area: notify
contract: 1
description: Reach the owner with a macOS notification.
---

## Notify: macOS notification

- Send one line through the adapter: `send "<title>" "<text>"` (text under 200 characters, the action first). The events that deserve it are in reference/owner.md, Notifications.
- In a dry run (`MC_DRY=1`) nothing is sent; the Needs-you list still shows the ask.

No settings.

Never: send more than one notification for the same event.
